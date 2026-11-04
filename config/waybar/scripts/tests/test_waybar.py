"""Offline checks for weather failures and GPU memory reporting."""

import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch


def load_script(name):
    path = Path(__file__).resolve().parents[1] / f"waybar-{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


weather = load_script("wttr")
gpu = load_script("gpu")
NOW = datetime(2026, 10, 23, 9)


def forecast():
    condition = {
        "weatherCode": "113", "temp_F": "47", "temp_C": "8",
        "FeelsLikeF": "44", "FeelsLikeC": "7", "humidity": "68",
        "windspeedKmph": "10", "weatherDesc": [{"value": "Clear & cold"}],
    }
    return {
        "current_condition": [condition],
        "nearest_area": [{"areaName": [{"value": "A < B"}]}],
        "weather": [{
            "date": "2026-10-23", "maxtempF": "54", "mintempF": "46",
            "maxtempC": "12", "mintempC": "8",
            "hourly": [dict(condition, time=str(hour * 100)) for hour in (6, 9, 12)],
        }],
    }


class WeatherTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache = Path(self.directory.name) / "weather.json"
        self.cache_patch = patch.object(weather, "cache_path", return_value=self.cache)
        self.cache_patch.start()
        self.addCleanup(self.cache_patch.stop)

    def test_forecast_hours_and_temperature_are_not_global(self):
        self.assertEqual([weather.format_time(t) for t in (0, 300, 1000, 1200, 2100)],
                         ["00:00", "03:00", "10:00", "12:00", "21:00"])
        self.assertEqual(weather.format_temp("-2", "C"), "-2°C")
        output = weather.render_weather(forecast(), now=NOW)
        self.assertEqual(output["text"], "☀️ 8°C")
        self.assertIn("09:00", output["tooltip"])
        self.assertNotIn("06:00", output["tooltip"])

    def test_units_unknown_codes_and_markup(self):
        data = forecast()
        data["current_condition"][0]["weatherCode"] = "999"
        output = weather.render_weather(data, "C", NOW)
        self.assertEqual(output["text"], "🌡️ 8°C")
        self.assertIn("A &lt; B", output["tooltip"])
        self.assertIn("Clear &amp; cold", output["tooltip"])
        self.assertEqual(weather.format_chances({}), "")

    def test_clear_night_uses_moon(self):
        condition = forecast()["current_condition"][0]
        condition["weatherIconUrl"] = [{"value": "clear_sky_night.png"}]
        self.assertEqual(weather.weather_icon(condition), "🌙")

    def test_success_is_cached(self):
        with patch.object(weather, "urlopen", return_value=io.StringIO(json.dumps(forecast()))):
            output = weather.get_weather(now=NOW)
        self.assertEqual(output["class"], "weather")
        self.assertIn("°C", output["text"])
        self.assertEqual(json.loads(self.cache.read_text())["weather"], forecast())

    def test_network_failure_uses_recent_cache(self):
        self.cache.write_text(json.dumps({"fetched_at": (NOW - timedelta(minutes=20)).isoformat(),
                                         "weather": forecast()}))
        with patch.object(weather, "urlopen", side_effect=TimeoutError("Timed out")):
            output = weather.get_weather(now=NOW)
        self.assertEqual(output["class"], "stale")
        self.assertIn("Offline", output["tooltip"])

    def test_bad_response_missing_corrupt_and_expired_cache(self):
        for contents in (None, "invalid JSON", json.dumps({
                "fetched_at": (NOW - timedelta(hours=7)).isoformat(), "weather": forecast()})):
            with self.subTest(cache=contents):
                if contents is not None:
                    self.cache.write_text(contents)
                with patch.object(weather, "urlopen", return_value=io.StringIO("{}")):
                    output = weather.get_weather(now=NOW)
                self.assertEqual(output["class"], "error")
                self.assertIn("Click to retry", output["tooltip"])

    def test_read_only_cache_does_not_hide_weather(self):
        with patch.object(weather, "urlopen", return_value=io.StringIO(json.dumps(forecast()))), \
                patch.object(Path, "mkdir", side_effect=PermissionError):
            self.assertEqual(weather.get_weather(now=NOW)["class"], "weather")


class GpuTests(unittest.TestCase):
    def test_multiple_nvidia_devices_use_aggregate_and_individual_totals(self):
        result = subprocess.CompletedProcess([], 0, "GPU A, 1024, 8192\nGPU B, 2048, 8192\n")
        with patch.object(gpu.subprocess, "run", return_value=result):
            devices = gpu.nvidia_memory("nvidia-smi")
        output = gpu.render_memory(devices)
        self.assertEqual(output["text"], "VRAM 3.0/16G")
        self.assertEqual(output["alt"], "VRAM 19%")
        self.assertEqual(output["percentage"], 19)
        self.assertIn("GPU B", output["tooltip"])

    def test_invalid_driver_counters_are_unavailable(self):
        for counter in ("N/A", "NaN", "inf", "-1"):
            result = subprocess.CompletedProcess([], 0, f"GPU, {counter}, 8192\n")
            with self.subTest(counter=counter), patch.object(gpu.subprocess, "run", return_value=result):
                with self.assertRaises(ValueError):
                    gpu.nvidia_memory("nvidia-smi")

    def test_driver_timeout_is_valid_waybar_output(self):
        with patch.object(gpu.shutil, "which", return_value="nvidia-smi"), \
                patch.object(gpu.subprocess, "run", side_effect=subprocess.TimeoutExpired("nvidia-smi", 2)):
            output = gpu.get_memory()
        self.assertEqual(output["class"], "unavailable")
        self.assertEqual(output["alt"], "VRAM N/A")

    def test_amd_sysfs_ignores_connectors_and_missing_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "card0" / "device"
            device.mkdir(parents=True)
            (device / "mem_info_vram_used").write_text(str(1024**3))
            (device / "mem_info_vram_total").write_text(str(8 * 1024**3))
            (root / "card0-DP-1").mkdir()
            (root / "card1").mkdir()
            self.assertEqual(gpu.drm_memory(root), [("AMD GPU (card0)", 1024, 8192)])

    def test_no_dedicated_gpu_hides_module(self):
        with patch.object(gpu.shutil, "which", return_value=None), \
                patch.object(Path, "is_file", return_value=False), \
                patch.object(gpu, "drm_memory", return_value=[]):
            self.assertEqual(gpu.get_memory()["text"], "")


if __name__ == "__main__":
    unittest.main()

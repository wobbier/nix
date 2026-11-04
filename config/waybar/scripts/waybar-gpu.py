#!/usr/bin/env python3
"""Report dedicated NVIDIA or AMD GPU memory to Waybar."""

import csv
import json
import math
import shutil
import subprocess
from html import escape
from pathlib import Path


def nvidia_memory(executable):
    result = subprocess.run(
        [executable, "--query-gpu=name,memory.used,memory.total",
         "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True, timeout=2,
    )
    devices = []
    for row in csv.reader(result.stdout.splitlines(), skipinitialspace=True):
        name, used, total = row
        used, total = float(used), float(total)
        if not (math.isfinite(used) and math.isfinite(total) and used >= 0 and total > 0):
            raise ValueError("Invalid GPU memory counters")
        devices.append((name, used, total))
    if not devices:
        raise ValueError("No NVIDIA memory counters available")
    return devices


def drm_memory(root=Path("/sys/class/drm")):
    devices = []
    for card in sorted(root.glob("card[0-9]*")):
        if not card.name[4:].isdigit():
            continue
        device = card / "device"
        try:
            used = int((device / "mem_info_vram_used").read_text()) / 1024**2
            total = int((device / "mem_info_vram_total").read_text()) / 1024**2
            if used >= 0 and total > 0:
                devices.append((f"AMD GPU ({card.name})", used, total))
        except (OSError, ValueError):
            continue
    return devices


def render_memory(devices):
    used = sum(device[1] for device in devices)
    total = sum(device[2] for device in devices)
    percentage = min(100, round(used / total * 100))
    state = "critical" if percentage >= 95 else "warning" if percentage >= 80 else "normal"
    lines = [f"<b>{escape(name)}</b>\nVRAM: {allocated / 1024:.1f} / "
             f"{capacity / 1024:.1f} GiB ({allocated / capacity:.0%})"
             for name, allocated, capacity in devices]
    return {"text": f"VRAM {used / 1024:.1f}/{total / 1024:.0f}G",
            "alt": f"VRAM {percentage}%",
            "tooltip": "\n\n".join(lines) + "\n\nLeft-click: usage / percentage\nRight-click: open btop",
            "percentage": percentage, "class": state}


def get_memory():
    nvidia = shutil.which("nvidia-smi")
    if not nvidia:
        driver_tool = Path("/run/opengl-driver/bin/nvidia-smi")
        if driver_tool.is_file():
            nvidia = str(driver_tool)
    if nvidia:
        try:
            return render_memory(nvidia_memory(nvidia))
        except (OSError, subprocess.SubprocessError, ValueError):
            return {"text": "VRAM N/A", "alt": "VRAM N/A", "class": "unavailable",
                    "tooltip": "NVIDIA driver did not report VRAM usage. Retrying in 2 seconds."}
    devices = drm_memory()
    if devices:
        return render_memory(devices)
    # Integrated GPUs often share system RAM and have no dedicated VRAM counters.
    return {"text": "", "tooltip": "No dedicated VRAM counters available", "class": "unavailable"}


if __name__ == "__main__":
    print(json.dumps(get_memory(), ensure_ascii=False))

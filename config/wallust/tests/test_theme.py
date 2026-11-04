import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / "theme.py"
spec = importlib.util.spec_from_file_location("wallpaper_theme", MODULE)
theme = importlib.util.module_from_spec(spec)
spec.loader.exec_module(theme)
MOUNTAINS = ["#050000", "#5F5554", "#586D7C", "#7E7476", "#597A92", "#A8835B", "#ACA7B2", "#EAE7EE",
             "#A4A1A6", "#6C5E5D", "#637E92", "#8C7C7F", "#76A3C2", "#E0AF79", "#E6DFED", "#EAE7EE"]


class PaletteTests(unittest.TestCase):
    def test_contrast_on_white_and_black_wallpaper(self):
        palettes = [MOUNTAINS, ["#FFFFFF"] * 16, ["#000000"] * 16,
                    ["#FF0000", "#00FF00", "#0000FF", "#FFFF00", "#FF00FF", "#00FFFF", "#FFFFFF", "#000000"] * 2]
        for samples in palettes:
            with self.subTest(samples=samples):
                colors = theme.build_theme(samples)
                for backdrop in ("#FFFFFF", "#000000"):
                    surfaces = [theme.composite(colors["surface_high"], backdrop, 0.96),
                                theme.composite(colors["background"], backdrop, 0.94)]
                    for bg in surfaces:
                        for key in ("foreground", "muted", "accent", "accent_alt", "success", "warning", "error"):
                            self.assertGreaterEqual(theme.contrast(colors[key], bg), 4.5)
                        self.assertGreaterEqual(theme.contrast(colors["foreground"], bg), 7)

    def test_bar_glass_is_clearer_over_dark_wallpaper_and_always_readable(self):
        dark = theme.build_theme(MOUNTAINS, "#101820")
        bright = theme.build_theme(MOUNTAINS, "#FFFFFF")
        self.assertLess(float(dark["glass_alpha"]), float(bright["glass_alpha"]))
        self.assertLess(float(dark["edge_alpha"]), float(dark["glass_alpha"]))
        for colors in (dark, bright):
            glass = theme.composite(colors["background"], colors["backdrop"], float(colors["glass_alpha"]))
            for key in theme.READABLE:
                self.assertGreaterEqual(theme.contrast(colors[key], glass), 4.5)

    def test_landscape_keeps_blue_primary_and_gold_secondary(self):
        colors = theme.build_theme(MOUNTAINS)
        self.assertTrue(210 < theme.to_oklch(colors["accent"])[2] < 270)
        self.assertTrue(50 < theme.to_oklch(colors["accent_alt"])[2] < 100)

    def test_monochrome_wallpaper_has_restrained_accents(self):
        colors = theme.build_theme(["#808080"] * 16)
        self.assertLess(theme.to_oklch(colors["accent"])[1], 0.04)

    def test_semantic_terminal_hues_and_bright_variants(self):
        colors = theme.build_theme(MOUNTAINS)
        for i, expected in enumerate((25, 150, 85, 255, 325, 200), 1):
            normal = theme.to_oklch(colors[f"color{i}"])
            bright = theme.to_oklch(colors[f"color{i + 8}"])
            self.assertLess(theme.distance(normal[2], expected), 10)
            self.assertGreater(bright[0] - normal[0], 0.05)

    def test_invalid_sampler_output_is_rejected(self):
        for invalid in ([], ["#FFFFFF"] * 15, ["not a color"] * 16, ["#FFFFFF;oops"] * 16):
            with self.assertRaises(ValueError):
                theme.build_theme(invalid)

    def test_all_templates_render_and_code_palette_is_valid_json(self):
        colors = theme.build_theme(MOUNTAINS)
        for template in theme.OUTPUTS:
            rendered = theme.render((theme.ROOT / "templates" / template).read_text(), colors)
            self.assertNotIn("{{", rendered)
            if template.endswith(".json"):
                self.assertEqual(json.loads(rendered)["terminal.ansiGreen"], colors["color2"])


class SettingsTests(unittest.TestCase):
    def test_jsonc_preserves_comments_unrelated_keys_and_trailing_commas(self):
        original = '''{
            // Keep my editor preferences
            "editor.fontSize": 14,
            "path": "https://example.com/{thing}",
            "nested": [{"test": "x,y"}],
            "workbench.colorCustomizations": {
                /* Keep my custom color */ "unrelated.color": "#123456",
                "foreground": "#FFFFFF",
            },
        }'''
        updates = {"workbench.colorCustomizations": {"foreground": "#EEEEEE", "focusBorder": "#88C2EC"}}
        updated = theme.merge_jsonc(original, updates)
        self.assertIn('// Keep my editor preferences', updated)
        self.assertIn('/* Keep my custom color */ "unrelated.color": "#123456"', updated)
        self.assertIn('"foreground": "#EEEEEE"', updated)
        self.assertIn('"editor.fontSize": 14', updated)
        self.assertIn('"path": "https://example.com/{thing}"', updated)
        self.assertEqual(theme.merge_jsonc(updated, updates), updated)

    def test_plain_json_remains_valid_and_existing_values_survive(self):
        original = '{"keep": true, "nested": {"list": [1, 2]}}'
        updated = theme.merge_jsonc(original, {"workbench.colorCustomizations": {"foreground": "#FFFFFF"}})
        self.assertEqual(json.loads(updated)["nested"], {"list": [1, 2]})

    def test_atomic_write_preserves_home_manager_symlink_and_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "actual"
            link = Path(directory) / "linked"
            target.write_text("before")
            target.chmod(0o600)
            link.symlink_to(target)
            theme.atomic_write(link, "after")
            self.assertTrue(link.is_symlink())
            self.assertEqual(target.read_text(), "after")
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()

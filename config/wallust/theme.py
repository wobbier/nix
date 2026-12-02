#!/usr/bin/env python3
"""Turn Wallust wallpaper samples into a contrast-checked desktop palette.

Uses only the Python stdlib. OKLCH keeps lightness and chroma consistent across
wallpapers. UI accents follow the image; terminal hues retain their ANSI meaning.
"""

import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
OUTPUTS = {
    "colors-waybar.css": "waybar/wallust/colors-waybar.css",
    "colors-hyprland.conf": "hypr/wallust/colors-hyprland.conf",
    "colors-hyprland.lua": "hypr/wallust/colors-hyprland.lua",
    "colors-kitty.conf": "kitty/wallust/colors-kitty.conf",
    "colors-rofi.rasi": "rofi/wallust/colors-rofi.rasi",
    "colors-mako.conf": "mako/wallust.conf",
    "colors-btop.theme": "btop/themes/wallust.theme",
    "colors-gtk.css": "wallust/colors-gtk.css",
    "colors-kde.colors": "wallust/Wallpaper.colors",
    "colors-code.json": "wallust/colors-code.json",
}
TOKEN = re.compile(r"{{\s*(\w+)(?:\s*\|\s*(strip|rgb))?\s*}}")
JSON_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|[{}\[\]:,]|[^\s{}\[\]:,]+')
READABLE = ("foreground", "muted", "accent", "accent_alt", "success", "warning", "error")
# Raised surfaces (hover pills, selections) are checked as near-opaque glass.
RAISED_OPACITY = 0.96
# Mako fills with background at E0 alpha over whatever window is underneath.
MAKO_OPACITY = 0.88
# Waybar fills with background at the lowest alpha in this range that keeps
# bar text readable over the brightest blurred patch of wallpaper behind it.
GLASS_RANGE = (0.45, 0.85)
BAR_STRIP = 64  # Waybar margin-top + height, plus blur bleed (logical px)


def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def luminance(color):
    return sum(linear(v) * w for v, w in zip(rgb(color), (0.2126, 0.7152, 0.0722)))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


def hex_rgb(values):
    return "#" + "".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in values)


def composite(foreground, background, opacity):
    return hex_rgb(a * opacity + b * (1 - opacity) for a, b in zip(rgb(foreground), rgb(background)))


def to_oklch(color):
    r, g, b = map(linear, rgb(color))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    light = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return light, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def oklch(light, chroma, hue):
    """Reduce chroma into sRGB gamut, preserving perceptual hue and lightness."""
    for _ in range(80):
        a = chroma * math.cos(math.radians(hue))
        b = chroma * math.sin(math.radians(hue))
        l = (light + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m = (light - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s = (light - 0.0894841775 * a - 1.2914855480 * b) ** 3
        values = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                  -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                  -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if all(-0.00001 <= v <= 1.00001 for v in values):
            return hex_rgb(12.92 * v if v <= 0.0031308 else 1.055 * max(0, v) ** (1 / 2.4) - 0.055 for v in values)
        chroma *= 0.94
    raise ValueError("Cannot map color into sRGB")


def distance(a, b):
    return abs((a - b + 180) % 360 - 180)


def readable(color, backgrounds, minimum=4.5):
    light, chroma, hue = to_oklch(color)
    for _ in range(100):
        if min(contrast(color, bg) for bg in backgrounds) >= minimum:
            return color
        light = min(1.0, light + 0.005)
        color = oklch(light, chroma, hue)
    raise ValueError(f"Cannot reach contrast {minimum} for {color}")


def bar_backdrop(wallpaper):
    """Brightest blurred patch of wallpaper behind Waybar, cropped to fill as awww shows it.

    Falls back to white, the worst case, when the monitor or image cannot be read.
    """
    try:
        monitors = json.loads(subprocess.run(["hyprctl", "-j", "monitors"], check=True, capture_output=True,
                                             text=True, timeout=5).stdout)
        monitor = next(m for m in monitors if m["focused"])
        width, height = monitor["width"], monitor["height"]
        strip = round(BAR_STRIP * monitor["scale"])
        # 32px blocks approximate Hyprland's blur behind the bar.
        crop = (f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
                f"crop={width}:{strip}:0:0,scale={width // 32}:2:flags=area")
        pixels = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wallpaper), "-frames:v", "1", "-vf", crop,
                                 "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                check=True, capture_output=True, timeout=30).stdout
        return max(("#" + pixels[i:i + 3].hex().upper() for i in range(0, len(pixels) - 2, 3)), key=luminance)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, StopIteration):
        return "#FFFFFF"


def glass_alpha(theme, backdrop):
    """Most see-through bar fill that keeps bar text readable over the backdrop."""
    alpha, highest = GLASS_RANGE
    while alpha < highest:
        glass = composite(theme["background"], backdrop, alpha)
        if contrast(theme["foreground"], glass) >= 7 and all(contrast(theme[k], glass) >= 4.5 for k in READABLE):
            return round(alpha, 2)
        alpha += 0.05
    return highest


def build_theme(samples, backdrop="#FFFFFF"):
    if len(samples) != 16 or not all(re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in samples):
        raise ValueError("Wallust must return exactly sixteen #RRGGBB colors")
    candidates = [to_oklch(c) for c in samples[1:7] + samples[9:15]]
    candidates = [c for c in candidates if c[1] >= 0.035 and 0.25 < c[0] < 0.9]
    # Clusters beat isolated saturated pixels: mountains should stay blue even
    # when a tiny lantern produces a strong gold sample.
    if candidates:
        primary = max(candidates, key=lambda c: sum(p[1] * max(0, 1 - distance(c[2], p[2]) / 50) for p in candidates))
        secondary = max(candidates, key=lambda c: min(distance(c[2], primary[2]), 140) * c[1])
        hue = primary[2]
        secondary_hue = secondary[2] if distance(secondary[2], hue) >= 45 else (hue + 65) % 360
        chroma = min(0.14, max(0.085, primary[1] * 1.25))
    else:
        # Grayscale images get restrained silver instead of a random accent.
        hue, secondary_hue, chroma = 250, 285, 0.025
    theme = {
        "background": oklch(0.175, min(chroma * 0.23, 0.025), hue),
        "surface": oklch(0.22, min(chroma * 0.25, 0.03), hue),
        "surface_alt": oklch(0.27, min(chroma * 0.30, 0.035), hue),
        "surface_high": oklch(0.32, min(chroma * 0.30, 0.035), hue),
        "foreground": oklch(0.95, 0.012, hue),
        "muted": oklch(0.73, 0.025, hue),
        "border": oklch(0.43, 0.045, hue),
        "accent": oklch(0.79, chroma, hue),
        "accent_alt": oklch(0.81, min(0.13, max(0.07, chroma)), secondary_hue),
        "accent_dim": oklch(0.52, chroma * 0.7, hue),
        "success": oklch(0.79, 0.13, 150),
        "warning": oklch(0.84, 0.13, 85),
        "error": oklch(0.77, 0.15, 25),
    }
    # Check the lightest possible glass, including white wallpaper underneath.
    backgrounds = [theme["background"], composite(theme["surface_high"], "#FFFFFF", RAISED_OPACITY),
                   composite(theme["background"], "#FFFFFF", 0.94),
                   composite(theme["background"], "#FFFFFF", MAKO_OPACITY)]
    alpha = glass_alpha(theme, backdrop)
    bar = composite(theme["background"], backdrop, alpha)
    for key in READABLE:
        theme[key] = readable(theme[key], backgrounds + [bar], 7.0 if key == "foreground" else 4.5)
    theme["backdrop"] = backdrop
    theme["glass_alpha"] = f"{alpha:.2f}"
    # The outline sits just below the fill so it reads as an edge, not a frame.
    theme["edge_alpha"] = f"{alpha - 0.1:.2f}"
    theme["on_accent"] = theme["background"]
    theme["cursor"] = theme["accent_alt"]
    theme["color0"] = theme["background"]
    theme["color7"] = oklch(0.87, 0.015, hue)
    theme["color8"] = theme["muted"]
    theme["color15"] = theme["foreground"]
    for slot, base_hue in enumerate((25, 150, 85, 255, 325, 200), 1):
        offset = max(-7, min(7, ((hue - base_hue + 180) % 360 - 180) * 0.05))
        for bright in (False, True):
            color = oklch(0.82 if bright else 0.73, 0.13 if bright else 0.11, base_hue + offset)
            theme[f"color{slot + (8 if bright else 0)}"] = readable(color, backgrounds)
    validate_theme(theme)
    return theme


def validate_theme(theme):
    backgrounds = [composite(theme["surface_high"], "#FFFFFF", RAISED_OPACITY),
                   composite(theme["background"], "#FFFFFF", 0.94),
                   composite(theme["background"], "#FFFFFF", MAKO_OPACITY),
                   composite(theme["background"], theme["backdrop"], float(theme["glass_alpha"]))]
    for key in READABLE:
        for bg in backgrounds:
            if contrast(theme[key], bg) < 4.5:
                raise ValueError(f"Insufficient contrast: {key} on {bg}")
    for key in ("accent", "accent_alt", "success", "warning", "error"):
        if contrast(theme["on_accent"], theme[key]) < 4.5:
            raise ValueError(f"Insufficient selection contrast: {key}")


def render(template, theme):
    def replace(match):
        value = theme[match[1]]
        if match[2] == "strip":
            return value.lstrip("#")
        if match[2] == "rgb":
            return ",".join(str(round(v * 255)) for v in rgb(value))
        return value
    result = TOKEN.sub(replace, template)
    if "{{" in result:
        raise ValueError("Unresolved template expression")
    return result


def atomic_write(path, content):
    # Resolve Home Manager's file symlinks before replacing their targets.
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def merge_jsonc(text, updates, indent=0):
    """Edit settings without discarding comments, other keys or JSONC commas."""
    tokens = [m for m in JSON_TOKEN.finditer(text) if not m[0].startswith(("//", "/*"))]
    if not tokens or tokens[0][0] != "{" or tokens[-1][0] != "}":
        raise ValueError("Expected a JSONC settings object")
    properties = {}
    i = 1
    while i < len(tokens) - 1:
        if tokens[i][0] == ",":
            i += 1
            continue
        key = json.loads(tokens[i][0])
        if tokens[i + 1][0] != ":":
            raise ValueError("Invalid JSONC property")
        start = i + 2
        i = start
        depth = 0
        while i < len(tokens) - 1:
            token = tokens[i][0]
            if depth == 0 and token == ",":
                break
            if token in ("{", "["):
                depth += 1
            elif token in ("}", "]"):
                depth -= 1
            i += 1
        properties[key] = (tokens[start].start(), tokens[i - 1].end())
    edits, missing = [], {}
    for key, value in updates.items():
        if key in properties:
            start, end = properties[key]
            replacement = merge_jsonc(text[start:end], value, indent + 4) if isinstance(value, dict) else json.dumps(value)
            edits.append((start, end, replacement))
        else:
            missing[key] = value
    if missing:
        body = json.dumps(missing, indent=4)[1:-1].strip("\n")
        body = "\n".join(" " * indent + line for line in body.splitlines())
        comma = "" if tokens[-2][0] in ("{", ",") else ","
        edits.append((tokens[-1].start(), tokens[-1].start(), comma + "\n" + body + "\n" + " " * indent))
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wallpaper", nargs="?", type=Path)
    parser.add_argument("--output-dir", type=Path, help="Stage into a config directory; leave desktop and caches alone")
    parser.add_argument("--dry-run", action="store_true", help="Print palette JSON without writing theme files")
    args = parser.parse_args()
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    wallpaper = (args.wallpaper or config / "rofi/.current_wallpaper").expanduser().resolve(strict=True)
    result = subprocess.run(["wallust", "run", "-s", "-T", "--no-hooks", "--print-scheme", "-C", str(ROOT / "wallust.toml"), str(wallpaper)],
                            check=True, capture_output=True, text=True, timeout=30)
    samples = result.stdout.splitlines()
    theme = build_theme(samples, bar_backdrop(wallpaper))
    if args.dry_run:
        print(json.dumps({"wallpaper": str(wallpaper), "roles": theme, "samples": samples}, indent=2))
        return
    # Render and validate everything before touching any consumer.
    rendered = {target: render((ROOT / "templates" / template).read_text(), theme) for template, target in OUTPUTS.items()}
    code_colors = json.loads(rendered["wallust/colors-code.json"])
    target_root = args.output_dir or config
    for target, content in rendered.items():
        atomic_write(target_root / target, content)
    atomic_write(target_root / "wallust/theme.json", json.dumps({"wallpaper": str(wallpaper), "roles": theme, "samples": samples}, indent=2) + "\n")
    if not args.output_dir:
        cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
        # Ambient lights retain the image's actual colors, not terminal hues.
        ambient = {"background": samples[0], **{f"color{i}": c for i, c in enumerate(samples)}}
        atomic_write(cache / "huemungus/palette.json", json.dumps(ambient, indent=2) + "\n")
        settings = config / "Code/User/settings.json"
        if settings.exists():
            original = settings.read_text()
            try:
                updated = merge_jsonc(original, {"workbench.colorCustomizations": code_colors})
                backup = settings.with_suffix(".json.wallust-backup")
                if not backup.exists():
                    atomic_write(backup, original)
                atomic_write(settings, updated)
            except (ValueError, IndexError, TypeError) as error:
                print(f"VS Code colors left unchanged: {error}")
    print(f"Theme: {wallpaper.name} · {theme['accent']} / {theme['accent_alt']}")


if __name__ == "__main__":
    main()

# Wallpaper theme

Wallust samples the wallpaper with `fastresize`, `lch`, and `dark16`.
`theme.py` groups the sampled hues, chooses a primary and secondary accent,
and creates the rest of the palette in OKLCH. Surfaces carry the primary hue;
text and accents keep consistent lightness across bright and dark images.
Grayscale images use restrained silver accents.

Readable roles are checked at 4.5:1 or better, and primary text at 7:1,
against raised surfaces and glass composited over a white wallpaper.
Kitty stays at 94% opacity and Mako at 88% (E0). If those opacities change, update
the corresponding contrast checks in `theme.py` too.

Waybar's glass is per wallpaper. `theme.py` finds the brightest blurred patch
of the wallpaper behind the bar (via ffmpeg) and picks the lowest fill alpha in
`GLASS_RANGE` that keeps bar text readable over it; the outline sits 0.1 below.
Dark wallpapers get a see-through bar, bright skies a more solid one.

ANSI red, green, yellow, blue, magenta, and cyan retain their meaning, with
distinct normal and bright variants. Ambient Hue lighting gets the raw image
samples through `~/.cache/huemungus/palette.json`, rather than the ANSI palette.

## Use

- **Super+W:** random wallpaper and theme.
- **Super+Shift+W:** wallpaper gallery.
- **Super+Shift+R:** regenerate from the current wallpaper and reload consumers.

```sh
# Apply a specific wallpaper, including transitions and consumer reloads:
~/.config/hypr/scripts/wallpaper_select.sh /path/to/image.jpg

# Inspect a palette without applying it:
python3 ~/.config/wallust/theme.py /path/to/image.jpg --dry-run

# Render into a separate directory, without changing desktop settings:
python3 ~/.config/wallust/theme.py /path/to/image.jpg --output-dir /tmp/theme-preview

python3 -m unittest discover -s config/wallust/tests -v
```

## Consumers

Edit `templates/` for app-specific output. `theme.py` renders all templates
before writing the results, then writes each file atomically. Generated files
are ignored by Git. The current roles, image samples, and source image are
recorded in `~/.config/wallust/theme.json`.

- Waybar, Hyprland, Kitty, Rofi, Mako, btop, and wlogout share the UI roles.
- GTK 3/4 import the generated palette through their user stylesheets.
- KDE/Dolphin use a generated native color scheme. Its filename includes a
  content hash so KDE reloads it when the wallpaper changes.
- VS Code receives workbench colors and terminal ANSI colors through
  `workbench.colorCustomizations`. Existing settings, comments, unrelated color
  overrides, and syntax themes are preserved. A one-time backup is saved as
  `~/.config/Code/User/settings.json.wallust-backup`.

Reloads use app-supported signals and Mako's reload command. Terminal jobs and
notification history remain open. Some GTK apps may need reopening to pick up
changed user CSS. Gammastep's existing day/night warmth settings are independent
of this palette and remain in effect.

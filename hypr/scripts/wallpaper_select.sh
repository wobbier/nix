#!/usr/bin/env bash
set -euo pipefail

wallpaperDir="$HOME/nix/wallpapers"
configDir="${XDG_CONFIG_HOME:-$HOME/.config}"
scriptsDir="$configDir/hypr/scripts"

# Serialize wallpaper changes so a slow run cannot overwrite a newer palette.
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/wallpaper-theme-$UID.lock"
flock 9

if (( $# )); then
    [[ -f "$1" ]] || { echo "Wallpaper does not exist: $1" >&2; exit 1; }
    selected_image=$(realpath -- "$1")
else
    mapfile -d '' images < <(
        find "$wallpaperDir" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.gif' \) -print0
    )
    (( ${#images[@]} )) || { echo "No wallpapers found in $wallpaperDir" >&2; exit 1; }
    selected_image="${images[RANDOM % ${#images[@]}]}"
fi

if ! awww query >/dev/null 2>&1; then
    awww-daemon --format xrgb >/dev/null 2>&1 9>&- &
    for _ in {1..25}; do
        awww query >/dev/null 2>&1 && break
        sleep 0.1
    done
fi

focused_monitor=$(hyprctl -j monitors | python3 -c 'import json,sys; print(next(m["name"] for m in json.load(sys.stdin) if m["focused"]))')

# Invalid images/samples fail before the current wallpaper is changed.
python3 "$configDir/wallust/theme.py" "$selected_image"
awww img -o "$focused_monitor" "$selected_image" \
    --transition-type fade --transition-fps 120 --transition-duration 0.7

mkdir -p "$configDir/rofi"
ln -sfn -- "$selected_image" "$configDir/rofi/.current_wallpaper"

# Child daemons must not retain the wallpaper lock.
"$scriptsDir/refresh.sh" --reload-only 9>&-
printf 'Wallpaper: %s (%s)\n' "$selected_image" "$focused_monitor"

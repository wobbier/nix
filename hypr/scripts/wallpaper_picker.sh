#!/usr/bin/env bash
set -euo pipefail

wallpaperDir="$HOME/nix/wallpapers"
configDir="${XDG_CONFIG_HOME:-$HOME/.config}"
mapfile -d '' images < <(
    find "$wallpaperDir" -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.gif' \) -print0 | sort -z
)
(( ${#images[@]} )) || exit 0

selected=$(
    for image in "${images[@]}"; do
        printf '%s\0icon\x1f%s\n' "${image##*/}" "$image"
    done | rofi -dmenu -show-icons -p "Wallpaper" -i -format i \
        -theme-str 'window { width: 1400px; }' \
        -theme-str 'listview { columns: 4; lines: 3; }' \
        -theme-str 'element { orientation: vertical; padding: 12px; }' \
        -theme-str 'element-icon { size: 180px; horizontal-align: 0.5; }' \
        -theme-str 'element-text { horizontal-align: 0.5; }'
) || exit 0

[[ "$selected" =~ ^[0-9]+$ ]] || exit 0
(( selected < ${#images[@]} )) || exit 1
exec "$configDir/hypr/scripts/wallpaper_select.sh" "${images[selected]}"

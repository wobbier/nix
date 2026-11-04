#!/usr/bin/env bash
set -euo pipefail

configDir="${XDG_CONFIG_HOME:-$HOME/.config}"
stateDir="${XDG_STATE_HOME:-$HOME/.local/state}/wallpaper-theme"
mkdir -p "$stateDir"

# Super+Shift+R also regenerates templates for the current image. Wallpaper
# selection already generated under its own lock, so only reload in that case.
if [[ "${1:-}" != "--reload-only" && -e "$configDir/rofi/.current_wallpaper" ]]; then
    exec 9>"${XDG_RUNTIME_DIR:-/tmp}/wallpaper-theme-$UID.lock"
    flock 9
    python3 "$configDir/wallust/theme.py"
    exec 9>&-
fi

# Reload consumers in place: keep open launchers, notifications and terminal jobs.
hyprctl reload
pkill -USR1 -x '(kitty|\.kitty-wrapped)' || true
pkill -USR2 -x '(btop|\.btop-wrapped)' || true

if pgrep -x '(waybar|\.waybar-wrapped)' >/dev/null; then
    pkill -USR2 -x '(waybar|\.waybar-wrapped)' || true
else
    waybar >>"$stateDir/waybar.log" 2>&1 &
fi

if pgrep -x '(mako|\.mako-wrapped)' >/dev/null; then
    makoctl reload || true
fi

# KDE caches schemes by name. Use a content-derived name so a changed palette
# is loaded even when both wallpapers use the same generated source file.
if command -v plasma-apply-colorscheme >/dev/null && [[ -f "$configDir/wallust/Wallpaper.colors" ]]; then
    schemeHash=$(sha256sum "$configDir/wallust/Wallpaper.colors")
    schemeName="Wallpaper-${schemeHash:0:12}"
    schemeDir="${XDG_DATA_HOME:-$HOME/.local/share}/color-schemes"
    mkdir -p "$schemeDir"
    ln -sfn "$configDir/wallust/Wallpaper.colors" "$schemeDir/$schemeName.colors"
    if [[ "$(kreadconfig6 --file kdeglobals --group General --key ColorScheme)" != "$schemeName" ]]; then
        plasma-apply-colorscheme "$schemeName" >>"$stateDir/toolkit.log" 2>&1 || true
    fi
    # kdeglobals keeps its own copy of the applied colors; drop superseded aliases.
    find "$schemeDir" -maxdepth 1 -type l -name 'Wallpaper-*.colors' ! -name "$schemeName.colors" -delete
fi

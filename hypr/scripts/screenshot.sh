#!/usr/bin/env bash

OUT_DIR="$HOME/Pictures/Screenshots"
mkdir -p "$OUT_DIR"

if [[ "$1" == "--edit" ]]; then
    TMP_PNG="$(mktemp --suffix=.png)"
    trap 'rm -f "$TMP_PNG"' EXIT

    if ! grimblast --freeze save area "$TMP_PNG"; then
        notify-send -a Screenshot "Screenshot" "Selection cancelled"
        exit 1
    fi

    satty \
        --filename "$TMP_PNG" \
        --output-filename "$OUT_DIR/screenshot-$(date +'%Y-%m-%d_%H-%M-%S').png" \
        --copy-command wl-copy \
        --early-exit all
else
    FILE="$OUT_DIR/screenshot-$(date +'%Y-%m-%d_%H-%M-%S').png"
    # Notify ourselves: grimblast's own notification is labelled ".grimblast-wrapped".
    grimblast --freeze copysave area "$FILE" &&
        notify-send -a Screenshot -i "$FILE" "Screenshot of Area" "Copied to clipboard and saved to ${FILE/#$HOME/\~}"
fi

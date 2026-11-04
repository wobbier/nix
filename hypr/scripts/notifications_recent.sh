#!/usr/bin/env bash
# Super+N: replay recent notifications (mako keeps the last 5), newest on top.
# They time out like new ones. Press again while any are up to clear them all.
set -euo pipefail

if [[ $(makoctl list -j | tr -d '[:space:]') != "[]" ]]; then
    makoctl dismiss --all
    exit 0
fi

# makoctl restore puts the oldest on top and never times out, so send copies
# instead, oldest first. Their category keeps them out of history.
makoctl history -j | python3 -c '
import json, subprocess, sys
for n in reversed(json.load(sys.stdin)):
    urgency = {"low": "low", "high": "critical", "critical": "critical"}.get(n["urgency"], "normal")
    icon = ["-i", n["app_icon"]] if n.get("app_icon") else []
    subprocess.run(["notify-send", "-a", n["app_name"], *icon, "-u", urgency, "-c", "mako-replay",
                    "--", n["summary"], n["body"]], check=False)
'

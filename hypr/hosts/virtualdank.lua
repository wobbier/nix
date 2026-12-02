-- virtualdank

hl.monitor({ output = "", mode = "1920x1440@60.00Hz", position = "auto", scale = 1 })

hl.on("hyprland.start", function()
    -- Media stack
    hl.exec_cmd("flaresolverr")
    hl.exec_cmd("radarr")
    hl.exec_cmd("Prowlarr")
    hl.exec_cmd("qbittorrent")
    hl.exec_cmd("Sonarr")
    hl.exec_cmd("Seerr")

    hl.exec_cmd("sleep 2; hyprctl output create headless HEADLESS-1; wayvnc --output=HEADLESS-1 localhost 5900")
end)

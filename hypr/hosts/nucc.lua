-- nucc

-- hl.monitor({ output = "", mode = "5120x1440@239.76Hz", position = "auto", scale = 1 })

hl.on("hyprland.start", function()
    hl.exec_cmd("flaresolverr")
    hl.exec_cmd("radarr")
    hl.exec_cmd("Prowlarr")
    hl.exec_cmd("qbittorrent")
    hl.exec_cmd("Sonarr")
    hl.exec_cmd("Seerr")

    -- Remote desktop (see modules/server.nix): create a virtual monitor and
    -- stream this session over VNC.
    -- `;` not `&&` after output create: when booted with no monitor attached,
    -- Hyprland may have already made a fallback headless output, which makes the
    -- create call fail on the duplicate name - wayvnc should still start.
    hl.exec_cmd("sleep 2; hyprctl output create headless HEADLESS-1; wayvnc --output=HEADLESS-1 localhost 5900")
end)

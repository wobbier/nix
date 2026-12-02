-- danktank

hl.monitor({ output = "", mode = "5120x1440@239.76Hz", position = "auto", scale = 1 })

-- Hyprland 0.57 auto-enables HDR for fullscreen apps -> red tint on this monitor
hl.config({
    render = {
        cm_auto_hdr = 0,
    },
})

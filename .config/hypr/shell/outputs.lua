-- Outputs are matched by description, not connector name: connector names follow DRM driver
-- load order (amdgpu loading before nvidia renamed DP-1/eDP-1 to DP-9/eDP-2 on 2026-11-23).
-- `desc:` matches the start of the description. The AOC on HDMI keeps a connector rule, placed
-- last so it overrides the AOC's DisplayPort rule there.
hl.monitor({ output = "desc:Chimei Innolux Corporation 0x1540", mode = "2560x1440@165.003", position = "7168x288", scale = 1.25, vrr = 0 })
hl.monitor({ output = "desc:AOC Q27G3XMN", mode = "2560x1440@180.002", position = "4608x0", scale = 1, vrr = 0, bitdepth = 10 })
hl.monitor({ output = "HDMI-A-1", mode = "2560x1440@143.999", position = "4608x0", scale = 1 })

-- The AOC always holds workspace 1, whichever port it is on.
hl.workspace_rule({ workspace = "1", monitor = "desc:AOC Q27G3XMN", persistent = true, default = true })

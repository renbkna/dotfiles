-- Window rules

-- Equibop on the communication special workspace
hl.window_rule({ match = { class = "^equibop$" }, workspace = "special:communication" })

-- File managers open as centred floating windows, not tiles that fill the screen
hl.window_rule({ match = { class = "^dev\\.noctalia\\.luciole$" }, float = true, size = "1280 820", center = true })
hl.window_rule({ match = { class = "^org\\.gnome\\.Nautilus$" }, float = true, size = "1280 820", center = true })

-- Anki floats
hl.window_rule({ match = { class = "^anki$" }, float = true })
hl.window_rule({ match = { class = "^btop-float$" }, float = true })

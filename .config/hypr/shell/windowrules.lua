-- Window rules

-- Equibop on the communication special workspace
hl.window_rule({ match = { class = "^equibop$" }, workspace = "special:communication" })

-- Nautilus opens as a centred floating window, not a tile that fills the screen
hl.window_rule({ match = { class = "^org\\.gnome\\.Nautilus$" }, float = true, size = "1280 820", center = true })

-- Anki floats
hl.window_rule({ match = { class = "^anki$" }, float = true })
hl.window_rule({ match = { class = "^btop-float$" }, float = true })

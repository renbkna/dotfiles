-- Layout and layer rules

hl.config({
	general = {
		-- 4 px everywhere: gaps_in applies to each side of a window, so 2 gives 4 px between tiles
		gaps_in = 2,
		gaps_out = 4,
		border_size = 1,
		resize_on_border = false,
	},
	decoration = {
		rounding = 16,
		blur = {
			-- Frosted glass: a third pass for a softer blur, a little grain so it reads as frost
			passes = 3,
			size = 6,
			noise = 0.02,
		},
	},
})

-- Noctalia animates its own surfaces
hl.layer_rule({ match = { namespace = "^noctalia-.*" }, no_anim = true })

-- Glass: blur behind Noctalia's translucent surfaces. ignore_alpha leaves pixels below half
-- opacity unblurred, so the bar strip between capsules and text-only desktop widgets stay clear.
hl.layer_rule({
	match = {
		namespace = "^noctalia-(bar-.+|notification|dock|osd|window-switcher|.*panel)$",
	},
	ignore_alpha = 0.5,
	blur = true,
	blur_popups = true,
})
hl.layer_rule({
	match = { namespace = "^noctalia-desktop-widget-(sticker|label|media_player)-.+$" },
	ignore_alpha = 0.5,
	blur = true,
})
hl.layer_rule({
	match = { namespace = "^ghostty-quick-terminal$" },
	ignore_alpha = 0.5,
	blur = true,
})

-- Desktop widgets blur the wallpaper rather than any window beneath them, so their glass looks
-- the same everywhere. The bar blurs what is really behind it: the wallpaper in its reserved
-- strip, or the app when one is fullscreen under it.
hl.layer_rule({ match = { namespace = "^noctalia-desktop-widget-.+$" }, xray = true })

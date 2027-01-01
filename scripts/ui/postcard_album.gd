extends Control


func _ready() -> void:
	AudioManager.play_bgm(&"hub", 0.8, -6.5)
	_build_ui()


func _build_ui() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Palette.SOFT_INDIGO.lerp(Palette.NIGHT_WALL, 0.35)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var ink := Palette.SOFT_INDIGO.darkened(0.24)
	var outer := VBoxContainer.new()
	outer.set_anchors_preset(Control.PRESET_FULL_RECT)
	outer.offset_left = 36
	outer.offset_right = -36
	outer.offset_top = 20
	outer.offset_bottom = -20
	outer.add_theme_constant_override("separation", 14)
	add_child(outer)

	var top := HBoxContainer.new()
	var title := Label.new()
	title.text = UiStrings.ALBUM_TITLE
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.add_theme_font_size_override("font_size", 28)
	title.add_theme_color_override("font_color", Palette.CREAM_PAPER)
	var back := Button.new()
	back.text = UiStrings.BTN_BACK
	back.add_theme_stylebox_override("normal", _paper_style(Palette.CREAM_PAPER, Palette.HONEY))
	back.add_theme_color_override("font_color", ink)
	back.pressed.connect(func() -> void:
		AudioManager.play_sfx(&"page_turn")
		get_tree().change_scene_to_file("res://scenes/hub_desk.tscn")
	)
	top.add_child(title)
	top.add_child(back)
	outer.add_child(top)

	var grid := GridContainer.new()
	grid.columns = 2
	grid.size_flags_vertical = Control.SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 18)
	grid.add_theme_constant_override("v_separation", 18)
	outer.add_child(grid)

	for i in 4:
		var card := PanelContainer.new()
		card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		card.size_flags_vertical = Control.SIZE_EXPAND_FILL
		card.add_theme_stylebox_override("panel", _paper_style(Palette.CREAM_PAPER, Palette.HONEY))
		var vb := VBoxContainer.new()
		vb.add_theme_constant_override("separation", 6)
		var unlocked := GameSession.is_postcard_unlocked(i + 1)
		var pic := TextureRect.new()
		pic.size_flags_vertical = Control.SIZE_EXPAND_FILL
		pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		if unlocked:
			pic.texture = AssetManifest.get_story_texture("postcard_%d" % (i + 1))
		else:
			pic.modulate = Color(0.5, 0.5, 0.6, 0.35)
		vb.add_child(pic)
		var ptitle := Label.new()
		ptitle.text = UiStrings.POSTCARD_TITLES[i] if unlocked else ("?? — " + UiStrings.CHAPTER_TITLES[i])
		ptitle.add_theme_font_size_override("font_size", 16)
		ptitle.add_theme_color_override("font_color", ink)
		vb.add_child(ptitle)
		var plines := Label.new()
		plines.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		plines.add_theme_font_size_override("font_size", 13)
		plines.add_theme_color_override("font_color", Palette.TERRACOTTA if unlocked else Palette.LAVENDER_GRAY)
		if unlocked:
			var arr: Array = UiStrings.POSTCARD_LINES[i]
			plines.text = "%s\n%s" % [str(arr[0]), str(arr[1])]
		else:
			plines.text = UiStrings.ALBUM_LOCKED_TEXT
		vb.add_child(plines)
		card.add_child(vb)
		grid.add_child(card)


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	sb.content_margin_top = 10
	sb.content_margin_bottom = 10
	return sb

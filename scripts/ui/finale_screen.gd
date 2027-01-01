extends Control


func _ready() -> void:
	AudioManager.play_bgm(&"finale", 1.0, -5.0)
	_build_ui()


func _build_ui() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Palette.SOFT_INDIGO
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var pic := TextureRect.new()
	pic.texture = AssetManifest.get_story_texture("postcard_4")
	pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	pic.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(pic)

	var ink := Palette.SOFT_INDIGO.darkened(0.24)
	var card := PanelContainer.new()
	card.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	card.offset_bottom = -14
	card.offset_top = -114
	card.offset_left = -360
	card.offset_right = 360
	card.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.90), Palette.SUN_GOLD))
	add_child(card)

	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 4)
	card.add_child(vb)

	var title := Label.new()
	title.text = UiStrings.FINALE_TITLE
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 22)
	title.add_theme_color_override("font_color", ink)
	vb.add_child(title)

	var sub := Label.new()
	sub.text = UiStrings.FINALE_SUBTITLE
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 14)
	sub.add_theme_color_override("font_color", Palette.TERRACOTTA)
	vb.add_child(sub)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 14)
	var album_btn := Button.new()
	album_btn.text = UiStrings.BTN_ALBUM_FROM_FINALE
	album_btn.add_theme_stylebox_override("normal", _paper_style(Palette.LAMP_YELLOW, Palette.KRAFT_DARK))
	album_btn.add_theme_color_override("font_color", ink)
	album_btn.pressed.connect(func() -> void:
		get_tree().change_scene_to_file("res://scenes/postcard_album.tscn")
	)
	var hub_btn := Button.new()
	hub_btn.text = UiStrings.BTN_FINISH_CREDITS
	hub_btn.add_theme_stylebox_override("normal", _paper_style(Palette.HONEY, Palette.TERRACOTTA))
	hub_btn.add_theme_color_override("font_color", ink)
	hub_btn.pressed.connect(func() -> void:
		get_tree().change_scene_to_file("res://scenes/hub_desk.tscn")
	)
	row.add_child(album_btn)
	row.add_child(hub_btn)
	vb.add_child(row)


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(14)
	sb.content_margin_left = 18
	sb.content_margin_right = 18
	sb.content_margin_top = 12
	sb.content_margin_bottom = 12
	return sb

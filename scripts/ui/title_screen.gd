extends Control

var _mode_btn: Button
var _cont_btn: Button


func _ready() -> void:
	InputMapSetup.ensure_default_bindings()
	AudioManager.play_bgm(&"hub", 1.0, -6.0)
	_build_ui()


func _build_ui() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Palette.SOFT_INDIGO
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var cover := TextureRect.new()
	cover.texture = AssetManifest.get_story_texture("title_cover")
	cover.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	cover.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	cover.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(cover)

	# Warm subtle scrim so fairy lights stay luminous
	var scrim := ColorRect.new()
	scrim.color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.22)
	scrim.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(scrim)

	var ink := Palette.SOFT_INDIGO.darkened(0.24)
	var card := PanelContainer.new()
	card.set_anchors_preset(Control.PRESET_CENTER_TOP)
	card.offset_left = -335
	card.offset_right = 335
	card.offset_top = 42
	card.offset_bottom = 236
	card.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.90), Palette.HONEY))
	add_child(card)

	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 10)
	card.add_child(vb)

	var title := Label.new()
	title.text = UiStrings.GAME_TITLE
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 36)
	title.add_theme_color_override("font_color", ink)
	vb.add_child(title)

	var sub := Label.new()
	sub.text = UiStrings.GAME_SUBTITLE
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 15)
	sub.add_theme_color_override("font_color", Palette.TERRACOTTA)
	vb.add_child(sub)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 10)
	var new_btn := _make_btn(UiStrings.BTN_NEW_ADVENTURE, Palette.HONEY, ink)
	new_btn.pressed.connect(func() -> void:
		AudioManager.play_sfx(&"page_turn")
		GameSession.reset_new_adventure(true)
		get_tree().change_scene_to_file("res://scenes/story_intro.tscn")
	)
	row.add_child(new_btn)

	_cont_btn = _make_btn(UiStrings.BTN_CONTINUE, Palette.LAMP_YELLOW, ink)
	_cont_btn.disabled = not GameSession.has_progress()
	_cont_btn.pressed.connect(func() -> void:
		AudioManager.play_sfx(&"page_turn")
		get_tree().change_scene_to_file("res://scenes/hub_desk.tscn")
	)
	row.add_child(_cont_btn)

	var album_btn := _make_btn(UiStrings.BTN_ALBUM, Palette.CREAM_PAPER, ink)
	album_btn.pressed.connect(func() -> void:
		AudioManager.play_sfx(&"page_turn")
		get_tree().change_scene_to_file("res://scenes/postcard_album.tscn")
	)
	row.add_child(album_btn)

	_mode_btn = _make_btn(UiStrings.MODE_2P if GameSession.p2_enabled else UiStrings.MODE_1P, Palette.CREAM_PAPER, ink)
	_mode_btn.pressed.connect(func() -> void:
		GameSession.p2_enabled = not GameSession.p2_enabled
		GameSession.save_to_disk()
		_mode_btn.text = UiStrings.MODE_2P if GameSession.p2_enabled else UiStrings.MODE_1P
	)
	row.add_child(_mode_btn)
	vb.add_child(row)


func _make_btn(text: String, fill: Color, ink: Color) -> Button:
	var btn := Button.new()
	btn.text = text
	btn.custom_minimum_size = Vector2(0, 42)
	btn.add_theme_font_size_override("font_size", 16)
	btn.add_theme_stylebox_override("normal", _paper_style(fill, Palette.KRAFT_DARK))
	btn.add_theme_stylebox_override("hover", _paper_style(Palette.LAMP_YELLOW, Palette.TERRACOTTA))
	btn.add_theme_stylebox_override("pressed", _paper_style(Palette.SOLAR_OCHRE, Palette.TERRACOTTA))
	btn.add_theme_stylebox_override("disabled", _paper_style(Color(0.84, 0.80, 0.74, 0.75), Palette.LAVENDER_GRAY))
	btn.add_theme_color_override("font_color", ink)
	btn.add_theme_color_override("font_hover_color", ink)
	btn.add_theme_color_override("font_pressed_color", ink)
	return btn


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 18
	sb.content_margin_right = 18
	sb.content_margin_top = 10
	sb.content_margin_bottom = 10
	return sb

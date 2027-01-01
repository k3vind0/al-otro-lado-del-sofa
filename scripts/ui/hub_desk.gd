extends Node3D

var _chapter_buttons: Array[Button] = []
var _p1_buttons: Array[Button] = []
var _p2_buttons: Array[Button] = []
var _p1_desc: Label
var _p2_desc: Label
var _p2_toggle_btn: Button
var _unlock_btn: Button
var _p2_box: VBoxContainer


func _ready() -> void:
	InputMapSetup.ensure_default_bindings()
	AudioManager.play_bgm(&"hub", 0.9, -6.5)
	_setup_backdrop()
	_build_ui()
	_refresh()


func _setup_backdrop() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Palette.SOFT_INDIGO.lerp(Palette.NIGHT_WALL, 0.35)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Palette.LAVENDER_GRAY.lerp(Palette.CREAM_PAPER, 0.25)
	env.ambient_light_energy = 0.85
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	var warm := OmniLight3D.new()
	warm.light_color = Palette.LAMP_YELLOW
	warm.light_energy = 4.6
	warm.omni_range = 12.0
	warm.position = Vector3(-1.8, 3.8, 1.5)
	add_child(warm)

	var model_path: String = str(AssetManifest.DIORAMA_MODELS.get("hub", ""))
	if not model_path.is_empty() and ResourceLoader.exists(model_path):
		var packed := load(model_path) as PackedScene
		if packed != null:
			var inst := packed.instantiate()
			inst.name = "HubDiorama"
			add_child(inst)

	var cam := Camera3D.new()
	cam.fov = 40.0
	add_child(cam)
	var look_pt := Vector3(0.0, 0.85, -0.25)
	var origin := Vector3(0.0, 6.2, 11.4)
	var dio := get_node_or_null("HubDiorama")
	if dio != null:
		var ca := dio.find_child("Camera_Anchor", true, false) as Node3D
		var cl := dio.find_child("Camera_LookAt", true, false) as Node3D
		var bulb := dio.find_child("Lamp_Bulb_1", true, false) as Node3D
		if ca != null:
			origin = ca.position
		if cl != null:
			look_pt = cl.position
		if bulb != null:
			warm.position = bulb.position
	cam.global_transform = Transform3D(Basis.looking_at((look_pt - origin).normalized(), Vector3.UP), origin)
	cam.make_current()


func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	var root_ctrl := Control.new()
	root_ctrl.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(root_ctrl)

	var ink := Palette.SOFT_INDIGO.darkened(0.24)

	# Top bar
	var header := PanelContainer.new()
	header.set_anchors_preset(Control.PRESET_TOP_WIDE)
	header.offset_left = 20
	header.offset_right = -20
	header.offset_top = 14
	header.offset_bottom = 78
	header.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.90), Palette.HONEY))
	root_ctrl.add_child(header)

	var hrow := HBoxContainer.new()
	hrow.add_theme_constant_override("separation", 12)
	header.add_child(hrow)

	var t_vb := VBoxContainer.new()
	t_vb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var t_lbl := _make_label(22, ink)
	t_lbl.text = UiStrings.HUB_TITLE
	var s_lbl := _make_label(13, Palette.TERRACOTTA)
	s_lbl.text = UiStrings.HUB_SUBTITLE
	t_vb.add_child(t_lbl)
	t_vb.add_child(s_lbl)
	hrow.add_child(t_vb)

	var album_btn := _make_btn(UiStrings.BTN_ALBUM, Palette.LAMP_YELLOW, ink)
	album_btn.pressed.connect(func() -> void:
		AudioManager.play_sfx(&"page_turn")
		get_tree().change_scene_to_file("res://scenes/postcard_album.tscn")
	)
	hrow.add_child(album_btn)

	_unlock_btn = _make_btn(UiStrings.BTN_UNLOCK_ALL_TEST, Palette.CREAM_PAPER, ink)
	_unlock_btn.pressed.connect(func() -> void:
		GameSession.unlock_all_debug = not GameSession.unlock_all_debug
		_refresh()
	)
	hrow.add_child(_unlock_btn)

	var back_btn := _make_btn(UiStrings.BTN_BACK, Palette.CREAM_PAPER, ink)
	back_btn.pressed.connect(func() -> void:
		get_tree().change_scene_to_file("res://scenes/title_screen.tscn")
	)
	hrow.add_child(back_btn)

	# Left card: Chapter Wax Seals (1..4)
	var left_card := PanelContainer.new()
	left_card.set_anchors_preset(Control.PRESET_LEFT_WIDE)
	left_card.offset_left = 20
	left_card.offset_right = 415
	left_card.offset_top = 96
	left_card.offset_bottom = -20
	left_card.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.90), Palette.TERRACOTTA))
	root_ctrl.add_child(left_card)

	var chap_vb := VBoxContainer.new()
	chap_vb.add_theme_constant_override("separation", 10)
	left_card.add_child(chap_vb)
	_chapter_buttons.clear()
	var seal_tex := AssetManifest.get_ui_texture("wax_seal")
	for i in 4:
		var chap_num := i + 1
		var btn := _make_btn("", Palette.CREAM_PAPER, ink)
		btn.alignment = HORIZONTAL_ALIGNMENT_LEFT
		btn.custom_minimum_size = Vector2(0, 74)
		btn.pressed.connect(func() -> void:
			if GameSession.is_chapter_unlocked(chap_num):
				AudioManager.play_sfx(&"page_turn")
				GameSession.current_chapter = chap_num
				GameSession.save_to_disk()
				get_tree().change_scene_to_file(AssetManifest.get_chapter_scene_path(chap_num))
		)
		var row_hb := HBoxContainer.new()
		row_hb.set_anchors_preset(Control.PRESET_FULL_RECT)
		row_hb.offset_left = 10
		row_hb.offset_right = -10
		row_hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row_hb.add_theme_constant_override("separation", 10)
		var seal_rect := TextureRect.new()
		seal_rect.texture = seal_tex
		seal_rect.custom_minimum_size = Vector2(44, 44)
		seal_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		seal_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		seal_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var lbl := _make_label(13, ink)
		lbl.name = "ChapText"
		lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row_hb.add_child(seal_rect)
		row_hb.add_child(lbl)
		btn.add_child(row_hb)
		chap_vb.add_child(btn)
		_chapter_buttons.append(btn)

	# Right card: Hero Picker (P1 + optional P2)
	var right_card := PanelContainer.new()
	right_card.set_anchors_preset(Control.PRESET_RIGHT_WIDE)
	right_card.offset_left = -415
	right_card.offset_right = -20
	right_card.offset_top = 96
	right_card.offset_bottom = -20
	right_card.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.90), Palette.CLIP_SKY))
	root_ctrl.add_child(right_card)

	var pick_vb := VBoxContainer.new()
	pick_vb.add_theme_constant_override("separation", 10)
	right_card.add_child(pick_vb)

	var p1_hdr := _make_label(16, ink)
	p1_hdr.text = UiStrings.LABEL_PLAYER_1
	pick_vb.add_child(p1_hdr)
	var p1_row := HBoxContainer.new()
	p1_row.add_theme_constant_override("separation", 6)
	for h_idx in 4:
		var hb := _make_hero_btn(h_idx, true, ink)
		p1_row.add_child(hb)
		_p1_buttons.append(hb)
	pick_vb.add_child(p1_row)
	_p1_desc = _make_label(13, Palette.TERRACOTTA)
	_p1_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	pick_vb.add_child(_p1_desc)

	var sep := HSeparator.new()
	pick_vb.add_child(sep)

	var p2_hdr_row := HBoxContainer.new()
	var p2_hdr := _make_label(16, ink)
	p2_hdr.text = UiStrings.LABEL_PLAYER_2
	p2_hdr.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_p2_toggle_btn = _make_btn(UiStrings.MODE_1P, Palette.CREAM_PAPER, ink)
	_p2_toggle_btn.pressed.connect(func() -> void:
		GameSession.p2_enabled = not GameSession.p2_enabled
		GameSession.save_to_disk()
		_refresh()
	)
	p2_hdr_row.add_child(p2_hdr)
	p2_hdr_row.add_child(_p2_toggle_btn)
	pick_vb.add_child(p2_hdr_row)

	_p2_box = VBoxContainer.new()
	_p2_box.add_theme_constant_override("separation", 6)
	var p2_row := HBoxContainer.new()
	p2_row.add_theme_constant_override("separation", 6)
	for h_idx in 4:
		var hb2 := _make_hero_btn(h_idx, false, ink)
		p2_row.add_child(hb2)
		_p2_buttons.append(hb2)
	_p2_box.add_child(p2_row)
	_p2_desc = _make_label(13, Palette.SOFT_INDIGO)
	_p2_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_p2_box.add_child(_p2_desc)
	pick_vb.add_child(_p2_box)


func _make_hero_btn(h_idx: int, is_p1: bool, ink: Color) -> Button:
	var btn := Button.new()
	var h_key := AssetManifest.hero_key(h_idx)
	var frames := AssetManifest.get_hero_frames(h_key, "idle", &"pinta_idle")
	if not frames.is_empty():
		btn.icon = frames[0]
		btn.expand_icon = true
	btn.text = AssetManifest.hero_name(h_idx)
	btn.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	btn.vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP
	btn.custom_minimum_size = Vector2(80, 92)
	btn.add_theme_font_size_override("font_size", 12)
	btn.add_theme_color_override("font_color", ink)
	btn.add_theme_color_override("font_hover_color", ink)
	btn.pressed.connect(func() -> void:
		AudioManager.play_sfx(&"sticker_pop", 0.08, -5.0)
		if is_p1:
			GameSession.p1_character = h_idx
		else:
			GameSession.p2_character = h_idx
		GameSession.save_to_disk()
		_refresh()
	)
	return btn


func _refresh() -> void:
	_unlock_btn.text = UiStrings.BTN_UNLOCK_ALL_ON if GameSession.unlock_all_debug else UiStrings.BTN_UNLOCK_ALL_TEST
	for i in 4:
		var chap_num := i + 1
		var unlocked := GameSession.is_chapter_unlocked(chap_num)
		var done := GameSession.completed_chapters.has(chap_num)
		var badge := UiStrings.LABEL_SEAL_DONE if done else (UiStrings.LABEL_SEAL_READY if unlocked else UiStrings.LABEL_SEAL_LOCKED)
		var chap_lbl := _chapter_buttons[i].find_child("ChapText", true, false) as Label
		if chap_lbl != null:
			chap_lbl.text = "%s\n%s · [%s]" % [UiStrings.CHAPTER_TITLES[i], UiStrings.CHAPTER_SHORT[i], badge]
		_chapter_buttons[i].disabled = not unlocked
		var fill := Palette.LAMP_YELLOW if done else (Palette.CREAM_PAPER if unlocked else Color(0.84, 0.82, 0.78, 0.7))
		_chapter_buttons[i].add_theme_stylebox_override("normal", _paper_style(fill, Palette.HONEY if done else Palette.KRAFT_DARK))

	for h_idx in 4:
		var p1_sel := (GameSession.p1_character == h_idx)
		_p1_buttons[h_idx].add_theme_stylebox_override("normal", _paper_style(Palette.HONEY if p1_sel else Palette.CREAM_PAPER, Palette.PINTA_CORAL if p1_sel else Palette.KRAFT_DARK))
		var p2_sel := (GameSession.p2_character == h_idx)
		_p2_buttons[h_idx].add_theme_stylebox_override("normal", _paper_style(Palette.LAMP_YELLOW if p2_sel else Palette.CREAM_PAPER, Palette.CLIP_SKY if p2_sel else Palette.KRAFT_DARK))

	_p1_desc.text = AssetManifest.hero_desc(GameSession.p1_character)
	_p2_toggle_btn.text = UiStrings.MODE_2P if GameSession.p2_enabled else UiStrings.MODE_1P
	_p2_box.visible = GameSession.p2_enabled
	_p2_desc.text = AssetManifest.hero_desc(GameSession.p2_character)


func _make_label(size: int, color: Color) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


func _make_btn(text: String, fill: Color, ink: Color) -> Button:
	var btn := Button.new()
	btn.text = text
	btn.add_theme_font_size_override("font_size", 14)
	btn.add_theme_stylebox_override("normal", _paper_style(fill, Palette.KRAFT_DARK))
	btn.add_theme_stylebox_override("hover", _paper_style(Palette.LAMP_YELLOW, Palette.TERRACOTTA))
	btn.add_theme_stylebox_override("disabled", _paper_style(Color(0.84, 0.80, 0.74, 0.7), Palette.LAVENDER_GRAY))
	btn.add_theme_color_override("font_color", ink)
	btn.add_theme_color_override("font_hover_color", ink)
	return btn


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	return sb

class_name GameHud
extends CanvasLayer

signal retry_requested
signal toggle_p2_requested
signal hub_requested
signal next_chapter_requested

var speech_bubble: SpeechBubbleOverlay

var _p1_card: PanelContainer
var _p1_portrait: TextureRect
var _p1_name: Label
var _p1_hearts: Array[TextureRect] = []
var _p1_sticker_icon: TextureRect
var _p1_meta: Label

var _p2_card: PanelContainer
var _p2_portrait: TextureRect
var _p2_name: Label
var _p2_hearts: Array[TextureRect] = []
var _p2_sticker_icon: TextureRect
var _p2_meta: Label

var _obj_label: Label
var _boss_card: PanelContainer
var _boss_label: Label
var _boss_fill: ColorRect
var _boss_bg: ColorRect

var _mode_btn: Button
var _controls_btn: Button
var _controls_card: PanelContainer
var _toast_card: PanelContainer
var _toast_label: Label
var _victory_card: PanelContainer
var _victory_title: Label
var _victory_sub: Label
var _next_btn: Button
var _controls_open: bool = false
var _heart_tex: Texture2D = null
var _sol_tex: Texture2D = null
var _star_tex: Texture2D = null


func _init() -> void:
	_heart_tex = AssetManifest.get_ui_texture("fold_heart")
	_sol_tex = AssetManifest.get_ui_texture("sticker_sol")
	_star_tex = AssetManifest.get_ui_texture("sticker_estrella")

	var root_ctrl := Control.new()
	root_ctrl.set_anchors_preset(Control.PRESET_FULL_RECT)
	root_ctrl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root_ctrl)

	var ink := Palette.SOFT_INDIGO.darkened(0.24)

	# Speech bubble overlay lives behind HUD buttons
	speech_bubble = SpeechBubbleOverlay.new()
	root_ctrl.add_child(speech_bubble)

	# Top-left player portraits + origami hearts
	var top_left := VBoxContainer.new()
	top_left.position = Vector2(16, 14)
	top_left.add_theme_constant_override("separation", 6)
	root_ctrl.add_child(top_left)

	var p1_built := _build_hero_card(Palette.PINTA_CORAL, ink)
	_p1_card = p1_built.card
	_p1_portrait = p1_built.portrait
	_p1_name = p1_built.name
	_p1_hearts = p1_built.hearts
	_p1_sticker_icon = p1_built.sticker
	_p1_meta = p1_built.meta
	top_left.add_child(_p1_card)

	var p2_built := _build_hero_card(Palette.CLIP_SKY, ink)
	_p2_card = p2_built.card
	_p2_portrait = p2_built.portrait
	_p2_name = p2_built.name
	_p2_hearts = p2_built.hearts
	_p2_sticker_icon = p2_built.sticker
	_p2_meta = p2_built.meta
	_p2_card.visible = false
	top_left.add_child(_p2_card)

	# Top-center compact 1-line objective + optional boss bar
	var top_center := VBoxContainer.new()
	top_center.set_anchors_preset(Control.PRESET_CENTER_TOP)
	top_center.offset_top = 12
	top_center.offset_left = -215
	top_center.offset_right = 215
	top_center.add_theme_constant_override("separation", 6)
	top_center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root_ctrl.add_child(top_center)

	var obj_card := _make_paper_card(Palette.HONEY)
	_obj_label = _make_label(14, ink)
	_obj_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	obj_card.add_child(_obj_label)
	top_center.add_child(obj_card)

	_boss_card = _make_paper_card(Palette.TERRACOTTA)
	_boss_card.visible = false
	var boss_vb := VBoxContainer.new()
	boss_vb.add_theme_constant_override("separation", 4)
	_boss_label = _make_label(13, ink)
	_boss_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	boss_vb.add_child(_boss_label)
	_boss_bg = ColorRect.new()
	_boss_bg.custom_minimum_size = Vector2(260, 12)
	_boss_bg.color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.25)
	_boss_fill = ColorRect.new()
	_boss_fill.color = Palette.SOLAR_OCHRE
	_boss_fill.position = Vector2.ZERO
	_boss_fill.size = Vector2(260, 12)
	_boss_bg.add_child(_boss_fill)
	boss_vb.add_child(_boss_bg)
	_boss_card.add_child(boss_vb)
	top_center.add_child(_boss_card)

	# Top-right compact utility buttons (no huge wall of controls!)
	var top_right := HBoxContainer.new()
	top_right.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	top_right.offset_top = 14
	top_right.offset_right = -16
	top_right.offset_left = -335
	top_right.alignment = BoxContainer.ALIGNMENT_END
	top_right.add_theme_constant_override("separation", 6)
	root_ctrl.add_child(top_right)

	_mode_btn = _make_mini_button(UiStrings.MODE_TOGGLE_FMT % UiStrings.MODE_1P, ink)
	_mode_btn.pressed.connect(func() -> void: toggle_p2_requested.emit())
	top_right.add_child(_mode_btn)

	_controls_btn = _make_mini_button(UiStrings.BTN_CONTROLS_TOGGLE, ink)
	_controls_btn.pressed.connect(toggle_controls_card)
	top_right.add_child(_controls_btn)

	var hub_btn := _make_mini_button(UiStrings.BTN_HUB, ink)
	hub_btn.pressed.connect(func() -> void: hub_requested.emit())
	top_right.add_child(hub_btn)

	# Collapsible compact controls card (hidden by default!)
	_controls_card = _make_paper_card(Palette.KRAFT_DARK)
	_controls_card.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_controls_card.offset_top = 56
	_controls_card.offset_right = -16
	_controls_card.offset_left = -450
	_controls_card.visible = false
	var c_lbl := _make_label(12, ink)
	c_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	c_lbl.text = "%s\n%s\n%s" % [UiStrings.CONTROLS_CARD_TITLE, UiStrings.CONTROLS_P1, UiStrings.CONTROLS_P2]
	_controls_card.add_child(c_lbl)
	root_ctrl.add_child(_controls_card)

	# Subtle toast card
	_toast_card = _make_paper_card(Palette.SUN_GOLD)
	_toast_card.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_toast_card.offset_top = 92
	_toast_card.offset_left = -180
	_toast_card.offset_right = 180
	_toast_card.visible = false
	_toast_label = _make_label(16, ink)
	_toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast_card.add_child(_toast_label)
	root_ctrl.add_child(_toast_card)

	# Cozy chapter-clear / victory banner (bottom-center so revealed sweater & heroes shine!)
	_victory_card = _make_paper_card(Palette.SUN_GOLD)
	_victory_card.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_victory_card.offset_left = -280
	_victory_card.offset_right = 280
	_victory_card.offset_top = -126
	_victory_card.offset_bottom = -18
	_victory_card.visible = false
	var v_box := VBoxContainer.new()
	v_box.alignment = BoxContainer.ALIGNMENT_CENTER
	v_box.add_theme_constant_override("separation", 6)
	_victory_title = _make_label(20, ink)
	_victory_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_victory_sub = _make_label(13, ink)
	_victory_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var btn_row := HBoxContainer.new()
	btn_row.alignment = BoxContainer.ALIGNMENT_CENTER
	btn_row.add_theme_constant_override("separation", 10)
	_next_btn = _make_mini_button(UiStrings.BTN_NEXT_CHAPTER, ink)
	_next_btn.pressed.connect(func() -> void: next_chapter_requested.emit())
	var retry_btn := _make_mini_button(UiStrings.RETRY_BUTTON, ink)
	retry_btn.pressed.connect(func() -> void: retry_requested.emit())
	btn_row.add_child(_next_btn)
	btn_row.add_child(retry_btn)
	v_box.add_child(_victory_title)
	v_box.add_child(_victory_sub)
	v_box.add_child(btn_row)
	_victory_card.add_child(v_box)
	root_ctrl.add_child(_victory_card)


func toggle_controls_card() -> void:
	_controls_open = not _controls_open
	_controls_card.visible = _controls_open


func update_state(state: Dictionary) -> void:
	var p1_char: int = int(state.get("p1_char", 0))
	var p1_folds: int = int(state.get("p1_folds", GameConstants.MAX_FOLDS))
	var p1_sticker_type: int = int(state.get("p1_sticker_type", GameConstants.STICKER_SOL))
	var p1_sticker_cd: float = float(state.get("p1_sticker_cd", 0.0))
	var p1_kit_cd: float = float(state.get("p1_kit_cd", 0.0))
	_update_hero_card(_p1_portrait, _p1_name, _p1_hearts, _p1_sticker_icon, _p1_meta, p1_char, p1_folds, p1_sticker_type, p1_sticker_cd, p1_kit_cd)

	var p2_active: bool = bool(state.get("p2_active", false))
	_p2_card.visible = p2_active
	if p2_active:
		var p2_char: int = int(state.get("p2_char", 1))
		var p2_folds: int = int(state.get("p2_folds", GameConstants.MAX_FOLDS))
		var p2_sticker_type: int = int(state.get("p2_sticker_type", GameConstants.STICKER_SOL))
		var p2_sticker_cd: float = float(state.get("p2_sticker_cd", 0.0))
		var p2_kit_cd: float = float(state.get("p2_kit_cd", 0.0))
		_update_hero_card(_p2_portrait, _p2_name, _p2_hearts, _p2_sticker_icon, _p2_meta, p2_char, p2_folds, p2_sticker_type, p2_sticker_cd, p2_kit_cd)

	_mode_btn.text = UiStrings.MODE_TOGGLE_FMT % (UiStrings.MODE_2P if p2_active else UiStrings.MODE_1P)
	_obj_label.text = str(state.get("objective", ""))

	var boss_name: String = str(state.get("boss_name", ""))
	if boss_name.is_empty():
		_boss_card.visible = false
	else:
		_boss_card.visible = true
		var boss_cur: int = int(state.get("boss_cur", 0))
		var boss_max: int = maxi(1, int(state.get("boss_max", 1)))
		_boss_label.text = "%s · %d/%d" % [boss_name, boss_cur, boss_max]
		var ratio := clampf(float(boss_cur) / float(boss_max), 0.0, 1.0)
		_boss_fill.size = Vector2(260.0 * ratio, 12.0)

	var wiped: bool = bool(state.get("wiped", false))
	var toast_text: String = str(state.get("toast_text", ""))
	if wiped:
		_toast_label.text = UiStrings.WIPE_TOAST
		_toast_card.visible = true
	elif not toast_text.is_empty():
		_toast_label.text = toast_text
		_toast_card.visible = true
	else:
		_toast_card.visible = false

	var show_victory: bool = bool(state.get("show_victory", false))
	_victory_card.visible = show_victory
	if show_victory:
		_victory_title.text = str(state.get("victory_title", UiStrings.VICTORY_TITLE))
		_victory_sub.text = str(state.get("victory_sub", UiStrings.VICTORY_SUBTITLE))
		speech_bubble.hide_bubble()


func _build_hero_card(border_color: Color, ink: Color) -> Dictionary:
	var card := _make_paper_card(border_color)
	var hb := HBoxContainer.new()
	hb.add_theme_constant_override("separation", 8)
	var portrait := TextureRect.new()
	portrait.custom_minimum_size = Vector2(46, 46)
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	hb.add_child(portrait)

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 2)
	var name_row := HBoxContainer.new()
	name_row.add_theme_constant_override("separation", 4)
	var name_lbl := _make_label(14, ink)
	name_row.add_child(name_lbl)
	var hearts: Array[TextureRect] = []
	for _i in GameConstants.MAX_FOLDS:
		var hr := TextureRect.new()
		hr.custom_minimum_size = Vector2(18, 18)
		hr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		hr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		hr.texture = _heart_tex
		name_row.add_child(hr)
		hearts.append(hr)
	vb.add_child(name_row)

	var meta_row := HBoxContainer.new()
	meta_row.add_theme_constant_override("separation", 4)
	var st_icon := TextureRect.new()
	st_icon.custom_minimum_size = Vector2(20, 20)
	st_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	st_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	st_icon.texture = _sol_tex
	meta_row.add_child(st_icon)
	var meta_lbl := _make_label(12, ink)
	meta_row.add_child(meta_lbl)
	vb.add_child(meta_row)

	hb.add_child(vb)
	card.add_child(hb)
	return {"card": card, "portrait": portrait, "name": name_lbl, "hearts": hearts, "sticker": st_icon, "meta": meta_lbl}


func _update_hero_card(
	portrait: TextureRect,
	name_lbl: Label,
	hearts: Array[TextureRect],
	sticker_icon: TextureRect,
	meta_lbl: Label,
	char_idx: int,
	folds: int,
	sticker_type: int,
	sticker_cd: float,
	kit_cd: float
) -> void:
	var h_key := AssetManifest.hero_key(char_idx)
	var frames := AssetManifest.get_hero_frames(h_key, "idle", &"pinta_idle")
	if not frames.is_empty():
		portrait.texture = frames[0]
	name_lbl.text = AssetManifest.hero_name(char_idx)
	for i in hearts.size():
		if _heart_tex != null:
			hearts[i].texture = _heart_tex
			hearts[i].modulate = Color.WHITE if i < folds else Color(0.55, 0.55, 0.65, 0.30)
		else:
			hearts[i].visible = false
	sticker_icon.texture = _star_tex if sticker_type == GameConstants.STICKER_ESTRELLA else _sol_tex
	var st_name := UiStrings.STICKER_STAR_LABEL if sticker_type == GameConstants.STICKER_ESTRELLA else UiStrings.STICKER_LABEL
	var kit_name := UiStrings.TRAIL_LABEL
	match char_idx:
		1:
			kit_name = UiStrings.TETHER_LABEL
		2:
			kit_name = UiStrings.ROLL_LABEL
		3:
			kit_name = UiStrings.BEAM_LABEL
	meta_lbl.text = "%s: %s · %s: %s" % [st_name, _fmt_cd(sticker_cd), kit_name, _fmt_cd(kit_cd)]


func _fmt_cd(sec: float) -> String:
	return UiStrings.READY_LABEL if sec <= 0.01 else (UiStrings.COOLDOWN_FMT % sec)


func _make_paper_card(border_color: Color) -> PanelContainer:
	var card := PanelContainer.new()
	card.add_theme_stylebox_override(
		"panel",
		_paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.92), border_color)
	)
	return card


func _make_mini_button(text: String, ink: Color) -> Button:
	var btn := Button.new()
	btn.text = text
	btn.focus_mode = Control.FOCUS_NONE
	btn.add_theme_font_size_override("font_size", 12)
	btn.add_theme_stylebox_override("normal", _paper_style(Palette.CREAM_PAPER, Palette.KRAFT_DARK))
	btn.add_theme_stylebox_override("hover", _paper_style(Palette.LAMP_YELLOW, Palette.TERRACOTTA))
	btn.add_theme_stylebox_override("pressed", _paper_style(Palette.HONEY, Palette.TERRACOTTA))
	btn.add_theme_color_override("font_color", ink)
	btn.add_theme_color_override("font_hover_color", ink)
	btn.add_theme_color_override("font_pressed_color", ink)
	return btn


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(10)
	sb.content_margin_left = 10
	sb.content_margin_right = 10
	sb.content_margin_top = 6
	sb.content_margin_bottom = 6
	return sb


func _make_label(size: int, color: Color) -> Label:
	var lbl := Label.new()
	lbl.add_theme_font_size_override("font_size", size)
	lbl.add_theme_color_override("font_color", color)
	return lbl

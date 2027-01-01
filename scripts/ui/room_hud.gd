class_name RoomHud
extends CanvasLayer

signal retry_requested
signal toggle_p2_requested

var _p1_label: Label
var _p2_card: PanelContainer
var _p2_label: Label
var _p2_hint_card: PanelContainer
var _checklist_label: Label
var _mode_button: Button
var _controls_label: Label
var _toast_card: PanelContainer
var _toast_label: Label
var _victory_card: PanelContainer


func _init() -> void:
	var root_ctrl := Control.new()
	root_ctrl.set_anchors_preset(Control.PRESET_FULL_RECT)
	root_ctrl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root_ctrl)

	var ink := Palette.SOFT_INDIGO.darkened(0.22)

	# Top-left player cards
	var top_left := VBoxContainer.new()
	top_left.position = Vector2(18, 16)
	top_left.add_theme_constant_override("separation", 8)
	root_ctrl.add_child(top_left)

	var p1_card := _make_paper_card(Palette.PINTA_CORAL)
	_p1_label = _make_label(14, ink)
	p1_card.add_child(_p1_label)
	top_left.add_child(p1_card)

	_p2_card = _make_paper_card(Palette.CLIP_SKY)
	_p2_label = _make_label(14, ink)
	_p2_card.add_child(_p2_label)
	_p2_card.visible = false
	top_left.add_child(_p2_card)

	_p2_hint_card = _make_paper_card(Palette.LAVENDER_GRAY)
	var hint_lbl := _make_label(13, ink)
	hint_lbl.text = UiStrings.PROMPT_P2_HINT
	_p2_hint_card.add_child(hint_lbl)
	top_left.add_child(_p2_hint_card)

	# Top-center room title
	var title_card := _make_paper_card(Palette.HONEY)
	title_card.set_anchors_preset(Control.PRESET_CENTER_TOP)
	title_card.offset_top = 14
	title_card.offset_left = -135
	title_card.offset_right = 135
	var title_lbl := _make_label(15, ink)
	title_lbl.text = UiStrings.ROOM_TITLE
	title_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title_card.add_child(title_lbl)
	root_ctrl.add_child(title_card)

	# Top-right checklist + 1P/2P toggle button
	var top_right := VBoxContainer.new()
	top_right.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	top_right.offset_top = 16
	top_right.offset_right = -18
	top_right.offset_left = -245
	top_right.add_theme_constant_override("separation", 8)
	root_ctrl.add_child(top_right)

	var status_card := _make_paper_card(Palette.SOLAR_OCHRE)
	_checklist_label = _make_label(14, ink)
	status_card.add_child(_checklist_label)
	top_right.add_child(status_card)

	_mode_button = Button.new()
	_mode_button.text = UiStrings.MODE_TOGGLE_FMT % UiStrings.MODE_1P
	_mode_button.focus_mode = Control.FOCUS_NONE
	_mode_button.add_theme_stylebox_override("normal", _paper_style(Palette.CREAM_PAPER, Palette.KRAFT_DARK))
	_mode_button.add_theme_stylebox_override("hover", _paper_style(Palette.LAMP_YELLOW, Palette.TERRACOTTA))
	_mode_button.add_theme_stylebox_override("pressed", _paper_style(Palette.HONEY, Palette.TERRACOTTA))
	_mode_button.add_theme_color_override("font_color", ink)
	_mode_button.add_theme_color_override("font_hover_color", ink)
	_mode_button.add_theme_color_override("font_pressed_color", ink)
	_mode_button.pressed.connect(func() -> void: toggle_p2_requested.emit())
	top_right.add_child(_mode_button)

	# Bottom compact controls strip
	var bottom_card := _make_paper_card(Palette.KRAFT_DARK)
	bottom_card.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	bottom_card.offset_bottom = -14
	bottom_card.offset_top = -62
	bottom_card.offset_left = -450
	bottom_card.offset_right = 450
	_controls_label = _make_label(12, ink)
	_controls_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_controls_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	bottom_card.add_child(_controls_label)
	root_ctrl.add_child(bottom_card)

	# Center toast (wipe / high-five)
	_toast_card = _make_paper_card(Palette.HONEY)
	_toast_card.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_toast_card.offset_top = 86
	_toast_card.offset_left = -190
	_toast_card.offset_right = 190
	_toast_card.visible = false
	_toast_label = _make_label(18, ink)
	_toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast_card.add_child(_toast_label)
	root_ctrl.add_child(_toast_card)

	# Victory overlay card
	_victory_card = _make_paper_card(Palette.SUN_GOLD)
	_victory_card.set_anchors_preset(Control.PRESET_CENTER)
	_victory_card.offset_left = -210
	_victory_card.offset_right = 210
	_victory_card.offset_top = -95
	_victory_card.offset_bottom = 95
	_victory_card.visible = false
	var v_box := VBoxContainer.new()
	v_box.alignment = BoxContainer.ALIGNMENT_CENTER
	v_box.add_theme_constant_override("separation", 10)
	var v_title := _make_label(24, ink)
	v_title.text = UiStrings.VICTORY_TITLE
	v_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var v_sub := _make_label(15, ink)
	v_sub.text = UiStrings.VICTORY_SUBTITLE
	v_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var retry_btn := Button.new()
	retry_btn.text = UiStrings.RETRY_BUTTON
	retry_btn.focus_mode = Control.FOCUS_NONE
	retry_btn.add_theme_stylebox_override("normal", _paper_style(Palette.HONEY, Palette.TERRACOTTA))
	retry_btn.add_theme_stylebox_override("hover", _paper_style(Palette.LAMP_YELLOW, Palette.TERRACOTTA))
	retry_btn.add_theme_color_override("font_color", ink)
	retry_btn.add_theme_color_override("font_hover_color", ink)
	retry_btn.pressed.connect(func() -> void: retry_requested.emit())
	v_box.add_child(v_title)
	v_box.add_child(v_sub)
	v_box.add_child(retry_btn)
	_victory_card.add_child(v_box)
	root_ctrl.add_child(_victory_card)


func update_state(state: Dictionary) -> void:
	var p1_folds: int = int(state.get("p1_folds", GameConstants.MAX_FOLDS))
	var p1_sticker_cd: float = float(state.get("p1_sticker_cd", 0.0))
	var p1_trail_cd: float = float(state.get("p1_trail_cd", 0.0))
	var p2_active: bool = bool(state.get("p2_active", false))
	var p2_folds: int = int(state.get("p2_folds", GameConstants.MAX_FOLDS))
	var p2_sticker_cd: float = float(state.get("p2_sticker_cd", 0.0))
	var p2_tether_cd: float = float(state.get("p2_tether_cd", 0.0))
	var lamp_lit: bool = bool(state.get("lamp_lit", false))
	var calmed: int = int(state.get("calmed", 0))
	var total_pinzas: int = int(state.get("total_pinzas", 2))
	var cleared: bool = bool(state.get("cleared", false))
	var wiped: bool = bool(state.get("wiped", false))
	var toast_text: String = str(state.get("toast_text", ""))

	_p1_label.text = "%s · %s: %d/%d\n%s: %s · %s: %s" % [
		UiStrings.CHAR_PINTA,
		UiStrings.FOLDS_LABEL,
		p1_folds,
		GameConstants.MAX_FOLDS,
		UiStrings.STICKER_LABEL,
		_fmt_cd(p1_sticker_cd),
		UiStrings.TRAIL_LABEL,
		_fmt_cd(p1_trail_cd),
	]

	_p2_card.visible = p2_active
	_p2_hint_card.visible = not p2_active
	if p2_active:
		_p2_label.text = "%s · %s: %d/%d\n%s: %s · %s: %s" % [
			UiStrings.CHAR_CLIP,
			UiStrings.FOLDS_LABEL,
			p2_folds,
			GameConstants.MAX_FOLDS,
			UiStrings.STICKER_LABEL,
			_fmt_cd(p2_sticker_cd),
			UiStrings.TETHER_LABEL,
			_fmt_cd(p2_tether_cd),
		]

	_mode_button.text = UiStrings.MODE_TOGGLE_FMT % (UiStrings.MODE_2P if p2_active else UiStrings.MODE_1P)

	var lamp_line := UiStrings.LAMP_STATUS_ON if lamp_lit else UiStrings.LAMP_STATUS_OFF
	var pinza_line := UiStrings.PINZAS_STATUS_FMT % [calmed, total_pinzas]
	_checklist_label.text = "%s\n%s" % [lamp_line, pinza_line]

	var ctrl_lines := UiStrings.CONTROLS_P1
	if p2_active:
		ctrl_lines += "\n" + UiStrings.CONTROLS_P2
	if cleared:
		ctrl_lines += "  ·  " + UiStrings.CONTROLS_RETRY_HINT
	_controls_label.text = ctrl_lines

	if wiped:
		_toast_label.text = UiStrings.WIPE_TOAST
		_toast_card.visible = true
	elif not toast_text.is_empty():
		_toast_label.text = toast_text
		_toast_card.visible = true
	else:
		_toast_card.visible = false

	_victory_card.visible = cleared


func _fmt_cd(sec: float) -> String:
	return UiStrings.READY_LABEL if sec <= 0.01 else (UiStrings.COOLDOWN_FMT % sec)


func _make_paper_card(border_color: Color) -> PanelContainer:
	var card := PanelContainer.new()
	card.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.92), border_color))
	return card


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(10)
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	return sb


func _make_label(size: int, color: Color) -> Label:
	var lbl := Label.new()
	lbl.add_theme_font_size_override("font_size", size)
	lbl.add_theme_color_override("font_color", color)
	return lbl

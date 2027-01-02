class_name RelicPickerOverlay
extends CanvasLayer
## Dark-fantasy 3-card Pactos del Eco (Relic) selection overlay between sub-chapters (1-1 -> 1-5).

signal relic_selected(relic_id: String)

var _root: Control
var _subtitle_lbl: Label
var _cards_row: HBoxContainer
var _first_btn: Button
var _offered_ids: Array[String] = []


func _ready() -> void:
	layer = 25
	process_mode = Node.PROCESS_MODE_ALWAYS
	_build_ui()
	visible = false


func _build_ui() -> void:
	_root = Control.new()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.theme = UiTheme.get_theme()
	add_child(_root)

	var scrim := ColorRect.new()
	scrim.color = Color(0.05, 0.04, 0.08, 0.86)
	scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.add_child(scrim)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.add_child(center)

	var outer := PanelContainer.new()
	outer.custom_minimum_size = Vector2(960, 460)
	outer.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.96, UiTheme.BRONZE, 12))
	center.add_child(outer)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	outer.add_child(v)

	var eyebrow := UiTheme.make_label("UMBRAL SUPERADO · ELIGE UN PACTO DEL ECO", 13, UiTheme.TEAL_RUNE)
	eyebrow.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(eyebrow)

	var title := UiTheme.make_label("PACTOS DEL ECO", 32, UiTheme.BRONZE_BRIGHT)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(title)

	_subtitle_lbl = UiTheme.make_label("Tu vínculo con las cavernas se fortalece antes de descender más hondo.", 15, UiTheme.PARCHMENT_DIM)
	_subtitle_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_subtitle_lbl)

	v.add_child(UiTheme.make_divider(UiTheme.BRONZE))

	_cards_row = HBoxContainer.new()
	_cards_row.alignment = BoxContainer.ALIGNMENT_CENTER
	_cards_row.add_theme_constant_override("separation", 18)
	v.add_child(_cards_row)

	var hint := UiTheme.make_label("Click o teclas [1] [2] [3] para sellar un Pacto", 13, UiTheme.PARCHMENT_DIM)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(hint)


func open_picker(next_sub_label: String, relics: Array[Dictionary]) -> void:
	_subtitle_lbl.text = "Sella una reliquia permanente para esta expedición antes de entrar a %s." % next_sub_label
	_offered_ids.clear()
	_first_btn = null

	for child in _cards_row.get_children():
		child.queue_free()

	var btns: Array[Button] = []
	for i in range(relics.size()):
		var r: Dictionary = relics[i]
		var rid: String = String(r.get("id", ""))
		_offered_ids.append(rid)
		var accent: Color = r.get("color", UiTheme.BRONZE_BRIGHT) as Color
		var card := PanelContainer.new()
		card.custom_minimum_size = Vector2(280, 272)
		card.add_theme_stylebox_override("panel", UiTheme.make_box(Color("#1d1825", 0.96), accent.darkened(0.22), 2, 10, 16, 14))
		_cards_row.add_child(card)

		var cv := VBoxContainer.new()
		cv.add_theme_constant_override("separation", 8)
		cv.alignment = BoxContainer.ALIGNMENT_CENTER
		card.add_child(cv)

		var key_lbl := UiTheme.make_label("[%d]" % (i + 1), 13, accent)
		key_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		cv.add_child(key_lbl)

		var icon_frame := PanelContainer.new()
		icon_frame.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		icon_frame.custom_minimum_size = Vector2(96, 96)
		icon_frame.add_theme_stylebox_override("panel", UiTheme.make_box(Color("#120f18"), accent, 2, 10, 6, 6))
		cv.add_child(icon_frame)

		var icon := TextureRect.new()
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.texture = UiTheme.load_texture_safe(String(r.get("icon_path", "res://assets/ui/relic_%s.png" % rid)))
		icon_frame.add_child(icon)

		var rname := UiTheme.make_label(String(r.get("name", rid)), 18, UiTheme.PARCHMENT)
		rname.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		rname.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		cv.add_child(rname)

		var rdesc := UiTheme.make_label(String(r.get("desc", "")), 13, UiTheme.PARCHMENT_DIM)
		rdesc.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		rdesc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		rdesc.size_flags_vertical = Control.SIZE_EXPAND_FILL
		cv.add_child(rdesc)

		var pick_btn := UiTheme.make_button("Sellar Pacto", Vector2(180, 38), 15)
		pick_btn.pressed.connect(_select_relic.bind(rid))
		cv.add_child(pick_btn)
		btns.append(pick_btn)
		if _first_btn == null:
			_first_btn = pick_btn

	for j in range(btns.size()):
		if j > 0:
			btns[j].focus_neighbor_left = btns[j - 1].get_path()
		if j < btns.size() - 1:
			btns[j].focus_neighbor_right = btns[j + 1].get_path()

	get_tree().paused = true
	visible = true
	if _first_btn != null:
		_first_btn.grab_focus.call_deferred()


func _select_relic(rid: String) -> void:
	if not visible or rid.is_empty():
		return
	visible = false
	get_tree().paused = false
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_sfx", "relic_pick", -2.0)
	relic_selected.emit(rid)


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var kc: int = (event as InputEventKey).physical_keycode
		if kc == KEY_1 and _offered_ids.size() >= 1:
			get_viewport().set_input_as_handled()
			_select_relic(_offered_ids[0])
		elif kc == KEY_2 and _offered_ids.size() >= 2:
			get_viewport().set_input_as_handled()
			_select_relic(_offered_ids[1])
		elif kc == KEY_3 and _offered_ids.size() >= 3:
			get_viewport().set_input_as_handled()
			_select_relic(_offered_ids[2])

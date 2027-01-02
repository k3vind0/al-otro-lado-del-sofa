class_name EndOverlays
extends CanvasLayer
## Pause menu, Chapter 1 Victory / Chapter 2 Portal carry-over screen,
## Permadeath Game Over overlay, and brief Hero Bio popup.

signal resume_requested
signal retry_lobby_requested
signal new_run_requested
signal main_menu_requested

var _root: Control
var _panel: PanelContainer
var _eyebrow_lbl: Label
var _title_lbl: Label
var _desc_lbl: Label
var _stats_box: VBoxContainer
var _btn_box: HBoxContainer
var _is_open: bool = false

var _toast_card: PanelContainer
var _toast_title: Label
var _toast_body: Label
var _toast_tween: Tween


func _ready() -> void:
	layer = 30
	process_mode = Node.PROCESS_MODE_ALWAYS
	_build_ui()


func _build_ui() -> void:
	_root = Control.new()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.theme = UiTheme.get_theme()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	# Modal scrim + centered card.
	var scrim := ColorRect.new()
	scrim.name = "ModalScrim"
	scrim.color = Color(0.05, 0.04, 0.07, 0.78)
	scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	scrim.visible = false
	_root.add_child(scrim)

	var center := CenterContainer.new()
	center.name = "ModalCenter"
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.visible = false
	_root.add_child(center)

	_panel = PanelContainer.new()
	_panel.custom_minimum_size = Vector2(560, 320)
	_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.97, UiTheme.BRONZE, 10))
	center.add_child(_panel)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	_panel.add_child(v)

	_eyebrow_lbl = UiTheme.make_label("", 13, UiTheme.BRONZE_BRIGHT)
	_eyebrow_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_eyebrow_lbl)

	_title_lbl = UiTheme.make_label("", 32, UiTheme.PARCHMENT)
	_title_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_title_lbl)

	v.add_child(UiTheme.make_divider(UiTheme.BRONZE))

	_desc_lbl = UiTheme.make_label("", 15, UiTheme.PARCHMENT_DIM)
	_desc_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_desc_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_desc_lbl)

	_stats_box = VBoxContainer.new()
	_stats_box.add_theme_constant_override("separation", 4)
	v.add_child(_stats_box)

	var sp := Control.new()
	sp.custom_minimum_size = Vector2(0, 8)
	v.add_child(sp)

	_btn_box = HBoxContainer.new()
	_btn_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_btn_box.add_theme_constant_override("separation", 14)
	v.add_child(_btn_box)

	# Non-blocking bottom-right / top-right Hero Bio / NPC card toast.
	_toast_card = PanelContainer.new()
	_toast_card.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_toast_card.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_toast_card.offset_left = -360
	_toast_card.offset_right = -24
	_toast_card.offset_top = 84
	_toast_card.custom_minimum_size = Vector2(310, 0)
	_toast_card.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.93, UiTheme.BRONZE, 8))
	_toast_card.modulate.a = 0.0
	_toast_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_toast_card)

	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 4)
	tv.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast_card.add_child(tv)

	_toast_title = UiTheme.make_label("", 16, UiTheme.BRONZE_BRIGHT)
	tv.add_child(_toast_title)
	_toast_body = UiTheme.make_label("", 13, UiTheme.PARCHMENT)
	_toast_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tv.add_child(_toast_body)


func is_modal_open() -> bool:
	return _is_open


func hide_modal() -> void:
	_is_open = false
	(_root.get_node("ModalScrim") as Control).visible = false
	(_root.get_node("ModalCenter") as Control).visible = false
	get_tree().paused = false


func show_hero_bio(title: String, body: String, hold_sec: float = 3.8) -> void:
	if _toast_tween != null and _toast_tween.is_valid():
		_toast_tween.kill()
	_toast_title.text = title
	_toast_body.text = body
	_toast_tween = create_tween()
	_toast_tween.tween_property(_toast_card, "modulate:a", 1.0, 0.25)
	_toast_tween.tween_interval(hold_sec)
	_toast_tween.tween_property(_toast_card, "modulate:a", 0.0, 0.65)


func _open_modal(eyebrow: String, title: String, desc: String, accent: Color, stat_lines: Array[String], buttons: Array[Dictionary]) -> void:
	_is_open = true
	_eyebrow_lbl.text = eyebrow
	_title_lbl.text = title
	_desc_lbl.text = desc
	_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.97, accent, 10))

	for child in _stats_box.get_children():
		child.queue_free()
	for line in stat_lines:
		var lbl := UiTheme.make_label(line, 15, UiTheme.PARCHMENT)
		lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_stats_box.add_child(lbl)

	for child in _btn_box.get_children():
		child.queue_free()
	var first_btn: Button = null
	for b in buttons:
		var btn := UiTheme.make_button(String(b["label"]), Vector2(210, 44), 15)
		btn.pressed.connect(b["callback"] as Callable)
		_btn_box.add_child(btn)
		if first_btn == null:
			first_btn = btn

	(_root.get_node("ModalScrim") as Control).visible = true
	(_root.get_node("ModalCenter") as Control).visible = true
	if first_btn != null:
		first_btn.grab_focus.call_deferred()


func _on_resume_btn() -> void:
	hide_modal()
	resume_requested.emit()


func _on_retry_lobby_btn() -> void:
	hide_modal()
	retry_lobby_requested.emit()


func _on_new_run_btn() -> void:
	hide_modal()
	new_run_requested.emit()


func _on_main_menu_btn() -> void:
	hide_modal()
	main_menu_requested.emit()


func show_pause() -> void:
	get_tree().paused = true
	_open_modal(
		"DESCENSO PAUSADO",
		"PAUSA",
		"Las antorchas esperan en silencio hasta que decidas continuar.",
		UiTheme.BRONZE,
		[],
		[
			{"label": "Reanudar", "callback": _on_resume_btn},
			{"label": "Volver al Refugio", "callback": _on_retry_lobby_btn},
			{"label": "Menú Principal", "callback": _on_main_menu_btn},
		]
	)


func show_game_over(summary: Dictionary) -> void:
	var rooms: int = int(summary.get("rooms_cleared", 0))
	var kills: int = int(summary.get("enemies_killed", 0))
	var gold: int = int(summary.get("gold", 0))
	var shards: int = int(summary.get("shards_earned", 0))
	var stats: Array[String] = [
		"Salas despejadas: %d  ·  Enemigos abatidos: %d" % [rooms, kills],
		"Oro perdido en la caída: %d" % gold,
		"Fragmentos de Memoria conservados: +%d ◆" % shards,
	]
	_open_modal(
		"MUERTE PERMANENTE · EL VACÍO RECLAMA",
		"HAS CAÍDO",
		"Tu cuerpo vuelve al polvo del abismo, pero Marek conserva cada fragmento de memoria en la forja.",
		UiTheme.CRIMSON_HP,
		stats,
		[
			{"label": "Volver al Refugio", "callback": _on_retry_lobby_btn},
			{"label": "Menú Principal", "callback": _on_main_menu_btn},
		]
	)


func show_chapter_victory(summary: Dictionary) -> void:
	var next_chap: int = int(summary.get("next_chapter", 2))
	var weapons_text: String = String(summary.get("weapons_text", "Pistola de Chispa ★"))
	var relics_text: String = String(summary.get("relics_text", "Ninguno"))
	var gold: int = int(summary.get("gold", 0))
	var shards: int = int(summary.get("shards_earned", 0))
	var max_hp: int = int(summary.get("max_hp", 3))
	var max_shield: int = int(summary.get("max_shield", 3))
	var companion: bool = bool(summary.get("companion_recruited", false))
	var kills: int = int(summary.get("enemies_killed", 0))

	var stats: Array[String] = [
		"Armas conservadas para Cap. %d: %s" % [next_chap, weapons_text],
		"Pactos del Eco: %s" % relics_text,
		"Estado transferido: %d Vida · %d Escudo · %d Oro" % [max_hp, max_shield, gold],
		"Compañera Vela: %s  ·  Abatidos: %d" % [("Rescatada y lista" if companion else "No reclutada"), kills],
		"Fragmentos de Memoria asegurados: +%d ◆" % shards,
	]
	_open_modal(
		"EL HOMBRE VACÍO HA SIDO QUEBRADO · PORTAL ABIERTO",
		"CAPÍTULO I COMPLETADO",
		"El umbral al Capítulo %d brilla con tu legado intacto: armas, mejoras, oro y compañera avanzan contigo." % next_chap,
		UiTheme.TEAL_RUNE,
		stats,
		[
			{"label": "Volver al Refugio (+Fragmentos)", "callback": _on_retry_lobby_btn},
			{"label": "Nueva Run", "callback": _on_new_run_btn},
		]
	)

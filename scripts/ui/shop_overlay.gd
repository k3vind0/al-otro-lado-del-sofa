class_name ShopOverlay
extends CanvasLayer
## Sleek dark-fantasy Blacksmith Marek upgrade overlay.
## Supports 'lobby' mode (permanent Memory Shard upgrades) and 'dungeon' mode (Gold weapon/heal camp).

signal closed
signal buy_meta_upgrade(upgrade_key: String)
signal buy_dungeon_action(action_key: String)
signal custom_action_chosen(action_key: String)

var _mode: String = "lobby"
var _root: Control
var _title_lbl: Label
var _subtitle_lbl: Label
var _currency_lbl: Label
var _items_box: VBoxContainer
var _close_btn: Button
var _first_btn: Button


func _ready() -> void:
	layer = 20
	process_mode = Node.PROCESS_MODE_ALWAYS
	_build_ui()
	visible = false


func _build_ui() -> void:
	_root = Control.new()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.theme = UiTheme.get_theme()
	add_child(_root)

	var scrim := ColorRect.new()
	scrim.color = UiTheme.BG_SCRIM
	scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.add_child(scrim)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.add_child(center)

	var card := PanelContainer.new()
	card.custom_minimum_size = Vector2(620, 420)
	card.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.97, UiTheme.BRONZE, 10))
	center.add_child(card)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	card.add_child(v)

	var head := HBoxContainer.new()
	v.add_child(head)

	var title_v := VBoxContainer.new()
	title_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title_v.add_theme_constant_override("separation", 2)
	head.add_child(title_v)

	_title_lbl = UiTheme.make_label("FORJA DE MAREK", 24, UiTheme.BRONZE_BRIGHT)
	title_v.add_child(_title_lbl)

	_subtitle_lbl = UiTheme.make_label("«El hierro recuerda cada golpe.»", 14, UiTheme.PARCHMENT_DIM)
	title_v.add_child(_subtitle_lbl)

	_currency_lbl = UiTheme.make_label("", 18, UiTheme.VIOLET_SHARD)
	_currency_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	head.add_child(_currency_lbl)

	v.add_child(UiTheme.make_divider(UiTheme.BRONZE))

	_items_box = VBoxContainer.new()
	_items_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_items_box.add_theme_constant_override("separation", 8)
	v.add_child(_items_box)

	var footer := HBoxContainer.new()
	footer.alignment = BoxContainer.ALIGNMENT_END
	v.add_child(footer)

	_close_btn = UiTheme.make_button("Cerrar · Esc", Vector2(160, 40), 15)
	_close_btn.pressed.connect(close_shop)
	footer.add_child(_close_btn)


func open_lobby_shop(shards: int, rows: Array[Dictionary]) -> void:
	_mode = "lobby"
	_title_lbl.text = "FORJA DE MAREK · EL REFUGIO"
	_subtitle_lbl.text = "«Gasta tus Fragmentos de Memoria. Lo que forjes aquí jamás muere.»"
	_currency_lbl.text = "◆ %d Fragmentos" % shards
	_currency_lbl.add_theme_color_override("font_color", UiTheme.VIOLET_SHARD)
	_populate_rows(rows, true)
	visible = true
	if _first_btn != null:
		_first_btn.grab_focus.call_deferred()
	else:
		_close_btn.grab_focus.call_deferred()


func open_dungeon_shop(gold: int, rows: Array[Dictionary]) -> void:
	_mode = "dungeon"
	_title_lbl.text = "CAMPAMENTO DE MAREK · MAZMORRA"
	_subtitle_lbl.text = "«Afina tu acero antes del siguiente umbral. Aquí manda el oro.»"
	_currency_lbl.text = "● %d Oro" % gold
	_currency_lbl.add_theme_color_override("font_color", UiTheme.GOLD_COIN)
	_populate_rows(rows, false)
	visible = true
	if _first_btn != null:
		_first_btn.grab_focus.call_deferred()
	else:
		_close_btn.grab_focus.call_deferred()


func open_taro_shop(gold: int, rows: Array[Dictionary]) -> void:
	_mode = "taro"
	_title_lbl.text = "MERCADER TARO · BAZAR ERRANTE"
	_subtitle_lbl.text = "«¡Reliquias, acero y pociones rescatadas del abismo! Hoy pago barato.»"
	_currency_lbl.text = "● %d Oro" % gold
	_currency_lbl.add_theme_color_override("font_color", UiTheme.GOLD_COIN)
	_populate_rows(rows, false, true)
	visible = true
	if _first_btn != null:
		_first_btn.grab_focus.call_deferred()
	else:
		_close_btn.grab_focus.call_deferred()


func open_oracle_pact(greeting: String, rows: Array[Dictionary]) -> void:
	_mode = "oracle"
	_title_lbl.text = "EL ORÁCULO DE CENIZA · PACTO"
	_subtitle_lbl.text = greeting
	_currency_lbl.text = "✦ GRATIS · RIESGO"
	_currency_lbl.add_theme_color_override("font_color", UiTheme.VIOLET_SHARD)
	_populate_rows(rows, false, true, true)
	visible = true
	if _first_btn != null:
		_first_btn.grab_focus.call_deferred()
	else:
		_close_btn.grab_focus.call_deferred()


func open_statue_blessing(gold: int, rows: Array[Dictionary]) -> void:
	_mode = "statue"
	_title_lbl.text = "ESTATUA DEL ECO ANTIGUO"
	_subtitle_lbl.text = "«Deposita tu tributo dorado en el cáliz. Tu definitiva despertará su bendición.»"
	_currency_lbl.text = "● %d Oro" % gold
	_currency_lbl.add_theme_color_override("font_color", UiTheme.GOLD_COIN)
	_populate_rows(rows, false, true)
	visible = true
	if _first_btn != null:
		_first_btn.grab_focus.call_deferred()
	else:
		_close_btn.grab_focus.call_deferred()


func _populate_rows(rows: Array[Dictionary], is_meta: bool, use_custom_signal: bool = false, is_free_pact: bool = false) -> void:
	for child in _items_box.get_children():
		child.queue_free()
	_first_btn = null

	for row in rows:
		var rkey: String = String(row.get("key", ""))
		var title: String = String(row.get("title", rkey))
		var desc: String = String(row.get("desc", ""))
		var cost: int = int(row.get("cost", 0))
		var level_text: String = String(row.get("level_text", ""))
		var can_buy: bool = bool(row.get("can_buy", false))
		var maxed: bool = bool(row.get("maxed", false))

		var plate := PanelContainer.new()
		plate.add_theme_stylebox_override("panel", UiTheme.make_box(Color("#211c2a", 0.92), UiTheme.BRONZE_DARK, 1, 6, 12, 8))
		_items_box.add_child(plate)

		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 12)
		plate.add_child(h)

		var info_v := VBoxContainer.new()
		info_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		info_v.add_theme_constant_override("separation", 2)
		h.add_child(info_v)

		var title_h := HBoxContainer.new()
		title_h.add_theme_constant_override("separation", 10)
		info_v.add_child(title_h)
		title_h.add_child(UiTheme.make_label(title, 16, UiTheme.PARCHMENT))
		if not level_text.is_empty():
			title_h.add_child(UiTheme.make_label(level_text, 14, UiTheme.BRONZE_BRIGHT))

		info_v.add_child(UiTheme.make_label(desc, 13, UiTheme.PARCHMENT_DIM))

		var max_word: String = "MÁXIMO" if is_meta else ("HECHO" if is_free_pact else "LLENO")
		var btn_label: String = max_word if maxed else (String(row.get("btn_text", "ACEPTAR")) if is_free_pact else (("%d ◆" if is_meta else "%d Oro") % cost))
		var btn := UiTheme.make_button(btn_label, Vector2(150, 38), 14)
		btn.disabled = (not can_buy) or maxed
		if use_custom_signal:
			btn.pressed.connect(func() -> void: custom_action_chosen.emit(rkey))
		elif is_meta:
			btn.pressed.connect(func() -> void: buy_meta_upgrade.emit(rkey))
		else:
			btn.pressed.connect(func() -> void: buy_dungeon_action.emit(rkey))
		h.add_child(btn)
		if _first_btn == null and not btn.disabled:
			_first_btn = btn


func close_shop() -> void:
	if not visible:
		return
	visible = false
	closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close_shop()

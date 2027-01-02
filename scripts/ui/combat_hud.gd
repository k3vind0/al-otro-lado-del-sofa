class_name CombatHUD
extends CanvasLayer
## Steam-quality minimal dark-fantasy HUD:
## Top-left: Hero portrait, HP gems, Shield pips + regen bar, Gold/Shards, Room tag.
## Top-center: Boss bar + whisper subtitles (visible only in Boss Sanctum).
## Bottom-center: Valorant-style Hero Ultimate meter + 2 Weapon slots + clean [F] prompt.

var _root: Control
var _portrait_rect: TextureRect
var _hero_name_lbl: Label
var _room_lbl: Label
var _hp_box: HBoxContainer
var _shield_box: HBoxContainer
var _shield_regen_bar: ProgressBar
var _gold_lbl: Label
var _shards_lbl: Label
var _relics_box: HBoxContainer
var _companion_badge: PanelContainer
var _minimap_holder: Control

var _boss_panel: PanelContainer
var _boss_name_lbl: Label
var _boss_bar: ProgressBar
var _boss_whisper_lbl: Label
var _whisper_tween: Tween

var _ult_panel: PanelContainer
var _ult_icon: TextureRect
var _ult_bar: ProgressBar
var _ult_name_lbl: Label
var _ult_key_lbl: Label
var _ult_ready_flag: bool = false
var _ult_pulse_time: float = 0.0

var _weapon_cards: Array[PanelContainer] = []
var _weapon_icons: Array[TextureRect] = []
var _weapon_names: Array[Label] = []
var _weapon_tiers: Array[Label] = []

var _prompt_panel: PanelContainer
var _prompt_lbl: Label

var _banner_panel: PanelContainer
var _banner_lbl: Label
var _banner_tween: Tween

var _damage_vignette: ColorRect
var _vignette_tween: Tween

var _hp_tex: Texture2D
var _shield_tex: Texture2D
var _coin_tex: Texture2D
var _shard_tex: Texture2D


func _ready() -> void:
	layer = 10
	_hp_tex = UiTheme.load_texture_safe("res://assets/ui/icon_hp.png")
	_shield_tex = UiTheme.load_texture_safe("res://assets/ui/icon_shield.png")
	_coin_tex = UiTheme.load_texture_safe("res://assets/ui/icon_coin.png")
	_shard_tex = UiTheme.load_texture_safe("res://assets/ui/icon_shard.png")
	_build_hud()


func _build_hud() -> void:
	_root = Control.new()
	_root.name = "HUDRoot"
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.theme = UiTheme.get_theme()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	# Full-screen damage flash vignette (non-blocking).
	_damage_vignette = ColorRect.new()
	_damage_vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_damage_vignette.color = Color(0.75, 0.14, 0.18, 0.0)
	_damage_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_damage_vignette)

	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 20)
	margin.add_theme_constant_override("margin_top", 16)
	margin.add_theme_constant_override("margin_right", 20)
	margin.add_theme_constant_override("margin_bottom", 16)
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(margin)

	var overlay := Control.new()
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	margin.add_child(overlay)

	_build_top_left(overlay)
	_build_top_right(overlay)
	_build_boss_bar(overlay)
	_build_room_banner(overlay)
	_build_bottom_center(overlay)


func _build_top_left(parent: Control) -> void:
	var panel := PanelContainer.new()
	panel.name = "VitalsPanel"
	panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.86, UiTheme.BRONZE_DARK, 8))
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(panel)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(row)

	var portrait_frame := PanelContainer.new()
	portrait_frame.custom_minimum_size = Vector2(64, 64)
	portrait_frame.add_theme_stylebox_override("panel", UiTheme.make_box(Color("#120f17"), UiTheme.BRONZE, 2, 6, 3, 3))
	portrait_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(portrait_frame)

	_portrait_rect = TextureRect.new()
	_portrait_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_portrait_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_portrait_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	portrait_frame.add_child(_portrait_rect)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 4)
	col.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(col)

	var name_row := HBoxContainer.new()
	name_row.add_theme_constant_override("separation", 10)
	name_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(name_row)

	_hero_name_lbl = UiTheme.make_label("NILO", 15, UiTheme.BRONZE_BRIGHT)
	name_row.add_child(_hero_name_lbl)

	_room_lbl = UiTheme.make_label("El Refugio", 13, UiTheme.PARCHMENT_DIM)
	name_row.add_child(_room_lbl)

	_hp_box = HBoxContainer.new()
	_hp_box.add_theme_constant_override("separation", 4)
	_hp_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(_hp_box)

	_shield_box = HBoxContainer.new()
	_shield_box.add_theme_constant_override("separation", 4)
	_shield_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(_shield_box)

	_shield_regen_bar = ProgressBar.new()
	_shield_regen_bar.min_value = 0.0
	_shield_regen_bar.max_value = 1.0
	_shield_regen_bar.value = 0.0
	_shield_regen_bar.show_percentage = false
	_shield_regen_bar.custom_minimum_size = Vector2(120, 4)
	_shield_regen_bar.add_theme_stylebox_override("background", UiTheme.make_box(Color("#121822"), Color("#2c3c4f"), 1, 2, 0, 0))
	_shield_regen_bar.add_theme_stylebox_override("fill", UiTheme.make_box(UiTheme.AZURE_SHIELD, UiTheme.AZURE_SHIELD, 0, 2, 0, 0))
	_shield_regen_bar.visible = false
	_shield_regen_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(_shield_regen_bar)

	var curr_row := HBoxContainer.new()
	curr_row.add_theme_constant_override("separation", 14)
	curr_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(curr_row)

	var coin_h := HBoxContainer.new()
	coin_h.add_theme_constant_override("separation", 4)
	curr_row.add_child(coin_h)
	var ci := TextureRect.new()
	ci.texture = _coin_tex
	ci.custom_minimum_size = Vector2(18, 18)
	ci.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ci.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	coin_h.add_child(ci)
	_gold_lbl = UiTheme.make_label("0", 14, UiTheme.GOLD_COIN)
	coin_h.add_child(_gold_lbl)

	var shard_h := HBoxContainer.new()
	shard_h.add_theme_constant_override("separation", 4)
	curr_row.add_child(shard_h)
	var si := TextureRect.new()
	si.texture = _shard_tex
	si.custom_minimum_size = Vector2(18, 18)
	si.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	si.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	shard_h.add_child(si)
	_shards_lbl = UiTheme.make_label("0", 14, UiTheme.VIOLET_SHARD)
	shard_h.add_child(_shards_lbl)

	# Compact active Relics icon strip below top-left vitals card.
	_relics_box = HBoxContainer.new()
	_relics_box.name = "RelicsStrip"
	_relics_box.add_theme_constant_override("separation", 5)
	_relics_box.position = Vector2(0, 108)
	_relics_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(_relics_box)


func _build_top_right(parent: Control) -> void:
	var tr_box := VBoxContainer.new()
	tr_box.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	tr_box.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	tr_box.add_theme_constant_override("separation", 6)
	tr_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(tr_box)

	var pause_pill := PanelContainer.new()
	pause_pill.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.76, UiTheme.BRONZE_DARK, 6))
	pause_pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr_box.add_child(pause_pill)
	var pause_lbl := UiTheme.make_label("Esc · Pausa  |  Espacio · Saltar  |  Shift · Esquivar", 12, UiTheme.PARCHMENT_DIM)
	pause_pill.add_child(pause_lbl)

	_minimap_holder = Control.new()
	_minimap_holder.name = "MinimapSlot"
	_minimap_holder.custom_minimum_size = Vector2(228, 196)
	_minimap_holder.size_flags_horizontal = Control.SIZE_SHRINK_END
	_minimap_holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr_box.add_child(_minimap_holder)

	_companion_badge = PanelContainer.new()
	_companion_badge.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.84, UiTheme.TEAL_RUNE, 6))
	_companion_badge.visible = false
	_companion_badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	tr_box.add_child(_companion_badge)
	var comp_lbl := UiTheme.make_label("✦ Vela · Escudera Activa", 13, UiTheme.TEAL_RUNE)
	_companion_badge.add_child(comp_lbl)


func _build_boss_bar(parent: Control) -> void:
	_boss_panel = PanelContainer.new()
	_boss_panel.name = "BossPanel"
	_boss_panel.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_boss_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_boss_panel.offset_left = -270
	_boss_panel.offset_right = 270
	_boss_panel.offset_top = 4
	_boss_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.90, Color("#a375ff"), 8))
	_boss_panel.visible = false
	_boss_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(_boss_panel)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 5)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_boss_panel.add_child(v)

	_boss_name_lbl = UiTheme.make_label("EL HOMBRE VACÍO", 18, Color("#e8d9ff"))
	_boss_name_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_boss_name_lbl)

	var bar_wrap := Control.new()
	bar_wrap.custom_minimum_size = Vector2(500, 18)
	bar_wrap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(bar_wrap)

	_boss_bar = ProgressBar.new()
	_boss_bar.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_boss_bar.min_value = 0.0
	_boss_bar.max_value = 100.0
	_boss_bar.value = 100.0
	_boss_bar.show_percentage = false
	_boss_bar.add_theme_stylebox_override("background", UiTheme.make_box(Color("#120d1b"), Color("#563e80"), 1, 4, 0, 0))
	_boss_bar.add_theme_stylebox_override("fill", UiTheme.make_box(Color("#9e6bff"), Color("#d6beff"), 0, 4, 0, 0))
	_boss_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar_wrap.add_child(_boss_bar)

	# Phase notches at 33% and 66%.
	for ratio in [0.333, 0.666]:
		var notch := ColorRect.new()
		notch.color = Color("#1c1229")
		notch.anchor_left = ratio
		notch.anchor_right = ratio
		notch.anchor_top = 0.0
		notch.anchor_bottom = 1.0
		notch.offset_left = -1
		notch.offset_right = 1
		notch.mouse_filter = Control.MOUSE_FILTER_IGNORE
		bar_wrap.add_child(notch)

	_boss_whisper_lbl = UiTheme.make_label("", 14, Color("#d4bfff"))
	_boss_whisper_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_boss_whisper_lbl.modulate.a = 0.0
	v.add_child(_boss_whisper_lbl)


func _build_room_banner(parent: Control) -> void:
	_banner_panel = PanelContainer.new()
	_banner_panel.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_banner_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_banner_panel.offset_left = -220
	_banner_panel.offset_right = 220
	_banner_panel.offset_top = 8
	_banner_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.84, UiTheme.BRONZE, 6))
	_banner_panel.modulate.a = 0.0
	_banner_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(_banner_panel)

	_banner_lbl = UiTheme.make_label("", 17, UiTheme.BRONZE_BRIGHT)
	_banner_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_banner_panel.add_child(_banner_lbl)


func _build_bottom_center(parent: Control) -> void:
	var bottom_v := VBoxContainer.new()
	bottom_v.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	bottom_v.grow_horizontal = Control.GROW_DIRECTION_BOTH
	bottom_v.grow_vertical = Control.GROW_DIRECTION_BEGIN
	bottom_v.add_theme_constant_override("separation", 8)
	bottom_v.alignment = BoxContainer.ALIGNMENT_END
	bottom_v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(bottom_v)

	# Clean floating diegetic prompt (only shown near chest/NPC/portal).
	_prompt_panel = PanelContainer.new()
	_prompt_panel.name = "InteractPrompt"
	_prompt_panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_prompt_panel.add_theme_stylebox_override("panel", UiTheme.make_box(Color("#18131f", 0.92), UiTheme.BRONZE_BRIGHT, 2, 18, 18, 6))
	_prompt_panel.visible = false
	_prompt_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bottom_v.add_child(_prompt_panel)

	_prompt_lbl = UiTheme.make_label("", 15, UiTheme.PARCHMENT)
	_prompt_panel.add_child(_prompt_lbl)

	var bar_row := HBoxContainer.new()
	bar_row.alignment = BoxContainer.ALIGNMENT_CENTER
	bar_row.add_theme_constant_override("separation", 12)
	bar_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bottom_v.add_child(bar_row)

	# Weapon Slot 1.
	bar_row.add_child(_make_weapon_slot(0))

	# Valorant-style central Ultimate Module.
	_ult_panel = PanelContainer.new()
	_ult_panel.name = "UltPanel"
	_ult_panel.custom_minimum_size = Vector2(216, 72)
	_ult_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.92, UiTheme.BRONZE_DARK, 10))
	_ult_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar_row.add_child(_ult_panel)

	var ult_h := HBoxContainer.new()
	ult_h.add_theme_constant_override("separation", 10)
	ult_h.alignment = BoxContainer.ALIGNMENT_CENTER
	ult_h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ult_panel.add_child(ult_h)

	_ult_icon = TextureRect.new()
	_ult_icon.custom_minimum_size = Vector2(46, 46)
	_ult_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_ult_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_ult_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ult_h.add_child(_ult_icon)

	var ult_v := VBoxContainer.new()
	ult_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ult_v.alignment = BoxContainer.ALIGNMENT_CENTER
	ult_v.add_theme_constant_override("separation", 3)
	ult_v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ult_h.add_child(ult_v)

	_ult_name_lbl = UiTheme.make_label("DEFINITIVA", 12, UiTheme.PARCHMENT_DIM)
	ult_v.add_child(_ult_name_lbl)

	_ult_bar = ProgressBar.new()
	_ult_bar.min_value = 0.0
	_ult_bar.max_value = 100.0
	_ult_bar.value = 0.0
	_ult_bar.show_percentage = false
	_ult_bar.custom_minimum_size = Vector2(132, 10)
	_ult_bar.add_theme_stylebox_override("background", UiTheme.make_box(Color("#120f17"), Color("#4d3f35"), 1, 4, 0, 0))
	_ult_bar.add_theme_stylebox_override("fill", UiTheme.make_box(UiTheme.BRONZE, UiTheme.BRONZE_BRIGHT, 0, 4, 0, 0))
	_ult_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ult_v.add_child(_ult_bar)

	_ult_key_lbl = UiTheme.make_label("0% · E / Click Der.", 12, UiTheme.PARCHMENT_DIM)
	ult_v.add_child(_ult_key_lbl)

	# Weapon Slot 2.
	bar_row.add_child(_make_weapon_slot(1))


func _make_weapon_slot(idx: int) -> PanelContainer:
	var card := PanelContainer.new()
	card.name = "WeaponSlot_%d" % (idx + 1)
	card.custom_minimum_size = Vector2(232, 72)
	card.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.86, UiTheme.BRONZE_DARK, 8))
	card.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 8)
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.add_child(h)

	var icon := TextureRect.new()
	icon.custom_minimum_size = Vector2(44, 44)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	h.add_child(icon)

	var v := VBoxContainer.new()
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 1)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	h.add_child(v)

	var slot_tag := UiTheme.make_label("[%d]" % (idx + 1), 11, UiTheme.BRONZE)
	v.add_child(slot_tag)

	var name_lbl := UiTheme.make_label("Vacío", 13, UiTheme.PARCHMENT_DIM)
	name_lbl.clip_text = false
	name_lbl.custom_minimum_size = Vector2(146, 0)
	v.add_child(name_lbl)

	var tier_lbl := UiTheme.make_label("", 12, UiTheme.GOLD_COIN)
	v.add_child(tier_lbl)

	_weapon_cards.append(card)
	_weapon_icons.append(icon)
	_weapon_names.append(name_lbl)
	_weapon_tiers.append(tier_lbl)
	return card


func _process(dt: float) -> void:
	if _ult_ready_flag and _ult_panel != null:
		_ult_pulse_time += dt * 4.2
		var pulse: float = 0.5 + 0.5 * sin(_ult_pulse_time)
		_ult_key_lbl.add_theme_color_override("font_color", UiTheme.BRONZE_BRIGHT.lerp(Color.WHITE, pulse * 0.6))


func set_hero(hero_id: String, display_name: String, ult_name: String, portrait_path: String, ult_icon_path: String) -> void:
	_hero_name_lbl.text = display_name.to_upper()
	_ult_name_lbl.text = ult_name.to_upper()
	var ptex: Texture2D = UiTheme.load_texture_safe(portrait_path)
	if ptex == null:
		ptex = UiTheme.load_texture_safe("res://assets/ui/portrait_%s.png" % hero_id)
	_portrait_rect.texture = ptex
	var utex: Texture2D = UiTheme.load_texture_safe(ult_icon_path)
	if utex == null:
		utex = UiTheme.load_texture_safe("res://assets/ui/ult_%s.png" % hero_id)
	_ult_icon.texture = utex


func set_room_label(text: String) -> void:
	_room_lbl.text = text


func update_vitals(hp: int, max_hp: int, shield: int, max_shield: int) -> void:
	_rebuild_pip_row(_hp_box, hp, max_hp, _hp_tex, UiTheme.CRIMSON_HP, Color("#3a1b22"))
	_rebuild_pip_row(_shield_box, shield, max_shield, _shield_tex, UiTheme.AZURE_SHIELD, Color("#182838"))


func _rebuild_pip_row(box: HBoxContainer, current: int, maximum: int, tex: Texture2D, on_color: Color, off_color: Color) -> void:
	for child in box.get_children():
		child.queue_free()
	var count: int = maxi(maximum, 0)
	for i in range(count):
		var active: bool = i < current
		if tex != null:
			var icon := TextureRect.new()
			icon.texture = tex
			icon.custom_minimum_size = Vector2(20, 20)
			icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			icon.modulate = Color.WHITE if active else Color(0.28, 0.25, 0.30, 0.55)
			icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
			box.add_child(icon)
		else:
			var pip := ColorRect.new()
			pip.custom_minimum_size = Vector2(18, 12)
			pip.color = on_color if active else off_color
			pip.mouse_filter = Control.MOUSE_FILTER_IGNORE
			box.add_child(pip)


func set_shield_regen_progress(ratio: float, active: bool) -> void:
	_shield_regen_bar.visible = active
	_shield_regen_bar.value = clampf(ratio, 0.0, 1.0)


func update_currencies(gold: int, shards: int) -> void:
	_gold_lbl.text = str(maxi(gold, 0))
	_shards_lbl.text = str(maxi(shards, 0))


func update_ult(charge: float, max_charge: float = 100.0) -> void:
	var pct: float = clampf(charge / maxf(max_charge, 1.0), 0.0, 1.0) * 100.0
	_ult_bar.value = pct
	_ult_ready_flag = pct >= 99.9
	if _ult_ready_flag:
		_ult_key_lbl.text = "¡LISTA! · E / Click Der."
		_ult_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.96, UiTheme.BRONZE_BRIGHT, 10))
		_ult_bar.add_theme_stylebox_override("fill", UiTheme.make_box(UiTheme.GOLD_COIN, Color("#fff2bd"), 0, 4, 0, 0))
	else:
		_ult_key_lbl.text = "%d%% · E / Click Der." % int(round(pct))
		_ult_key_lbl.add_theme_color_override("font_color", UiTheme.PARCHMENT_DIM)
		_ult_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.90, UiTheme.BRONZE_DARK, 10))
		_ult_bar.add_theme_stylebox_override("fill", UiTheme.make_box(UiTheme.BRONZE, UiTheme.BRONZE_BRIGHT, 0, 4, 0, 0))


func update_weapons(weapons: Array, active_idx: int, weapon_lookup: Callable = Callable()) -> void:
	for i in range(2):
		if i < weapons.size() and weapons[i] is Dictionary:
			var w: Dictionary = weapons[i] as Dictionary
			var wid: String = String(w.get("id", ""))
			var tier: int = int(w.get("tier", 1))
			var display_name: String = wid.replace("_", " ").capitalize()
			var icon_path: String = "res://assets/ui/wpn_%s.png" % wid
			var rarity: String = "Común"
			if weapon_lookup.is_valid():
				var info: Variant = weapon_lookup.call(wid)
				if info is Dictionary:
					var d := info as Dictionary
					display_name = String(d.get("name", display_name))
					icon_path = String(d.get("icon_path", d.get("icon", icon_path)))
					rarity = String(d.get("rarity", rarity))

			_weapon_names[i].text = display_name
			_weapon_names[i].add_theme_color_override("font_color", UiTheme.PARCHMENT if i == active_idx else UiTheme.PARCHMENT_DIM)
			_weapon_icons[i].texture = UiTheme.load_texture_safe(icon_path)
			_weapon_tiers[i].text = "★".repeat(clampi(tier, 1, 3))
			var border: Color = UiTheme.BRONZE_BRIGHT if i == active_idx else UiTheme.rarity_color(rarity).darkened(0.35)
			_weapon_cards[i].add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.95 if i == active_idx else 0.78, border, 8))
		else:
			_weapon_names[i].text = "Ranura vacía"
			_weapon_names[i].add_theme_color_override("font_color", Color("#766c62"))
			_weapon_icons[i].texture = null
			_weapon_tiers[i].text = ""
			_weapon_cards[i].add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.68, Color("#3a3230"), 8))


func set_prompt(text: String) -> void:
	if text.strip_edges().is_empty():
		_prompt_panel.visible = false
	else:
		_prompt_lbl.text = text
		_prompt_panel.visible = true


func set_companion_active(is_active: bool) -> void:
	_companion_badge.visible = is_active


func mount_minimap(minimap_ctrl: Control) -> void:
	if _minimap_holder == null or minimap_ctrl == null:
		return
	for ch in _minimap_holder.get_children():
		ch.queue_free()
	minimap_ctrl.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_minimap_holder.add_child(minimap_ctrl)


func update_relics(relic_ids: Array, relic_lookup: Callable = Callable()) -> void:
	if _relics_box == null:
		return
	for ch in _relics_box.get_children():
		ch.queue_free()
	for raw_id in relic_ids:
		var rid: String = String(raw_id)
		var icon_path: String = "res://assets/ui/relic_%s.png" % rid
		var border_col: Color = UiTheme.TEAL_RUNE
		if relic_lookup.is_valid():
			var info: Variant = relic_lookup.call(rid)
			if info is Dictionary:
				var d := info as Dictionary
				icon_path = String(d.get("icon_path", icon_path))
				border_col = d.get("color", border_col) as Color
		var frame := PanelContainer.new()
		frame.custom_minimum_size = Vector2(30, 30)
		frame.add_theme_stylebox_override("panel", UiTheme.make_box(Color("#14111a", 0.90), border_col, 1, 5, 2, 2))
		frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var icon := TextureRect.new()
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.texture = UiTheme.load_texture_safe(icon_path)
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		frame.add_child(icon)
		_relics_box.add_child(frame)


func show_boss_bar(boss_name: String, ratio: float = 1.0) -> void:
	if _banner_tween != null and _banner_tween.is_valid():
		_banner_tween.kill()
	_banner_panel.modulate.a = 0.0
	_boss_name_lbl.text = boss_name.to_upper()
	_boss_bar.value = clampf(ratio, 0.0, 1.0) * 100.0
	_boss_panel.visible = true


func update_boss_ratio(ratio: float) -> void:
	_boss_bar.value = clampf(ratio, 0.0, 1.0) * 100.0


func hide_boss_bar() -> void:
	_boss_panel.visible = false


func show_boss_whisper(text: String, hold_sec: float = 3.2) -> void:
	if _whisper_tween != null and _whisper_tween.is_valid():
		_whisper_tween.kill()
	_boss_whisper_lbl.text = "«%s»" % text
	_whisper_tween = create_tween()
	_whisper_tween.tween_property(_boss_whisper_lbl, "modulate:a", 1.0, 0.35)
	_whisper_tween.tween_interval(hold_sec)
	_whisper_tween.tween_property(_boss_whisper_lbl, "modulate:a", 0.0, 0.85)


func show_room_banner(text: String, hold_sec: float = 2.6) -> void:
	if _boss_panel.visible:
		return
	if _banner_tween != null and _banner_tween.is_valid():
		_banner_tween.kill()
	_banner_lbl.text = text
	_banner_tween = create_tween()
	_banner_tween.tween_property(_banner_panel, "modulate:a", 1.0, 0.30)
	_banner_tween.tween_interval(hold_sec)
	_banner_tween.tween_property(_banner_panel, "modulate:a", 0.0, 0.65)


func hide_room_banner() -> void:
	if _banner_tween != null and _banner_tween.is_valid():
		_banner_tween.kill()
	_banner_panel.modulate.a = 0.0


func flash_damage(is_shield: bool) -> void:
	if _vignette_tween != null and _vignette_tween.is_valid():
		_vignette_tween.kill()
	_damage_vignette.color = Color(0.24, 0.62, 0.92, 0.28) if is_shield else Color(0.78, 0.14, 0.20, 0.36)
	_vignette_tween = create_tween()
	_vignette_tween.tween_property(_damage_vignette, "color:a", 0.0, 0.42)

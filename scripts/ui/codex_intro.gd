extends Control
## Ancient Hieroglyphic Book Intro — displays 4 carved ink-on-parchment chronicle pages
## with animated ink-stroke reveal shader wipe, poetic Spanish narration, and smooth skipping.

const LOBBY_SCENE: String = "res://scenes/lobby_refugio.tscn"

const DEFAULT_PAGES: Array[Dictionary] = [
	{
		"path": "res://assets/codex/page_1_fractura.png",
		"fallback_path": "res://assets/codex/page_1_caida.png",
		"title": "I · La Fractura de los Cuatro Sellos",
		"text": "Cuando el mundo de arriba se resquebrajó, los Cuatro Sellos de la Memoria cayeron al abismo. Sin ellos, el pasado se disuelve en piedra y silencio.",
	},
	{
		"path": "res://assets/codex/page_2_reinos.png",
		"fallback_path": "res://assets/codex/page_1_caida.png",
		"title": "II · Los Cuatro Reinos Subterráneos",
		"text": "Bajo la grieta laten cuatro dominios: las Cavernas del Eco, el Invernadero Sumergido, la Torre del Reloj Roto y el Corazón del Despertar.",
	},
	{
		"path": "res://assets/codex/page_3_hombre_vacio.png",
		"fallback_path": "res://assets/codex/page_2_hombre_vacio.png",
		"title": "III · El Primer Guardián",
		"text": "Al final de las Cavernas aguarda El Hombre Vacío: solo el primero de los guardianes. Su pecho hueco devora ecos y sella las puertas del umbral.",
	},
	{
		"path": "res://assets/codex/page_4_errantes.png",
		"fallback_path": "res://assets/codex/page_3_errantes.png",
		"title": "IV · Los Tres Errantes",
		"text": "Nilo, Sera y Bram descienden por pasajes que cambian en cada incursión. Cada caída borra su camino, mas nunca lo aprendido en la sombra.",
	},
	{
		"path": "res://assets/codex/page_5_pacto.png",
		"fallback_path": "res://assets/codex/page_4_pacto.png",
		"title": "V · El Pacto de la Forja Eterna",
		"text": "Forja los Fragmentos de Memoria en el Refugio, sella Pactos del Eco entre pisos y abre paso hacia los reinos que aguardan más allá del Vacío.",
	},
]

var _pages: Array[Dictionary] = []
var _current_idx: int = 0
var _page_tex_rect: TextureRect
var _reveal_mat: ShaderMaterial
var _reveal_tween: Tween
var _title_lbl: Label
var _body_lbl: Label
var _dots_box: HBoxContainer
var _btn_prev: Button
var _btn_next: Button
var _btn_skip: Button


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = UiTheme.get_theme()
	_pages = _load_codex_pages()
	_build_ui()
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_menu_codex", 1.1)
	show_page(0, false)
	if _btn_next != null:
		_btn_next.grab_focus.call_deferred()


func _load_codex_pages() -> Array[Dictionary]:
	# Prefer StringsEs chronicle text dynamically when available.
	var pages: Array[Dictionary] = []
	for p in DEFAULT_PAGES:
		pages.append(p.duplicate())

	if ResourceLoader.exists("res://data/strings_es.gd"):
		var s_res: Resource = load("res://data/strings_es.gd")
		if s_res != null and s_res is GDScript:
			var constants: Dictionary = (s_res as GDScript).get_script_constant_map()
			if constants.has("CODEX_PAGES") and constants["CODEX_PAGES"] is Array:
				var external_pages: Array = constants["CODEX_PAGES"] as Array
				var built: Array[Dictionary] = []
				for i in range(external_pages.size()):
					var entry: Variant = external_pages[i]
					if entry is Dictionary:
						var d := entry as Dictionary
						var img_path: String = String(d.get("image", d.get("path", "")))
						var fb_path: String = String(pages[i].get("fallback_path", img_path)) if i < pages.size() else img_path
						built.append({
							"path": img_path if not img_path.is_empty() else fb_path,
							"fallback_path": fb_path,
							"title": String(d.get("title", pages[i]["title"] if i < pages.size() else "")),
							"text": String(d.get("caption", d.get("text", d.get("body", "")))),
						})
				if built.size() >= 4:
					return built
	return pages


func _build_ui() -> void:
	var bg := ColorRect.new()
	bg.color = Color("#0f0c14")
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg)

	# Radial-ish warm vignette backing behind the open book.
	var outer_margin := MarginContainer.new()
	outer_margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	outer_margin.add_theme_constant_override("margin_left", 42)
	outer_margin.add_theme_constant_override("margin_top", 24)
	outer_margin.add_theme_constant_override("margin_right", 42)
	outer_margin.add_theme_constant_override("margin_bottom", 22)
	add_child(outer_margin)

	var root_v := VBoxContainer.new()
	root_v.add_theme_constant_override("separation", 12)
	outer_margin.add_child(root_v)

	# Header bar with subtle book title + Skip button.
	var top_bar := HBoxContainer.new()
	root_v.add_child(top_bar)
	var header_lbl := UiTheme.make_label("CÓDICE DEL UMBRAL", 15, UiTheme.BRONZE)
	header_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top_bar.add_child(header_lbl)
	_btn_skip = UiTheme.make_button("Saltar · Esc", Vector2(140, 34), 14)
	_btn_skip.pressed.connect(_finish_codex)
	top_bar.add_child(_btn_skip)

	# Framed parchment plate holding the full-bleed hieroglyphic illustration (ZERO text baked over image!).
	var plate_frame := PanelContainer.new()
	plate_frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	plate_frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var frame_sb := UiTheme.make_box(Color("#1d1613"), UiTheme.BRONZE, 3, 8, 10, 10)
	frame_sb.shadow_color = Color(0.03, 0.02, 0.04, 0.72)
	frame_sb.shadow_size = 18
	plate_frame.add_theme_stylebox_override("panel", frame_sb)
	root_v.add_child(plate_frame)

	var click_btn := Control.new()
	click_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	click_btn.size_flags_vertical = Control.SIZE_EXPAND_FILL
	click_btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	click_btn.gui_input.connect(_on_page_gui_input)
	plate_frame.add_child(click_btn)

	_page_tex_rect = TextureRect.new()
	_page_tex_rect.name = "CodexPageArt"
	_page_tex_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_page_tex_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_page_tex_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_page_tex_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_reveal_mat = _build_ink_reveal_material()
	_page_tex_rect.material = _reveal_mat
	click_btn.add_child(_page_tex_rect)

	# Clean Spanish narration band below the illustration.
	var caption_panel := PanelContainer.new()
	caption_panel.add_theme_stylebox_override("panel", UiTheme.make_panel_style(0.95, UiTheme.BRONZE_DARK, 8))
	root_v.add_child(caption_panel)

	var cap_v := VBoxContainer.new()
	cap_v.add_theme_constant_override("separation", 6)
	caption_panel.add_child(cap_v)

	_title_lbl = UiTheme.make_label("", 22, UiTheme.BRONZE_BRIGHT)
	_title_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	cap_v.add_child(_title_lbl)

	_body_lbl = UiTheme.make_label("", 16, UiTheme.PARCHMENT)
	_body_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_body_lbl.custom_minimum_size = Vector2(0, 48)
	cap_v.add_child(_body_lbl)

	# Navigation footer: Previous / Dots / Next.
	var nav_row := HBoxContainer.new()
	nav_row.alignment = BoxContainer.ALIGNMENT_CENTER
	nav_row.add_theme_constant_override("separation", 18)
	root_v.add_child(nav_row)

	_btn_prev = UiTheme.make_button("← Anterior", Vector2(146, 38), 15)
	_btn_prev.pressed.connect(_prev_page)
	nav_row.add_child(_btn_prev)

	_dots_box = HBoxContainer.new()
	_dots_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_dots_box.add_theme_constant_override("separation", 12)
	nav_row.add_child(_dots_box)

	for i in range(_pages.size()):
		var dot := ColorRect.new()
		dot.custom_minimum_size = Vector2(12, 12)
		dot.color = UiTheme.BRONZE_DARK
		_dots_box.add_child(dot)

	_btn_next = UiTheme.make_button("Siguiente · Espacio →", Vector2(210, 38), 15)
	_btn_next.pressed.connect(_next_page)
	nav_row.add_child(_btn_next)

	_btn_prev.focus_neighbor_right = _btn_next.get_path()
	_btn_next.focus_neighbor_left = _btn_prev.get_path()
	_btn_next.focus_neighbor_top = _btn_skip.get_path()


func _build_ink_reveal_material() -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """
shader_type canvas_item;

uniform float reveal : hint_range(0.0, 1.0) = 1.0;
uniform float edge_softness : hint_range(0.01, 0.25) = 0.11;
uniform vec4 ink_tint : source_color = vec4(0.18, 0.12, 0.08, 1.0);

void fragment() {
	vec4 tex = texture(TEXTURE, UV);
	float wave = sin(UV.y * 19.0) * 0.025 + cos(UV.y * 7.0) * 0.02;
	float coord = UV.x + wave;
	float mask = smoothstep(coord - edge_softness, coord + 0.01, reveal * 1.16);
	float burn = smoothstep(coord - edge_softness * 1.1, coord - edge_softness * 0.25, reveal * 1.16) * (1.0 - mask);
	vec3 rgb = mix(ink_tint.rgb, tex.rgb, mask);
	rgb = mix(rgb, vec3(0.84, 0.62, 0.28), burn * 0.55);
	COLOR = vec4(rgb, tex.a * max(mask, burn * 0.85));
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("reveal", 1.0)
	return mat


func show_page(idx: int, instant: bool = false) -> void:
	_current_idx = clampi(idx, 0, _pages.size() - 1)
	var page: Dictionary = _pages[_current_idx]
	var tex: Texture2D = UiTheme.load_texture_safe(String(page["path"]))
	if tex == null and page.has("fallback_path"):
		tex = UiTheme.load_texture_safe(String(page["fallback_path"]))
	_page_tex_rect.texture = tex
	_title_lbl.text = String(page["title"])
	_body_lbl.text = String(page["text"])

	for i in range(_dots_box.get_child_count()):
		var dot := _dots_box.get_child(i) as ColorRect
		dot.color = UiTheme.BRONZE_BRIGHT if i == _current_idx else UiTheme.BRONZE_DARK

	_btn_prev.disabled = (_current_idx == 0)
	if _current_idx == _pages.size() - 1:
		_btn_next.text = "Entrar al Refugio →"
	else:
		_btn_next.text = "Siguiente · Espacio →"

	if _reveal_tween != null and _reveal_tween.is_valid():
		_reveal_tween.kill()
	if instant:
		_reveal_mat.set_shader_parameter("reveal", 1.0)
	else:
		_reveal_mat.set_shader_parameter("reveal", 0.0)
		_reveal_tween = create_tween()
		_reveal_tween.set_trans(Tween.TRANS_CUBIC)
		_reveal_tween.set_ease(Tween.EASE_OUT)
		_reveal_tween.tween_method(
			func(v: float) -> void: _reveal_mat.set_shader_parameter("reveal", v),
			0.0, 1.0, 0.95
		)


func _on_page_gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.pressed and mb.button_index == MOUSE_BUTTON_LEFT:
			_next_page()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		_finish_codex()
	elif event.is_action_pressed("jump") or event.is_action_pressed("ui_right"):
		get_viewport().set_input_as_handled()
		_next_page()
	elif event.is_action_pressed("ui_left"):
		get_viewport().set_input_as_handled()
		_prev_page()


func _prev_page() -> void:
	if _current_idx > 0:
		_play_sfx("book_page")
		show_page(_current_idx - 1, false)


func _next_page() -> void:
	if _reveal_tween != null and _reveal_tween.is_running():
		_reveal_tween.kill()
		_reveal_mat.set_shader_parameter("reveal", 1.0)
		return
	if _current_idx < _pages.size() - 1:
		_play_sfx("book_page")
		show_page(_current_idx + 1, false)
	else:
		_finish_codex()


func _play_sfx(sfx_name: String) -> void:
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_sfx", sfx_name, -3.0)


func _finish_codex() -> void:
	if has_node("/root/MetaSaveNode"):
		get_node("/root/MetaSaveNode").call("mark_codex_seen")
	_play_sfx("door_open")
	get_tree().change_scene_to_file(LOBBY_SCENE)

extends Node3D
## Interactive 3D Dark-Fantasy Main Menu.
## Displays a live torchlit subterranean gate scene behind a clean bronze/parchment menu.

const CODEX_SCENE: String = "res://scenes/codex_intro.tscn"
const LOBBY_SCENE: String = "res://scenes/lobby_refugio.tscn"
const LOBBY_GLB: String = "res://assets/models/worlds/lobby_refugio.glb"

var _camera: Camera3D
var _flickers: Array[Dictionary] = []
var _elapsed: float = 0.0
var _btn_start: Button
var _btn_continue: Button
var _btn_codex: Button
var _btn_quit: Button
var _ui_root: Control
var _base_cam_pos: Vector3 = Vector3(1.6, 4.6, 6.2)
var _base_cam_target: Vector3 = Vector3(-0.3, 1.9, -6.4)
var _title_lbl: Label
var _subtitle_lbl: Label


func _ready() -> void:
	_setup_3d_backdrop()
	_build_ui()
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_menu_codex", 1.2)
	set_menu_focus.call_deferred()


func _setup_3d_backdrop() -> void:
	var we: WorldEnvironment = AtmosphereFX.build_dark_environment(
		Color("#171321"), 0.015, Color("#2f2a42"), 0.45, true, 0.024
	)
	add_child(we)
	add_child(AtmosphereFX.create_key_dir_light(Vector3(-48, -28, 0), Color("#7f8ec7"), 0.58, true))

	_camera = Camera3D.new()
	_camera.name = "MenuCamera3D"
	_camera.fov = 44.0
	_camera.current = true
	add_child(_camera)
	_camera.global_position = _base_cam_pos
	_camera.look_at(_base_cam_target, Vector3.UP)

	var loaded_world := false
	if ResourceLoader.exists(LOBBY_GLB):
		var packed: Resource = load(LOBBY_GLB)
		if packed is PackedScene:
			var world_inst := (packed as PackedScene).instantiate() as Node3D
			if world_inst != null:
				world_inst.name = "BackdropSanctuary"
				add_child(world_inst)
				loaded_world = true
				var torches: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(world_inst, "Torch_")
				for i in range(torches.size()):
					_flickers.append(
						AtmosphereFX.spawn_torch_light(
							self, torches[i].global_position, Color("#ff983d"), 3.2, 13.0, i < 2, true
						)
					)
				var gate: Node3D = AtmosphereFX.find_node_ci(world_inst, "Gate_Dungeon_Anchor")
				if gate != null:
					# Let lobby_refugio.glb's own clean swirling teal vortex shine unobstructed!
					var sigil := AtmosphereFX.create_floor_sigil(2.2, Color("#4ad7c7"))
					sigil.position = gate.global_position + Vector3(0.0, 0.06, 0.9)
					add_child(sigil)
					_flickers.append(AtmosphereFX.spawn_crystal_light(self, gate.global_position + Vector3(0.0, 2.2, 0.9), Color("#46d6c3"), 3.6, 13.0))
					_base_cam_target = gate.global_position + Vector3(-1.2, 1.8, 0.6)
				else:
					_add_gate_glow(Vector3(0.0, 0.0, -7.2))
				var marek: Node3D = AtmosphereFX.find_node_ci(world_inst, "NPC_Marek_Anchor")
				if marek != null:
					_flickers.append(
						AtmosphereFX.spawn_torch_light(
							self, marek.global_position + Vector3(0.0, 1.6, 0.0), Color("#ff7c32"), 3.6, 12.0, false, false
						)
					)

	if not loaded_world:
		_build_fallback_arch_backdrop()

	AtmosphereFX.spawn_floating_embers(self, Vector3(0.0, 1.5, -2.5), Vector3(7.0, 2.2, 6.0), 58, Color("#ffae4a"), 0.7)
	AtmosphereFX.spawn_floating_embers(self, Vector3(0.0, 2.0, -6.5), Vector3(4.0, 2.5, 2.5), 32, Color("#6fe8d8"), 0.42)


func _build_fallback_arch_backdrop() -> void:
	var stone_mat := StandardMaterial3D.new()
	stone_mat.albedo_color = Color("#2b2833")
	stone_mat.roughness = 0.88

	var floor_mesh := BoxMesh.new()
	floor_mesh.size = Vector3(28.0, 0.4, 28.0)
	var floor_node := MeshInstance3D.new()
	floor_node.mesh = floor_mesh
	floor_node.material_override = stone_mat
	floor_node.position = Vector3(0.0, -0.2, -3.0)
	add_child(floor_node)

	for x_pos in [-2.6, 2.6]:
		var pillar_mesh := BoxMesh.new()
		pillar_mesh.size = Vector3(1.1, 5.4, 1.1)
		var pillar := MeshInstance3D.new()
		pillar.mesh = pillar_mesh
		pillar.material_override = stone_mat
		pillar.position = Vector3(x_pos, 2.7, -6.8)
		add_child(pillar)
		_flickers.append(AtmosphereFX.spawn_torch_light(self, Vector3(x_pos * 0.78, 2.7, -5.8), Color("#ff983c"), 3.6, 12.0, true, true))

	var lintel_mesh := BoxMesh.new()
	lintel_mesh.size = Vector3(6.8, 1.2, 1.3)
	var lintel := MeshInstance3D.new()
	lintel.mesh = lintel_mesh
	lintel.material_override = stone_mat
	lintel.position = Vector3(0.0, 5.6, -6.8)
	add_child(lintel)

	_add_gate_glow(Vector3(0.0, 0.0, -6.8))


func _add_gate_glow(pos: Vector3) -> void:
	var portal_plane := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(3.4, 4.4)
	portal_plane.mesh = quad
	portal_plane.material_override = AtmosphereFX.create_runic_seal_shader(Color("#4ad7c7"))
	portal_plane.position = pos + Vector3(0.0, 2.2, 0.0)
	add_child(portal_plane)

	var sigil := AtmosphereFX.create_floor_sigil(2.2, Color("#4ad7c7"))
	sigil.position = pos + Vector3(0.0, 0.06, 0.8)
	add_child(sigil)

	_flickers.append(AtmosphereFX.spawn_crystal_light(self, pos + Vector3(0.0, 2.2, 0.8), Color("#46d6c3"), 3.8, 13.0))


func _build_ui() -> void:
	var layer := CanvasLayer.new()
	layer.name = "MenuCanvas"
	add_child(layer)

	_ui_root = Control.new()
	_ui_root.name = "MenuRoot"
	_ui_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ui_root.theme = UiTheme.get_theme()
	_ui_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(_ui_root)

	# Atmospheric left-side gradient scrim for ultra-crisp title & buttons without hiding the 3D gate.
	var grad := Gradient.new()
	grad.colors = PackedColorArray([
		Color(0.06, 0.05, 0.08, 0.92),
		Color(0.07, 0.06, 0.10, 0.68),
		Color(0.07, 0.06, 0.10, 0.0),
	])
	grad.offsets = PackedFloat32Array([0.0, 0.44, 0.78])
	var gtex := GradientTexture2D.new()
	gtex.gradient = grad
	gtex.width = 256
	gtex.height = 4
	var scrim := TextureRect.new()
	scrim.texture = gtex
	scrim.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	scrim.stretch_mode = TextureRect.STRETCH_SCALE
	scrim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	scrim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui_root.add_child(scrim)

	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 68)
	margin.add_theme_constant_override("margin_top", 54)
	margin.add_theme_constant_override("margin_right", 68)
	margin.add_theme_constant_override("margin_bottom", 44)
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui_root.add_child(margin)

	var vbox := VBoxContainer.new()
	vbox.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	vbox.size_flags_vertical = Control.SIZE_EXPAND_FILL
	vbox.add_theme_constant_override("separation", 12)
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	margin.add_child(vbox)

	var top_spacer := Control.new()
	top_spacer.custom_minimum_size = Vector2(0, 26)
	top_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(top_spacer)

	var eyebrow := UiTheme.make_label("CRÓNICA SUBTERRÁNEA · CAPÍTULO I", 13, UiTheme.BRONZE_BRIGHT)
	eyebrow.add_theme_constant_override("shadow_offset_y", 1)
	vbox.add_child(eyebrow)

	_title_lbl = UiTheme.make_label("EL UMBRAL\nDEL VACÍO", 52, UiTheme.PARCHMENT)
	_title_lbl.add_theme_constant_override("line_spacing", -6)
	_title_lbl.add_theme_color_override("font_shadow_color", Color(0.04, 0.03, 0.06, 0.95))
	_title_lbl.add_theme_constant_override("shadow_offset_x", 2)
	_title_lbl.add_theme_constant_override("shadow_offset_y", 4)
	vbox.add_child(_title_lbl)

	var div := UiTheme.make_divider(UiTheme.BRONZE)
	div.custom_minimum_size = Vector2(280, 2)
	div.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	vbox.add_child(div)

	_subtitle_lbl = UiTheme.make_label("Desciende al Refugio. Escucha las piedras.\nEnfréntate al Hombre Vacío.", 16, UiTheme.PARCHMENT_DIM)
	_subtitle_lbl.add_theme_constant_override("line_spacing", 4)
	vbox.add_child(_subtitle_lbl)

	var mid_spacer := Control.new()
	mid_spacer.custom_minimum_size = Vector2(0, 24)
	mid_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(mid_spacer)

	var btn_box := VBoxContainer.new()
	btn_box.add_theme_constant_override("separation", 12)
	vbox.add_child(btn_box)

	_btn_start = UiTheme.make_button("Iniciar Aventura", Vector2(276, 48), 18)
	_btn_start.name = "StartButton"
	_btn_start.pressed.connect(_on_start_pressed)
	btn_box.add_child(_btn_start)

	_btn_continue = UiTheme.make_button("Continuar al Refugio", Vector2(276, 44), 16)
	_btn_continue.name = "ContinueButton"
	_btn_continue.pressed.connect(_on_continue_pressed)
	btn_box.add_child(_btn_continue)

	_btn_codex = UiTheme.make_button("Códice del Umbral", Vector2(276, 44), 16)
	_btn_codex.name = "CodexButton"
	_btn_codex.pressed.connect(_on_codex_pressed)
	btn_box.add_child(_btn_codex)

	_btn_quit = UiTheme.make_button("Salir", Vector2(276, 42), 16)
	_btn_quit.name = "QuitButton"
	_btn_quit.pressed.connect(_on_quit_pressed)
	btn_box.add_child(_btn_quit)

	# Wire explicit wrap focus neighbors for seamless keyboard/gamepad navigation.
	_btn_start.focus_neighbor_top = _btn_quit.get_path()
	_btn_start.focus_neighbor_bottom = _btn_continue.get_path()
	_btn_continue.focus_neighbor_top = _btn_start.get_path()
	_btn_continue.focus_neighbor_bottom = _btn_codex.get_path()
	_btn_codex.focus_neighbor_top = _btn_continue.get_path()
	_btn_codex.focus_neighbor_bottom = _btn_quit.get_path()
	_btn_quit.focus_neighbor_top = _btn_codex.get_path()
	_btn_quit.focus_neighbor_bottom = _btn_start.get_path()

	var bot_spacer := Control.new()
	bot_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	bot_spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(bot_spacer)

	var hint := UiTheme.make_label("WASD · Ratón / Mando  |  Espacio Saltar  |  Shift Esquivar  |  E / Click Der. Definitiva", 13, Color(UiTheme.PARCHMENT_DIM.r, UiTheme.PARCHMENT_DIM.g, UiTheme.PARCHMENT_DIM.b, 0.78))
	vbox.add_child(hint)


func set_menu_focus() -> void:
	if _btn_start != null and is_instance_valid(_btn_start):
		_btn_start.grab_focus()


func _process(dt: float) -> void:
	_elapsed += dt
	AtmosphereFX.update_torch_flickers(_flickers, _elapsed)
	if _camera != null:
		var sway_x: float = sin(_elapsed * 0.24) * 0.72
		var sway_y: float = cos(_elapsed * 0.18) * 0.22
		_camera.global_position = _base_cam_pos + Vector3(sway_x, sway_y, 0.0)
		_camera.look_at(_base_cam_target, Vector3.UP)


func _play_sfx(sfx_name: String) -> void:
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_sfx", sfx_name, -4.0)


func _on_start_pressed() -> void:
	_play_sfx("door_open")
	get_tree().change_scene_to_file(CODEX_SCENE)


func _on_continue_pressed() -> void:
	_play_sfx("upgrade")
	get_tree().change_scene_to_file(LOBBY_SCENE)


func _on_codex_pressed() -> void:
	_play_sfx("book_page")
	get_tree().change_scene_to_file(CODEX_SCENE)


func _on_quit_pressed() -> void:
	get_tree().quit()

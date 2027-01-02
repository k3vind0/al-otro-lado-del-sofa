class_name DungeonGate3D
extends Area3D
## Multi-mode 3D dungeon gate / combat room seal barrier / Chapter 2 portal.

enum GateMode { LOBBY_TO_DUNGEON, COMBAT_SEAL_DOOR, CHAPTER_2_PORTAL }

signal gate_activated(mode: int, gate: DungeonGate3D)

@export var gate_mode: GateMode = GateMode.LOBBY_TO_DUNGEON
@export var is_sealed: bool = false
@export var is_active: bool = true

var _blocker_body: StaticBody3D = null
var _barrier_visual: Node3D = null
var _portal_visual: Node3D = null
var _portal_light: OmniLight3D = null


func _ready() -> void:
	collision_layer = V2Constants.LAYER_INTERACT
	collision_mask = V2Constants.LAYER_PLAYER
	monitoring = true

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(3.8, 3.2, 1.8)
	col.shape = box
	col.position = Vector3(0.0, 1.5, 0.0)
	add_child(col)

	match gate_mode:
		GateMode.LOBBY_TO_DUNGEON, GateMode.CHAPTER_2_PORTAL:
			_setup_portal()
			set_portal_active(is_active)
		GateMode.COMBAT_SEAL_DOOR:
			_setup_seal_door()
			set_sealed(is_sealed, false)


func _setup_portal() -> void:
	var col_c: Color = V2Constants.COLOR_RUNE_TEAL if gate_mode == GateMode.LOBBY_TO_DUNGEON else V2Constants.COLOR_VOID_VIOLET
	_portal_visual = AssetManifest.load_glb_scene("res://assets/models/props/prop_portal.glb", "portal", col_c)
	add_child(_portal_visual)

	_portal_light = OmniLight3D.new()
	_portal_light.light_color = col_c
	_portal_light.light_energy = 3.2
	_portal_light.omni_range = 8.5
	_portal_light.position = Vector3(0.0, 1.8, 0.35)
	_portal_light.shadow_enabled = false
	add_child(_portal_light)


func _setup_seal_door() -> void:
	_blocker_body = StaticBody3D.new()
	_blocker_body.name = "SealBlocker"
	_blocker_body.collision_layer = V2Constants.LAYER_WORLD
	_blocker_body.collision_mask = 0
	var bcol := CollisionShape3D.new()
	var bbox := BoxShape3D.new()
	bbox.size = Vector3(4.6, 3.8, 0.55)
	bcol.shape = bbox
	bcol.position = Vector3(0.0, 1.9, 0.0)
	_blocker_body.add_child(bcol)
	add_child(_blocker_body)

	_barrier_visual = Node3D.new()
	_barrier_visual.name = "BarrierBars"
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.88, 0.36, 0.24, 0.9)
	mat.emission_enabled = true
	mat.emission = V2Constants.COLOR_EMBER_ORANGE
	mat.emission_energy_multiplier = 2.4

	for i: int in 5:
		var bar := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.07
		cyl.bottom_radius = 0.07
		cyl.height = 3.6
		bar.mesh = cyl
		bar.material_override = mat
		bar.position = Vector3(-1.8 + float(i) * 0.9, 1.8, 0.0)
		_barrier_visual.add_child(bar)
	add_child(_barrier_visual)


func set_portal_active(active: bool) -> void:
	is_active = active
	visible = active
	if active and gate_mode != GateMode.COMBAT_SEAL_DOOR:
		if not is_in_group(V2Constants.GROUP_INTERACTABLE):
			add_to_group(V2Constants.GROUP_INTERACTABLE)
	else:
		if is_in_group(V2Constants.GROUP_INTERACTABLE):
			remove_from_group(V2Constants.GROUP_INTERACTABLE)
	if _portal_light != null:
		_portal_light.visible = active


func set_sealed(sealed: bool, play_audio: bool = true) -> void:
	if gate_mode != GateMode.COMBAT_SEAL_DOOR:
		return
	var changed: bool = is_sealed != sealed
	is_sealed = sealed
	if _blocker_body != null:
		_blocker_body.set_deferred("collision_layer", V2Constants.LAYER_WORLD if sealed else 0)
	if _barrier_visual != null:
		_barrier_visual.visible = sealed
	if play_audio and changed:
		V2Constants.play_sfx(self, "sfx_door_seal" if sealed else "sfx_door_open")
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 3.2, V2Constants.COLOR_EMBER_ORANGE if sealed else V2Constants.COLOR_RUNE_TEAL, 0.36, 0.25)


func _process(_delta: float) -> void:
	if _portal_light != null and _portal_light.visible:
		_portal_light.light_energy = 3.0 + sin(Time.get_ticks_msec() * 0.004) * 0.45


func get_prompt_text() -> String:
	if not is_active:
		return ""
	match gate_mode:
		GateMode.LOBBY_TO_DUNGEON:
			return StringsEs.PROMPT_GATE_DUNGEON
		GateMode.CHAPTER_2_PORTAL:
			return StringsEs.PROMPT_GATE_CH2
		_:
			return ""


func interact(_player: Node) -> void:
	if not is_active or gate_mode == GateMode.COMBAT_SEAL_DOOR:
		return
	gate_activated.emit(int(gate_mode), self)

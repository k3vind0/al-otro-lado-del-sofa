class_name RoomInstance3D
extends Node3D
## Modular 3D dungeon room instance with:
## - Unused N/S/E/W doorways sealed solidly with stone plug walls + LAYER_WORLD colliders.
## - Connected doorways outfitted with physical sliding `prop_portcullis.glb` gates
##   whose StaticBody3D colliders SLAM SHUT across ALL doors (INCLUDING THE REAR DOOR!)
##   the instant the player steps 2.4m inside the inner trigger box.
## - Organic micro-detail scatter (rubble, glowing mushrooms, chains, urns) and
##   interactive hazards (explosive barrels, destructible crates, crystal resonators,
##   jumpable ruin platforms) + flickering torch lights and ambient particles.

signal room_entered(room: RoomInstance3D)
signal room_cleared(room: RoomInstance3D)

const DEFAULT_HALF_EXTENT: float = 12.0 # 24m x 24m standard modular room
const TRIGGER_INSET: float = 2.4        # Player steps 2.4m inside before rear gate slams shut
const DOOR_OPEN_Y: float = 3.55         # Raised cleanly above lintel when open
const DOOR_CLOSED_Y: float = 0.0        # Seated flush on floor when sealed
const DOOR_WIDTH: float = 4.8

const _FloorGen := preload("res://scripts/world/floor_generator.gd")
const PORTCULLIS_GLB: String = "res://assets/models/props/prop_portcullis.glb"
const DOOR_PLUG_GLB: String = "res://assets/models/worlds/mod_door_plug.glb"
const CORRIDOR_GLB: String = "res://assets/models/worlds/mod_room_corridor.glb"
const BARREL_GLB: String = "res://assets/models/props/prop_barril_brasa.glb"
const CRATE_GLB: String = "res://assets/models/props/prop_caja_madera.glb"
const RESONATOR_GLB: String = "res://assets/models/props/prop_resonador_cristal.glb"
const PLATFORM_GLB: String = "res://assets/models/props/prop_plataforma_ruina.glb"
const DETAILS_GLB: String = "res://assets/models/props/prop_detalles_suelo.glb"

const BARREL_SCRIPT: String = "res://scripts/props/explosive_barrel_3d.gd"
const CRATE_SCRIPT: String = "res://scripts/props/destructible_crate_3d.gd"
const RESONATOR_SCRIPT: String = "res://scripts/props/crystal_resonator_3d.gd"

const DIR_OUTWARD: Dictionary = {
	"N": Vector3(0.0, 0.0, -1.0),
	"S": Vector3(0.0, 0.0, 1.0),
	"E": Vector3(1.0, 0.0, 0.0),
	"W": Vector3(-1.0, 0.0, 0.0),
}

const DIR_YAW: Dictionary = {
	"N": 0.0,
	"S": PI,
	"E": -PI * 0.5,
	"W": PI * 0.5,
}

@export var auto_seal_on_entry: bool = true

var room_data: Dictionary = {}
var _room_id: String = ""
var _room_type: String = "COMBAT"
var _glb_kind: String = "combat_a"
var _open_dirs: Array[String] = []
var _half_extent: Vector2 = Vector2(DEFAULT_HALF_EXTENT, DEFAULT_HALF_EXTENT)
var _sealed: bool = false
var _visited: bool = false
var _cleared: bool = false
var _combat_triggered: bool = false
var _built: bool = false
var _elapsed: float = 0.0
var _in_physics_callback: bool = false
var _triggers_armed: bool = true
var _pending_entry_body: Node3D = null
var _entry_deferred_queued: bool = false

var _room_mesh_root: Node3D = null
var _room_center_offset_local: Vector3 = Vector3.ZERO
var _door_container: Node3D = null
var _plug_container: Node3D = null
var _props_container: Node3D = null
var _fx_container: Node3D = null
var _inner_trigger: Area3D = null
var _doors: Dictionary = {} # dir -> {pivot, body, shape, visual, tween}
var _plug_count: int = 0
var _flickers: Array[Dictionary] = []
var _interactive_props: Array[Node3D] = []
var _spawn_points_local: Array[Vector3] = []
var _prop_anchors_local: Array[Vector3] = []
var _special_anchor_local: Vector3 = Vector3.ZERO
var _boss_spawn_local: Vector3 = Vector3(0.0, 0.05, -4.0)
var _boss_drop_local: Vector3 = Vector3(0.0, 0.05, -2.5)
var _portal_anchor_local: Vector3 = Vector3(0.0, 0.05, -10.5)
var _rng := RandomNumberGenerator.new()


func setup(data: Dictionary) -> void:
	room_data = data.duplicate(true)
	_room_id = String(room_data.get("id", "R0"))
	_room_type = String(room_data.get("type", "COMBAT"))
	_glb_kind = String(room_data.get("glb_kind", "combat_a"))
	_visited = bool(room_data.get("visited", false))
	_cleared = bool(room_data.get("cleared", _room_type != "COMBAT" and _room_type != "BOSS"))
	_rng.seed = int(room_data.get("room_seed", _room_id.hash()))

	_open_dirs.clear()
	for d_var in (room_data.get("open_dirs", []) as Array):
		var d: String = String(d_var).to_upper()
		if d in ["N", "S", "E", "W"] and not _open_dirs.has(d):
			_open_dirs.append(d)

	name = "Room_%s_%s" % [_room_id, _room_type]
	var wpos: Vector3 = room_data.get("world_pos", Vector3.ZERO) as Vector3
	position = wpos

	if is_inside_tree():
		_build_once()


func _ready() -> void:
	if not _built and not room_data.is_empty():
		_build_once()


func _build_once() -> void:
	if _built:
		return
	_built = true

	_door_container = Node3D.new()
	_door_container.name = "Doors"
	add_child(_door_container)

	_plug_container = Node3D.new()
	_plug_container.name = "DoorPlugs"
	add_child(_plug_container)

	_props_container = Node3D.new()
	_props_container.name = "RoomProps"
	add_child(_props_container)

	_fx_container = Node3D.new()
	_fx_container.name = "RoomFX"
	add_child(_fx_container)

	_load_room_module()
	_detect_bounds_and_anchors()
	_build_doorways_and_plugs()
	_build_inner_trigger()
	_populate_lights_and_fx()
	_populate_details_and_hazards()


func _load_room_module() -> void:
	var glb_path: String = String(room_data.get("glb_path", _FloorGen.ROOM_MOD_PATHS.get(_glb_kind, "")))
	if not glb_path.is_empty() and ResourceLoader.exists(glb_path):
		var res: Resource = ResourceLoader.load(glb_path)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst is Node3D:
				_room_mesh_root = inst as Node3D
				_room_mesh_root.name = "ModuleGLB"
				add_child(_room_mesh_root)
				AtmosphereFX.configure_world_colliders(_room_mesh_root, V2Constants.LAYER_WORLD)
				return

	# Safe procedural fallback room shell (floor + 4 walls with 4.8m doorway openings + corner pillars).
	_room_mesh_root = _build_fallback_room_shell()
	add_child(_room_mesh_root)


func _build_fallback_room_shell() -> Node3D:
	var shell := Node3D.new()
	shell.name = "FallbackRoomShell"
	var half: float = 15.0 if _room_type == "BOSS" else DEFAULT_HALF_EXTENT
	var size: float = half * 2.0

	var floor_color: Color = Color("#24212d")
	match _glb_kind:
		"combat_b":
			floor_color = Color("#1e262e")
		"special":
			floor_color = Color("#2a2422")
		"boss":
			floor_color = Color("#1b1724")
		"start":
			floor_color = Color("#26242d")

	# Solid floor slab.
	_add_static_box(shell, "FloorSlab", Vector3(0.0, -0.35, 0.0), Vector3(size + 2.0, 0.7, size + 2.0), floor_color)

	# Perimeter walls with centered 4.8m doorway openings on N/S/E/W.
	var wall_color: Color = floor_color.lightened(0.08)
	var side_len: float = (size - DOOR_WIDTH) * 0.5
	var side_off: float = DOOR_WIDTH * 0.5 + side_len * 0.5
	var wall_h: float = 5.4
	var wall_t: float = 1.2

	# North & South walls
	for z_sign: float in [-1.0, 1.0]:
		var z_pos: float = z_sign * half
		_add_static_box(shell, "Wall_Z%s_L" % ("N" if z_sign < 0.0 else "S"), Vector3(-side_off, wall_h * 0.5, z_pos), Vector3(side_len, wall_h, wall_t), wall_color)
		_add_static_box(shell, "Wall_Z%s_R" % ("N" if z_sign < 0.0 else "S"), Vector3(side_off, wall_h * 0.5, z_pos), Vector3(side_len, wall_h, wall_t), wall_color)
		_add_static_box(shell, "Lintel_%s" % ("N" if z_sign < 0.0 else "S"), Vector3(0.0, 4.5, z_pos), Vector3(DOOR_WIDTH + 0.6, 1.8, wall_t + 0.2), wall_color.darkened(0.1))
	# East & West walls
	for x_sign: float in [-1.0, 1.0]:
		var x_pos: float = x_sign * half
		_add_static_box(shell, "Wall_X%s_L" % ("W" if x_sign < 0.0 else "E"), Vector3(x_pos, wall_h * 0.5, -side_off), Vector3(wall_t, wall_h, side_len), wall_color)
		_add_static_box(shell, "Wall_X%s_R" % ("W" if x_sign < 0.0 else "E"), Vector3(x_pos, wall_h * 0.5, side_off), Vector3(wall_t, wall_h, side_len), wall_color)
		_add_static_box(shell, "Lintel_%s" % ("W" if x_sign < 0.0 else "E"), Vector3(x_pos, 4.5, 0.0), Vector3(wall_t + 0.2, 1.8, DOOR_WIDTH + 0.6), wall_color.darkened(0.1))

	# Outer dark rim skirt so the world never exposes an edge under isometric camera.
	_add_visual_box(shell, "OuterSkirt", Vector3(0.0, -0.8, 0.0), Vector3(size + 24.0, 0.4, size + 24.0), Color("#13111a"))

	if _room_type == "BOSS":
		shell.position.z -= (half - DEFAULT_HALF_EXTENT)

	return shell


func _add_static_box(parent: Node3D, node_name: String, pos: Vector3, size: Vector3, color: Color) -> StaticBody3D:
	var sb := StaticBody3D.new()
	sb.name = node_name
	sb.collision_layer = V2Constants.LAYER_WORLD
	sb.collision_mask = 0
	sb.position = pos

	var col := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	col.shape = shape
	sb.add_child(col)

	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = 0.88
	mat.metallic = 0.06
	mi.material_override = mat
	sb.add_child(mi)

	parent.add_child(sb)
	return sb


func _add_visual_box(parent: Node3D, node_name: String, pos: Vector3, size: Vector3, color: Color) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.position = pos
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = 0.94
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _detect_bounds_and_anchors() -> void:
	_half_extent = Vector2(DEFAULT_HALF_EXTENT, DEFAULT_HALF_EXTENT)
	_room_center_offset_local = Vector3.ZERO
	if _room_type == "BOSS":
		var boss_door_s: Node3D = AtmosphereFX.find_node_ci(_room_mesh_root, "Door_S") if _room_mesh_root != null else null
		if boss_door_s != null:
			var ds_local: Vector3 = _to_room_local(boss_door_s)
			var detected_hz: float = maxf(DEFAULT_HALF_EXTENT, absf(ds_local.z))
			_half_extent = Vector2(detected_hz, detected_hz)
			# Auto-shift the room module if Door_S sits at +15m instead of +12m so it mates flush
			# with the corridor end at local z = +12.0m (leaving room_pos anchored on the 30m grid!).
			var excess: float = absf(ds_local.z) - DEFAULT_HALF_EXTENT
			if excess > 0.25 and _room_mesh_root != null:
				_room_mesh_root.position.z -= excess
				_room_center_offset_local = Vector3(0.0, 0.0, -excess)
		else:
			_half_extent = Vector2(15.0, 15.0)
			if _room_mesh_root != null and _room_mesh_root.name == "ModuleGLB":
				_room_mesh_root.position.z -= 3.0
				_room_center_offset_local = Vector3(0.0, 0.0, -3.0)
			elif _room_mesh_root != null:
				_room_center_offset_local = Vector3(0.0, 0.0, _room_mesh_root.position.z)

	_spawn_points_local.clear()
	_prop_anchors_local.clear()

	if _room_mesh_root != null:
		var spawns: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(_room_mesh_root, "Spawn_")
		for sp: Node3D in spawns:
			if sp.name.to_lower() == "spawn_center":
				continue
			_spawn_points_local.append(_to_room_local(sp))

		var b_adds: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(_room_mesh_root, "Boss_Add_")
		for ba: Node3D in b_adds:
			_spawn_points_local.append(_to_room_local(ba))

		var props: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(_room_mesh_root, "Prop_")
		for pr: Node3D in props:
			_prop_anchors_local.append(_to_room_local(pr))
		var side_props: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(_room_mesh_root, "Side_Prop_")
		for spr: Node3D in side_props:
			_prop_anchors_local.append(_to_room_local(spr))

		var special: Node3D = AtmosphereFX.find_node_ci(_room_mesh_root, "Special_Center")
		if special != null:
			_special_anchor_local = _to_room_local(special)

		var b_spawn: Node3D = AtmosphereFX.find_node_ci(_room_mesh_root, "Boss_Spawn")
		if b_spawn != null:
			_boss_spawn_local = _to_room_local(b_spawn)

		var b_drop: Node3D = AtmosphereFX.find_node_ci(_room_mesh_root, "Boss_Drop_Anchor")
		if b_drop != null:
			_boss_drop_local = _to_room_local(b_drop)

		var portal: Node3D = AtmosphereFX.find_node_ci(_room_mesh_root, "Portal_Cap2")
		if portal != null:
			_portal_anchor_local = _to_room_local(portal)

	if _spawn_points_local.is_empty():
		_spawn_points_local = [
			Vector3(-6.0, 0.05, -4.5),
			Vector3(6.0, 0.05, -4.5),
			Vector3(-6.5, 0.05, 4.0),
			Vector3(6.5, 0.05, 4.0),
			Vector3(0.0, 0.05, -6.5),
			Vector3(0.0, 0.05, 5.5),
		]

	if _prop_anchors_local.is_empty():
		_prop_anchors_local = [
			Vector3(-7.5, 0.0, -7.2),
			Vector3(7.5, 0.0, -7.2),
			Vector3(-8.0, 0.0, 6.2),
			Vector3(8.0, 0.0, 6.2),
			Vector3(-4.2, 0.0, -1.5),
			Vector3(4.2, 0.0, 1.5),
		]


func _to_room_local(node: Node3D) -> Vector3:
	if node == null:
		return Vector3.ZERO
	if is_inside_tree() and node.is_inside_tree():
		return to_local(node.global_position)
	# Manual fallback when queried before entering tree.
	var p: Vector3 = node.position
	var cur: Node = node.get_parent()
	while cur != null and cur != self:
		if cur is Node3D:
			p = (cur as Node3D).transform * p
		cur = cur.get_parent()
	return p


func _get_door_local_pos(dir: String) -> Vector3:
	if _room_mesh_root != null:
		var anchor: Node3D = AtmosphereFX.find_node_ci(_room_mesh_root, "Door_" + dir)
		if anchor != null:
			var local_p: Vector3 = _to_room_local(anchor)
			return Vector3(local_p.x, 0.0, local_p.z)
	var out: Vector3 = DIR_OUTWARD[dir] as Vector3
	if _room_type == "BOSS" and dir == "S":
		return Vector3(0.0, 0.0, DEFAULT_HALF_EXTENT)
	return Vector3(out.x * DEFAULT_HALF_EXTENT, 0.0, out.z * DEFAULT_HALF_EXTENT)


func _build_doorways_and_plugs() -> void:
	_doors.clear()
	_plug_count = 0
	var is_real_glb: bool = (_room_mesh_root != null and _room_mesh_root.name == "ModuleGLB")

	for dir: String in _FloorGen.DIR_ORDER:
		var has_anchor: bool = is_real_glb and (AtmosphereFX.find_node_ci(_room_mesh_root, "Door_" + dir) != null)
		var door_pos: Vector3 = _get_door_local_pos(dir)
		var yaw: float = float(DIR_YAW[dir])

		if _open_dirs.has(dir):
			_build_portcullis_door(dir, door_pos, yaw)
		elif (not is_real_glb) or has_anchor:
			# Only plug directions that actually have a doorway opening (avoids phantom plugs
			# inside mod_room_boss.glb, whose N/E/W cathedral walls are already solid with only Door_S).
			_build_door_plug(dir, door_pos, yaw)


func _build_portcullis_door(dir: String, local_pos: Vector3, yaw: float) -> void:
	var pivot := Node3D.new()
	pivot.name = "Portcullis_%s" % dir
	pivot.position = local_pos
	pivot.rotation.y = yaw
	_door_container.add_child(pivot)

	# Visual sliding gate (raised and hidden cleanly above arch lintel when open).
	var visual: Node3D = _load_portcullis_visual()
	visual.name = "GateVisual"
	visual.position = Vector3(0.0, DOOR_OPEN_Y, 0.0)
	visual.visible = false
	pivot.add_child(visual)

	# Thick colliding StaticBody3D (blocks player + enemy shots/movement when sealed).
	var body := StaticBody3D.new()
	body.name = "GateCollider_%s" % dir
	body.collision_layer = 0
	body.collision_mask = 0

	var shape_node := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(DOOR_WIDTH + 0.4, 4.2, 0.85)
	shape_node.shape = box
	shape_node.position = Vector3(0.0, 2.0, 0.0)
	shape_node.disabled = true
	body.add_child(shape_node)
	pivot.add_child(body)

	# Subtle crimson floor threshold sigil right under the gate frame.
	var threshold := MeshInstance3D.new()
	threshold.name = "GateGlow_%s" % dir
	var pm := PlaneMesh.new()
	pm.size = Vector2(DOOR_WIDTH - 0.3, 0.55)
	threshold.mesh = pm
	var tmat := StandardMaterial3D.new()
	tmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	tmat.albedo_color = Color("#e34b3c")
	tmat.emission_enabled = true
	tmat.emission = Color("#ff5b36")
	tmat.emission_energy_multiplier = 2.2
	tmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	threshold.material_override = tmat
	threshold.position = Vector3(0.0, 0.04, 0.0)
	threshold.visible = false
	pivot.add_child(threshold)

	_doors[dir] = {
		"pivot": pivot,
		"visual": visual,
		"body": body,
		"shape": shape_node,
		"glow": threshold,
		"tween": null,
	}


func _load_portcullis_visual() -> Node3D:
	if ResourceLoader.exists(PORTCULLIS_GLB):
		var res: Resource = ResourceLoader.load(PORTCULLIS_GLB)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst is Node3D:
				return inst as Node3D

	# Fallback detailed wrought-iron spiked portcullis with crimson rune lock medallion.
	var root := Node3D.new()
	root.name = "FallbackPortcullis"
	var iron_mat := StandardMaterial3D.new()
	iron_mat.albedo_color = Color("#242024")
	iron_mat.metallic = 0.85
	iron_mat.roughness = 0.38

	var rune_mat := StandardMaterial3D.new()
	rune_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rune_mat.albedo_color = Color("#ff5038")
	rune_mat.emission_enabled = true
	rune_mat.emission = Color("#ff4226")
	rune_mat.emission_energy_multiplier = 2.8

	for i in range(9):
		var x: float = -2.0 + float(i) * 0.5
		var bar := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.065
		cyl.bottom_radius = 0.075
		cyl.height = 3.7
		bar.mesh = cyl
		bar.material_override = iron_mat
		bar.position = Vector3(x, 1.95, 0.0)
		root.add_child(bar)

		var spike := MeshInstance3D.new()
		var cone := CylinderMesh.new()
		cone.top_radius = 0.075
		cone.bottom_radius = 0.005
		cone.height = 0.35
		spike.mesh = cone
		spike.material_override = iron_mat
		spike.position = Vector3(x, 0.14, 0.0)
		root.add_child(spike)

	for hy: float in [0.95, 2.05, 3.25]:
		var brace := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(4.65, 0.18, 0.22)
		brace.mesh = bm
		brace.material_override = iron_mat
		brace.position = Vector3(0.0, hy, 0.0)
		root.add_child(brace)

	var lock_med := MeshInstance3D.new()
	var lm := SphereMesh.new()
	lm.radius = 0.28
	lm.height = 0.56
	lm.radial_segments = 6
	lm.rings = 3
	lock_med.mesh = lm
	lock_med.material_override = rune_mat
	lock_med.position = Vector3(0.0, 2.05, 0.18)
	lock_med.scale = Vector3(1.0, 1.25, 0.45)
	root.add_child(lock_med)

	return root


func _build_door_plug(dir: String, local_pos: Vector3, yaw: float) -> void:
	var plug_root := Node3D.new()
	plug_root.name = "Plug_%s" % dir
	plug_root.position = local_pos
	plug_root.rotation.y = yaw
	_plug_container.add_child(plug_root)

	var loaded_mesh := false
	if ResourceLoader.exists(DOOR_PLUG_GLB):
		var res: Resource = ResourceLoader.load(DOOR_PLUG_GLB)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst is Node3D:
				plug_root.add_child(inst as Node3D)
				AtmosphereFX.configure_world_colliders(inst, V2Constants.LAYER_WORLD)
				loaded_mesh = true

	if not loaded_mesh:
		_add_static_box(plug_root, "PlugStone_%s" % dir, Vector3(0.0, 2.6, 0.0), Vector3(DOOR_WIDTH + 0.8, 5.2, 1.45), Color("#282430"))
		# Recessed stone arch ribs for visual richness.
		_add_visual_box(plug_root, "PlugTrim_%s" % dir, Vector3(0.0, 2.4, 0.72), Vector3(DOOR_WIDTH - 0.5, 4.0, 0.18), Color("#1e1b26"))
	else:
		# Always guarantee a watertight solid collider regardless of GLB naming.
		var sb := StaticBody3D.new()
		sb.name = "PlugSafetyCollider_%s" % dir
		sb.collision_layer = V2Constants.LAYER_WORLD
		sb.collision_mask = 0
		var col := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = Vector3(DOOR_WIDTH + 0.7, 5.2, 1.25)
		col.shape = box
		col.position = Vector3(0.0, 2.6, 0.0)
		sb.add_child(col)
		plug_root.add_child(sb)

	_plug_count += 1


func _build_inner_trigger() -> void:
	_inner_trigger = Area3D.new()
	_inner_trigger.name = "InnerTrigger"
	_inner_trigger.collision_layer = 0
	_inner_trigger.collision_mask = V2Constants.LAYER_PLAYER
	_inner_trigger.monitoring = _triggers_armed
	_inner_trigger.monitorable = false

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	var inner_w: float = maxf(6.0, (_half_extent.x - TRIGGER_INSET) * 2.0)
	var inner_d: float = maxf(6.0, (_half_extent.y - TRIGGER_INSET) * 2.0)
	box.size = Vector3(inner_w, 4.5, inner_d)
	col.shape = box
	col.position = _room_center_offset_local + Vector3(0.0, 2.0, 0.0)
	_inner_trigger.add_child(col)

	_inner_trigger.body_entered.connect(_on_inner_trigger_body_entered)
	add_child(_inner_trigger)


func set_triggers_armed(armed: bool) -> void:
	_triggers_armed = armed
	if not armed:
		_pending_entry_body = null
		_in_physics_callback = false
		_entry_deferred_queued = false
	if _inner_trigger != null:
		_inner_trigger.set_deferred("monitoring", armed)


func _on_inner_trigger_body_entered(body: Node3D) -> void:
	if not _triggers_armed or body == null:
		return
	var is_player: bool = body.is_in_group(V2Constants.GROUP_PLAYER) or (body.collision_layer & V2Constants.LAYER_PLAYER) != 0
	if not is_player:
		return
	_pending_entry_body = body
	_in_physics_callback = true
	if not _entry_deferred_queued:
		_entry_deferred_queued = true
		call_deferred("_deferred_handle_player_entry", body)


func _deferred_handle_player_entry(arg_body: Node3D = null) -> void:
	var from_signal: bool = _in_physics_callback or (arg_body != null)
	var body: Node3D = arg_body if arg_body != null else _pending_entry_body
	_entry_deferred_queued = false
	_in_physics_callback = false
	_pending_entry_body = null
	if not _triggers_armed:
		return
	if from_signal and (body == null or not is_instance_valid(body)):
		return
	if body != null and is_instance_valid(body) and body.is_inside_tree():
		var local_p: Vector3 = to_local(body.global_position) - _room_center_offset_local
		var half_w: float = maxf(3.0, _half_extent.x - TRIGGER_INSET)
		var half_d: float = maxf(3.0, _half_extent.y - TRIGGER_INSET)
		if absf(local_p.x) > half_w + 0.5 or absf(local_p.z) > half_d + 0.5:
			return
	set_visited(true)
	if auto_seal_on_entry and (_room_type == "COMBAT" or _room_type == "BOSS") and not _cleared and not _combat_triggered:
		_combat_triggered = true
		seal_all_doors(true)
	room_entered.emit(self)


func _populate_lights_and_fx() -> void:
	_flickers.clear()
	var anchors: Array[Node3D] = []
	if _room_mesh_root != null:
		anchors = AtmosphereFX.find_anchors_by_prefix(_room_mesh_root, "Torch_")

	if anchors.is_empty():
		var h: float = minf(_half_extent.x, _half_extent.y) - 1.8
		var fallback_coords: Array[Vector3] = [
			Vector3(-h * 0.65, 2.6, -h),
			Vector3(h * 0.65, 2.6, -h),
			Vector3(-h * 0.65, 2.6, h),
			Vector3(h * 0.65, 2.6, h),
		]
		for i in range(fallback_coords.size()):
			var col: Color = _torch_color_for_room()
			_flickers.append(
				AtmosphereFX.spawn_torch_light(_fx_container, to_global(fallback_coords[i]), col, 2.9, 13.5, i == 0 and _room_type == "BOSS", true)
			)
	else:
		for i in range(anchors.size()):
			var col: Color = _torch_color_for_room()
			var cast_shadow: bool = (i == 0 and (_room_type == "BOSS" or _room_type == "START"))
			_flickers.append(
				AtmosphereFX.spawn_torch_light(_fx_container, anchors[i].global_position, col, 3.0 if _room_type != "BOSS" else 2.6, 13.5, cast_shadow, true)
			)

	# Biome-matched accent light & ambient floating particles.
	var p_col: Color = Color("#ffaa55")
	if _glb_kind == "combat_b":
		p_col = Color("#57e0cf")
		_flickers.append(AtmosphereFX.spawn_crystal_light(_fx_container, global_position + Vector3(-5.0, 2.1, -4.0), Color("#3fd8c8"), 3.2, 14.5))
		_flickers.append(AtmosphereFX.spawn_crystal_light(_fx_container, global_position + Vector3(5.5, 2.0, 3.5), Color("#f0a642"), 2.6, 13.0))
	elif _room_type == "BOSS":
		p_col = Color("#b89aff")
		_flickers.append(AtmosphereFX.spawn_crystal_light(_fx_container, global_position + _room_center_offset_local + Vector3(0.0, 7.2, -2.0), Color("#a89cff"), 4.6, 30.0))
	elif _room_type == "TREASURE":
		p_col = Color("#f4c44e")
		_flickers.append(AtmosphereFX.spawn_crystal_light(_fx_container, global_position + Vector3(0.0, 2.8, 0.0), Color("#f4c44e"), 2.8, 12.0))
	elif _room_type == "NPC":
		p_col = Color("#5ce1d1")
		_flickers.append(AtmosphereFX.spawn_crystal_light(_fx_container, global_position + Vector3(0.0, 2.6, 0.0), Color("#ff9848"), 2.8, 13.0))

	if DisplayServer.get_name() != "headless":
		AtmosphereFX.spawn_floating_embers(
			_fx_container,
			global_position + _room_center_offset_local + Vector3(0.0, 2.4, 0.0),
			Vector3(_half_extent.x * 0.72, 2.4, _half_extent.y * 0.72),
			24 if _room_type != "BOSS" else 42,
			p_col,
			0.32
		)


func _torch_color_for_room() -> Color:
	if _room_type == "BOSS":
		return Color("#9d8dff")
	if _glb_kind == "combat_b":
		return Color("#ffab62")
	return Color("#ff9c42")


func _populate_details_and_hazards() -> void:
	_interactive_props.clear()

	# 1. Interactive gameplay props in COMBAT rooms (kept clear of doorways and spawn centers).
	if _room_type == "COMBAT":
		var used_spots: Array[Vector3] = []
		var candidates: Array[Vector3] = _prop_anchors_local.duplicate()
		_shuffle_vec_array(candidates)

		# 2-3 Explosive Ember Barrels
		var barrel_count: int = _rng.randi_range(2, 3)
		for i in range(barrel_count):
			var pos: Vector3 = _pick_safe_prop_pos(candidates, used_spots, 2.8)
			if pos == Vector3.INF:
				break
			used_spots.append(pos)
			var barrel: Node3D = _spawn_interactive_prop("barrel", pos)
			if barrel != null:
				_interactive_props.append(barrel)

		# 2-3 Destructible Wooden Crates
		var crate_count: int = _rng.randi_range(2, 3)
		for i in range(crate_count):
			var pos: Vector3 = _pick_safe_prop_pos(candidates, used_spots, 2.4)
			if pos == Vector3.INF:
				break
			used_spots.append(pos)
			var crate: Node3D = _spawn_interactive_prop("crate", pos)
			if crate != null:
				_interactive_props.append(crate)

		# 1-2 Crystal Resonators (more prominent in combat_b crystal grottos!)
		var res_count: int = 2 if _glb_kind == "combat_b" else 1
		for i in range(res_count):
			var pos: Vector3 = _pick_safe_prop_pos(candidates, used_spots, 3.0)
			if pos == Vector3.INF:
				break
			used_spots.append(pos)
			var resonator: Node3D = _spawn_interactive_prop("resonator", pos)
			if resonator != null:
				_interactive_props.append(resonator)

		# 1-2 Jumpable carved ruin platforms (0.55m tall with walkable LAYER_WORLD collider!)
		var plat_count: int = 2 if _rng.randf() < 0.55 else 1
		var plat_spots: Array[Vector3] = [
			Vector3(-5.8, 0.0, 5.0),
			Vector3(5.8, 0.0, -5.0),
			Vector3(6.2, 0.0, 4.6),
			Vector3(-6.2, 0.0, -4.6),
		]
		_shuffle_vec_array(plat_spots)
		for i in range(plat_count):
			var p_pos: Vector3 = plat_spots[i]
			var clear_of_props := true
			for u: Vector3 in used_spots:
				if Vector2(u.x - p_pos.x, u.z - p_pos.z).length() < 2.6:
					clear_of_props = false
					break
			if clear_of_props:
				used_spots.append(p_pos)
				_spawn_jump_platform(p_pos)

	elif _room_type == "BOSS":
		# Dramatic corner barrels & crystal resonators to enrich Boss Sanctum combat!
		var b_spots: Array[Vector3] = [
			_room_center_offset_local + Vector3(-8.5, 0.0, -5.5),
			_room_center_offset_local + Vector3(8.5, 0.0, -5.5),
		]
		for bp: Vector3 in b_spots:
			var barrel: Node3D = _spawn_interactive_prop("barrel", bp)
			if barrel != null:
				_interactive_props.append(barrel)
		var r_spots: Array[Vector3] = [
			_room_center_offset_local + Vector3(-9.0, 0.0, 4.0),
			_room_center_offset_local + Vector3(9.0, 0.0, 4.0),
		]
		for rp: Vector3 in r_spots:
			var res_node: Node3D = _spawn_interactive_prop("resonator", rp)
			if res_node != null:
				_interactive_props.append(res_node)

	# 2. Non-blocking organic micro-details extracted from prop_detalles_suelo.glb
	_scatter_floor_micro_details()


func _spawn_interactive_prop(kind: String, local_pos: Vector3) -> Node3D:
	var script_path: String = ""
	var glb_path: String = ""
	var fallback_color: Color = Color("#c85a32")
	match kind:
		"barrel":
			script_path = BARREL_SCRIPT
			glb_path = BARREL_GLB
			fallback_color = Color("#d95324")
		"crate":
			script_path = CRATE_SCRIPT
			glb_path = CRATE_GLB
			fallback_color = Color("#8f6239")
		"resonator":
			script_path = RESONATOR_SCRIPT
			glb_path = RESONATOR_GLB
			fallback_color = Color("#3ad6c8")

	var node: Node3D = null
	if not script_path.is_empty() and ResourceLoader.exists(script_path):
		var script_res: Resource = ResourceLoader.load(script_path)
		if script_res is GDScript:
			var inst: Variant = (script_res as GDScript).new()
			if inst is Node3D:
				node = inst as Node3D

	if node == null:
		node = Node3D.new()
		node.name = "Prop_%s" % kind.capitalize()
		var visual: Node3D = AssetManifest.load_glb_scene(glb_path, "box", fallback_color)
		node.add_child(visual)
		node.set_meta("hazard_kind", kind)
		# Add light static collider so fallback props occupy real physical space.
		var sb := StaticBody3D.new()
		sb.collision_layer = V2Constants.LAYER_WORLD
		sb.collision_mask = 0
		var col := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = Vector3(0.9, 1.1 if kind != "resonator" else 1.8, 0.9)
		col.shape = box
		col.position = Vector3(0.0, box.size.y * 0.5, 0.0)
		sb.add_child(col)
		node.add_child(sb)

	_props_container.add_child(node)
	node.position = Vector3(local_pos.x, 0.0, local_pos.z)
	node.rotation.y = _rng.randf_range(0.0, TAU)
	return node


func _spawn_jump_platform(local_pos: Vector3) -> Node3D:
	var plat := Node3D.new()
	plat.name = "RuinPlatform"
	plat.position = Vector3(local_pos.x, 0.0, local_pos.z)

	var loaded := false
	if ResourceLoader.exists(PLATFORM_GLB):
		var res: Resource = ResourceLoader.load(PLATFORM_GLB)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst is Node3D:
				plat.add_child(inst as Node3D)
				AtmosphereFX.configure_world_colliders(inst, V2Constants.LAYER_WORLD)
				loaded = true

	if not loaded:
		_add_static_box(plat, "PlatformStep", Vector3(0.0, 0.275, 0.0), Vector3(3.2, 0.55, 3.2), Color("#3c3944"))
		_add_visual_box(plat, "PlatformMossTrim", Vector3(0.0, 0.54, 0.0), Vector3(2.85, 0.05, 2.85), Color("#3d4d42"))
	else:
		# Ensure walkable collision slab exists even if GLB omits collider suffix.
		var has_body := false
		for child in plat.find_children("*", "StaticBody3D", true, false):
			has_body = true
			break
		if not has_body:
			var sb := StaticBody3D.new()
			sb.collision_layer = V2Constants.LAYER_WORLD
			sb.collision_mask = 0
			var col := CollisionShape3D.new()
			var bm := BoxShape3D.new()
			bm.size = Vector3(3.2, 0.55, 3.2)
			col.shape = bm
			col.position = Vector3(0.0, 0.275, 0.0)
			sb.add_child(col)
			plat.add_child(sb)

	_props_container.add_child(plat)
	return plat


func _scatter_floor_micro_details() -> void:
	var corner_spots: Array[Vector3] = [
		Vector3(-9.4, 0.0, -9.2),
		Vector3(9.4, 0.0, -9.2),
		Vector3(-9.4, 0.0, 9.2),
		Vector3(9.4, 0.0, 9.2),
		Vector3(-7.6, 0.0, -9.8),
		Vector3(7.6, 0.0, 9.8),
		Vector3(-9.8, 0.0, 3.6),
		Vector3(9.8, 0.0, -3.6),
	]
	if _room_type == "BOSS":
		corner_spots = [
			_room_center_offset_local + Vector3(-10.8, 0.0, -10.0),
			_room_center_offset_local + Vector3(10.8, 0.0, -10.0),
			_room_center_offset_local + Vector3(-10.8, 0.0, 9.8),
			_room_center_offset_local + Vector3(10.8, 0.0, 9.8),
			_room_center_offset_local + Vector3(-8.5, 0.0, -10.4),
			_room_center_offset_local + Vector3(8.5, 0.0, -10.4),
		]

	if not ResourceLoader.exists(DETAILS_GLB):
		# Subtle non-colliding stone rubble scatter fallback.
		var rub_mat := StandardMaterial3D.new()
		rub_mat.albedo_color = Color("#34303b")
		rub_mat.roughness = 0.92
		for i in range(4):
			var p: Vector3 = corner_spots[i]
			var rock := MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = _rng.randf_range(0.24, 0.42)
			sm.height = sm.radius * 1.15
			rock.mesh = sm
			rock.material_override = rub_mat
			rock.position = p + Vector3(_rng.randf_range(-0.6, 0.6), sm.radius * 0.25, _rng.randf_range(-0.6, 0.6))
			rock.scale = Vector3(1.25, 0.65, 1.0)
			_props_container.add_child(rock)
		return

	var res: Resource = ResourceLoader.load(DETAILS_GLB)
	if not (res is PackedScene):
		return
	var template: Node = (res as PackedScene).instantiate()
	var pieces: Dictionary = {}
	for piece_name: String in ["Rubble", "Mushrooms", "Chain", "Urns"]:
		var n: Node3D = AtmosphereFX.find_node_ci(template, piece_name)
		if n != null:
			pieces[piece_name] = n

	if pieces.is_empty():
		template.queue_free()
		return

	# Scatter rubble & urns along outer perimeter corners.
	for i in range(mini(corner_spots.size(), 6)):
		var spot: Vector3 = corner_spots[i]
		var pick: String = "Rubble"
		if i % 3 == 1 and pieces.has("Urns"):
			pick = "Urns"
		elif i % 3 == 2 and pieces.has("Mushrooms"):
			pick = "Mushrooms"
		if pieces.has(pick):
			var dup: Node3D = (pieces[pick] as Node3D).duplicate() as Node3D
			dup.position = spot + Vector3(_rng.randf_range(-0.45, 0.45), 0.0, _rng.randf_range(-0.45, 0.45))
			dup.rotation.y = _rng.randf_range(0.0, TAU)
			var sc: float = _rng.randf_range(0.85, 1.18)
			dup.scale = Vector3.ONE * sc
			_props_container.add_child(dup)

	# Hang iron chains near perimeter ceiling in combat & boss rooms.
	if pieces.has("Chain") and (_room_type == "COMBAT" or _room_type == "BOSS"):
		for c_idx in range(2):
			var c_spot: Vector3 = corner_spots[c_idx * 2]
			var chain: Node3D = (pieces["Chain"] as Node3D).duplicate() as Node3D
			chain.position = Vector3(c_spot.x * 0.88, 3.1, c_spot.z * 0.88)
			chain.rotation.y = _rng.randf_range(0.0, TAU)
			_props_container.add_child(chain)

	template.queue_free()


func _pick_safe_prop_pos(candidates: Array[Vector3], used: Array[Vector3], min_sep: float) -> Vector3:
	for p: Vector3 in candidates:
		# Keep clear of all doorway lanes.
		if absf(p.x) < 3.4 or absf(p.z) < 3.4:
			if p.length() > 6.5:
				continue
		if p.length() < 2.2:
			continue
		var ok := true
		for u: Vector3 in used:
			if Vector2(u.x - p.x, u.z - p.z).length() < min_sep:
				ok = false
				break
		if ok:
			return p
	return Vector3.INF


func _shuffle_vec_array(arr: Array[Vector3]) -> void:
	for i in range(arr.size() - 1, 0, -1):
		var j: int = _rng.randi_range(0, i)
		var tmp: Vector3 = arr[i]
		arr[i] = arr[j]
		arr[j] = tmp


func _process(dt: float) -> void:
	_elapsed += dt
	if not _flickers.is_empty():
		AtmosphereFX.update_torch_flickers(_flickers, _elapsed)


func seal_all_doors(play_audio: bool = true) -> void:
	if _room_type == "START":
		return
	var changed: bool = not _sealed
	_sealed = true

	for d_key in _doors.keys():
		var entry: Dictionary = _doors[d_key] as Dictionary
		var body: StaticBody3D = entry["body"] as StaticBody3D
		var shape: CollisionShape3D = entry["shape"] as CollisionShape3D
		var visual: Node3D = entry["visual"] as Node3D
		var glow: MeshInstance3D = entry["glow"] as MeshInstance3D

		if _in_physics_callback:
			body.set_deferred("collision_layer", V2Constants.LAYER_WORLD)
			shape.set_deferred("disabled", false)
		else:
			body.collision_layer = V2Constants.LAYER_WORLD
			shape.disabled = false

		if glow != null:
			glow.visible = true

		var old_tw: Tween = entry.get("tween") as Tween
		if old_tw != null and old_tw.is_valid():
			old_tw.kill()

		if is_inside_tree() and DisplayServer.get_name() != "headless":
			visual.visible = true
			var tw: Tween = create_tween()
			tw.tween_property(visual, "position:y", DOOR_CLOSED_Y, 0.18).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
			entry["tween"] = tw
		else:
			visual.visible = true
			visual.position.y = DOOR_CLOSED_Y

	if changed and play_audio and is_inside_tree():
		V2Constants.play_sfx(self, "sfx_door_seal")
		V2Constants.add_camera_trauma(self, 0.22)


func open_all_doors(play_audio: bool = true) -> void:
	var changed: bool = _sealed
	_sealed = false

	for d_key in _doors.keys():
		var entry: Dictionary = _doors[d_key] as Dictionary
		var body: StaticBody3D = entry["body"] as StaticBody3D
		var shape: CollisionShape3D = entry["shape"] as CollisionShape3D
		var visual: Node3D = entry["visual"] as Node3D
		var glow: MeshInstance3D = entry["glow"] as MeshInstance3D

		if _in_physics_callback:
			body.set_deferred("collision_layer", 0)
			shape.set_deferred("disabled", true)
		else:
			body.collision_layer = 0
			shape.disabled = true

		if glow != null:
			glow.visible = false

		var old_tw: Tween = entry.get("tween") as Tween
		if old_tw != null and old_tw.is_valid():
			old_tw.kill()

		if is_inside_tree() and DisplayServer.get_name() != "headless":
			var tw: Tween = create_tween()
			tw.tween_property(visual, "position:y", DOOR_OPEN_Y, 0.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT)
			tw.tween_callback(func() -> void:
				if not _sealed and is_instance_valid(visual):
					visual.visible = false
			)
			entry["tween"] = tw
		else:
			visual.position.y = DOOR_OPEN_Y
			visual.visible = false

	if changed and play_audio and is_inside_tree():
		V2Constants.play_sfx(self, "sfx_door_open")


func mark_cleared() -> void:
	if _cleared:
		return
	_cleared = true
	room_data["cleared"] = true
	open_all_doors(true)
	room_cleared.emit(self)


func is_sealed() -> bool:
	return _sealed


func is_cleared() -> bool:
	return _cleared


func is_visited() -> bool:
	return _visited


func set_visited(v: bool) -> void:
	_visited = v
	room_data["visited"] = v


func get_door_count() -> int:
	return _doors.size()


func get_door_nodes() -> Dictionary:
	return _doors


func get_plug_count() -> int:
	return _plug_count


func get_spawn_points() -> Array[Vector3]:
	var out: Array[Vector3] = []
	for p: Vector3 in _spawn_points_local:
		out.append(global_position + p if is_inside_tree() else position + p)
	return out


func get_special_anchor() -> Vector3:
	return (global_position if is_inside_tree() else position) + _special_anchor_local


func get_boss_spawn_point() -> Vector3:
	return (global_position if is_inside_tree() else position) + _boss_spawn_local


func get_boss_drop_point() -> Vector3:
	return (global_position if is_inside_tree() else position) + _boss_drop_local


func get_portal_anchor() -> Vector3:
	return (global_position if is_inside_tree() else position) + _portal_anchor_local


func get_interactive_props() -> Array[Node3D]:
	return _interactive_props


func get_world_center() -> Vector3:
	return (global_position if is_inside_tree() else position) + _room_center_offset_local


func get_room_id() -> String:
	return _room_id


func get_room_type() -> String:
	return _room_type


func get_room_data() -> Dictionary:
	return room_data


func get_inner_trigger() -> Area3D:
	return _inner_trigger


func get_half_extent() -> Vector2:
	return _half_extent


func update_fx(elapsed: float) -> void:
	if not _flickers.is_empty():
		AtmosphereFX.update_torch_flickers(_flickers, elapsed)


## Builds a seamless 6.0m arched stone corridor connecting two adjacent grid rooms.
static func build_corridor(corridor_data: Dictionary) -> Node3D:
	var root := Node3D.new()
	var id_a: String = String(corridor_data.get("from", "A"))
	var id_b: String = String(corridor_data.get("to", "B"))
	root.name = "Corridor_%s_%s" % [id_a, id_b]
	root.position = corridor_data.get("world_pos", Vector3.ZERO) as Vector3
	root.rotation.y = float(corridor_data.get("rot_y", 0.0))

	var loaded := false
	if ResourceLoader.exists(CORRIDOR_GLB):
		var res: Resource = ResourceLoader.load(CORRIDOR_GLB)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst is Node3D:
				root.add_child(inst as Node3D)
				AtmosphereFX.configure_world_colliders(inst, V2Constants.LAYER_WORLD)
				# Spawn animated warm corridor torchlight once corridor enters the SceneTree.
				var inst_ref: Node3D = inst as Node3D
				root.ready.connect(func() -> void:
					if not is_instance_valid(root) or not is_instance_valid(inst_ref):
						return
					var torches: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(inst_ref, "Torch_")
					for t: Node3D in torches:
						AtmosphereFX.spawn_torch_light(root, t.global_position, Color("#ff9c42"), 2.4, 10.5, false, true)
				, CONNECT_ONE_SHOT)
				loaded = true

	if not loaded:
		# Watertight 6.0m x 4.8m corridor shell with stone floor, side walls, and outer dark trim.
		var floor_sb := StaticBody3D.new()
		floor_sb.collision_layer = V2Constants.LAYER_WORLD
		floor_sb.collision_mask = 0
		var fc := CollisionShape3D.new()
		var fb := BoxShape3D.new()
		fb.size = Vector3(5.6, 0.7, 6.4)
		fc.shape = fb
		fc.position = Vector3(0.0, -0.35, 0.0)
		floor_sb.add_child(fc)
		var fm := MeshInstance3D.new()
		var fmesh := BoxMesh.new()
		fmesh.size = Vector3(5.6, 0.7, 6.4)
		fm.mesh = fmesh
		var fmat := StandardMaterial3D.new()
		fmat.albedo_color = Color("#211e29")
		fmat.roughness = 0.90
		fm.material_override = fmat
		fm.position = Vector3(0.0, -0.35, 0.0)
		floor_sb.add_child(fm)
		root.add_child(floor_sb)

		for side: float in [-1.0, 1.0]:
			var wsb := StaticBody3D.new()
			wsb.collision_layer = V2Constants.LAYER_WORLD
			wsb.collision_mask = 0
			var wc := CollisionShape3D.new()
			var wb := BoxShape3D.new()
			wb.size = Vector3(1.1, 4.6, 6.4)
			wc.shape = wb
			wc.position = Vector3(side * 2.95, 2.3, 0.0)
			wsb.add_child(wc)
			var wm := MeshInstance3D.new()
			var wmesh := BoxMesh.new()
			wmesh.size = Vector3(1.1, 4.6, 6.4)
			wm.mesh = wmesh
			var wmat := StandardMaterial3D.new()
			wmat.albedo_color = Color("#2c2836")
			wmat.roughness = 0.88
			wm.material_override = wmat
			wm.position = Vector3(side * 2.95, 2.3, 0.0)
			wsb.add_child(wm)
			root.add_child(wsb)

	return root

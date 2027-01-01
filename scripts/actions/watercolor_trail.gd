class_name WatercolorTrail
extends Area3D

var owner_slot: int = 0

var _origin: Vector3 = Vector3.ZERO
var _dir: Vector3 = Vector3.RIGHT
var _elapsed: float = 0.0
var _expired: bool = false
var _affected_players: Array[PlayerController] = []
var _affected_enemies: Array[Node3D] = []
var _mesh: MeshInstance3D = null
var _mat: StandardMaterial3D = null


func _init() -> void:
	collision_layer = GameConstants.LAYER_EFFECTS
	collision_mask = 0
	monitoring = false
	monitorable = false

	_mesh = MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(GameConstants.TRAIL_LENGTH, 0.03, GameConstants.TRAIL_WIDTH)
	_mesh.mesh = box
	_mat = StandardMaterial3D.new()
	_mat.albedo_color = Color(Palette.WATERCOLOR_TRAIL.r, Palette.WATERCOLOR_TRAIL.g, Palette.WATERCOLOR_TRAIL.b, 0.48)
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mesh.material_override = _mat
	_mesh.position = Vector3(GameConstants.TRAIL_LENGTH * 0.5, 0.025, 0.0)
	add_child(_mesh)


func setup(origin: Vector3, facing: Vector3, slot: int) -> void:
	owner_slot = slot
	_origin = origin
	_elapsed = 0.0
	_expired = false
	var flat := Vector3(facing.x, 0.0, facing.z)
	_dir = flat.normalized() if flat.length_squared() > 0.001 else Vector3.RIGHT
	if is_inside_tree():
		global_position = origin
	else:
		position = origin
	rotation.y = atan2(-_dir.z, _dir.x)


func tick(delta: float, players: Array[PlayerController], enemies: Array[Node3D]) -> void:
	if _expired:
		return
	_elapsed += delta
	if _elapsed >= GameConstants.TRAIL_DURATION:
		_expired = true
		clear_effects()
		return

	if _mat != null:
		var remain_ratio := clampf(1.0 - (_elapsed / GameConstants.TRAIL_DURATION), 0.15, 1.0)
		_mat.albedo_color.a = 0.48 * remain_ratio

	var current_players: Array[PlayerController] = []
	for p: PlayerController in players:
		if p == null or not is_instance_valid(p):
			continue
		var pos := p.global_position if p.is_inside_tree() else p.position
		if _contains_point(pos):
			p.set_speed_multiplier(GameConstants.TRAIL_ALLY_BOOST)
			current_players.append(p)
	for prev: PlayerController in _affected_players:
		if is_instance_valid(prev) and not current_players.has(prev):
			prev.set_speed_multiplier(1.0)
	_affected_players = current_players

	var current_enemies: Array[Node3D] = []
	for e: Node3D in enemies:
		if e == null or not is_instance_valid(e):
			continue
		var pos := e.global_position if e.is_inside_tree() else e.position
		if _contains_point(pos) and e.has_method("set_speed_multiplier"):
			e.call("set_speed_multiplier", GameConstants.TRAIL_ENEMY_SLOW)
			current_enemies.append(e)
	for prev_e: Node3D in _affected_enemies:
		if is_instance_valid(prev_e) and not current_enemies.has(prev_e) and prev_e.has_method("set_speed_multiplier"):
			prev_e.call("set_speed_multiplier", 1.0)
	_affected_enemies = current_enemies


func is_expired() -> bool:
	return _expired


func clear_effects() -> void:
	for p: PlayerController in _affected_players:
		if is_instance_valid(p):
			p.set_speed_multiplier(1.0)
	_affected_players.clear()
	for e: Node3D in _affected_enemies:
		if is_instance_valid(e) and e.has_method("set_speed_multiplier"):
			e.call("set_speed_multiplier", 1.0)
	_affected_enemies.clear()


func _contains_point(world_pos: Vector3) -> bool:
	if absf(world_pos.y - _origin.y) > 1.2:
		return false
	var rel := Vector3(world_pos.x - _origin.x, 0.0, world_pos.z - _origin.z)
	var along := rel.dot(_dir)
	var perp_vec := rel - _dir * along
	return along >= -0.25 and along <= GameConstants.TRAIL_LENGTH + 0.25 and perp_vec.length() <= GameConstants.TRAIL_WIDTH * 0.65

class_name StickyPuddle
extends Node3D

var _elapsed: float = 0.0
var _active: bool = false
var _slowed: Array[PlayerController] = []


func _init() -> void:
	var mesh_inst := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = GameConstants.PUDDLE_RADIUS
	cyl.bottom_radius = GameConstants.PUDDLE_RADIUS
	cyl.height = 0.03
	cyl.radial_segments = 18
	mesh_inst.mesh = cyl
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.72)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mesh_inst.material_override = mat
	mesh_inst.position = Vector3(0.0, 0.025, 0.0)
	add_child(mesh_inst)


func setup(world_pos: Vector3) -> void:
	_elapsed = 0.0
	_active = true
	if is_inside_tree():
		global_position = world_pos
	else:
		position = world_pos


func tick(delta: float, players: Array[PlayerController]) -> void:
	if not _active:
		return
	_elapsed += delta
	if _elapsed >= GameConstants.PUDDLE_DURATION:
		erase_and_remove()
		return
	var origin := global_position if is_inside_tree() else position
	var now_slowed: Array[PlayerController] = []
	for p: PlayerController in players:
		if p == null or not is_instance_valid(p) or p.is_folded:
			continue
		var p_pos := p.global_position if p.is_inside_tree() else p.position
		var dist := Vector2(p_pos.x - origin.x, p_pos.z - origin.z).length()
		if dist <= GameConstants.PUDDLE_RADIUS and absf(p_pos.y - origin.y) <= 0.35:
			p.set_speed_multiplier(GameConstants.PUDDLE_SLOW)
			now_slowed.append(p)
	for prev: PlayerController in _slowed:
		if is_instance_valid(prev) and not now_slowed.has(prev):
			prev.set_speed_multiplier(1.0)
	_slowed = now_slowed


func is_active() -> bool:
	return _active


func erase_and_remove() -> void:
	if not _active:
		return
	_active = false
	for p: PlayerController in _slowed:
		if is_instance_valid(p):
			p.set_speed_multiplier(1.0)
	_slowed.clear()
	queue_free()

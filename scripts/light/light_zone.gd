class_name LightZone
extends Area3D

enum ZoneSource { LAMP, FLAP_OPENING, STICKER_SUN, LUPA_BEAM }

signal lit_state_changed(zone: LightZone, active: bool)

@export var source_type: ZoneSource = ZoneSource.LAMP
@export var is_lit: bool = false

var _collision_shape: CollisionShape3D = null


func _init() -> void:
	collision_layer = GameConstants.LAYER_LIGHT_ZONES
	collision_mask = GameConstants.LAYER_PLAYERS | GameConstants.LAYER_ENEMIES
	monitoring = false
	monitorable = true


func setup_cylinder(radius: float, height: float, active: bool, source: ZoneSource) -> void:
	var shape := CylinderShape3D.new()
	shape.radius = radius
	shape.height = height
	_apply_shape(shape)
	source_type = source
	set_lit(active)


func setup_box(size: Vector3, active: bool, source: ZoneSource) -> void:
	var shape := BoxShape3D.new()
	shape.size = size
	_apply_shape(shape)
	source_type = source
	set_lit(active)


func set_lit(active: bool) -> void:
	var changed := (is_lit != active)
	is_lit = active
	if is_inside_tree():
		set_deferred("monitoring", active)
	else:
		monitoring = active
	if changed:
		lit_state_changed.emit(self, active)


func contains_world_point(world_pos: Vector3) -> bool:
	if not is_lit or _collision_shape == null or _collision_shape.shape == null:
		return false
	var local: Vector3 = to_local(world_pos) if is_inside_tree() else (world_pos - position)
	local -= _collision_shape.position
	if _collision_shape.shape is CylinderShape3D:
		var cyl := _collision_shape.shape as CylinderShape3D
		return Vector2(local.x, local.z).length() <= cyl.radius and absf(local.y) <= cyl.height * 0.5
	if _collision_shape.shape is BoxShape3D:
		var box := _collision_shape.shape as BoxShape3D
		var half := box.size * 0.5
		return absf(local.x) <= half.x and absf(local.y) <= half.y and absf(local.z) <= half.z
	return false


func _apply_shape(shape: Shape3D) -> void:
	if _collision_shape == null:
		_collision_shape = CollisionShape3D.new()
		add_child(_collision_shape)
	_collision_shape.shape = shape

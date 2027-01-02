class_name ActionCamera3D
extends Node3D
## Smooth damped angled/isometric 3D action camera with look-ahead bias,
## trauma-based screen shake, bounds clamping, boss zoom-out, and a 3D aim reticle.

@export var fov_deg: float = 42.0
@export var base_offset: Vector3 = Vector3(0.0, 11.4, 10.2)
@export var focus_height_offset: float = 0.85
@export var follow_rate: float = 6.8
@export var look_ahead_rate: float = 8.0
@export var max_look_ahead: float = 1.65
@export var mouse_look_bias: float = 0.22
@export var trauma_decay: float = 2.4
@export var max_shake_offset: Vector3 = Vector3(0.45, 0.30, 0.45)
@export var max_shake_roll_rad: float = 0.018

var camera: Camera3D
var aim_reticle: Node3D
var target_node: Node3D

var _focus_pos: Vector3 = Vector3.ZERO
var _look_ahead: Vector3 = Vector3.ZERO
var _trauma: float = 0.0
var _shake_time: float = 0.0
var _zoom_factor: float = 1.0
var _zoom_goal: float = 1.0
var _zoom_rate: float = 2.8

var _bounds_enabled: bool = false
var _bounds_min: Vector2 = Vector2(-100.0, -200.0)
var _bounds_max: Vector2 = Vector2(100.0, 100.0)

var _aim_world_pos: Vector3 = Vector3.ZERO
var _aim_override_active: bool = false
var _aim_override_pos: Vector3 = Vector3.ZERO
var _reticle_ring: MeshInstance3D
var _reticle_diamond: MeshInstance3D
var _reticle_spin: float = 0.0


func _ready() -> void:
	top_level = true
	camera = Camera3D.new()
	camera.name = "Camera3D"
	camera.fov = fov_deg
	camera.near = 0.2
	camera.far = 220.0
	camera.current = true
	add_child(camera)

	_build_aim_reticle()
	_apply_camera_transform(Vector3.ZERO, 0.0)


func _build_aim_reticle() -> void:
	aim_reticle = Node3D.new()
	aim_reticle.name = "AimReticle3D"
	aim_reticle.top_level = true
	add_child(aim_reticle)

	var ring_mesh := TorusMesh.new()
	ring_mesh.inner_radius = 0.34
	ring_mesh.outer_radius = 0.42
	ring_mesh.rings = 24
	ring_mesh.ring_segments = 8
	var ring_mat := StandardMaterial3D.new()
	ring_mat.albedo_color = Color("#e8be74")
	ring_mat.emission_enabled = true
	ring_mat.emission = Color("#f3ca7c")
	ring_mat.emission_energy_multiplier = 2.2
	ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ring_mat.albedo_color.a = 0.88

	_reticle_ring = MeshInstance3D.new()
	_reticle_ring.mesh = ring_mesh
	_reticle_ring.material_override = ring_mat
	_reticle_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_reticle_ring.position = Vector3(0.0, 0.05, 0.0)
	aim_reticle.add_child(_reticle_ring)

	var diamond_mesh := BoxMesh.new()
	diamond_mesh.size = Vector3(0.14, 0.03, 0.14)
	var diamond_mat := StandardMaterial3D.new()
	diamond_mat.albedo_color = Color("#fff0cf")
	diamond_mat.emission_enabled = true
	diamond_mat.emission = Color("#ffde98")
	diamond_mat.emission_energy_multiplier = 3.0
	diamond_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	_reticle_diamond = MeshInstance3D.new()
	_reticle_diamond.mesh = diamond_mesh
	_reticle_diamond.material_override = diamond_mat
	_reticle_diamond.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_reticle_diamond.position = Vector3(0.0, 0.06, 0.0)
	_reticle_diamond.rotation_degrees = Vector3(0.0, 45.0, 0.0)
	aim_reticle.add_child(_reticle_diamond)


func set_target(node: Node3D, snap: bool = false) -> void:
	target_node = node
	if snap and is_instance_valid(target_node):
		snap_to(target_node.global_position)


func snap_to(world_pos: Vector3) -> void:
	_focus_pos = _clamp_focus(world_pos)
	_look_ahead = Vector3.ZERO
	_zoom_factor = _zoom_goal
	_aim_world_pos = world_pos + Vector3(0.0, 0.05, -2.5)
	_apply_camera_transform(Vector3.ZERO, 0.0)


func set_zoom_factor(factor: float, immediate: bool = false) -> void:
	_zoom_goal = clampf(factor, 0.72, 1.65)
	if immediate:
		_zoom_factor = _zoom_goal


func set_world_bounds(min_xz: Vector2, max_xz: Vector2) -> void:
	_bounds_enabled = true
	_bounds_min = min_xz
	_bounds_max = max_xz


func clear_world_bounds() -> void:
	_bounds_enabled = false


func add_trauma(amount: float) -> void:
	_trauma = clampf(_trauma + absf(amount), 0.0, 1.0)


func set_reticle_visible(is_visible_flag: bool) -> void:
	if aim_reticle != null:
		aim_reticle.visible = is_visible_flag


func set_aim_override(world_pt: Vector3, enabled: bool = true) -> void:
	_aim_override_active = enabled
	_aim_override_pos = world_pt
	if enabled:
		_aim_world_pos = Vector3(world_pt.x, 0.05, world_pt.z)
		if aim_reticle != null:
			aim_reticle.global_position = _aim_world_pos


func get_aim_world_pos() -> Vector3:
	return _aim_world_pos


func get_camera() -> Camera3D:
	return camera


func step_follow(dt: float, target_pos: Vector3, desired_aim_world: Vector3) -> void:
	# Exposed pure-ish update step for deterministic headless camera tests.
	var safe_dt: float = maxf(dt, 0.0)
	_zoom_factor = lerpf(_zoom_factor, _zoom_goal, 1.0 - exp(-_zoom_rate * safe_dt))

	var aim_delta: Vector3 = desired_aim_world - target_pos
	aim_delta.y = 0.0
	var bias_goal: Vector3 = aim_delta * mouse_look_bias
	if bias_goal.length() > max_look_ahead:
		bias_goal = bias_goal.normalized() * max_look_ahead

	_look_ahead = _look_ahead.lerp(bias_goal, 1.0 - exp(-look_ahead_rate * safe_dt))
	var goal_focus: Vector3 = _clamp_focus(target_pos + _look_ahead)
	_focus_pos = _focus_pos.lerp(goal_focus, 1.0 - exp(-follow_rate * safe_dt))

	_trauma = maxf(0.0, _trauma - trauma_decay * safe_dt)
	_shake_time += safe_dt * 34.0
	var shake_mag: float = _trauma * _trauma
	var shake_offset := Vector3(
		sin(_shake_time * 1.13) * max_shake_offset.x,
		cos(_shake_time * 1.71) * max_shake_offset.y,
		sin(_shake_time * 0.89 + 1.4) * max_shake_offset.z
	) * shake_mag
	var roll: float = sin(_shake_time * 1.47 + 0.7) * max_shake_roll_rad * shake_mag

	_apply_camera_transform(shake_offset, roll)


func _process(dt: float) -> void:
	if not is_instance_valid(target_node):
		return

	_update_aim_point()

	var target_pos: Vector3 = target_node.global_position
	if target_node is CharacterBody3D:
		var vel: Vector3 = (target_node as CharacterBody3D).velocity
		if vel.length_squared() > 0.1 and DisplayServer.get_name() == "headless" and not _aim_override_active:
			_aim_world_pos = target_pos + vel.normalized() * 3.0

	step_follow(dt, target_pos, _aim_world_pos)

	if aim_reticle != null and aim_reticle.visible:
		_reticle_spin += dt * 1.4
		aim_reticle.global_position = Vector3(_aim_world_pos.x, 0.05, _aim_world_pos.z)
		if _reticle_ring != null:
			var pulse: float = 1.0 + sin(_reticle_spin * 2.2) * 0.06
			_reticle_ring.scale = Vector3(pulse, 1.0, pulse)
		if _reticle_diamond != null:
			_reticle_diamond.rotation.y = _reticle_spin


func _update_aim_point() -> void:
	if _aim_override_active:
		_aim_world_pos = Vector3(_aim_override_pos.x, 0.05, _aim_override_pos.z)
		return
	if camera == null or get_viewport() == null:
		return

	# Twin-stick right stick support takes precedence when deflected past deadzone.
	var stick := Vector2(
		Input.get_joy_axis(0, JOY_AXIS_RIGHT_X),
		Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y)
	)
	if stick.length() > 0.28 and is_instance_valid(target_node):
		var dir := Vector3(stick.x, 0.0, stick.y).normalized()
		_aim_world_pos = target_node.global_position + dir * 4.5
		_aim_world_pos.y = 0.05
		return

	var vp: Viewport = get_viewport()
	if DisplayServer.get_name() == "headless":
		return
	var mouse_pos: Vector2 = vp.get_mouse_position()
	var origin: Vector3 = camera.project_ray_origin(mouse_pos)
	var ray_dir: Vector3 = camera.project_ray_normal(mouse_pos)
	var plane := Plane(Vector3.UP, 0.05)
	var hit: Variant = plane.intersects_ray(origin, ray_dir)
	if hit is Vector3:
		_aim_world_pos = hit as Vector3


func _clamp_focus(pos: Vector3) -> Vector3:
	if not _bounds_enabled:
		return Vector3(pos.x, 0.0, pos.z)
	return Vector3(
		clampf(pos.x, _bounds_min.x, _bounds_max.x),
		0.0,
		clampf(pos.z, _bounds_min.y, _bounds_max.y)
	)


func _apply_camera_transform(shake_offset: Vector3, roll_rad: float) -> void:
	if camera == null:
		return
	var look_point := Vector3(_focus_pos.x, focus_height_offset, _focus_pos.z)
	var cam_pos := look_point + base_offset * _zoom_factor + shake_offset
	camera.global_position = cam_pos
	if cam_pos.distance_squared_to(look_point) > 0.01:
		camera.look_at(look_point, Vector3.UP)
	if absf(roll_rad) > 0.0001:
		camera.rotate_object_local(Vector3.FORWARD, roll_rad)

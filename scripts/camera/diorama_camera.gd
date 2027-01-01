class_name DioramaCamera
extends Camera3D

const PITCH_RAD: float = deg_to_rad(34.0)
const MIN_DIST: float = 9.4
const MAX_DIST: float = 15.8

var use_custom_anchor: bool = false
var custom_anchor: Vector3 = Vector3(0.0, 5.5, 10.5)
var custom_look_at: Vector3 = Vector3(0.0, 0.8, 0.0)


func _init() -> void:
	fov = 40.0
	near = 0.2
	far = 75.0
	current = true


func configure_room_framing(anchor: Vector3, look_at_pt: Vector3) -> void:
	use_custom_anchor = true
	custom_anchor = anchor
	custom_look_at = look_at_pt


func compute_target_transform(targets: Array[Vector3]) -> Transform3D:
	if use_custom_anchor:
		var focus := custom_look_at
		var base_offset := custom_anchor - custom_look_at
		var base_dist := base_offset.length()
		var dir := base_offset.normalized()
		if not targets.is_empty():
			var min_x := INF
			var max_x := -INF
			var min_z := INF
			var max_z := -INF
			for p: Vector3 in targets:
				min_x = minf(min_x, p.x)
				max_x = maxf(max_x, p.x)
				min_z = minf(min_z, p.z)
				max_z = maxf(max_z, p.z)
			var mid_x := (min_x + max_x) * 0.5
			var mid_z := (min_z + max_z) * 0.5
			focus.x = lerpf(custom_look_at.x, clampf(mid_x, custom_look_at.x - 2.2, custom_look_at.x + 2.2), 0.35)
			focus.z = lerpf(custom_look_at.z, clampf(mid_z, custom_look_at.z - 1.0, custom_look_at.z + 1.0), 0.25)
			var spread := maxf(max_x - min_x, (max_z - min_z) * 1.1)
			base_dist = clampf(base_dist + maxf(0.0, spread - 5.0) * 0.55, base_dist * 0.96, 17.5)
		var origin := focus + dir * base_dist
		var fwd := (focus - origin).normalized()
		return Transform3D(Basis.looking_at(fwd, Vector3.UP), origin)

	var default_focus := Vector3(0.2, 0.25, 0.0)
	var dist := 10.6
	if not targets.is_empty():
		var min_x := INF
		var max_x := -INF
		var min_z := INF
		var max_z := -INF
		var min_y := INF
		var max_y := -INF
		for p: Vector3 in targets:
			min_x = minf(min_x, p.x)
			max_x = maxf(max_x, p.x)
			min_z = minf(min_z, p.z)
			max_z = maxf(max_z, p.z)
			min_y = minf(min_y, p.y)
			max_y = maxf(max_y, p.y)
		default_focus = Vector3(
			clampf((min_x + max_x) * 0.5, -2.4, 2.4),
			clampf((min_y + max_y) * 0.5 + 0.55, 0.35, 1.45),
			clampf((min_z + max_z) * 0.5, -1.2, 1.2)
		)
		var spread := maxf(max_x - min_x, (max_z - min_z) * 1.15)
		dist = clampf(MIN_DIST + spread * 0.62, MIN_DIST, MAX_DIST)

	var origin_def := default_focus + Vector3(0.0, sin(PITCH_RAD) * dist, cos(PITCH_RAD) * dist)
	var forward_def := (default_focus - origin_def).normalized()
	return Transform3D(Basis.looking_at(forward_def, Vector3.UP), origin_def)


func frame_targets(targets: Array[Vector3], delta: float) -> void:
	var desired := compute_target_transform(targets)
	var alpha := clampf(1.0 - exp(-5.0 * delta), 0.0, 1.0)
	if is_inside_tree():
		global_transform = global_transform.interpolate_with(desired, alpha)
	else:
		transform = transform.interpolate_with(desired, alpha)

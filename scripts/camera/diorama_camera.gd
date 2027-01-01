class_name DioramaCamera
extends Camera3D

const PITCH_RAD: float = deg_to_rad(38.0)
const MIN_DIST: float = 8.6
const MAX_DIST: float = 13.8


func _init() -> void:
	fov = 38.0
	near = 0.2
	far = 60.0
	current = true


func compute_target_transform(targets: Array[Vector3]) -> Transform3D:
	var focus := Vector3(0.2, 0.25, 0.0)
	var dist := 9.8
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
		focus = Vector3(
			clampf((min_x + max_x) * 0.5, -2.4, 2.4),
			clampf((min_y + max_y) * 0.5 + 0.45, 0.25, 1.35),
			clampf((min_z + max_z) * 0.5, -1.2, 1.2)
		)
		var spread := maxf(max_x - min_x, (max_z - min_z) * 1.15)
		dist = clampf(MIN_DIST + spread * 0.62, MIN_DIST, MAX_DIST)

	var origin := focus + Vector3(0.0, sin(PITCH_RAD) * dist, cos(PITCH_RAD) * dist)
	var forward := (focus - origin).normalized()
	var basis := Basis.looking_at(forward, Vector3.UP)
	return Transform3D(basis, origin)


func frame_targets(targets: Array[Vector3], delta: float) -> void:
	var desired := compute_target_transform(targets)
	var alpha := clampf(1.0 - exp(-5.0 * delta), 0.0, 1.0)
	if is_inside_tree():
		global_transform = global_transform.interpolate_with(desired, alpha)
	else:
		transform = transform.interpolate_with(desired, alpha)

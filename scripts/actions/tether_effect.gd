class_name TetherEffect
extends Node3D

enum TetherResult { NONE, PULLED_FLAP, PULLED_ALLY }


static func execute_clip_tether(
	actor: PlayerController,
	flap: FoldableFlap,
	allies: Array[PlayerController],
	actors_for_flap: Array[Node3D]
) -> TetherResult:
	if actor == null or actor.is_folded:
		return TetherResult.NONE
	var origin := actor.global_position if actor.is_inside_tree() else actor.position
	var flat_facing := Vector3(actor.facing.x, 0.0, actor.facing.z)
	if flat_facing.length_squared() < 0.001:
		flat_facing = Vector3.RIGHT
	else:
		flat_facing = flat_facing.normalized()

	# Priority 1: remotely toggle the foldable flap within tether cone
	if flap != null and is_instance_valid(flap):
		var f_origin := flap.global_position if flap.is_inside_tree() else flap.position
		var flap_center := f_origin + Vector3(0.8, 0.0, 0.0)
		if _in_tether_cone(origin, flat_facing, flap_center):
			flap.toggle(actors_for_flap)
			_spawn_ribbon(actor, origin + Vector3(0.0, 0.45, 0.0), flap_center + Vector3(0.0, 0.2, 0.0))
			return TetherResult.PULLED_FLAP

	# Priority 2: pull closest ally toward actor's safe spot
	var best_ally: PlayerController = null
	var best_dist := GameConstants.TETHER_RANGE
	for ally: PlayerController in allies:
		if ally == null or not is_instance_valid(ally) or ally == actor:
			continue
		var a_pos := ally.global_position if ally.is_inside_tree() else ally.position
		if not _in_tether_cone(origin, flat_facing, a_pos):
			continue
		var dist := Vector2(a_pos.x - origin.x, a_pos.z - origin.z).length()
		if dist <= best_dist:
			best_dist = dist
			best_ally = ally

	if best_ally != null:
		var pull_target := origin + flat_facing * 0.9
		if actor.is_inside_tree() and not actor.is_on_floor():
			pull_target = actor.last_safe_position
		else:
			pull_target.y = actor.last_safe_position.y
		if best_ally.is_inside_tree():
			best_ally.global_position = pull_target
		else:
			best_ally.position = pull_target
		best_ally.velocity = Vector3.ZERO
		_spawn_ribbon(actor, origin + Vector3(0.0, 0.45, 0.0), pull_target + Vector3(0.0, 0.45, 0.0))
		return TetherResult.PULLED_ALLY

	return TetherResult.NONE


static func _in_tether_cone(origin: Vector3, flat_facing: Vector3, target: Vector3) -> bool:
	var delta := Vector3(target.x - origin.x, 0.0, target.z - origin.z)
	var dist := delta.length()
	if dist <= 0.05 or dist > GameConstants.TETHER_RANGE:
		return false
	return delta.normalized().dot(flat_facing) >= GameConstants.TETHER_CONE_DOT


static func _spawn_ribbon(owner: Node3D, from_pos: Vector3, to_pos: Vector3) -> void:
	if not owner.is_inside_tree():
		return
	var diff := to_pos - from_pos
	var length := diff.length()
	if length < 0.05:
		return
	var ribbon := MeshInstance3D.new()
	ribbon.top_level = true
	var mesh := BoxMesh.new()
	mesh.size = Vector3(length, 0.06, 0.06)
	ribbon.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Palette.CLIP_SKY
	mat.emission_enabled = true
	mat.emission = Palette.CLIP_SKY
	mat.emission_energy_multiplier = 0.8
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ribbon.material_override = mat
	owner.add_child(ribbon)
	ribbon.global_position = (from_pos + to_pos) * 0.5
	var dir := diff.normalized()
	ribbon.rotation.y = atan2(-dir.z, dir.x)
	var tween := ribbon.create_tween()
	tween.tween_property(ribbon, "scale", Vector3(1.0, 0.1, 0.1), 0.25)
	tween.tween_callback(ribbon.queue_free)

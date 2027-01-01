class_name ActionResolver
extends RefCounted

enum Action1Kind { NONE, REVIVE_ALLY, INTERACT_LAMP, ATTACK }
enum Action2Kind { NONE, TOGGLE_FLAP, STAMP_STICKER }


static func find_nearest_folded_ally(actor: PlayerController, allies: Array[PlayerController]) -> PlayerController:
	if actor == null or actor.is_folded:
		return null
	var actor_pos := _node_pos(actor)
	var best: PlayerController = null
	var best_dist := GameConstants.INTERACT_RADIUS
	for ally: PlayerController in allies:
		if ally == null or not is_instance_valid(ally) or ally == actor or not ally.is_folded:
			continue
		var dist := actor_pos.distance_to(_node_pos(ally))
		if dist <= best_dist:
			best_dist = dist
			best = ally
	return best


static func resolve_action1(actor: PlayerController, allies: Array[PlayerController], lamp: LampSwitch) -> Action1Kind:
	if actor == null or actor.is_folded:
		return Action1Kind.NONE
	if find_nearest_folded_ally(actor, allies) != null:
		return Action1Kind.REVIVE_ALLY
	if lamp != null and is_instance_valid(lamp) and not lamp.is_lit:
		if _node_pos(actor).distance_to(_node_pos(lamp)) <= GameConstants.INTERACT_RADIUS:
			return Action1Kind.INTERACT_LAMP
	return Action1Kind.ATTACK


static func resolve_action2(actor: PlayerController, flap: FoldableFlap) -> Action2Kind:
	if actor == null or actor.is_folded:
		return Action2Kind.NONE
	if flap != null and is_instance_valid(flap) and flap.is_actor_in_interact_range(actor):
		return Action2Kind.TOGGLE_FLAP
	return Action2Kind.STAMP_STICKER


static func perform_attack(actor: PlayerController, enemies: Array[Node3D]) -> int:
	if actor == null or actor.is_folded:
		return 0
	var origin := _node_pos(actor)
	var flat_facing := Vector3(actor.facing.x, 0.0, actor.facing.z)
	if flat_facing.length_squared() < 0.001:
		flat_facing = Vector3.RIGHT
	else:
		flat_facing = flat_facing.normalized()

	var hit_count := 0
	for enemy: Node3D in enemies:
		if enemy == null or not is_instance_valid(enemy):
			continue
		var e_pos := _node_pos(enemy)
		if absf(e_pos.y - origin.y) > 1.25:
			continue
		var delta := Vector3(e_pos.x - origin.x, 0.0, e_pos.z - origin.z)
		var dist := delta.length()
		if dist > GameConstants.ATTACK_RANGE:
			continue
		var in_cone := dist <= 0.65 or delta.normalized().dot(flat_facing) >= GameConstants.ATTACK_CONE_DOT
		if not in_cone:
			continue
		if enemy.has_method("receive_artisanal_hit"):
			var did_hit: bool = bool(enemy.call("receive_artisanal_hit", flat_facing))
			if did_hit:
				hit_count += 1
	return hit_count


static func _node_pos(node: Node3D) -> Vector3:
	return node.global_position if node.is_inside_tree() else node.position

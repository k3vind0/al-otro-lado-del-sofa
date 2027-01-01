class_name StickerManager
extends Node3D

signal sticker_stamped(sticker: SunSticker, slot: int)
signal bounce_star_stamped(star: BounceStar, slot: int)

var _registry: LightZoneRegistry = null
var _stickers: Array[SunSticker] = []
var _bounce_stars: Array[BounceStar] = []
var _cooldowns: Dictionary[int, float] = {}


func setup(registry: LightZoneRegistry) -> void:
	_registry = registry
	_cooldowns.clear()


func tick(delta: float, players: Array[PlayerController] = [], enemies: Array[Node3D] = []) -> void:
	var keys := _cooldowns.keys()
	for slot: int in keys:
		var remaining: float = maxf(0.0, _cooldowns[slot] - delta)
		_cooldowns[slot] = remaining
	var kept_stars: Array[BounceStar] = []
	for star: BounceStar in _bounce_stars:
		if is_instance_valid(star) and star.is_active():
			star.tick(delta, players, enemies)
			if star.is_active():
				kept_stars.append(star)
	_bounce_stars = kept_stars


func get_cooldown_remaining(slot: int) -> float:
	var rem: float = _cooldowns.get(slot, 0.0)
	return rem


func reduce_cooldown(slot: int, amount: float) -> void:
	if _cooldowns.has(slot):
		_cooldowns[slot] = maxf(0.0, _cooldowns[slot] - amount)


func can_stamp(slot: int) -> bool:
	return get_cooldown_remaining(slot) <= 0.0


func try_stamp_for_player(
	slot: int,
	origin: Vector3,
	facing: Vector3,
	space_state: PhysicsDirectSpaceState3D
) -> SunSticker:
	if not can_stamp(slot) or space_state == null:
		return null

	var hit := _find_ground(origin, facing, space_state)
	if hit.is_empty():
		return null

	var hit_pos: Vector3 = hit["position"]
	_prune_inactive()
	while _stickers.size() >= GameConstants.MAX_ACTIVE_STICKERS:
		var oldest: SunSticker = _stickers.pop_front()
		if is_instance_valid(oldest):
			oldest.peel_and_remove()

	var sticker := SunSticker.new()
	add_child(sticker)
	sticker.setup(hit_pos + Vector3(0.0, 0.02, 0.0), _registry)
	_stickers.append(sticker)
	_cooldowns[slot] = GameConstants.STICKER_COOLDOWN
	AudioManager.play_sfx(&"sticker_pop")
	sticker_stamped.emit(sticker, slot)
	return sticker


func try_stamp_bounce_star(
	slot: int,
	origin: Vector3,
	facing: Vector3,
	space_state: PhysicsDirectSpaceState3D
) -> BounceStar:
	if not can_stamp(slot) or space_state == null:
		return null
	var hit := _find_ground(origin, facing, space_state)
	if hit.is_empty():
		return null
	var hit_pos: Vector3 = hit["position"]
	while _bounce_stars.size() >= 2:
		var oldest: BounceStar = _bounce_stars.pop_front()
		if is_instance_valid(oldest):
			oldest.peel_and_remove()
	var star := BounceStar.new()
	add_child(star)
	star.setup(hit_pos + Vector3(0.0, 0.02, 0.0))
	_bounce_stars.append(star)
	_cooldowns[slot] = GameConstants.STICKER_COOLDOWN
	AudioManager.play_sfx(&"sticker_pop", 0.08, -2.0)
	bounce_star_stamped.emit(star, slot)
	return star


func active_sticker_count() -> int:
	_prune_inactive()
	return _stickers.size()


func clear_all() -> void:
	for sticker: SunSticker in _stickers:
		if is_instance_valid(sticker):
			sticker.peel_and_remove()
	_stickers.clear()
	for star: BounceStar in _bounce_stars:
		if is_instance_valid(star):
			star.peel_and_remove()
	_bounce_stars.clear()
	_cooldowns.clear()


func _find_ground(origin: Vector3, facing: Vector3, space_state: PhysicsDirectSpaceState3D) -> Dictionary:
	var flat_dir := Vector3(facing.x, 0.0, facing.z)
	if flat_dir.length_squared() < 0.001:
		flat_dir = Vector3.RIGHT
	else:
		flat_dir = flat_dir.normalized()

	var target_probe := origin + flat_dir * GameConstants.STICKER_OFFSET
	var hit := _raycast_ground(target_probe, space_state)
	if hit.is_empty():
		hit = _raycast_ground(origin, space_state)
	return hit


func _raycast_ground(probe: Vector3, space_state: PhysicsDirectSpaceState3D) -> Dictionary:
	var from := probe + Vector3(0.0, 1.5, 0.0)
	var to := probe + Vector3(0.0, -2.5, 0.0)
	var query := PhysicsRayQueryParameters3D.create(from, to, GameConstants.LAYER_WORLD)
	var result := space_state.intersect_ray(query)
	if result.is_empty():
		return {}
	var normal: Vector3 = result["normal"]
	if normal.y < 0.7:
		return {}
	return result


func _prune_inactive() -> void:
	var kept: Array[SunSticker] = []
	for sticker: SunSticker in _stickers:
		if is_instance_valid(sticker) and sticker.is_active():
			kept.append(sticker)
	_stickers = kept

class_name Tejedor3D
extends EnemyBase3D
## Floating mist weaver wraith: teleports away when approached and casts homing pale-violet mist orbs.

var _cast_timer: float = 1.25
var _blink_cooldown: float = 2.0


func _init() -> void:
	enemy_id = "tejedor"
	display_name = "Tejedor de Bruma"
	glb_path = "res://assets/models/chars/mob_tejedor.glb"
	max_hp = 58.0
	move_speed = 3.4
	contact_damage = 1
	attack_range = 14.0
	gold_drop_min = 3
	gold_drop_max = 6
	shard_drop_chance = 0.30
	heart_drop_chance = 0.14
	knockback_resist = 0.35
	is_hovering = true
	accent_color = Color(0.68, 0.50, 0.96, 1.0)


func _ai_step(delta: float) -> void:
	var dist: float = _dist_to_player()
	var to_p: Vector3 = _dir_to_player()
	_blink_cooldown = maxf(0.0, _blink_cooldown - delta)
	_cast_timer -= delta * (1.0 - _slow_factor)

	if to_p != Vector3.ZERO:
		_face_direction(to_p, delta, 9.0)

	# Teleport short distance if player crowds too close
	if dist < 4.2 and _blink_cooldown <= 0.0:
		_blink_away(to_p)
		_blink_cooldown = 3.2
		return

	var drift := Vector3(-to_p.z, 0.0, to_p.x) * sin(Time.get_ticks_msec() * 0.002)
	velocity = drift * (_get_effective_speed() * 0.72)
	if dist > 11.5:
		velocity += to_p * (_get_effective_speed() * 0.65)

	if _cast_timer <= 0.0 and to_p != Vector3.ZERO:
		_cast_mist_orbs(to_p)
		_cast_timer = _rng.randf_range(2.2, 2.9)


func _blink_away(to_p: Vector3) -> void:
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.9, 0.0), accent_color, 12, 4.5)
	var away: Vector3 = (-to_p).rotated(Vector3.UP, _rng.randf_range(-0.9, 0.9)).normalized()
	var dest: Vector3 = global_position + away * 5.2
	dest.y = global_position.y
	# Clamp away from world walls using short raycast
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(global_position + Vector3(0.0, 0.8, 0.0), dest + Vector3(0.0, 0.8, 0.0))
	q.collision_mask = V2Constants.LAYER_WORLD
	var hit: Dictionary = space.intersect_ray(q)
	if not hit.is_empty():
		var hp: Vector3 = hit.get("position", dest) as Vector3
		dest = hp - away * 0.95
		dest.y = global_position.y
	global_position = dest
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.9, 0.0), accent_color, 12, 4.5)


func _cast_mist_orbs(dir: Vector3) -> void:
	var angles: Array[float] = [-22.0, 0.0, 22.0] if is_elite else [-14.0, 14.0]
	for deg: float in angles:
		var shot_dir: Vector3 = dir.rotated(Vector3.UP, deg_to_rad(deg)).normalized()
		_fire_enemy_projectile(shot_dir, 9.8 if is_elite else 9.2, 1, Color(0.72, 0.56, 1.0), 2.4 if is_elite else 2.2, 1.18, 3.6)
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.2, 1.35, accent_color, 0.3, 1.1)

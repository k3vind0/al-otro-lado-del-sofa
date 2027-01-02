class_name Escupidor3D
extends EnemyBase3D
## Crystalline ember imp: keeps mid-range spacing and shoots a 3-bolt volcanic spread.

var _fire_timer: float = 1.1
var _strafe_sign: float = 1.0
var _strafe_switch_timer: float = 2.0


func _init() -> void:
	enemy_id = "escupidor"
	display_name = "Escupidor de Brasas"
	glb_path = "res://assets/models/chars/mob_escupidor.glb"
	max_hp = 46.0
	move_speed = 3.6
	contact_damage = 1
	attack_range = 12.0
	gold_drop_min = 2
	gold_drop_max = 5
	shard_drop_chance = 0.24
	heart_drop_chance = 0.14
	knockback_resist = 0.20
	accent_color = Color(1.0, 0.44, 0.14, 1.0)


func _ai_step(delta: float) -> void:
	var dist: float = _dist_to_player()
	var to_p: Vector3 = _dir_to_player()
	if to_p == Vector3.ZERO:
		velocity = Vector3.ZERO
		return

	_face_direction(to_p, delta, 10.0)
	_strafe_switch_timer -= delta
	if _strafe_switch_timer <= 0.0:
		_strafe_switch_timer = _rng.randf_range(1.6, 2.8)
		_strafe_sign = -_strafe_sign

	var spd: float = _get_effective_speed()
	var strafe := Vector3(-to_p.z, 0.0, to_p.x) * _strafe_sign
	if dist < 6.0:
		velocity = (-to_p * 0.8 + strafe * 0.5).normalized() * spd
	elif dist > 10.5:
		velocity = (to_p * 0.85 + strafe * 0.35).normalized() * spd
	else:
		velocity = strafe * (spd * 0.65)

	_fire_timer -= delta * (1.0 - _slow_factor)
	if _fire_timer <= 0.0 and dist <= attack_range + 2.0:
		_fire_ember_spread(to_p)
		_fire_timer = _rng.randf_range(1.9, 2.55)


func _fire_ember_spread(dir: Vector3) -> void:
	var spread_angles: Array[float] = [-28.0, -14.0, 0.0, 14.0, 28.0] if is_elite else [-17.0, 0.0, 17.0]
	for deg: float in spread_angles:
		var shot_dir: Vector3 = dir.rotated(Vector3.UP, deg_to_rad(deg)).normalized()
		_fire_enemy_projectile(shot_dir, 13.0 if is_elite else 12.2, 1, V2Constants.COLOR_EMBER_ORANGE, 0.0, 1.05, 2.6)
	HitFlashFX.spawn_muzzle_flash(self, global_position + dir * 0.65 + Vector3(0.0, 0.9, 0.0), V2Constants.COLOR_EMBER_ORANGE, 2.2)
	if rig != null:
		rig.trigger_recoil(0.85)

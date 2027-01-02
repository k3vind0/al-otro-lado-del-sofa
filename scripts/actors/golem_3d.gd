class_name Golem3D
extends EnemyBase3D
## Armored mossy stone runic golem: telegraphs circular shockwave slam + radial stone shards.

enum State { ADVANCE, WINDUP, RECOVER }

var _state: State = State.ADVANCE
var _timer: float = 1.2
var _telegraph_disc: MeshInstance3D = null
const SLAM_RADIUS: float = 4.6


func _init() -> void:
	enemy_id = "golem"
	display_name = "Gólem de Piedra Rúnica"
	glb_path = "res://assets/models/chars/mob_golem.glb"
	max_hp = 135.0
	move_speed = 2.6
	contact_damage = 1
	attack_range = 4.8
	gold_drop_min = 4
	gold_drop_max = 6
	shard_drop_chance = 0.35
	heart_drop_chance = 0.18
	knockback_resist = 0.78
	accent_color = Color(0.26, 0.84, 0.82, 1.0)


func _setup_collision() -> void:
	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.62
	cap.height = 1.95
	col.shape = cap
	col.position = Vector3(0.0, 0.98, 0.0)
	add_child(col)


func _ai_step(delta: float) -> void:
	_timer = maxf(0.0, _timer - delta)
	var dist: float = _dist_to_player()
	var to_p: Vector3 = _dir_to_player()

	match _state:
		State.ADVANCE:
			velocity = to_p * _get_effective_speed()
			_face_direction(to_p, delta, 5.5)
			if dist <= attack_range and _timer <= 0.0:
				_state = State.WINDUP
				_timer = 0.88
				velocity = Vector3.ZERO
				_telegraph_disc = HitFlashFX.create_telegraph_disc(self, global_position, SLAM_RADIUS, V2Constants.COLOR_RUNE_TEAL, 0.85)
				if rig != null:
					rig.trigger_attack_swing(0.85)
		State.WINDUP:
			velocity = Vector3.ZERO
			if _timer <= 0.0:
				_execute_slam()
				_state = State.RECOVER
				_timer = 1.15
		State.RECOVER:
			velocity = Vector3.ZERO
			if _timer <= 0.0:
				_state = State.ADVANCE
				_timer = 1.5


func _execute_slam() -> void:
	_clear_telegraph()
	V2Constants.play_sfx(self, "sfx_boss_slam")
	V2Constants.add_camera_trauma(self, 0.36)
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.5, SLAM_RADIUS, V2Constants.COLOR_RUNE_TEAL, 0.42, 0.14)
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.3, 0.0), Color(0.45, 0.65, 0.62), 14, 5.2)

	if _dist_to_player() <= SLAM_RADIUS and target_player != null and target_player.global_position.y < 0.72 and target_player.has_method("take_damage"):
		target_player.call("take_damage", 1, global_position)

	# 6 radial stone shard bolts (8 when Elite!)
	var shard_count: int = 8 if is_elite else 6
	for i: int in shard_count:
		var ang: float = (TAU / float(shard_count)) * float(i)
		var dir := Vector3(cos(ang), 0.0, sin(ang))
		_fire_enemy_projectile(dir, 11.2 if is_elite else 10.5, 1, V2Constants.COLOR_RUNE_TEAL, 0.0, 1.12, 2.4)


func _clear_telegraph() -> void:
	if _telegraph_disc != null and is_instance_valid(_telegraph_disc):
		_telegraph_disc.queue_free()
		_telegraph_disc = null


func _exit_tree() -> void:
	_clear_telegraph()

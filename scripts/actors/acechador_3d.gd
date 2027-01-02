class_name Acechador3D
extends EnemyBase3D
## Cave stalker: stalks into range, telegraphs a glowing red ground lunge, then dashes rapidly.

enum State { STALK, TELEGRAPH, LUNGE, RECOVER }

var _state: State = State.STALK
var _state_timer: float = 0.0
var _lunge_dir: Vector3 = Vector3(0.0, 0.0, -1.0)
var _lunge_chain_left: int = 0
var _telegraph_disc: MeshInstance3D = null


func _init() -> void:
	enemy_id = "acechador"
	display_name = "Acechador de Cueva"
	glb_path = "res://assets/models/chars/mob_acechador.glb"
	max_hp = 52.0
	move_speed = 4.6
	contact_damage = 1
	attack_range = 6.2
	gold_drop_min = 2
	gold_drop_max = 4
	shard_drop_chance = 0.20
	heart_drop_chance = 0.12
	knockback_resist = 0.15
	accent_color = Color(0.92, 0.22, 0.24, 1.0)


func _ai_step(delta: float) -> void:
	_state_timer = maxf(0.0, _state_timer - delta)
	var dist: float = _dist_to_player()
	var to_p: Vector3 = _dir_to_player()

	match _state:
		State.STALK:
			velocity = to_p * _get_effective_speed()
			_face_direction(to_p, delta, 10.0)
			if dist <= attack_range and _state_timer <= 0.0:
				_lunge_chain_left = 1 if is_elite else 0
				_enter_telegraph(to_p)
		State.TELEGRAPH:
			velocity = Vector3.ZERO
			_face_direction(_lunge_dir, delta, 12.0)
			if _state_timer <= 0.0:
				_clear_telegraph()
				_state = State.LUNGE
				_state_timer = 0.34
				if rig != null:
					rig.trigger_attack_swing(0.32)
		State.LUNGE:
			velocity = _lunge_dir * (_get_effective_speed() * 3.15)
			if _state_timer <= 0.0:
				if _lunge_chain_left > 0:
					_lunge_chain_left -= 1
					_enter_telegraph(to_p)
				else:
					_state = State.RECOVER
					_state_timer = 0.58 if is_elite else 0.65
		State.RECOVER:
			velocity = Vector3.ZERO
			if _state_timer <= 0.0:
				_state = State.STALK
				_state_timer = 0.85


func _enter_telegraph(dir: Vector3) -> void:
	_state = State.TELEGRAPH
	_state_timer = 0.55
	_lunge_dir = dir if dir.length_squared() > 0.001 else Vector3(0.0, 0.0, -1.0)
	_telegraph_disc = HitFlashFX.create_telegraph_disc(self, global_position + _lunge_dir * 2.2, 1.3, V2Constants.COLOR_BLOOD_CRIMSON, 0.52)


func _clear_telegraph() -> void:
	if _telegraph_disc != null and is_instance_valid(_telegraph_disc):
		_telegraph_disc.queue_free()
		_telegraph_disc = null


func _exit_tree() -> void:
	_clear_telegraph()

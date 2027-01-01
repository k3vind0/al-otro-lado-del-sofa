class_name PinzaEnemy
extends CharacterBody3D

enum State { SHADOW_AGGRO, LIT_STUNNED, CALMED }

signal calmed(enemy: PinzaEnemy)

var state: State = State.SHADOW_AGGRO
var remaining_clips: int = GameConstants.PINZA_MAX_CLIPS
var spawn_position: Vector3 = Vector3.ZERO
var speed_multiplier: float = 1.0

var rig: CutoutRig = null
var _registry: LightZoneRegistry = null
var _flap_stun_timer: float = 0.0
var _lit_linger_timer: float = 0.0
var _attack_cooldown: float = 0.0
var _wobble_phase: float = 0.0


func _init() -> void:
	collision_layer = GameConstants.LAYER_ENEMIES
	collision_mask = GameConstants.LAYER_WORLD
	floor_max_angle = deg_to_rad(46.0)

	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.34
	cap.height = 0.96
	cs.shape = cap
	cs.position = Vector3(0.0, 0.48, 0.0)
	add_child(cs)

	rig = CutoutRig.new()
	rig.configure_world_height(
		AssetManifest.get_enemy_frames("pinza", "shadow", &"pinza_shadow"),
		GameConstants.ENEMY_WORLD_HEIGHT,
		4.0
	)
	add_child(rig)


func setup(pos: Vector3, registry: LightZoneRegistry) -> void:
	spawn_position = pos
	_registry = registry
	reset_to_spawn()


func reset_to_spawn() -> void:
	state = State.SHADOW_AGGRO
	remaining_clips = GameConstants.PINZA_MAX_CLIPS
	speed_multiplier = 1.0
	_flap_stun_timer = 0.0
	_lit_linger_timer = 0.0
	_attack_cooldown = 0.0
	_wobble_phase = 0.0
	collision_layer = GameConstants.LAYER_ENEMIES
	velocity = Vector3.ZERO
	if is_inside_tree():
		global_position = spawn_position
	else:
		position = spawn_position
	_refresh_visuals()


func step_ai(delta: float, players: Array[PlayerController]) -> void:
	var cur_pos := global_position if is_inside_tree() else position
	if cur_pos.y < GameConstants.FALL_LIMIT_Y:
		if is_inside_tree():
			global_position = spawn_position
		else:
			position = spawn_position
		velocity = Vector3.ZERO
		return

	if state == State.CALMED:
		velocity.x = move_toward(velocity.x, 0.0, GameConstants.FRICTION * delta)
		velocity.z = move_toward(velocity.z, 0.0, GameConstants.FRICTION * delta)
		if is_inside_tree() and not is_on_floor():
			velocity.y -= GameConstants.GRAVITY * delta
		if is_inside_tree():
			move_and_slide()
		return

	_attack_cooldown = maxf(0.0, _attack_cooldown - delta)
	_flap_stun_timer = maxf(0.0, _flap_stun_timer - delta)
	var is_lit := _registry != null and _registry.is_body_lit(self)
	if is_lit:
		_lit_linger_timer = GameConstants.PINZA_STUN_ON_LIT
	else:
		_lit_linger_timer = maxf(0.0, _lit_linger_timer - delta)

	var next_state := State.LIT_STUNNED if (is_lit or _flap_stun_timer > 0.0 or _lit_linger_timer > 0.0) else State.SHADOW_AGGRO
	if next_state != state:
		state = next_state
		_refresh_visuals()
		if rig != null:
			rig.trigger_squash(Vector3(1.18, 0.84, 1.0), 0.14)

	var target := _find_nearest_active_player(players)
	if state == State.LIT_STUNNED:
		_wobble_phase += delta * 7.5
		var wobble_speed := GameConstants.PINZA_LIT_SPEED * speed_multiplier
		velocity.x = move_toward(velocity.x, sin(_wobble_phase) * wobble_speed, 10.0 * delta)
		velocity.z = move_toward(velocity.z, cos(_wobble_phase * 0.7) * wobble_speed * 0.45, 10.0 * delta)
	else:
		if target != null:
			var t_pos := target.global_position if target.is_inside_tree() else target.position
			var diff := Vector3(t_pos.x - cur_pos.x, 0.0, t_pos.z - cur_pos.z)
			var dist := diff.length()
			if dist > 0.05:
				var dir := diff / dist
				var chase_speed := GameConstants.PINZA_SHADOW_SPEED * speed_multiplier
				velocity.x = move_toward(velocity.x, dir.x * chase_speed, 18.0 * delta)
				velocity.z = move_toward(velocity.z, dir.z * chase_speed, 18.0 * delta)
				if rig != null:
					rig.set_facing_x(dir.x)
				if dist <= GameConstants.PINZA_ATTACK_RANGE and absf(t_pos.y - cur_pos.y) <= 1.0 and _attack_cooldown <= 0.0:
					if target.apply_damage(1, dir * 3.5):
						_attack_cooldown = GameConstants.PINZA_ATTACK_COOLDOWN
						if rig != null:
							rig.trigger_squash(Vector3(1.26, 0.80, 1.0), 0.16)
			else:
				velocity.x = move_toward(velocity.x, 0.0, 18.0 * delta)
				velocity.z = move_toward(velocity.z, 0.0, 18.0 * delta)
		else:
			velocity.x = move_toward(velocity.x, 0.0, 16.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 16.0 * delta)

	if is_inside_tree():
		if not is_on_floor():
			velocity.y -= GameConstants.GRAVITY * delta
		move_and_slide()


func receive_artisanal_hit(knockback_dir: Vector3) -> bool:
	if state != State.LIT_STUNNED:
		if rig != null:
			rig.trigger_squash(Vector3(1.10, 0.92, 1.0), 0.10)
		return false
	remaining_clips = maxi(0, remaining_clips - 1)
	var flat := Vector3(knockback_dir.x, 0.0, knockback_dir.z)
	if flat.length_squared() > 0.001:
		flat = flat.normalized()
		velocity.x = flat.x * 3.6
		velocity.z = flat.z * 3.6
	if rig != null:
		rig.trigger_squash(Vector3(1.30, 0.72, 1.0), 0.18)
	if remaining_clips <= 0:
		state = State.CALMED
		collision_layer = 0
		velocity = Vector3.ZERO
		_refresh_visuals()
		AudioManager.play_sfx(&"enemy_calm", 0.05, -2.0)
		if rig != null:
			rig.trigger_squash(Vector3(0.84, 1.24, 1.0), 0.24)
		calmed.emit(self)
	else:
		AudioManager.play_sfx(&"attack", 0.08, -3.0)
	return true


func apply_flap_stun(duration: float = GameConstants.FLAP_STUN_DURATION) -> void:
	if state == State.CALMED:
		return
	_flap_stun_timer = maxf(_flap_stun_timer, duration)
	if state != State.LIT_STUNNED:
		state = State.LIT_STUNNED
		_refresh_visuals()
		AudioManager.play_sfx(&"enemy_stun", 0.08, -3.0)
	if rig != null:
		rig.trigger_squash(Vector3(1.34, 0.66, 1.0), 0.20)


func set_speed_multiplier(mult: float) -> void:
	speed_multiplier = maxf(0.1, mult)


func _find_nearest_active_player(players: Array[PlayerController]) -> PlayerController:
	var cur_pos := global_position if is_inside_tree() else position
	var best: PlayerController = null
	var best_dist := INF
	for p: PlayerController in players:
		if p == null or not is_instance_valid(p) or p.is_folded:
			continue
		var p_pos := p.global_position if p.is_inside_tree() else p.position
		var d := cur_pos.distance_to(p_pos)
		if d < best_dist:
			best_dist = d
			best = p
	return best


func _refresh_visuals() -> void:
	if rig == null:
		return
	match state:
		State.SHADOW_AGGRO:
			rig.configure_world_height(AssetManifest.get_enemy_frames("pinza", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
			rig.set_tint(Color(0.94, 0.92, 1.0, 1.0))
		State.LIT_STUNNED:
			rig.configure_world_height(AssetManifest.get_enemy_frames("pinza", "lit", &"pinza_stunned"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
			rig.set_tint(Palette.LAMP_YELLOW.lerp(Color.WHITE, 0.45))
		State.CALMED:
			rig.configure_world_height(AssetManifest.get_enemy_frames("pinza", "calmed", &"pinza_calmed"), GameConstants.ENEMY_WORLD_HEIGHT * 0.92, 4.0)
			rig.set_tint(Color.WHITE)

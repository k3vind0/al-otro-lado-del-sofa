class_name TintaEnemy
extends CharacterBody3D

enum State { SHADOW_AGGRO, LIT_STUNNED, CALMED }

signal calmed(enemy: TintaEnemy)

var state: State = State.SHADOW_AGGRO
var remaining_clips: int = 1
var spawn_position: Vector3 = Vector3.ZERO
var speed_multiplier: float = 1.0

var rig: CutoutRig = null
var _registry: LightZoneRegistry = null
var _flap_stun_timer: float = 0.0
var _lit_linger_timer: float = 0.0
var _weave_phase: float = 0.0


func _init() -> void:
	collision_layer = GameConstants.LAYER_ENEMIES
	collision_mask = GameConstants.LAYER_WORLD
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.30
	cap.height = 0.85
	cs.shape = cap
	cs.position = Vector3(0.0, 0.42, 0.0)
	add_child(cs)
	rig = CutoutRig.new()
	rig.configure_world_height(AssetManifest.get_enemy_frames("tinta", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT * 0.90, 4.0)
	add_child(rig)


func setup(pos: Vector3, registry: LightZoneRegistry) -> void:
	spawn_position = pos
	_registry = registry
	reset_to_spawn()


func reset_to_spawn() -> void:
	state = State.SHADOW_AGGRO
	remaining_clips = 1
	speed_multiplier = 1.0
	_flap_stun_timer = 0.0
	_lit_linger_timer = 0.0
	_weave_phase = 0.0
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
		# Blooms into a fluttering colorful butterfly hovering slightly
		_weave_phase += delta * 3.5
		if rig != null:
			rig.position.y = 0.25 + sin(_weave_phase) * 0.14
		return

	_flap_stun_timer = maxf(0.0, _flap_stun_timer - delta)
	var is_lit := _registry != null and _registry.is_body_lit(self)
	if is_lit:
		_lit_linger_timer = 1.3
	else:
		_lit_linger_timer = maxf(0.0, _lit_linger_timer - delta)
	var next_state := State.LIT_STUNNED if (is_lit or _flap_stun_timer > 0.0 or _lit_linger_timer > 0.0) else State.SHADOW_AGGRO
	if next_state != state:
		state = next_state
		_refresh_visuals()

	if state == State.LIT_STUNNED:
		velocity.x = move_toward(velocity.x, 0.0, 12.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, 12.0 * delta)
	else:
		_weave_phase += delta * 3.0
		var target := _nearest_player(players)
		if target != null:
			var tp := target.global_position if target.is_inside_tree() else target.position
			var diff := Vector3(tp.x - cur_pos.x, 0.0, tp.z - cur_pos.z)
			var dist := diff.length()
			if dist > 0.1:
				var d := diff / dist
				var side := Vector3(-d.z, 0.0, d.x) * sin(_weave_phase) * 0.45
				var steer := (d + side).normalized()
				velocity.x = move_toward(velocity.x, steer.x * GameConstants.TINTA_SPEED * speed_multiplier, 15.0 * delta)
				velocity.z = move_toward(velocity.z, steer.z * GameConstants.TINTA_SPEED * speed_multiplier, 15.0 * delta)
				if rig != null:
					rig.set_facing_x(d.x)
				if dist <= 0.92 and absf(tp.y - cur_pos.y) <= 1.0:
					target.apply_damage(1, d * 3.2)

	if is_inside_tree():
		if not is_on_floor():
			velocity.y -= GameConstants.GRAVITY * delta
		move_and_slide()
		if rig != null:
			rig.set_moving(Vector2(velocity.x, velocity.z).length() > 0.2)


func receive_artisanal_hit(_knockback_dir: Vector3) -> bool:
	if state != State.LIT_STUNNED:
		return false
	remaining_clips = 0
	state = State.CALMED
	collision_layer = 0
	velocity = Vector3.ZERO
	_refresh_visuals()
	AudioManager.play_sfx(&"enemy_calm", 0.06, -2.0)
	if rig != null:
		rig.trigger_squash(Vector3(1.22, 1.22, 1.0), 0.25)
	calmed.emit(self)
	return true


func apply_flap_stun(duration: float = GameConstants.FLAP_STUN_DURATION) -> void:
	if state == State.CALMED:
		return
	_flap_stun_timer = maxf(_flap_stun_timer, duration)
	state = State.LIT_STUNNED
	_refresh_visuals()
	AudioManager.play_sfx(&"enemy_stun", 0.08, -3.0)


func set_speed_multiplier(mult: float) -> void:
	speed_multiplier = maxf(0.1, mult)


func _nearest_player(players: Array[PlayerController]) -> PlayerController:
	var cur_pos := global_position if is_inside_tree() else position
	var best: PlayerController = null
	var best_d := INF
	for p: PlayerController in players:
		if p == null or not is_instance_valid(p) or p.is_folded:
			continue
		var pp := p.global_position if p.is_inside_tree() else p.position
		var d := cur_pos.distance_to(pp)
		if d < best_d:
			best_d = d
			best = p
	return best


func _refresh_visuals() -> void:
	if rig == null:
		return
	rig.position.y = 0.0
	if state == State.CALMED:
		rig.configure_world_height(AssetManifest.get_enemy_frames("tinta", "calmed", &"pinza_calmed"), GameConstants.ENEMY_WORLD_HEIGHT * 0.96, 4.0)
		rig.set_tint(Color.WHITE)
	elif state == State.LIT_STUNNED:
		rig.configure_world_height(AssetManifest.get_enemy_frames("tinta", "shadow", &"pinza_stunned"), GameConstants.ENEMY_WORLD_HEIGHT * 0.9, 4.0)
		rig.set_tint(Palette.LAMP_YELLOW.lerp(Color.WHITE, 0.45))
	else:
		rig.configure_world_height(AssetManifest.get_enemy_frames("tinta", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT * 0.9, 4.0)
		rig.set_tint(Color.WHITE)

class_name BotonEnemy
extends CharacterBody3D

enum State { SHADOW_AGGRO, LIT_STUNNED, CALMED }

signal calmed(enemy: BotonEnemy)

var state: State = State.SHADOW_AGGRO
var remaining_clips: int = 2
var spawn_position: Vector3 = Vector3.ZERO
var speed_multiplier: float = 1.0

var rig: CutoutRig = null
var _registry: LightZoneRegistry = null
var _flap_stun_timer: float = 0.0
var _lit_linger_timer: float = 0.0


func _init() -> void:
	collision_layer = GameConstants.LAYER_ENEMIES
	collision_mask = GameConstants.LAYER_WORLD
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.36
	cap.height = 0.92
	cs.shape = cap
	cs.position = Vector3(0.0, 0.46, 0.0)
	add_child(cs)
	rig = CutoutRig.new()
	rig.configure_world_height(AssetManifest.get_enemy_frames("boton", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
	add_child(rig)


func setup(pos: Vector3, registry: LightZoneRegistry) -> void:
	spawn_position = pos
	_registry = registry
	reset_to_spawn()


func reset_to_spawn() -> void:
	state = State.SHADOW_AGGRO
	remaining_clips = 2
	speed_multiplier = 1.0
	_flap_stun_timer = 0.0
	_lit_linger_timer = 0.0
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
		if is_inside_tree():
			if not is_on_floor():
				velocity.y -= GameConstants.GRAVITY * delta
			velocity.x = move_toward(velocity.x, 0.0, 12.0 * delta)
			velocity.z = move_toward(velocity.z, 0.0, 12.0 * delta)
			move_and_slide()
		return

	_flap_stun_timer = maxf(0.0, _flap_stun_timer - delta)
	var is_lit := _registry != null and _registry.is_body_lit(self)
	if is_lit:
		_lit_linger_timer = 1.15
	else:
		_lit_linger_timer = maxf(0.0, _lit_linger_timer - delta)
	var next_state := State.LIT_STUNNED if (is_lit or _flap_stun_timer > 0.0 or _lit_linger_timer > 0.0) else State.SHADOW_AGGRO
	if next_state != state:
		state = next_state
		_refresh_visuals()

	if state == State.LIT_STUNNED:
		velocity.x = move_toward(velocity.x, 0.0, 9.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, 9.0 * delta)
	else:
		var target := _nearest_player(players)
		if target != null:
			var tp := target.global_position if target.is_inside_tree() else target.position
			var diff := Vector3(tp.x - cur_pos.x, 0.0, tp.z - cur_pos.z)
			var dist := diff.length()
			if dist > 0.1:
				var d := diff / dist
				velocity.x = move_toward(velocity.x, d.x * GameConstants.BOTON_SPEED * speed_multiplier, 10.0 * delta)
				velocity.z = move_toward(velocity.z, d.z * GameConstants.BOTON_SPEED * speed_multiplier, 10.0 * delta)
				if rig != null:
					rig.set_facing_x(d.x)
				if dist <= 1.0 and absf(tp.y - cur_pos.y) <= 1.0:
					target.apply_damage(1, d * 4.5)

	if is_inside_tree():
		if not is_on_floor():
			velocity.y -= GameConstants.GRAVITY * delta
		move_and_slide()
		if rig != null:
			rig.set_moving(Vector2(velocity.x, velocity.z).length() > 0.2)


func receive_artisanal_hit(knockback_dir: Vector3) -> bool:
	if state != State.LIT_STUNNED:
		return false
	remaining_clips = maxi(0, remaining_clips - 1)
	var flat := Vector3(knockback_dir.x, 0.0, knockback_dir.z).normalized()
	velocity.x = flat.x * 2.8
	velocity.z = flat.z * 2.8
	if remaining_clips <= 0:
		state = State.CALMED
		collision_layer = 0
		velocity = Vector3.ZERO
		_refresh_visuals()
		AudioManager.play_sfx(&"enemy_calm", 0.06, -2.0)
		calmed.emit(self)
	else:
		AudioManager.play_sfx(&"attack", 0.08, -3.0)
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
	if state == State.CALMED:
		rig.configure_world_height(AssetManifest.get_enemy_frames("boton", "calmed", &"pinza_calmed"), GameConstants.ENEMY_WORLD_HEIGHT * 0.94, 4.0)
		rig.set_tint(Color.WHITE)
	elif state == State.LIT_STUNNED:
		rig.configure_world_height(AssetManifest.get_enemy_frames("boton", "shadow", &"pinza_stunned"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
		rig.set_tint(Palette.LAMP_YELLOW.lerp(Color.WHITE, 0.45))
	else:
		rig.configure_world_height(AssetManifest.get_enemy_frames("boton", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
		rig.set_tint(Color.WHITE)

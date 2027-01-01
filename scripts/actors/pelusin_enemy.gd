class_name PelusinEnemy
extends CharacterBody3D

enum State { SHADOW_AGGRO, LIT_STUNNED, CALMED }

signal calmed(enemy: PelusinEnemy)
signal blew_out_lamp(lamp: LampSwitch)

var state: State = State.SHADOW_AGGRO
var remaining_clips: int = 2
var spawn_position: Vector3 = Vector3.ZERO
var speed_multiplier: float = 1.0

var rig: CutoutRig = null
var _registry: LightZoneRegistry = null
var _lamps: Array[LampSwitch] = []
var _flap_stun_timer: float = 0.0
var _lit_linger_timer: float = 0.0
var _blow_cooldown: float = 0.0


func _init() -> void:
	collision_layer = GameConstants.LAYER_ENEMIES
	collision_mask = GameConstants.LAYER_WORLD
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.34
	cap.height = 0.9
	cs.shape = cap
	cs.position = Vector3(0.0, 0.45, 0.0)
	add_child(cs)
	rig = CutoutRig.new()
	rig.configure_world_height(AssetManifest.get_enemy_frames("pelusin", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
	add_child(rig)


func setup(pos: Vector3, registry: LightZoneRegistry, lamps: Array[LampSwitch] = []) -> void:
	spawn_position = pos
	_registry = registry
	_lamps = lamps
	reset_to_spawn()


func set_lamps(lamps: Array[LampSwitch]) -> void:
	_lamps = lamps


func reset_to_spawn() -> void:
	state = State.SHADOW_AGGRO
	remaining_clips = 2
	speed_multiplier = 1.0
	_flap_stun_timer = 0.0
	_lit_linger_timer = 0.0
	_blow_cooldown = 1.0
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

	_blow_cooldown = maxf(0.0, _blow_cooldown - delta)
	_flap_stun_timer = maxf(0.0, _flap_stun_timer - delta)
	var is_lit := _registry != null and _registry.is_body_lit(self)
	if is_lit:
		_lit_linger_timer = 1.0
	else:
		_lit_linger_timer = maxf(0.0, _lit_linger_timer - delta)
	var next_state := State.LIT_STUNNED if (is_lit or _flap_stun_timer > 0.0 or _lit_linger_timer > 0.0) else State.SHADOW_AGGRO
	if next_state != state:
		state = next_state
		_refresh_visuals()

	if state == State.LIT_STUNNED:
		# Shy puffball scurries slightly away from players when dazzled
		var flee_target := _nearest_player(players)
		var dir := Vector3.ZERO
		if flee_target != null:
			var tp := flee_target.global_position if flee_target.is_inside_tree() else flee_target.position
			dir = Vector3(cur_pos.x - tp.x, 0.0, cur_pos.z - tp.z)
			if dir.length_squared() > 0.001:
				dir = dir.normalized()
		velocity.x = move_toward(velocity.x, dir.x * GameConstants.PELUSIN_FLEE_SPEED * 0.45, 14.0 * delta)
		velocity.z = move_toward(velocity.z, dir.z * GameConstants.PELUSIN_FLEE_SPEED * 0.45, 14.0 * delta)
	else:
		var lamp_target := _nearest_lit_lamp(cur_pos)
		if lamp_target != null:
			var lp := lamp_target.global_position if lamp_target.is_inside_tree() else lamp_target.position
			var diff := Vector3(lp.x - cur_pos.x, 0.0, lp.z - cur_pos.z)
			var dist := diff.length()
			if dist <= GameConstants.PELUSIN_BLOW_RANGE and _blow_cooldown <= 0.0:
				if lamp_target.extinguish():
					_blow_cooldown = GameConstants.PELUSIN_BLOW_COOLDOWN
					AudioManager.play_sfx(&"lamp_off", 0.08, -2.0)
					if rig != null:
						rig.trigger_squash(Vector3(1.30, 0.78, 1.0), 0.2)
					blew_out_lamp.emit(lamp_target)
			elif dist > 0.1:
				var d := diff / dist
				velocity.x = move_toward(velocity.x, d.x * GameConstants.PELUSIN_SPEED * speed_multiplier, 15.0 * delta)
				velocity.z = move_toward(velocity.z, d.z * GameConstants.PELUSIN_SPEED * speed_multiplier, 15.0 * delta)
				if rig != null:
					rig.set_facing_x(d.x)
		else:
			var p := _nearest_player(players)
			if p != null:
				var tp := p.global_position if p.is_inside_tree() else p.position
				var diff := Vector3(tp.x - cur_pos.x, 0.0, tp.z - cur_pos.z)
				var dist := diff.length()
				if dist > 0.1:
					var d := diff / dist
					velocity.x = move_toward(velocity.x, d.x * GameConstants.PELUSIN_SPEED * speed_multiplier, 14.0 * delta)
					velocity.z = move_toward(velocity.z, d.z * GameConstants.PELUSIN_SPEED * speed_multiplier, 14.0 * delta)
					if dist <= 0.95 and absf(tp.y - cur_pos.y) <= 1.0:
						p.apply_damage(1, d * 3.0)

	if is_inside_tree():
		if not is_on_floor():
			velocity.y -= GameConstants.GRAVITY * delta
		move_and_slide()
		if rig != null:
			rig.set_moving(Vector2(velocity.x, velocity.z).length() > 0.25)


func receive_artisanal_hit(knockback_dir: Vector3) -> bool:
	if state != State.LIT_STUNNED:
		return false
	remaining_clips = maxi(0, remaining_clips - 1)
	var flat := Vector3(knockback_dir.x, 0.0, knockback_dir.z).normalized()
	velocity.x = flat.x * 3.5
	velocity.z = flat.z * 3.5
	if rig != null:
		rig.trigger_squash(Vector3(1.28, 0.72, 1.0), 0.16)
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


func _nearest_lit_lamp(cur_pos: Vector3) -> LampSwitch:
	var best: LampSwitch = null
	var best_d := INF
	for l: LampSwitch in _lamps:
		if l == null or not is_instance_valid(l) or not l.is_lit:
			continue
		var lp := l.global_position if l.is_inside_tree() else l.position
		var d := cur_pos.distance_to(lp)
		if d < best_d:
			best_d = d
			best = l
	return best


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
		rig.configure_world_height(AssetManifest.get_enemy_frames("pelusin", "calmed", &"pinza_calmed"), GameConstants.ENEMY_WORLD_HEIGHT * 0.9, 4.0)
		rig.set_tint(Color.WHITE)
	elif state == State.LIT_STUNNED:
		rig.configure_world_height(AssetManifest.get_enemy_frames("pelusin", "shadow", &"pinza_stunned"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
		rig.set_tint(Palette.LAMP_YELLOW.lerp(Color.WHITE, 0.45))
	else:
		rig.configure_world_height(AssetManifest.get_enemy_frames("pelusin", "shadow", &"pinza_shadow"), GameConstants.ENEMY_WORLD_HEIGHT, 4.0)
		rig.set_tint(Color.WHITE)

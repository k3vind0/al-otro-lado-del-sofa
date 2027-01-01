class_name PlayerController
extends CharacterBody3D

enum CharacterId { PINTA, CLIP, BORRADOR, LUPA }

signal folds_changed(player: PlayerController, folds: int)
signal folded_changed(player: PlayerController, is_folded: bool)
signal emoted(player: PlayerController)
signal fell_and_recovered(player: PlayerController)
signal sticker_swapped(player: PlayerController, sticker_type: int)

@export var player_slot: int = 0
@export var character_id: CharacterId = CharacterId.PINTA

var folds: int = GameConstants.MAX_FOLDS
var is_folded: bool = false
var facing: Vector3 = Vector3.RIGHT
var last_safe_position: Vector3 = Vector3.ZERO
var speed_multiplier: float = 1.0
var active_sticker_type: int = GameConstants.STICKER_SOL
var action_handler: Callable = Callable()

var rig: CutoutRig = null
var _input_source: PlayerInputSource = null
var _coyote_timer: float = 0.0
var _jump_buffer_timer: float = 0.0
var _invuln_timer: float = 0.0
var _emote_cooldown: float = 0.0
var _roll_timer: float = 0.0
var _roll_dir: Vector3 = Vector3.RIGHT
var _action_pose_timer: float = 0.0
var _current_pose: String = ""
var _collision_shape: CollisionShape3D = null


func _init() -> void:
	collision_layer = GameConstants.LAYER_PLAYERS
	collision_mask = GameConstants.LAYER_WORLD
	floor_max_angle = deg_to_rad(46.0)

	_collision_shape = CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.32
	cap.height = 1.0
	_collision_shape.shape = cap
	_collision_shape.position = Vector3(0.0, 0.5, 0.0)
	add_child(_collision_shape)

	rig = CutoutRig.new()
	rig.configure_world_height(
		AssetManifest.get_hero_frames("pinta", "idle", &"pinta_idle"),
		GameConstants.HERO_WORLD_HEIGHT,
		4.0
	)
	add_child(rig)


func setup(slot: int, char_id: CharacterId, input_source: PlayerInputSource, spawn_pos: Vector3) -> void:
	player_slot = slot
	character_id = char_id
	_input_source = input_source
	folds = GameConstants.MAX_FOLDS
	is_folded = false
	facing = Vector3.RIGHT
	speed_multiplier = 1.0
	active_sticker_type = GameConstants.STICKER_SOL
	_coyote_timer = 0.0
	_jump_buffer_timer = 0.0
	_invuln_timer = 0.0
	_emote_cooldown = 0.0
	_roll_timer = 0.0
	_action_pose_timer = 0.0
	_current_pose = ""
	velocity = Vector3.ZERO
	if is_inside_tree():
		global_position = spawn_pos
	else:
		position = spawn_pos
	last_safe_position = spawn_pos
	_refresh_visuals("idle")


func _physics_process(delta: float) -> void:
	var cmd := _input_source.sample() if _input_source != null else InputCommand.new()
	step_physics(delta, cmd)


func step_physics(delta: float, cmd: InputCommand) -> void:
	if _invuln_timer > 0.0:
		_invuln_timer = maxf(0.0, _invuln_timer - delta)
		if rig != null:
			var blink := 0.55 if int(_invuln_timer * 18.0) % 2 == 0 else 1.0
			rig.set_tint(Color(1.0, 1.0, 1.0, blink))
	elif rig != null and not is_folded:
		rig.set_tint(Color.WHITE)

	if _emote_cooldown > 0.0:
		_emote_cooldown = maxf(0.0, _emote_cooldown - delta)
	if _action_pose_timer > 0.0:
		_action_pose_timer = maxf(0.0, _action_pose_timer - delta)

	if is_folded:
		velocity.x = 0.0
		velocity.z = 0.0
		if rig != null:
			rig.set_moving(false)
		_check_fall_recovery()
		if is_inside_tree() and not is_on_floor():
			velocity.y = maxf(velocity.y - GameConstants.GRAVITY * 0.25 * delta, -3.5)
			move_and_slide()
			_check_fall_recovery()
		else:
			velocity.y = 0.0
		return

	if cmd.jump_pressed:
		_jump_buffer_timer = GameConstants.JUMP_BUFFER
	else:
		_jump_buffer_timer = maxf(0.0, _jump_buffer_timer - delta)

	if is_on_floor():
		_coyote_timer = GameConstants.COYOTE_TIME
	else:
		_coyote_timer = maxf(0.0, _coyote_timer - delta)

	var move_dir := Vector3(cmd.move.x, 0.0, cmd.move.y)
	var is_moving := move_dir.length_squared() > 0.0025

	if _roll_timer > 0.0:
		_roll_timer = maxf(0.0, _roll_timer - delta)
		velocity.x = _roll_dir.x * GameConstants.BORRADOR_ROLL_SPEED
		velocity.z = _roll_dir.z * GameConstants.BORRADOR_ROLL_SPEED
		is_moving = true
	else:
		if is_moving:
			move_dir = move_dir.limit_length(1.0)
			facing = move_dir.normalized()
			if rig != null:
				rig.set_facing_x(facing.x)
		var target_speed := GameConstants.MOVE_SPEED * speed_multiplier
		var target_vx := move_dir.x * target_speed if is_moving else 0.0
		var target_vz := move_dir.z * target_speed if is_moving else 0.0
		var rate := GameConstants.ACCEL if is_moving else GameConstants.FRICTION
		velocity.x = move_toward(velocity.x, target_vx, rate * delta)
		velocity.z = move_toward(velocity.z, target_vz, rate * delta)

	if _jump_buffer_timer > 0.0 and _coyote_timer > 0.0:
		velocity.y = GameConstants.JUMP_VELOCITY
		_jump_buffer_timer = 0.0
		_coyote_timer = 0.0
		AudioManager.play_sfx(&"jump", 0.08, -5.0)
		if rig != null:
			rig.trigger_squash(Vector3(0.84, 1.24, 1.0), 0.14)
	elif not is_on_floor():
		velocity.y -= GameConstants.GRAVITY * delta

	var was_airborne := not is_on_floor()
	if is_inside_tree():
		move_and_slide()
	if was_airborne and is_on_floor():
		AudioManager.play_sfx(&"land", 0.08, -8.0)
		if rig != null:
			rig.trigger_squash(Vector3(1.20, 0.80, 1.0), 0.14)

	if rig != null:
		rig.set_moving(is_moving and is_on_floor())
		var want_pose := "action" if _action_pose_timer > 0.0 else ("walk" if is_moving else "idle")
		_refresh_visuals(want_pose)

	_update_last_safe_position()
	_check_fall_recovery()

	if cmd.emote_pressed and _emote_cooldown <= 0.0:
		trigger_emote()

	if not is_folded and action_handler.is_valid():
		action_handler.call(self, cmd)


func start_roll(dir: Vector3, duration: float = GameConstants.BORRADOR_ROLL_DURATION) -> void:
	var flat := Vector3(dir.x, 0.0, dir.z)
	_roll_dir = flat.normalized() if flat.length_squared() > 0.001 else facing
	_roll_timer = duration
	_invuln_timer = maxf(_invuln_timer, duration + 0.1)
	trigger_action_pose(duration)
	if rig != null:
		rig.trigger_squash(Vector3(1.32, 0.72, 1.0), duration)


func is_rolling() -> bool:
	return _roll_timer > 0.0


func trigger_action_pose(duration: float = 0.28) -> void:
	_action_pose_timer = maxf(_action_pose_timer, duration)
	_refresh_visuals("action")


func cycle_sticker() -> int:
	active_sticker_type = GameConstants.STICKER_ESTRELLA if active_sticker_type == GameConstants.STICKER_SOL else GameConstants.STICKER_SOL
	sticker_swapped.emit(self, active_sticker_type)
	return active_sticker_type


func apply_damage(amount: int = 1, knockback: Vector3 = Vector3.ZERO) -> bool:
	if amount <= 0 or is_folded or is_invulnerable():
		return false
	folds = maxi(0, folds - amount)
	_invuln_timer = GameConstants.INVULN_DURATION
	if knockback.length_squared() > 0.001:
		velocity.x = knockback.x
		velocity.z = knockback.z
		velocity.y = maxf(velocity.y, 2.5)
	AudioManager.play_sfx(&"player_hurt", 0.08, -2.0)
	if rig != null:
		rig.trigger_squash(Vector3(1.28, 0.72, 1.0), 0.18)
	folds_changed.emit(self, folds)
	if folds <= 0:
		is_folded = true
		velocity = Vector3.ZERO
		_roll_timer = 0.0
		_refresh_visuals("plane")
		folded_changed.emit(self, true)
	return true


func revive() -> void:
	if not is_folded:
		return
	is_folded = false
	folds = GameConstants.REVIVE_FOLDS
	_invuln_timer = GameConstants.INVULN_DURATION
	velocity = Vector3.ZERO
	_current_pose = ""
	_refresh_visuals("idle")
	AudioManager.play_sfx(&"paper_revive", 0.05, -2.0)
	if rig != null:
		rig.trigger_squash(Vector3(0.85, 1.25, 1.0), 0.2)
	folds_changed.emit(self, folds)
	folded_changed.emit(self, false)


func reset_for_spawn(pos: Vector3) -> void:
	is_folded = false
	folds = GameConstants.MAX_FOLDS
	speed_multiplier = 1.0
	_invuln_timer = 0.0
	_coyote_timer = 0.0
	_jump_buffer_timer = 0.0
	_emote_cooldown = 0.0
	_roll_timer = 0.0
	_action_pose_timer = 0.0
	_current_pose = ""
	velocity = Vector3.ZERO
	if is_inside_tree():
		global_position = pos
	else:
		position = pos
	last_safe_position = pos
	_refresh_visuals("idle")
	if rig != null:
		rig.set_tint(Color.WHITE)
	folds_changed.emit(self, folds)
	folded_changed.emit(self, false)


func set_speed_multiplier(mult: float) -> void:
	speed_multiplier = maxf(0.1, mult)


func is_invulnerable() -> bool:
	return is_folded or _invuln_timer > 0.0 or _roll_timer > 0.0


func trigger_emote() -> void:
	_emote_cooldown = GameConstants.EMOTE_COOLDOWN
	if rig != null:
		rig.trigger_squash(Vector3(1.18, 1.22, 1.0), 0.22)
	emoted.emit(self)


func _update_last_safe_position() -> void:
	if is_folded or not is_on_floor():
		return
	var found_floor := false
	var touched_foldable := false
	for idx in get_slide_collision_count():
		var col := get_slide_collision(idx)
		if col == null or col.get_normal().y <= 0.7:
			continue
		found_floor = true
		var collider := col.get_collider()
		if collider is Node and (collider as Node).is_in_group("foldable_surface"):
			touched_foldable = true
	if found_floor and not touched_foldable:
		last_safe_position = global_position if is_inside_tree() else position


func _check_fall_recovery() -> void:
	var cur_pos := global_position if is_inside_tree() else position
	if cur_pos.y >= GameConstants.FALL_LIMIT_Y:
		return
	if is_inside_tree():
		global_position = last_safe_position
	else:
		position = last_safe_position
	velocity = Vector3.ZERO
	if not is_folded:
		folds = maxi(0, folds - 1)
		_invuln_timer = GameConstants.INVULN_DURATION
		AudioManager.play_sfx(&"player_hurt", 0.08, -2.0)
		folds_changed.emit(self, folds)
		if folds <= 0:
			is_folded = true
			_refresh_visuals("plane")
			folded_changed.emit(self, true)
	fell_and_recovered.emit(self)


func _refresh_visuals(pose: String) -> void:
	if rig == null:
		return
	var want := "plane" if is_folded else pose
	if want == _current_pose:
		return
	_current_pose = want
	var key := AssetManifest.hero_key(int(character_id))
	var fallback: StringName = &"paper_plane" if is_folded else (&"clip_idle" if character_id == CharacterId.CLIP else &"pinta_idle")
	var frames := AssetManifest.get_hero_frames(key, want, fallback)
	var h := GameConstants.HERO_WORLD_HEIGHT * (0.68 if is_folded else 1.0)
	rig.configure_world_height(frames, h, 4.0)
	if is_folded:
		rig.set_tint(Palette.CREAM_PAPER)
	else:
		rig.set_tint(Color.WHITE)

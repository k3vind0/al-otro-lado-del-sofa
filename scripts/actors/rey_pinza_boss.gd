class_name ReyPinzaBoss
extends CharacterBody3D

enum State { SHADOW_AGGRO, LIT_STUNNED, CALMED }

signal calmed(boss: ReyPinzaBoss)
signal phase_changed(remaining_broches: int)
signal line_requested(speaker: String, text: String, target: Node3D)

var state: State = State.SHADOW_AGGRO
var remaining_clips: int = GameConstants.REY_PINZA_MAX_BROCHES
var max_clips: int = GameConstants.REY_PINZA_MAX_BROCHES
var spawn_position: Vector3 = Vector3.ZERO
var speed_multiplier: float = 1.0

var rig: CutoutRig = null
var _registry: LightZoneRegistry = null
var _flap_stun_timer: float = 0.0
var _lit_linger_timer: float = 0.0
var _wave_timer: float = 2.6
var _active_wave_radius: float = -1.0
var _wave_mesh: MeshInstance3D = null
var _hit_cd: float = 0.0


func _init() -> void:
	collision_layer = GameConstants.LAYER_ENEMIES
	collision_mask = GameConstants.LAYER_WORLD
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.72
	cap.height = 1.9
	cs.shape = cap
	cs.position = Vector3(0.0, 0.95, 0.0)
	add_child(cs)

	rig = CutoutRig.new()
	rig.configure_world_height(AssetManifest.get_boss_frames("rey_pinza", "idle", &"pinza_shadow"), GameConstants.BOSS_WORLD_HEIGHT, 4.0)
	add_child(rig)

	_wave_mesh = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.85
	torus.outer_radius = 1.0
	torus.rings = 24
	torus.ring_segments = 8
	_wave_mesh.mesh = torus
	var wmat := StandardMaterial3D.new()
	wmat.albedo_color = Palette.PINTA_CORAL
	wmat.emission_enabled = true
	wmat.emission = Palette.TERRACOTTA
	wmat.emission_energy_multiplier = 1.1
	wmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_wave_mesh.material_override = wmat
	_wave_mesh.position = Vector3(0.0, 0.14, 0.0)
	_wave_mesh.visible = false
	add_child(_wave_mesh)


func setup(pos: Vector3, registry: LightZoneRegistry) -> void:
	spawn_position = pos
	_registry = registry
	reset_to_spawn()


func reset_to_spawn() -> void:
	state = State.SHADOW_AGGRO
	remaining_clips = GameConstants.REY_PINZA_MAX_BROCHES
	speed_multiplier = 1.0
	_flap_stun_timer = 0.0
	_lit_linger_timer = 0.0
	_wave_timer = 2.6
	_active_wave_radius = -1.0
	_hit_cd = 0.0
	if _wave_mesh != null:
		_wave_mesh.visible = false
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
		if _wave_mesh != null:
			_wave_mesh.visible = false
		return

	_hit_cd = maxf(0.0, _hit_cd - delta)
	_flap_stun_timer = maxf(0.0, _flap_stun_timer - delta)
	var is_lit := _registry != null and _registry.is_body_lit(self)
	if is_lit:
		_lit_linger_timer = 1.6
	else:
		_lit_linger_timer = maxf(0.0, _lit_linger_timer - delta)

	var next_state := State.LIT_STUNNED if (is_lit or _flap_stun_timer > 0.0 or _lit_linger_timer > 0.0) else State.SHADOW_AGGRO
	if next_state != state:
		state = next_state
		_refresh_visuals()
		if state == State.LIT_STUNNED:
			AudioManager.play_sfx(&"enemy_stun", 0.06, -1.0)
			line_requested.emit(UiStrings.BOSS_PINZA_NAME, UiStrings.BUBBLE_CAP2_STUN, self)

	# Sock shockwave ring (jumpable!)
	if _active_wave_radius >= 0.0:
		_active_wave_radius += GameConstants.REY_PINZA_WAVE_SPEED * delta
		if _wave_mesh != null:
			_wave_mesh.visible = true
			_wave_mesh.scale = Vector3(_active_wave_radius, 1.0, _active_wave_radius)
		for p: PlayerController in players:
			if p == null or not is_instance_valid(p) or p.is_folded:
				continue
			var pp := p.global_position if p.is_inside_tree() else p.position
			var dist := Vector2(pp.x - cur_pos.x, pp.z - cur_pos.z).length()
			if absf(dist - _active_wave_radius) <= 0.45 and pp.y - cur_pos.y < 0.42:
				var dir := Vector3(pp.x - cur_pos.x, 0.0, pp.z - cur_pos.z).normalized()
				p.apply_damage(1, dir * 4.2)
		if _active_wave_radius > 5.8:
			_active_wave_radius = -1.0
			if _wave_mesh != null:
				_wave_mesh.visible = false

	if state == State.SHADOW_AGGRO:
		_wave_timer -= delta
		if _wave_timer <= 0.0:
			_wave_timer = maxf(2.0, GameConstants.REY_PINZA_WAVE_INTERVAL - float(max_clips - remaining_clips) * 0.45)
			_active_wave_radius = 0.65
			if rig != null:
				rig.trigger_squash(Vector3(1.24, 0.78, 1.0), 0.22)
		var target := _nearest_player(players)
		if target != null:
			var tp := target.global_position if target.is_inside_tree() else target.position
			var diff := Vector3(tp.x - cur_pos.x, 0.0, tp.z - cur_pos.z)
			var dist := diff.length()
			if dist > 0.35:
				var d := diff / dist
				var spd := 1.45 * speed_multiplier
				velocity.x = move_toward(velocity.x, d.x * spd, 10.0 * delta)
				velocity.z = move_toward(velocity.z, d.z * spd, 10.0 * delta)
				if rig != null:
					rig.set_facing_x(d.x)
	else:
		velocity.x = move_toward(velocity.x, 0.0, 12.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, 12.0 * delta)

	if is_inside_tree():
		if not is_on_floor():
			velocity.y -= GameConstants.GRAVITY * delta
		move_and_slide()
		if rig != null:
			rig.set_moving(Vector2(velocity.x, velocity.z).length() > 0.2)


func receive_artisanal_hit(knockback_dir: Vector3) -> bool:
	if state != State.LIT_STUNNED or _hit_cd > 0.0:
		return false
	_hit_cd = 0.55
	remaining_clips = maxi(0, remaining_clips - 1)
	var flat := Vector3(knockback_dir.x, 0.0, knockback_dir.z).normalized()
	velocity.x = flat.x * 2.5
	velocity.z = flat.z * 2.5
	if rig != null:
		rig.trigger_squash(Vector3(1.30, 0.72, 1.0), 0.22)
	phase_changed.emit(remaining_clips)
	if remaining_clips <= 0:
		state = State.CALMED
		collision_layer = 0
		velocity = Vector3.ZERO
		if _wave_mesh != null:
			_wave_mesh.visible = false
		_refresh_visuals()
		AudioManager.play_sfx(&"victory_chime", 0.02, -1.0)
		line_requested.emit(UiStrings.BOSS_PINZA_NAME, UiStrings.BUBBLE_CAP2_CALM, self)
		calmed.emit(self)
	else:
		AudioManager.play_sfx(&"enemy_calm", 0.05, -2.0)
	return true


func apply_flap_stun(duration: float = GameConstants.FLAP_STUN_DURATION) -> void:
	if state == State.CALMED:
		return
	_flap_stun_timer = maxf(_flap_stun_timer, duration)
	if state != State.LIT_STUNNED:
		state = State.LIT_STUNNED
		_refresh_visuals()
		AudioManager.play_sfx(&"enemy_stun", 0.06, -1.0)
		line_requested.emit(UiStrings.BOSS_PINZA_NAME, UiStrings.BUBBLE_CAP2_STUN, self)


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
	match state:
		State.SHADOW_AGGRO:
			rig.configure_world_height(AssetManifest.get_boss_frames("rey_pinza", "idle", &"pinza_shadow"), GameConstants.BOSS_WORLD_HEIGHT, 4.0)
			rig.set_tint(Color.WHITE)
		State.LIT_STUNNED:
			rig.configure_world_height(AssetManifest.get_boss_frames("rey_pinza", "dizzy", &"pinza_stunned"), GameConstants.BOSS_WORLD_HEIGHT, 4.0)
			rig.set_tint(Palette.LAMP_YELLOW.lerp(Color.WHITE, 0.45))
		State.CALMED:
			rig.configure_world_height(AssetManifest.get_boss_frames("rey_pinza", "calmed", &"pinza_calmed"), GameConstants.BOSS_WORLD_HEIGHT * 0.94, 4.0)
			rig.set_tint(Color.WHITE)

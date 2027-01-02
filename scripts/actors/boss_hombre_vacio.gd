class_name BossHombreVacio
extends EnemyBase3D
## Centerpiece 3-phase boss: El Hombre Vacío.
## Phase 1 (100-66%): Void Dash Slash + 10-orb Ring of the Hollow.
## Phase 2 (66-33%): Summons 2 Acechadores + Twin Spiral Barrage + Shadow Pillar Eruptions.
## Phase 3 (33-0%): Arena dims + Triple Void Blink Slash + Staggered Abyssal Rings + Pillar Storm.

signal phase_changed(phase: int, whisper_text: String)
signal summon_adds_requested(positions: Array[Vector3])
signal boss_defeated(drop_pos: Vector3)
signal hp_updated(hp_val: float, max_hp_val: float)
signal arena_mood_requested(phase: int)

enum BossAction { STALK, DASH_TELEGRAPH, DASH, SPIRAL, PILLARS, RINGS, RECOVER }

var current_phase: int = 1
var arena_center: Vector3 = Vector3(0.0, 0.0, -126.0)
var arena_radius: float = 12.2

var _action: BossAction = BossAction.STALK
var _action_timer: float = 1.4
var _pattern_idx: int = 0
var _dash_dir: Vector3 = Vector3(0.0, 0.0, 1.0)
var _dash_chain_left: int = 0
var _spiral_angle: float = 0.0
var _spiral_tick: float = 0.0
var _ring_waves_left: int = 0
var _ring_wave_timer: float = 0.0
var _telegraph_disc: MeshInstance3D = null
var _core_light: OmniLight3D = null
var _phase_2_triggered: bool = false
var _phase_3_triggered: bool = false
var _defeat_handled: bool = false


func _init() -> void:
	enemy_id = "hombre_vacio"
	display_name = StringsEs.BOSS_NAME
	glb_path = "res://assets/models/chars/boss_hombre_vacio.glb"
	max_hp = 680.0
	move_speed = 3.8
	contact_damage = 1
	attack_range = 14.0
	gold_drop_min = 12
	gold_drop_max = 18
	shard_drop_chance = 0.0  # Boss grants guaranteed 25 shards directly!
	heart_drop_chance = 0.0
	knockback_resist = 0.92
	is_boss = true
	is_hovering = true
	accent_color = V2Constants.COLOR_VOID_VIOLET


func _ready() -> void:
	super._ready()
	_core_light = OmniLight3D.new()
	_core_light.name = "VoidCoreLight"
	_core_light.position = Vector3(0.0, 1.9, -0.15)
	_core_light.light_color = Color(0.76, 0.60, 1.0, 1.0)
	_core_light.light_energy = 2.8
	_core_light.omni_range = 9.0
	_core_light.shadow_enabled = false
	add_child(_core_light)

	hp_updated.emit(hp, max_hp)
	phase_changed.emit(1, StringsEs.BOSS_WHISPER_P1)
	arena_mood_requested.emit(1)
	V2Constants.play_sfx(self, "sfx_boss_roar")


func set_arena_bounds(center: Vector3, radius: float = 12.2) -> void:
	arena_center = center
	arena_radius = maxf(6.0, radius)


func take_damage(amount: float, hit_dir: Vector3 = Vector3.ZERO, knockback: float = 4.0, is_crit: bool = false) -> void:
	super.take_damage(amount, hit_dir, knockback, is_crit)
	hp_updated.emit(hp, max_hp)
	_check_phase_transitions()


func _check_phase_transitions() -> void:
	if not _alive:
		return
	var ratio: float = hp / maxf(1.0, max_hp)
	if not _phase_2_triggered and ratio <= 0.66:
		_phase_2_triggered = true
		current_phase = 2
		V2Constants.play_sfx(self, "sfx_boss_roar")
		V2Constants.add_camera_trauma(self, 0.55)
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.8, 10.5, V2Constants.COLOR_VOID_VIOLET, 0.6, 0.25)
		if _core_light != null:
			_core_light.light_energy = 4.2
		phase_changed.emit(2, StringsEs.BOSS_WHISPER_P2)
		arena_mood_requested.emit(2)
		_request_phase_2_adds()
		_action = BossAction.RECOVER
		_action_timer = 0.75
	elif not _phase_3_triggered and ratio <= 0.33:
		_phase_3_triggered = true
		current_phase = 3
		V2Constants.play_sfx(self, "sfx_boss_roar")
		V2Constants.add_camera_trauma(self, 0.75)
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.8, 13.0, Color(0.90, 0.78, 1.0), 0.7, 0.25)
		if _core_light != null:
			_core_light.light_color = Color(0.94, 0.84, 1.0)
			_core_light.light_energy = 6.2
			_core_light.omni_range = 14.0
		phase_changed.emit(3, StringsEs.BOSS_WHISPER_P3)
		arena_mood_requested.emit(3)
		_action = BossAction.RECOVER
		_action_timer = 0.65


func _request_phase_2_adds() -> void:
	var adds: Array[Vector3] = [
		arena_center + Vector3(-7.0, 0.05, 4.0),
		arena_center + Vector3(7.0, 0.05, 4.0),
	]
	summon_adds_requested.emit(adds)


func _ai_step(delta: float) -> void:
	_action_timer = maxf(0.0, _action_timer - delta)
	var to_p: Vector3 = _dir_to_player()
	if to_p != Vector3.ZERO and _action != BossAction.DASH:
		_face_direction(to_p, delta, 8.0)

	if _core_light != null:
		var pulse: float = 1.0 + sin(Time.get_ticks_msec() * 0.006 * float(current_phase)) * 0.22
		_core_light.light_energy = (2.8 if current_phase == 1 else (4.2 if current_phase == 2 else 6.0)) * pulse

	match _action:
		BossAction.STALK:
			var speed_boost: float = 1.0 + float(current_phase - 1) * 0.22
			velocity = to_p * (_get_effective_speed() * speed_boost)
			if _action_timer <= 0.0:
				_pick_next_pattern(to_p)
		BossAction.DASH_TELEGRAPH:
			velocity = Vector3.ZERO
			if _action_timer <= 0.0:
				_clear_telegraph()
				_action = BossAction.DASH
				_action_timer = 0.30 if current_phase < 3 else 0.24
				V2Constants.play_sfx(self, "sfx_dodge")
				if rig != null:
					rig.trigger_attack_swing(0.28)
		BossAction.DASH:
			var dash_spd: float = 21.0 if current_phase < 3 else 25.5
			velocity = _dash_dir * dash_spd
			if _action_timer <= 0.0:
				HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 3.0, V2Constants.COLOR_VOID_VIOLET, 0.3, 0.2)
				V2Constants.play_sfx(self, "sfx_boss_slam")
				if _dash_chain_left > 0:
					_dash_chain_left -= 1
					_start_dash_telegraph(_dir_to_player(), true)
				else:
					_action = BossAction.RECOVER
					_action_timer = 0.72 if current_phase < 3 else 0.50
		BossAction.SPIRAL:
			velocity = Vector3.ZERO
			_spiral_tick -= delta
			if _spiral_tick <= 0.0:
				_spiral_tick = 0.13 if current_phase == 2 else 0.10
				_spiral_angle += 0.38
				for arm: int in 2:
					var ang: float = _spiral_angle + float(arm) * PI
					var d := Vector3(cos(ang), 0.0, sin(ang))
					_fire_enemy_projectile(d, 10.2, 1, Color(0.80, 0.62, 1.0), 0.0, 1.08, 3.6)
			if _action_timer <= 0.0:
				_action = BossAction.RECOVER
				_action_timer = 0.85
		BossAction.RINGS:
			velocity = Vector3.ZERO
			_ring_wave_timer -= delta
			if _ring_wave_timer <= 0.0 and _ring_waves_left > 0:
				_fire_void_ring(10 if current_phase == 1 else 14, float(_ring_waves_left) * 0.22)
				_ring_waves_left -= 1
				_ring_wave_timer = 0.65
			if _ring_waves_left <= 0 and _action_timer <= 0.0:
				_action = BossAction.RECOVER
				_action_timer = 0.90 if current_phase < 3 else 0.62
		BossAction.PILLARS:
			velocity = Vector3.ZERO
			if _action_timer <= 0.0:
				_action = BossAction.RECOVER
				_action_timer = 0.95
		BossAction.RECOVER:
			velocity = Vector3.ZERO
			if _action_timer <= 0.0:
				_action = BossAction.STALK
				_action_timer = 1.05 if current_phase == 1 else (0.78 if current_phase == 2 else 0.55)

	# Keep boss within sanctum bounds
	var flat_offset := Vector3(global_position.x - arena_center.x, 0.0, global_position.z - arena_center.z)
	if flat_offset.length() > arena_radius:
		var clamped: Vector3 = arena_center + flat_offset.normalized() * arena_radius
		global_position.x = clamped.x
		global_position.z = clamped.z


func _pick_next_pattern(to_p: Vector3) -> void:
	_pattern_idx += 1
	if current_phase == 1:
		if _pattern_idx % 2 == 1:
			_dash_chain_left = 0
			_start_dash_telegraph(to_p, false)
		else:
			_start_rings(1)
	elif current_phase == 2:
		var mod: int = _pattern_idx % 3
		if mod == 0:
			_start_spiral(2.6)
		elif mod == 1:
			_start_shadow_pillars(3)
		else:
			_dash_chain_left = 1
			_start_dash_telegraph(to_p, false)
	else:
		var mod3: int = _pattern_idx % 3
		if mod3 == 0:
			_dash_chain_left = 2  # Triple Void Blink Slash!
			_start_dash_telegraph(to_p, true)
		elif mod3 == 1:
			_start_rings(2)
		else:
			_start_shadow_pillars(4)


func _start_dash_telegraph(dir: Vector3, fast: bool) -> void:
	_action = BossAction.DASH_TELEGRAPH
	_action_timer = 0.34 if fast else 0.58
	_dash_dir = dir.normalized() if dir.length_squared() > 0.001 else Vector3(0.0, 0.0, 1.0)
	_telegraph_disc = HitFlashFX.create_telegraph_disc(self, global_position + _dash_dir * 3.0, 1.85, V2Constants.COLOR_VOID_VIOLET, _action_timer)


func _start_spiral(duration: float) -> void:
	_action = BossAction.SPIRAL
	_action_timer = duration
	_spiral_tick = 0.0


func _start_rings(waves: int) -> void:
	_action = BossAction.RINGS
	_ring_waves_left = waves
	_ring_wave_timer = 0.0
	_action_timer = float(waves) * 0.65 + 0.35


func _fire_void_ring(count: int, offset_rad: float) -> void:
	V2Constants.play_sfx(self, "sfx_boss_slam")
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.6, 5.2, V2Constants.COLOR_VOID_VIOLET, 0.45, 0.45)
	for i: int in count:
		var ang: float = offset_rad + (TAU / float(count)) * float(i)
		var dir := Vector3(cos(ang), 0.0, sin(ang))
		_fire_enemy_projectile(dir, 9.6 if current_phase < 3 else 11.2, 1, Color(0.84, 0.72, 1.0), 0.0, 1.15, 3.8)


func _start_shadow_pillars(count: int) -> void:
	_action = BossAction.PILLARS
	_action_timer = 1.25
	var base_pos: Vector3 = target_player.global_position if target_player != null else arena_center
	for i: int in count:
		var offset := Vector3.ZERO
		if i > 0:
			var ang: float = (TAU / float(maxi(1, count - 1))) * float(i) + randf_range(-0.3, 0.3)
			offset = Vector3(cos(ang), 0.0, sin(ang)) * randf_range(2.8, 4.8)
		var target_pos: Vector3 = base_pos + offset
		target_pos.y = 0.05
		_spawn_shadow_pillar(target_pos, 0.78 + float(i) * 0.12)


func _spawn_shadow_pillar(world_pos: Vector3, delay: float) -> void:
	var disc: MeshInstance3D = HitFlashFX.create_telegraph_disc(self, world_pos, 2.0, Color(0.76, 0.48, 1.0), delay)
	await get_tree().create_timer(delay).timeout
	if is_instance_valid(disc):
		disc.queue_free()
	if not is_inside_tree() or not _alive:
		return

	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node != null:
		var pillar := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 1.35
		cyl.bottom_radius = 1.85
		cyl.height = 8.5
		pillar.mesh = cyl
		var pmat := StandardMaterial3D.new()
		pmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		pmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		pmat.albedo_color = Color(0.72, 0.46, 1.0, 0.75)
		pmat.emission_enabled = true
		pmat.emission = V2Constants.COLOR_VOID_VIOLET
		pmat.emission_energy_multiplier = 3.0
		pillar.material_override = pmat
		parent_node.add_child(pillar)
		pillar.global_position = Vector3(world_pos.x, 4.2, world_pos.z)
		var tw: Tween = pillar.create_tween()
		tw.set_parallel(true)
		tw.tween_property(pillar, "scale", Vector3(0.2, 1.15, 0.2), 0.36)
		tw.tween_property(pmat, "albedo_color:a", 0.0, 0.36)
		tw.set_parallel(false)
		tw.tween_callback(pillar.queue_free)

	V2Constants.play_sfx(self, "sfx_boss_slam")
	V2Constants.add_camera_trauma(self, 0.32)
	HitFlashFX.spawn_shockwave_ring(self, world_pos, 0.4, 2.6, V2Constants.COLOR_VOID_VIOLET, 0.35, 0.14)
	if target_player != null and is_instance_valid(target_player):
		var d: float = Vector2(target_player.global_position.x - world_pos.x, target_player.global_position.z - world_pos.z).length()
		if d <= 2.1 and target_player.global_position.y < 0.78 and target_player.has_method("take_damage"):
			target_player.call("take_damage", 1, world_pos)


func _die() -> void:
	if _defeat_handled:
		return
	_defeat_handled = true
	_clear_telegraph()
	_alive = false
	remove_from_group(V2Constants.GROUP_ENEMIES)
	remove_from_group(V2Constants.GROUP_BOSS)
	set_deferred("collision_layer", 0)
	set_deferred("collision_mask", 0)

	var rs: Node = V2Constants.find_run_state(self)
	if rs != null:
		rs.set("boss_defeated", true)
		if rs.has_method("add_shards_earned"):
			rs.call("add_shards_earned", V2Constants.BOSS_SHARD_REWARD)
		if rs.has_method("record_enemy_kill"):
			rs.call("record_enemy_kill")
		else:
			rs.set("enemies_killed", int(rs.get("enemies_killed")) + 1)

	# Clear remaining enemy projectiles for clean celebratory drop
	var tree: SceneTree = get_tree()
	if tree != null:
		for p: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMY_PROJ):
			if p is Projectile3D and is_instance_valid(p):
				(p as Projectile3D).clear_enemy_projectile()

	V2Constants.play_sfx(self, "sfx_boss_roar")
	V2Constants.add_camera_trauma(self, 0.85)
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.8, 15.0, V2Constants.COLOR_VOID_VIOLET, 0.85, 0.5)
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 1.5, 0.0), V2Constants.COLOR_VOID_VIOLET, 40, 8.0)

	var drop_pos := Vector3(global_position.x, 0.05, global_position.z)
	_spawn_legendary_drop(drop_pos)
	phase_changed.emit(0, StringsEs.BOSS_WHISPER_DEFEAT)
	boss_defeated.emit(drop_pos)
	enemy_died.emit(self, global_position)

	if rig != null:
		rig.play_death_collapse(0.9)
	await get_tree().create_timer(1.0).timeout
	if is_inside_tree():
		queue_free()


func _spawn_legendary_drop(drop_pos: Vector3) -> void:
	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node == null:
		return
	var pickup := WeaponPickup3D.new()
	pickup.weapon_id = "revolver_vacio"
	pickup.tier = 1
	parent_node.add_child(pickup)
	pickup.global_position = drop_pos


func _clear_telegraph() -> void:
	if _telegraph_disc != null and is_instance_valid(_telegraph_disc):
		_telegraph_disc.queue_free()
		_telegraph_disc = null


func _exit_tree() -> void:
	_clear_telegraph()
	HitFlashFX.reset_hit_stop()

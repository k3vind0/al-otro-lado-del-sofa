class_name Player3D
extends CharacterBody3D
## Responsive 3D action-roguelike player (v3):
## - Real parabolic Jump (Espacio) with coyote time & jump buffer + strict Y>=0 clamp
## - Separate tactical horizontal Dash (Shift) with i-frames, dash-lean & ghost afterimages
## - Zero Engine.time_scale freeze on Ultimates (Nilo slows ONLY enemies & enemy projectiles!)
## - All 8 Pactos del Eco relic synergies + Statue Blessing Ult hooks + 9 weapons.

signal weapon_fired(weapon_id: String, muzzle_pos: Vector3, dir: Vector3)
signal hero_changed(hero_id: String)
signal ult_activated(hero_id: String, ult_name: String)
signal player_damaged(result: Dictionary)
signal player_died
signal interact_requested
signal shield_regenerated(new_shield: int)
signal dodge_started(dir: Vector3)
signal jumped
signal landed(impact_vy: float)

@export var input_enabled: bool = true
@export var allow_combat_in_lobby: bool = true

var rig: ArticulatedRig = null
var hero_id: String = "nilo"
var aim_world_point: Vector3 = Vector3(0.0, 0.0, -5.0)
var aim_direction: Vector3 = Vector3(0.0, 0.0, -1.0)
var use_explicit_aim: bool = false

var _run_state_override: RunStateNode = null
var _fire_cooldown: float = 0.0
var _dodge_timer: float = 0.0
var _dodge_cooldown: float = 0.0
var _dodge_dir: Vector3 = Vector3(0.0, 0.0, -1.0)
var _iframe_timer: float = 0.0
var _time_since_damage: float = 0.0
var _shield_regen_accum: float = 0.0
var _dead: bool = false

# Jump physics state (coyote time + input buffer + landing detection)
var _was_grounded: bool = true
var _coyote_timer: float = 0.0
var _jump_buffer_timer: float = 0.0
var _last_air_vy: float = 0.0

# Active ultimate buff states
var _solar_overcharge_timer: float = 0.0
var _solar_aura_ring: MeshInstance3D = null
var _active_dome_node: Node3D = null
var _active_turret_node: Node3D = null
var _lantern_light: OmniLight3D = null
var _shield_bubble: MeshInstance3D = null
var _afterimage_timer: float = 0.0


func set_run_state(rs: RunStateNode) -> void:
	if _run_state_override != null:
		if _run_state_override.weapons_changed.is_connected(_on_weapons_changed):
			_run_state_override.weapons_changed.disconnect(_on_weapons_changed)
	_run_state_override = rs
	if _run_state_override != null:
		if not _run_state_override.weapons_changed.is_connected(_on_weapons_changed):
			_run_state_override.weapons_changed.connect(_on_weapons_changed)
		switch_hero(_run_state_override.hero_id)
		if rig != null:
			rig.equip_weapon(_run_state_override.get_active_weapon_id())


func get_run_state() -> RunStateNode:
	if _run_state_override != null and is_instance_valid(_run_state_override):
		return _run_state_override
	var node: Node = V2Constants.find_run_state(self)
	if node is RunStateNode:
		return node as RunStateNode
	return null


func _ready() -> void:
	add_to_group(V2Constants.GROUP_PLAYER)
	add_to_group(V2Constants.GROUP_DAMAGEABLE)
	collision_layer = V2Constants.LAYER_PLAYER
	collision_mask = V2Constants.LAYER_WORLD | V2Constants.LAYER_ENEMY
	floor_max_angle = deg_to_rad(52.0)

	_build_collision_and_visuals()

	var rs: RunStateNode = get_run_state()
	if rs != null:
		if not rs.weapons_changed.is_connected(_on_weapons_changed):
			rs.weapons_changed.connect(_on_weapons_changed)
		hero_id = rs.hero_id if HeroDB.has_hero(rs.hero_id) else "nilo"
		switch_hero(hero_id)
		rig.equip_weapon(rs.get_active_weapon_id())
	else:
		switch_hero(hero_id)
		rig.equip_weapon("pistola_chispa")


func _exit_tree() -> void:
	# Guarantee scene swaps or freed player never leave Engine.time_scale slowed!
	HitFlashFX.reset_hit_stop()


func _build_collision_and_visuals() -> void:
	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.34
	cap.height = 1.24
	col.shape = cap
	col.position = Vector3(0.0, 0.62, 0.0)
	add_child(col)

	rig = ArticulatedRig.new()
	rig.name = "Rig"
	add_child(rig)

	_lantern_light = OmniLight3D.new()
	_lantern_light.name = "HeroLanternLight"
	_lantern_light.position = Vector3(0.0, 1.35, -0.15)
	_lantern_light.light_color = Color(1.0, 0.80, 0.48, 1.0)
	_lantern_light.light_energy = 1.85
	_lantern_light.omni_range = 7.8
	_lantern_light.shadow_enabled = false
	add_child(_lantern_light)

	_shield_bubble = MeshInstance3D.new()
	_shield_bubble.name = "ShieldBubble"
	var sm := SphereMesh.new()
	sm.radius = 0.72
	sm.height = 1.44
	_shield_bubble.mesh = sm
	_shield_bubble.position = Vector3(0.0, 0.68, 0.0)
	var smat := StandardMaterial3D.new()
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.albedo_color = Color(0.35, 0.76, 1.0, 0.0)
	smat.emission_enabled = true
	smat.emission = V2Constants.COLOR_SHIELD_AZURE
	smat.emission_energy_multiplier = 2.0
	_shield_bubble.material_override = smat
	_shield_bubble.visible = false
	add_child(_shield_bubble)


func switch_hero(new_hero_id: String) -> void:
	hero_id = new_hero_id if HeroDB.has_hero(new_hero_id) else "nilo"
	var data: Dictionary = HeroDB.get_hero(hero_id)
	var rs: RunStateNode = get_run_state()
	if rs != null:
		rs.hero_id = hero_id
	if rig != null:
		var glb_path: String = str(data.get("glb_path", ""))
		var accent: Color = data.get("accent_color", Color(0.95, 0.72, 0.25)) as Color
		rig.load_character(glb_path, "human", accent)
		var wid: String = rs.get_active_weapon_id() if rs != null else "pistola_chispa"
		rig.equip_weapon(wid)
	if _lantern_light != null:
		var accent_c: Color = data.get("accent_color", Color(1.0, 0.80, 0.48)) as Color
		_lantern_light.light_color = Color(0.92, 0.84, 0.72).lerp(accent_c, 0.35)
	hero_changed.emit(hero_id)


func _on_weapons_changed(_weapons: Array, _active_idx: int) -> void:
	var rs: RunStateNode = get_run_state()
	if rs != null and rig != null:
		rig.equip_weapon(rs.get_active_weapon_id())


func set_aim_world_point(world_pt: Vector3) -> void:
	aim_world_point = world_pt
	var flat: Vector3 = Vector3(world_pt.x - global_position.x, 0.0, world_pt.z - global_position.z)
	if flat.length_squared() > 0.01:
		aim_direction = flat.normalized()
		use_explicit_aim = true


func is_invulnerable() -> bool:
	return _iframe_timer > 0.0


func is_dodging() -> bool:
	return _dodge_timer > 0.0


func is_grounded() -> bool:
	return is_on_floor() or global_position.y <= V2Constants.PLAYER_GROUND_MIN_Y + 0.03


func is_jumping() -> bool:
	return global_position.y > V2Constants.PLAYER_GROUND_MIN_Y + 0.08 or velocity.y > 0.2


func is_dead() -> bool:
	return _dead


func is_solar_overcharge_active() -> bool:
	return _solar_overcharge_timer > 0.0


func get_active_shield_dome() -> Node3D:
	return _active_dome_node if (_active_dome_node != null and is_instance_valid(_active_dome_node)) else null


func _physics_process(delta: float) -> void:
	if _dead:
		return

	_fire_cooldown = maxf(0.0, _fire_cooldown - delta)
	_dodge_cooldown = maxf(0.0, _dodge_cooldown - delta)
	_iframe_timer = maxf(0.0, _iframe_timer - delta)
	_jump_buffer_timer = maxf(0.0, _jump_buffer_timer - delta)
	_time_since_damage += delta

	if _solar_overcharge_timer > 0.0:
		_solar_overcharge_timer = maxf(0.0, _solar_overcharge_timer - delta)
		if _solar_aura_ring != null and is_instance_valid(_solar_aura_ring):
			_solar_aura_ring.rotate_y(delta * 5.2)
		if _solar_overcharge_timer <= 0.0 and _solar_aura_ring != null and is_instance_valid(_solar_aura_ring):
			_solar_aura_ring.queue_free()
			_solar_aura_ring = null

	_update_shield_regen(delta)

	var grounded_before: bool = is_grounded()
	if grounded_before:
		_coyote_timer = V2Constants.COYOTE_TIME
	else:
		_coyote_timer = maxf(0.0, _coyote_timer - delta)

	if input_enabled:
		if InputMap.has_action("jump") and Input.is_action_just_pressed("jump"):
			_jump_buffer_timer = V2Constants.JUMP_BUFFER_TIME

	if _jump_buffer_timer > 0.0 and _coyote_timer > 0.0:
		_perform_jump()

	var move_input: Vector2 = _read_move_input()
	var move_dir := Vector3(move_input.x, 0.0, move_input.y)
	if move_dir.length_squared() > 1.0:
		move_dir = move_dir.normalized()

	if _dodge_timer > 0.0:
		_dodge_timer = maxf(0.0, _dodge_timer - delta)
		velocity.x = _dodge_dir.x * V2Constants.DODGE_SPEED
		velocity.z = _dodge_dir.z * V2Constants.DODGE_SPEED
		_afterimage_timer += delta
		if _afterimage_timer >= 0.055:
			_afterimage_timer = 0.0
			var accent: Color = HeroDB.get_hero(hero_id).get("accent_color", Color(0.75, 0.80, 0.92)) as Color
			HitFlashFX.spawn_afterimage(self, global_position, accent, 1.15, 0.24)
	else:
		var hero_data: Dictionary = HeroDB.get_hero(hero_id)
		var speed_mult: float = float(hero_data.get("move_speed_mult", 1.0))
		if _solar_overcharge_timer > 0.0:
			speed_mult *= 1.18
		var target_vel := move_dir * V2Constants.PLAYER_MOVE_SPEED * speed_mult
		var accel: float = V2Constants.PLAYER_ACCEL if move_dir.length_squared() > 0.01 else V2Constants.PLAYER_FRICTION
		velocity.x = move_toward(velocity.x, target_vel.x, accel * delta)
		velocity.z = move_toward(velocity.z, target_vel.z, accel * delta)

	# Real parabolic gravity
	if not is_on_floor():
		velocity.y -= V2Constants.GRAVITY * delta
		_last_air_vy = velocity.y
	elif velocity.y < 0.0:
		velocity.y = 0.0

	move_and_slide()

	# STRICT FLOOR CLAMP: player may NEVER sink beneath world floor Y = 0.0!
	if global_position.y < V2Constants.PLAYER_GROUND_MIN_Y:
		global_position.y = V2Constants.PLAYER_GROUND_MIN_Y
		if velocity.y < 0.0:
			_last_air_vy = velocity.y
			velocity.y = 0.0

	var grounded_after: bool = is_grounded()
	if not _was_grounded and grounded_after and _last_air_vy < -2.2:
		_on_landed(_last_air_vy)
		_last_air_vy = 0.0
	_was_grounded = grounded_after

	var look_dir: Vector3 = aim_direction if use_explicit_aim else move_dir
	if look_dir.length_squared() > 0.01:
		var target_yaw: float = atan2(-look_dir.x, -look_dir.z)
		rotation.y = lerp_angle(rotation.y, target_yaw, clampf(delta * 20.0, 0.0, 1.0))

	if rig != null:
		rig.set_airborne(not grounded_after, velocity.y)
		var speed_ratio: float = Vector2(velocity.x, velocity.z).length() / V2Constants.PLAYER_MOVE_SPEED
		rig.update_locomotion(speed_ratio, delta)

	if input_enabled:
		_handle_action_inputs()


func trigger_jump() -> bool:
	if _dead:
		return false
	if is_grounded() or _coyote_timer > 0.0:
		_perform_jump()
		return true
	_jump_buffer_timer = V2Constants.JUMP_BUFFER_TIME
	return false


func _perform_jump() -> void:
	velocity.y = V2Constants.JUMP_VELOCITY
	_coyote_timer = 0.0
	_jump_buffer_timer = 0.0
	_was_grounded = false
	_last_air_vy = velocity.y
	V2Constants.play_sfx(self, "sfx_jump")
	HitFlashFX.spawn_impact_sparks(self, Vector3(global_position.x, maxf(0.05, global_position.y + 0.08), global_position.z), Color(0.84, 0.80, 0.72), 4, 0.45)
	jumped.emit()


func _on_landed(impact_vy: float) -> void:
	var rs: RunStateNode = get_run_state()
	if rs != null and rs.has_relic("salto_sismico"):
		V2Constants.play_sfx(self, "sfx_seismic_land")
		V2Constants.add_camera_trauma(self, 0.34)
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 4.6, V2Constants.COLOR_SOLAR_GOLD, 0.38, 0.12)
		HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.2, 0.0), V2Constants.COLOR_SOLAR_GOLD, 14, 5.2)
		var tree: SceneTree = get_tree()
		if tree != null:
			for e: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
				if e is Node3D and is_instance_valid(e):
					var en: Node3D = e as Node3D
					if global_position.distance_to(en.global_position) <= 4.7:
						var push: Vector3 = en.global_position - global_position
						push.y = 0.0
						if push.length_squared() < 0.001:
							push = Vector3(0.0, 0.0, -1.0)
						if en.has_method("take_damage"):
							en.call("take_damage", 24.0, push.normalized(), 9.0, true)
						if en.has_method("apply_slow"):
							en.call("apply_slow", 0.55, 1.4)
	else:
		V2Constants.play_sfx(self, "sfx_land")
		HitFlashFX.spawn_impact_sparks(self, Vector3(global_position.x, maxf(0.05, global_position.y + 0.06), global_position.z), Color(0.76, 0.72, 0.66), 5, 0.52)
	landed.emit(impact_vy)


func _update_shield_regen(delta: float) -> void:
	var rs: RunStateNode = get_run_state()
	if rs == null:
		return
	if rs.shield >= rs.max_shield:
		_shield_regen_accum = 0.0
		return
	if _time_since_damage >= V2Constants.SHIELD_REGEN_DELAY:
		_shield_regen_accum += delta
		if _shield_regen_accum >= V2Constants.SHIELD_REGEN_INTERVAL:
			_shield_regen_accum -= V2Constants.SHIELD_REGEN_INTERVAL
			if rs.regen_shield(1):
				V2Constants.play_sfx(self, "sfx_shield_regen")
				_pulse_shield_bubble(V2Constants.COLOR_SHIELD_AZURE, 0.35)
				HitFlashFX.spawn_shockwave_ring(self, global_position, 0.3, 1.25, V2Constants.COLOR_SHIELD_AZURE, 0.32, 0.25)
				shield_regenerated.emit(rs.shield)


func _read_move_input() -> Vector2:
	if not input_enabled:
		return Vector2.ZERO
	var x: float = 0.0
	var y: float = 0.0
	if InputMap.has_action("move_right") and Input.is_action_pressed("move_right"):
		x += 1.0
	if InputMap.has_action("move_left") and Input.is_action_pressed("move_left"):
		x -= 1.0
	if InputMap.has_action("move_down") and Input.is_action_pressed("move_down"):
		y += 1.0
	if InputMap.has_action("move_up") and Input.is_action_pressed("move_up"):
		y -= 1.0
	return Vector2(x, y)


func _handle_action_inputs() -> void:
	if InputMap.has_action("dodge") and Input.is_action_just_pressed("dodge"):
		var move_in: Vector2 = _read_move_input()
		var d := Vector3(move_in.x, 0.0, move_in.y)
		trigger_dodge(d if d.length_squared() > 0.01 else aim_direction)

	if InputMap.has_action("interact") and Input.is_action_just_pressed("interact"):
		interact_requested.emit()

	if InputMap.has_action("swap_weapon") and Input.is_action_just_pressed("swap_weapon"):
		swap_to_weapon(-1)
	elif InputMap.has_action("weapon_1") and Input.is_action_just_pressed("weapon_1"):
		swap_to_weapon(0)
	elif InputMap.has_action("weapon_2") and Input.is_action_just_pressed("weapon_2"):
		swap_to_weapon(1)

	if InputMap.has_action("ult") and Input.is_action_just_pressed("ult"):
		trigger_ultimate()

	if allow_combat_in_lobby and InputMap.has_action("fire") and Input.is_action_pressed("fire"):
		fire_active_weapon()


func _unhandled_input(event: InputEvent) -> void:
	if not input_enabled or _dead:
		return
	if event is InputEventMouseButton:
		var mb: InputEventMouseButton = event as InputEventMouseButton
		if mb.pressed and (mb.button_index == MOUSE_BUTTON_WHEEL_UP or mb.button_index == MOUSE_BUTTON_WHEEL_DOWN):
			swap_to_weapon(-1)


func swap_to_weapon(index: int = -1) -> bool:
	var rs: RunStateNode = get_run_state()
	if rs == null:
		return false
	var changed: bool = rs.swap_weapon(index)
	if changed and rig != null:
		rig.equip_weapon(rs.get_active_weapon_id())
		rig.trigger_recoil(0.35)
	return changed


func trigger_dodge(dir: Vector3 = Vector3.ZERO) -> bool:
	if _dead or _dodge_cooldown > 0.0 or _dodge_timer > 0.0:
		return false
	var d := Vector3(dir.x, 0.0, dir.z)
	if d.length_squared() < 0.001:
		d = aim_direction
	_dodge_dir = d.normalized()
	_dodge_timer = V2Constants.DODGE_DURATION
	_iframe_timer = maxf(_iframe_timer, V2Constants.DODGE_IFRAMES)
	_dodge_cooldown = V2Constants.DODGE_COOLDOWN
	V2Constants.play_sfx(self, "sfx_dodge")
	if rig != null:
		rig.trigger_dash_lean(V2Constants.DODGE_DURATION)
	HitFlashFX.spawn_impact_sparks(self, global_position + Vector3(0.0, 0.3, 0.0), Color(0.86, 0.80, 0.72), 6, 0.6)

	var rs: RunStateNode = get_run_state()
	if rs != null and rs.has_relic("paso_fantasma"):
		_drop_shadow_mine(global_position)

	dodge_started.emit(_dodge_dir)
	return true


func _drop_shadow_mine(mine_pos: Vector3) -> void:
	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node == null:
		return
	var mine := MeshInstance3D.new()
	mine.name = "ShadowMine"
	var sph := SphereMesh.new()
	sph.radius = 0.28
	sph.height = 0.36
	mine.mesh = sph
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = V2Constants.COLOR_VOID_VIOLET
	mat.emission_enabled = true
	mat.emission = V2Constants.COLOR_VOID_VIOLET
	mat.emission_energy_multiplier = 2.6
	mine.material_override = mat
	parent_node.add_child(mine)
	mine.global_position = Vector3(mine_pos.x, 0.22, mine_pos.z)

	var disc: MeshInstance3D = HitFlashFX.create_telegraph_disc(self, mine_pos, 2.8, V2Constants.COLOR_VOID_VIOLET, 0.75)
	await get_tree().create_timer(0.75).timeout
	if is_instance_valid(disc):
		disc.queue_free()
	if is_instance_valid(mine):
		var pos_blast: Vector3 = mine.global_position
		mine.queue_free()
		if is_inside_tree():
			HitFlashFX.spawn_shockwave_ring(self, pos_blast, 0.3, 3.0, V2Constants.COLOR_VOID_VIOLET, 0.34, 0.14)
			V2Constants.play_sfx(self, "sfx_barrel_explode")
			for e: Node in get_tree().get_nodes_in_group(V2Constants.GROUP_ENEMIES):
				if e is Node3D and is_instance_valid(e):
					var en: Node3D = e as Node3D
					if pos_blast.distance_to(en.global_position) <= 3.1 and en.has_method("take_damage"):
						en.call("take_damage", 38.0, (en.global_position - pos_blast).normalized(), 6.5, true)


func fire_active_weapon(force_ignore_cooldown: bool = false) -> Array[Projectile3D]:
	var spawned: Array[Projectile3D] = []
	if _dead or _dodge_timer > 0.0:
		return spawned
	if not force_ignore_cooldown and _fire_cooldown > 0.0:
		return spawned

	var rs: RunStateNode = get_run_state()
	var weapon_id: String = rs.get_active_weapon_id() if rs != null else "pistola_chispa"
	var tier: int = rs.get_active_weapon_tier() if rs != null else 1
	var dmg_lvl: int = rs.damage_level if rs != null else 0
	var stats: Dictionary = WeaponDB.compute_scaled_stats(weapon_id, tier, dmg_lvl)

	var fire_rate: float = float(stats.get("fire_rate", 3.0))
	var dmg: float = float(stats.get("damage", 16.0))
	var is_solar: bool = _solar_overcharge_timer > 0.0
	if is_solar:
		fire_rate *= 1.45
		dmg *= 1.35

	_fire_cooldown = 1.0 / maxf(0.2, fire_rate)

	var pellets: int = int(stats.get("pellet_count", 1))
	var spread_deg: float = float(stats.get("spread_deg", 0.0))
	var bounces: int = int(stats.get("bounces", 0))
	var burn_dps: float = 0.0

	# Relic synergies!
	if rs != null:
		if rs.has_relic("eco_dividido"):
			pellets += 1
			spread_deg = maxf(spread_deg, 10.0)
		if rs.has_relic("rebote_runico"):
			bounces += 1
		if rs.has_relic("balas_brasa"):
			burn_dps = 9.0

	var proj_speed: float = float(stats.get("projectile_speed", 24.0))
	var pierce: int = int(stats.get("pierce", 0))
	var exp_r: float = float(stats.get("explosive_radius", 0.0))
	var homing: float = float(stats.get("homing", 0.0))
	var chain_cnt: int = int(stats.get("chain_count", 0))
	var kb: float = float(stats.get("knockback", 3.2))
	var pscale: float = float(stats.get("proj_scale", 1.0))
	var life: float = float(stats.get("proj_lifetime", 1.5))
	var color: Color = V2Constants.COLOR_SOLAR_GOLD if is_solar else (stats.get("color", Color(1.0, 0.78, 0.34)) as Color)
	var mcolor: Color = V2Constants.COLOR_SOLAR_GOLD if is_solar else (stats.get("muzzle_color", color) as Color)
	var sfx: String = str(stats.get("sfx_name", "sfx_pistola"))

	var muzzle: Vector3 = rig.get_muzzle_global_position() if rig != null else global_position + aim_direction * 0.7 + Vector3(0.0, 0.75, 0.0)
	muzzle.y = maxf(0.75, global_position.y + 0.78)
	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()

	for i: int in pellets:
		var angle_rad: float = 0.0
		if pellets > 1:
			var t: float = float(i) / float(pellets - 1) - 0.5
			angle_rad = deg_to_rad(spread_deg * t + randf_range(-1.8, 1.8))
		elif spread_deg > 0.0:
			angle_rad = deg_to_rad(randf_range(-spread_deg * 0.5, spread_deg * 0.5))
		var shot_dir: Vector3 = aim_direction.rotated(Vector3.UP, angle_rad).normalized()

		if parent_node != null:
			var proj := Projectile3D.new()
			proj.configure({
				"is_player": true,
				"direction": shot_dir,
				"speed": proj_speed,
				"damage": dmg,
				"lifetime": life,
				"pierce": pierce,
				"bounces": bounces,
				"explosive_radius": exp_r,
				"homing": homing,
				"chain_count": chain_cnt,
				"burn_dps": burn_dps,
				"knockback": kb,
				"color": color,
				"proj_scale": pscale,
				"weapon_id": weapon_id,
				"is_void_crescent": weapon_id == "revolver_vacio",
				"slow_on_hit": 0.35 if is_solar else 0.0,
				"is_crit": is_solar,
				"source": self,
			})
			parent_node.add_child(proj)
			proj.global_position = muzzle
			spawned.append(proj)

	if rig != null:
		rig.trigger_recoil(1.0 if pellets == 1 else 1.35)
	HitFlashFX.spawn_muzzle_flash(self, muzzle, mcolor, 3.0 if pellets == 1 else 4.2)
	V2Constants.play_sfx(self, sfx)
	V2Constants.add_camera_trauma(self, 0.06 if pellets == 1 else 0.14)
	weapon_fired.emit(weapon_id, muzzle, aim_direction)
	return spawned


func trigger_ultimate() -> bool:
	if _dead:
		return false
	var rs: RunStateNode = get_run_state()
	if rs == null or not rs.consume_ult():
		return false

	# NEVER alter Engine.time_scale inside Ultimates!
	Engine.time_scale = 1.0

	var hero_data: Dictionary = HeroDB.get_hero(hero_id)
	var ult_name: String = str(hero_data.get("ult_name", "Definitiva"))
	var ult_sfx: String = str(hero_data.get("ult_sfx", "sfx_ult_nilo"))
	V2Constants.play_sfx(self, ult_sfx)
	V2Constants.add_camera_trauma(self, 0.50)
	HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 2.2, 0.0), ult_name.to_upper() + "!", hero_data.get("accent_color", V2Constants.COLOR_SOLAR_GOLD) as Color, 1.45)

	match hero_id:
		"nilo":
			_execute_ult_nilo()
		"sera":
			_execute_ult_sera()
		"bram":
			_execute_ult_bram(rs)
		_:
			_execute_ult_nilo()

	# Relic bonus: Sobrecarga Rápida releases an extra arcane nova
	if rs.has_relic("sobrecarga_rapida"):
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 7.2, V2Constants.COLOR_SOLAR_GOLD, 0.42, 0.25)
		var tree_n: SceneTree = get_tree()
		if tree_n != null:
			for e: Node in tree_n.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
				if e is Node3D and is_instance_valid(e):
					var en: Node3D = e as Node3D
					if global_position.distance_to(en.global_position) <= 7.5 and en.has_method("take_damage"):
						en.call("take_damage", 26.0, (en.global_position - global_position).normalized(), 6.0, true)

	# Statue Blessing passive hook
	if not rs.statue_blessing.is_empty():
		_trigger_statue_blessing(rs)

	ult_activated.emit(hero_id, ult_name)
	return true


func _trigger_statue_blessing(rs: RunStateNode) -> void:
	var tree: SceneTree = get_tree()
	if tree == null:
		return
	var parent_node: Node = tree.current_scene if tree.current_scene != null else get_parent()
	match rs.statue_blessing:
		"llamarada_solar":
			for i: int in 8:
				var ang: float = (TAU / 8.0) * float(i)
				var d := Vector3(cos(ang), 0.0, sin(ang))
				if parent_node != null:
					var bolt := Projectile3D.new()
					bolt.configure({"is_player": true, "direction": d, "speed": 22.0, "damage": 24.0, "lifetime": 1.3, "burn_dps": 8.0, "color": V2Constants.COLOR_EMBER_ORANGE, "source": self})
					parent_node.add_child(bolt)
					bolt.global_position = global_position + Vector3(0.0, 0.85, 0.0)
		"egida_eterna":
			rs.regen_shield(2)
			_pulse_shield_bubble(V2Constants.COLOR_SHIELD_AZURE, 0.45)
		"vortice_vacio":
			var hits: int = 0
			for e: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
				if hits >= 4:
					break
				if e is Node3D and is_instance_valid(e):
					var en: Node3D = e as Node3D
					HitFlashFX.spawn_lightning_arc(self, global_position + Vector3(0.0, 1.0, 0.0), en.global_position + Vector3(0.0, 0.9, 0.0), V2Constants.COLOR_LIGHTNING_CYAN, 0.35)
					if en.has_method("take_damage"):
						en.call("take_damage", 32.0, Vector3.ZERO, 4.0, true)
					hits += 1


func _execute_ult_nilo() -> void:
	# Sobrecarga Solar: slows ONLY enemies & enemy projectiles to 30% speed for 5.5s (Nilo runs at 100%+!)
	_solar_overcharge_timer = 5.5
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.6, 13.5, V2Constants.COLOR_SOLAR_GOLD, 0.55, 0.18)
	HitFlashFX.spawn_solar_rays(self, global_position, 8, 6.2, 0.65)
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.9, 0.0), V2Constants.COLOR_SOLAR_GOLD, 26, 7.8)

	var tree: SceneTree = get_tree()
	if tree != null:
		for p: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMY_PROJ):
			if p is Projectile3D and is_instance_valid(p):
				var pd: Projectile3D = p as Projectile3D
				if global_position.distance_to(pd.global_position) <= 10.5:
					pd.clear_enemy_projectile()
				else:
					pd.set_time_slow(0.30, 5.5)
		for e: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
			if e is Node3D and is_instance_valid(e):
				var en: Node3D = e as Node3D
				if en.has_method("set_time_slow"):
					en.call("set_time_slow", 0.30, 5.5)
				elif en.has_method("apply_slow"):
					en.call("apply_slow", 0.70, 5.5)
				if global_position.distance_to(en.global_position) <= 12.5 and en.has_method("take_damage"):
					en.call("take_damage", 20.0, (en.global_position - global_position).normalized(), 5.0, true)

	if _solar_aura_ring != null and is_instance_valid(_solar_aura_ring):
		_solar_aura_ring.queue_free()
	_solar_aura_ring = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 1.09
	torus.outer_radius = 1.15
	torus.rings = 32
	torus.ring_segments = 10
	_solar_aura_ring.mesh = torus
	_solar_aura_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	mat.albedo_color = Color(1.0, 0.82, 0.32, 0.48)
	mat.emission_enabled = true
	mat.emission = V2Constants.COLOR_SOLAR_GOLD
	mat.emission_energy_multiplier = 1.55
	_solar_aura_ring.material_override = mat
	_solar_aura_ring.position = Vector3(0.0, 0.14, 0.0)
	add_child(_solar_aura_ring)


func _execute_ult_sera() -> void:
	var start_pos: Vector3 = global_position
	var dash_dir: Vector3 = aim_direction.normalized()
	var dash_dist: float = 8.5
	_iframe_timer = maxf(_iframe_timer, 0.75)

	var end_pos: Vector3 = start_pos + dash_dir * dash_dist
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(start_pos + Vector3(0.0, 0.6, 0.0), end_pos + Vector3(0.0, 0.6, 0.0))
	q.collision_mask = V2Constants.LAYER_WORLD
	var hit: Dictionary = space.intersect_ray(q)
	if not hit.is_empty():
		var hp: Vector3 = hit.get("position", end_pos) as Vector3
		end_pos = hp - dash_dir * 0.75
	end_pos.y = maxf(V2Constants.PLAYER_GROUND_MIN_Y, start_pos.y)

	# Crimson afterimage ribbon along Sera's blink path
	for k: int in 6:
		var pt: Vector3 = start_pos.lerp(end_pos, float(k) / 5.0)
		HitFlashFX.spawn_afterimage(self, pt, V2Constants.COLOR_BLOOD_CRIMSON, 1.25, 0.42)
	HitFlashFX.spawn_burst_particles(self, start_pos + Vector3(0.0, 0.7, 0.0), V2Constants.COLOR_BLOOD_CRIMSON, 18, 6.2)
	HitFlashFX.spawn_shockwave_ring(self, start_pos, 0.3, 2.8, V2Constants.COLOR_BLOOD_CRIMSON, 0.35, 0.2)

	var rs: RunStateNode = get_run_state()
	var dmg_mult: float = 1.0 + float(rs.damage_level if rs != null else 0) * V2Constants.META_DMG_PER_LEVEL
	var slice_dmg: float = 30.0 * dmg_mult
	var detonate_dmg: float = 55.0 * dmg_mult

	var tree: SceneTree = get_tree()
	if tree != null:
		var seg: Vector3 = end_pos - start_pos
		var seg_len_sq: float = maxf(0.001, seg.length_squared())
		for e: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
			if e is Node3D and is_instance_valid(e):
				var en: Node3D = e as Node3D
				var to_e: Vector3 = en.global_position - start_pos
				var proj_t: float = clampf(to_e.dot(seg) / seg_len_sq, 0.0, 1.0)
				var closest: Vector3 = start_pos + seg * proj_t
				var dist: float = Vector2(en.global_position.x - closest.x, en.global_position.z - closest.z).length()
				if dist <= 2.75:
					if en.has_method("take_damage"):
						en.call("take_damage", slice_dmg, dash_dir, 4.5, true)
					if en.has_method("apply_shadow_mark"):
						en.call("apply_shadow_mark", detonate_dmg, 0.45, self)
					HitFlashFX.spawn_shockwave_ring(self, en.global_position, 0.2, 1.8, V2Constants.COLOR_BLOOD_CRIMSON, 0.4, 0.3)

	global_position = end_pos
	HitFlashFX.spawn_burst_particles(self, end_pos + Vector3(0.0, 0.7, 0.0), V2Constants.COLOR_BLOOD_CRIMSON, 18, 6.2)
	if rig != null:
		rig.trigger_attack_swing(0.32)


func _execute_ult_bram(rs: RunStateNode) -> void:
	rs.restore_full_shield()
	_pulse_shield_bubble(V2Constants.COLOR_RUNE_TEAL, 0.6)
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 4.2, V2Constants.COLOR_RUNE_TEAL, 0.5, 0.14)

	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node == null:
		return

	if _active_dome_node != null and is_instance_valid(_active_dome_node):
		_active_dome_node.queue_free()
	if _active_turret_node != null and is_instance_valid(_active_turret_node):
		_active_turret_node.queue_free()

	var dome := Area3D.new()
	dome.name = "BaluarteRunicoDome"
	dome.add_to_group("shield_dome")
	dome.collision_layer = 0
	dome.collision_mask = V2Constants.LAYER_ENEMY_PROJ
	dome.monitoring = true
	dome.monitorable = true

	var col := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 3.8
	col.shape = sph
	dome.add_child(col)

	var visual := MeshInstance3D.new()
	var vsph := SphereMesh.new()
	vsph.radius = 3.8
	vsph.height = 4.6
	vsph.radial_segments = 24
	vsph.rings = 12
	visual.mesh = vsph
	var dmat := StandardMaterial3D.new()
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	dmat.albedo_color = Color(0.24, 0.86, 0.82, 0.14)
	dmat.emission_enabled = true
	dmat.emission = V2Constants.COLOR_RUNE_TEAL
	dmat.emission_energy_multiplier = 1.4
	visual.material_override = dmat
	dome.add_child(visual)

	var ring := MeshInstance3D.new()
	var rtor := TorusMesh.new()
	rtor.inner_radius = 3.65
	rtor.outer_radius = 3.85
	ring.mesh = rtor
	var rmat := StandardMaterial3D.new()
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rmat.albedo_color = V2Constants.COLOR_RUNE_TEAL
	rmat.emission_enabled = true
	rmat.emission = V2Constants.COLOR_RUNE_TEAL
	rmat.emission_energy_multiplier = 2.6
	ring.material_override = rmat
	ring.position = Vector3(0.0, 0.08, 0.0)
	dome.add_child(ring)

	parent_node.add_child(dome)
	dome.global_position = Vector3(global_position.x, 0.05, global_position.z)
	_active_dome_node = dome

	var turret := Node3D.new()
	turret.name = "BaluarteTurret"
	var base := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.28
	cyl.bottom_radius = 0.42
	cyl.height = 0.55
	base.mesh = cyl
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Color(0.24, 0.26, 0.30)
	bmat.metallic = 0.72
	bmat.roughness = 0.38
	base.material_override = bmat
	base.position = Vector3(0.0, 0.28, 0.0)
	turret.add_child(base)

	var crystal := MeshInstance3D.new()
	var prism := BoxMesh.new()
	prism.size = Vector3(0.32, 0.56, 0.32)
	crystal.mesh = prism
	crystal.rotation_degrees = Vector3(45.0, 45.0, 0.0)
	var cmat := StandardMaterial3D.new()
	cmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	cmat.albedo_color = V2Constants.COLOR_RUNE_TEAL
	cmat.emission_enabled = true
	cmat.emission = V2Constants.COLOR_RUNE_TEAL
	cmat.emission_energy_multiplier = 2.8
	crystal.material_override = cmat
	crystal.position = Vector3(0.0, 0.95, 0.0)
	turret.add_child(crystal)

	parent_node.add_child(turret)
	turret.global_position = Vector3(global_position.x, 0.0, global_position.z)
	_active_turret_node = turret

	_run_bram_turret_loop(dome, turret, rs.damage_level, 8.0)


func _run_bram_turret_loop(dome: Area3D, turret: Node3D, dmg_level: int, duration: float) -> void:
	var elapsed: float = 0.0
	var tick: float = 0.24
	var dmg: float = 15.0 * (1.0 + float(dmg_level) * V2Constants.META_DMG_PER_LEVEL)
	while elapsed < duration and is_inside_tree() and is_instance_valid(dome) and is_instance_valid(turret):
		var tree: SceneTree = get_tree()
		if tree == null:
			break
		for proj: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMY_PROJ):
			if proj is Projectile3D and is_instance_valid(proj):
				var pd: Projectile3D = proj as Projectile3D
				if dome.global_position.distance_to(pd.global_position) <= 3.85:
					pd.clear_enemy_projectile()
		var target: Node3D = _find_nearest_enemy_from(turret.global_position, 14.0)
		if target != null:
			var dir: Vector3 = target.global_position - turret.global_position
			dir.y = 0.0
			if dir.length_squared() > 0.01:
				dir = dir.normalized()
				var bolt := Projectile3D.new()
				bolt.configure({
					"is_player": true,
					"direction": dir,
					"speed": 28.0,
					"damage": dmg,
					"lifetime": 1.1,
					"color": V2Constants.COLOR_RUNE_TEAL,
					"proj_scale": 0.9,
					"source": self,
				})
				turret.get_parent().add_child(bolt)
				bolt.global_position = turret.global_position + Vector3(0.0, 0.95, 0.0)
		await tree.create_timer(tick).timeout
		elapsed += tick
	if is_instance_valid(dome):
		dome.queue_free()
	if is_instance_valid(turret):
		turret.queue_free()


func _find_nearest_enemy_from(pos: Vector3, max_dist: float) -> Node3D:
	var tree: SceneTree = get_tree()
	if tree == null:
		return null
	var best: Node3D = null
	var best_sq: float = max_dist * max_dist
	for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
		if n is Node3D and is_instance_valid(n):
			var dsq: float = pos.distance_squared_to((n as Node3D).global_position)
			if dsq < best_sq:
				best_sq = dsq
				best = n as Node3D
	return best


func take_damage(amount: int, from_pos: Vector3 = Vector3.ZERO) -> Dictionary:
	if _dead or is_invulnerable():
		return {"ignored": true, "died": false, "shield_broken": false}

	var rs: RunStateNode = get_run_state()
	if rs == null:
		return {"ignored": true, "died": false, "shield_broken": false}

	_time_since_damage = 0.0
	_shield_regen_accum = 0.0
	_iframe_timer = V2Constants.PLAYER_HURT_IFRAMES

	var result: Dictionary = rs.apply_damage(maxi(1, amount))
	var absorbed: int = int(result.get("shield_absorbed", 0))
	var hp_lost: int = int(result.get("hp_lost", 0))
	var broke: bool = bool(result.get("shield_broken", false))
	var died: bool = bool(result.get("died", false))

	if broke:
		V2Constants.play_sfx(self, "sfx_shield_break")
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.3, 2.2, V2Constants.COLOR_SHIELD_AZURE, 0.35, 0.65)
		V2Constants.add_camera_trauma(self, 0.40)
	elif absorbed > 0 and hp_lost == 0:
		V2Constants.play_sfx(self, "sfx_shield_hit")
		_pulse_shield_bubble(V2Constants.COLOR_SHIELD_AZURE, 0.25)
		V2Constants.add_camera_trauma(self, 0.22)
	else:
		V2Constants.play_sfx(self, "sfx_hp_hit")
		V2Constants.add_camera_trauma(self, 0.42)
		HitFlashFX.apply_hit_stop(self, 0.045, 0.14)

	if rig != null:
		rig.trigger_hit_flash(V2Constants.COLOR_SHIELD_AZURE if (absorbed > 0 and hp_lost == 0) else V2Constants.COLOR_BLOOD_CRIMSON, 0.14)

	if from_pos != Vector3.ZERO:
		var push: Vector3 = global_position - from_pos
		push.y = 0.0
		if push.length_squared() > 0.001:
			velocity += push.normalized() * 6.5

	player_damaged.emit(result)

	if died:
		_dead = true
		input_enabled = false
		V2Constants.play_sfx(self, "sfx_player_death")
		HitFlashFX.reset_hit_stop()
		if rig != null:
			rig.play_death_collapse(0.55)
		player_died.emit()

	return result


func _pulse_shield_bubble(color: Color, duration: float = 0.28) -> void:
	if _shield_bubble == null or not is_instance_valid(_shield_bubble):
		return
	var mat: StandardMaterial3D = _shield_bubble.material_override as StandardMaterial3D
	if mat == null:
		return
	_shield_bubble.visible = true
	mat.emission = color
	mat.albedo_color = Color(color.r, color.g, color.b, 0.38)
	var tween: Tween = create_tween()
	tween.tween_property(mat, "albedo_color:a", 0.0, duration)
	tween.tween_callback(func() -> void:
		if is_instance_valid(_shield_bubble):
			_shield_bubble.visible = false
	)

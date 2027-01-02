class_name EnemyBase3D
extends CharacterBody3D
## Base 3D subterranean enemy (v3): supports Elite variants, sub-chapter scaling, burn DoT,
## independent set_time_slow() (zero Engine.time_scale!), 3D HP bar, and loot drops.

signal enemy_died(enemy: EnemyBase3D, world_pos: Vector3)
signal damaged(amount: float, hp_left: float, max_hp_val: float)

@export var enemy_id: String = "acechador"
@export var display_name: String = "Acechador de Cueva"
@export var glb_path: String = ""
@export var max_hp: float = 55.0
@export var move_speed: float = 4.2
@export var contact_damage: int = 1
@export var attack_range: float = 4.0
@export var gold_drop_min: int = 2
@export var gold_drop_max: int = 5
@export var shard_drop_chance: float = 0.22
@export var heart_drop_chance: float = 0.12
@export var knockback_resist: float = 0.2
@export var is_boss: bool = false
@export var is_hovering: bool = false
@export var is_elite: bool = false
@export var accent_color: Color = Color(0.86, 0.26, 0.26, 1.0)

var hp: float = 55.0
var rig: ArticulatedRig = null
var target_player: Node3D = null

var _alive: bool = true
var _knockback_vel: Vector3 = Vector3.ZERO
var _slow_factor: float = 0.0
var _slow_timer: float = 0.0
var _time_slow_mult: float = 1.0
var _time_slow_timer: float = 0.0
var _burn_dps: float = 0.0
var _burn_timer: float = 0.0
var _burn_tick_accum: float = 0.0
var _perception_timer: float = 0.0
var _contact_cooldown: float = 0.0
var _hp_bar_root: Node3D = null
var _hp_bar_fill: MeshInstance3D = null
var _mark_glyph: MeshInstance3D = null
var _elite_ring: MeshInstance3D = null
var _hp_bar_width: float = 1.15
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	hp = max_hp
	add_to_group(V2Constants.GROUP_ENEMIES)
	add_to_group(V2Constants.GROUP_DAMAGEABLE)
	if is_boss:
		add_to_group(V2Constants.GROUP_BOSS)
	collision_layer = V2Constants.LAYER_ENEMY
	collision_mask = V2Constants.LAYER_WORLD | V2Constants.LAYER_PLAYER | V2Constants.LAYER_ENEMY
	_setup_collision()
	_setup_rig()
	if not is_boss:
		_setup_world_hp_bar()
	if is_elite:
		_apply_elite_visuals()
	_refresh_perception()


func apply_elite_variant() -> void:
	if is_elite or is_boss:
		return
	is_elite = true
	max_hp *= 1.60
	hp = max_hp
	gold_drop_min += 2
	gold_drop_max += 4
	shard_drop_chance = minf(1.0, shard_drop_chance + 0.35)
	if rig != null:
		_apply_elite_visuals()


func scale_for_subchapter(sub_ch: int) -> void:
	var step: int = maxi(0, sub_ch - 1)
	if step <= 0 or is_boss:
		return
	var mult: float = 1.0 + 0.18 * float(step)
	max_hp *= mult
	hp = max_hp
	move_speed *= (1.0 + 0.05 * float(step))


func _apply_elite_visuals() -> void:
	if rig != null:
		rig.scale = Vector3.ONE * 1.18
	if _elite_ring != null:
		return
	_elite_ring = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.68
	torus.outer_radius = 0.80
	_elite_ring.mesh = torus
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = V2Constants.COLOR_SOLAR_GOLD
	mat.emission_enabled = true
	mat.emission = V2Constants.COLOR_VOID_VIOLET
	mat.emission_energy_multiplier = 2.2
	_elite_ring.material_override = mat
	_elite_ring.position = Vector3(0.0, 0.08, 0.0)
	add_child(_elite_ring)


func _setup_collision() -> void:
	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.42 if not is_boss else 0.72
	cap.height = 1.30 if not is_boss else 2.85
	col.shape = cap
	col.position = Vector3(0.0, cap.height * 0.5, 0.0)
	add_child(col)


func _setup_rig() -> void:
	rig = ArticulatedRig.new()
	rig.name = "Rig"
	add_child(rig)
	var fallback: String = "boss" if is_boss else "enemy"
	rig.load_character(glb_path, fallback, accent_color)


func _setup_world_hp_bar() -> void:
	_hp_bar_root = Node3D.new()
	_hp_bar_root.name = "HPBar3D"
	_hp_bar_root.position = Vector3(0.0, 1.95 if not is_elite else 2.25, 0.0)
	_hp_bar_root.visible = false
	add_child(_hp_bar_root)

	var bg := MeshInstance3D.new()
	var bgm := BoxMesh.new()
	bgm.size = Vector3(_hp_bar_width + 0.08, 0.12, 0.03)
	bg.mesh = bgm
	var bgmat := StandardMaterial3D.new()
	bgmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bgmat.albedo_color = Color(0.08, 0.07, 0.10, 0.85)
	bg.material_override = bgmat
	_hp_bar_root.add_child(bg)

	_hp_bar_fill = MeshInstance3D.new()
	var fm := BoxMesh.new()
	fm.size = Vector3(_hp_bar_width, 0.08, 0.04)
	_hp_bar_fill.mesh = fm
	var fmat := StandardMaterial3D.new()
	fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var bar_col: Color = V2Constants.COLOR_SOLAR_GOLD if is_elite else Color(0.92, 0.24, 0.24, 1.0)
	fmat.albedo_color = bar_col
	fmat.emission_enabled = true
	fmat.emission = bar_col
	fmat.emission_energy_multiplier = 1.4
	_hp_bar_fill.material_override = fmat
	_hp_bar_fill.position = Vector3(0.0, 0.0, 0.01)
	_hp_bar_root.add_child(_hp_bar_fill)


func _update_hp_bar() -> void:
	if _hp_bar_root == null or _hp_bar_fill == null:
		return
	var ratio: float = clampf(hp / maxf(1.0, max_hp), 0.0, 1.0)
	_hp_bar_root.visible = ratio < 0.999 and _alive
	_hp_bar_fill.scale.x = maxf(0.01, ratio)
	_hp_bar_fill.position.x = -_hp_bar_width * 0.5 * (1.0 - ratio)


func _physics_process(delta: float) -> void:
	if not _alive:
		return

	_perception_timer += delta
	if _perception_timer >= 0.125:
		_perception_timer = 0.0
		_refresh_perception()

	_contact_cooldown = maxf(0.0, _contact_cooldown - delta)
	if _slow_timer > 0.0:
		_slow_timer = maxf(0.0, _slow_timer - delta)
		if _slow_timer <= 0.0:
			_slow_factor = 0.0

	if _time_slow_timer > 0.0:
		_time_slow_timer = maxf(0.0, _time_slow_timer - delta)
		if _time_slow_timer <= 0.0:
			_time_slow_mult = 1.0

	if _burn_timer > 0.0:
		_burn_timer = maxf(0.0, _burn_timer - delta)
		_burn_tick_accum += delta
		if _burn_tick_accum >= 0.5:
			_burn_tick_accum -= 0.5
			take_damage(_burn_dps * 0.5, Vector3.ZERO, 0.0, false)
			HitFlashFX.spawn_impact_sparks(self, global_position + Vector3(0.0, 0.85, 0.0), V2Constants.COLOR_EMBER_ORANGE, 3, 0.35)
			if not _alive:
				return

	if _elite_ring != null:
		_elite_ring.rotate_y(delta * 2.4)

	var eff_delta: float = delta * _time_slow_mult
	_knockback_vel = _knockback_vel.move_toward(Vector3.ZERO, 22.0 * delta)
	_ai_step(eff_delta)
	velocity += _knockback_vel
	velocity.y = 0.0
	move_and_slide()

	# Keep grounded above Y = 0
	if global_position.y < 0.0:
		global_position.y = 0.0

	if _hp_bar_root != null and _hp_bar_root.visible:
		var cam: Camera3D = get_viewport().get_camera_3d() if get_viewport() != null else null
		if cam != null:
			_hp_bar_root.look_at(cam.global_position, Vector3.UP)

	if rig != null:
		var speed_r: float = Vector2(velocity.x, velocity.z).length() / maxf(1.0, move_speed)
		rig.update_locomotion(speed_r, eff_delta, is_hovering)

	_check_contact_damage()


func _refresh_perception() -> void:
	if target_player == null or not is_instance_valid(target_player):
		target_player = V2Constants.find_player(self)


func _ai_step(_delta: float) -> void:
	pass


func _get_effective_speed() -> float:
	return move_speed * (1.0 - _slow_factor) * _time_slow_mult


func _face_direction(dir: Vector3, delta: float, turn_rate: float = 10.0) -> void:
	var flat := Vector3(dir.x, 0.0, dir.z)
	if flat.length_squared() > 0.001:
		var yaw: float = atan2(-flat.x, -flat.z)
		rotation.y = lerp_angle(rotation.y, yaw, clampf(delta * turn_rate, 0.0, 1.0))


func _dir_to_player() -> Vector3:
	if target_player == null or not is_instance_valid(target_player):
		return Vector3.ZERO
	var d: Vector3 = target_player.global_position - global_position
	d.y = 0.0
	return d.normalized() if d.length_squared() > 0.0001 else Vector3.ZERO


func _dist_to_player() -> float:
	if target_player == null or not is_instance_valid(target_player):
		return 9999.0
	return Vector2(target_player.global_position.x - global_position.x, target_player.global_position.z - global_position.z).length()


func _check_contact_damage() -> void:
	if _contact_cooldown > 0.0 or contact_damage <= 0:
		return
	if target_player == null or not is_instance_valid(target_player):
		return
	var reach: float = 1.05 if not is_boss else 1.65
	if target_player.global_position.y > 0.95 and not is_boss:
		return
	if _dist_to_player() <= reach:
		if target_player.has_method("take_damage"):
			target_player.call("take_damage", contact_damage, global_position)
		_contact_cooldown = 0.85


func _fire_enemy_projectile(dir: Vector3, speed_val: float, dmg: int, color: Color, homing_val: float = 0.0, pscale: float = 1.0, life: float = 3.2) -> Projectile3D:
	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node == null:
		return null
	var proj := Projectile3D.new()
	proj.configure({
		"is_player": false,
		"direction": dir,
		"speed": speed_val,
		"damage": float(dmg),
		"lifetime": life,
		"homing": homing_val,
		"color": color,
		"proj_scale": pscale,
		"source": self,
	})
	parent_node.add_child(proj)
	proj.global_position = Vector3(global_position.x, 0.82 if not is_boss else 1.45, global_position.z) + dir.normalized() * (0.65 if not is_boss else 1.1)
	if _time_slow_timer > 0.0:
		proj.set_time_slow(_time_slow_mult, _time_slow_timer)
	return proj


func apply_slow(factor: float, duration: float) -> void:
	_slow_factor = maxf(_slow_factor, clampf(factor, 0.0, 0.85))
	_slow_timer = maxf(_slow_timer, duration)


func set_time_slow(speed_mult: float, duration: float) -> void:
	_time_slow_mult = minf(_time_slow_mult, clampf(speed_mult, 0.15, 1.0))
	_time_slow_timer = maxf(_time_slow_timer, duration)


func apply_burn(dps: float, duration: float) -> void:
	_burn_dps = maxf(_burn_dps, dps)
	_burn_timer = maxf(_burn_timer, duration)


func apply_shadow_mark(burst_damage: float, delay: float = 0.45, _source: Node = null) -> void:
	if not _alive or not is_inside_tree():
		return
	if _mark_glyph != null and is_instance_valid(_mark_glyph):
		_mark_glyph.queue_free()
	_mark_glyph = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.45
	torus.outer_radius = 0.60
	_mark_glyph.mesh = torus
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = V2Constants.COLOR_BLOOD_CRIMSON
	mat.emission_enabled = true
	mat.emission = V2Constants.COLOR_BLOOD_CRIMSON
	mat.emission_energy_multiplier = 3.0
	_mark_glyph.material_override = mat
	_mark_glyph.position = Vector3(0.0, 1.35, 0.0)
	add_child(_mark_glyph)

	await get_tree().create_timer(delay).timeout
	if not is_inside_tree() or not _alive:
		return
	if _mark_glyph != null and is_instance_valid(_mark_glyph):
		_mark_glyph.queue_free()
		_mark_glyph = null
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.3, 2.4, V2Constants.COLOR_BLOOD_CRIMSON, 0.36, 0.35)
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.8, 0.0), V2Constants.COLOR_BLOOD_CRIMSON, 14, 5.5)
	take_damage(burst_damage, Vector3.ZERO, 5.0, true)


func take_damage(amount: float, hit_dir: Vector3 = Vector3.ZERO, knockback: float = 4.0, is_crit: bool = false) -> void:
	if not _alive or amount <= 0.0:
		return
	hp = maxf(0.0, hp - amount)
	_update_hp_bar()

	var kb_scale: float = clampf(1.0 - knockback_resist, 0.0, 1.0)
	var flat_dir := Vector3(hit_dir.x, 0.0, hit_dir.z)
	if flat_dir.length_squared() > 0.001 and kb_scale > 0.0:
		_knockback_vel += flat_dir.normalized() * knockback * kb_scale

	if rig != null:
		rig.trigger_hit_flash(Color(1.0, 0.86, 0.65) if not is_crit else V2Constants.COLOR_SOLAR_GOLD, 0.09)
	HitFlashFX.spawn_damage_number(self, global_position + Vector3(0.0, 1.9 if not is_boss else 3.2, 0.0), maxi(1, int(round(amount))), V2Constants.COLOR_SOLAR_GOLD if is_crit else Color(1.0, 0.94, 0.82), is_crit)
	V2Constants.play_sfx(self, "sfx_enemy_hit")

	var rs: Node = V2Constants.find_run_state(self)
	if rs != null and rs.has_method("add_ult_charge"):
		rs.call("add_ult_charge", V2Constants.ULT_CHARGE_PER_BOSS_HIT if is_boss else V2Constants.ULT_CHARGE_PER_HIT)

	damaged.emit(amount, hp, max_hp)

	if hp <= 0.0:
		_die()


func _die() -> void:
	if not _alive:
		return
	_alive = false
	remove_from_group(V2Constants.GROUP_ENEMIES)
	set_deferred("collision_layer", 0)
	set_deferred("collision_mask", 0)

	var rs: Node = V2Constants.find_run_state(self)
	if rs != null:
		if rs.has_method("add_ult_charge"):
			rs.call("add_ult_charge", V2Constants.ULT_CHARGE_PER_KILL)
		if rs.has_method("record_enemy_kill"):
			rs.call("record_enemy_kill")
		else:
			rs.set("enemies_killed", int(rs.get("enemies_killed")) + 1)

	V2Constants.play_sfx(self, "sfx_enemy_death")
	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.8, 0.0), accent_color, 16 if not is_boss else 36, 5.8)
	_spawn_loot()
	enemy_died.emit(self, global_position)

	if rig != null:
		rig.play_death_collapse(0.38)
	await get_tree().create_timer(0.42).timeout
	if is_inside_tree():
		queue_free()


func _spawn_loot() -> void:
	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node == null:
		return
	var coin_count: int = _rng.randi_range(gold_drop_min, gold_drop_max)
	for i: int in coin_count:
		var coin := GoldCoin3D.new()
		coin.kind = "gold"
		coin.value = 1
		parent_node.add_child(coin)
		coin.global_position = global_position + Vector3(0.0, 0.65, 0.0)
		coin.launch_random(_rng)

	if _rng.randf() <= shard_drop_chance:
		var shard := GoldCoin3D.new()
		shard.kind = "shard"
		shard.value = 2
		parent_node.add_child(shard)
		shard.global_position = global_position + Vector3(0.0, 0.72, 0.0)
		shard.launch_random(_rng)

	if _rng.randf() <= heart_drop_chance:
		var heart := GoldCoin3D.new()
		heart.kind = "heart"
		heart.value = 1
		parent_node.add_child(heart)
		heart.global_position = global_position + Vector3(0.0, 0.75, 0.0)
		heart.launch_random(_rng)

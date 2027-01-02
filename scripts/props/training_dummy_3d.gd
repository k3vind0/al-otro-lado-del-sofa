class_name TrainingDummy3D
extends CharacterBody3D
## Lobby practice target that wobbles on hit, shows floating damage numbers, and charges player Ult.

signal dummy_hit(amount: float)

var _visual: Node3D = null
var _wobble_t: float = 0.0
var _wobble_dir: Vector3 = Vector3(0.0, 0.0, 1.0)
var _recent_dmg: float = 0.0
var _dps_reset_timer: float = 0.0


func _ready() -> void:
	add_to_group(V2Constants.GROUP_DAMAGEABLE)
	add_to_group("dummy")
	collision_layer = V2Constants.LAYER_ENEMY
	collision_mask = V2Constants.LAYER_WORLD | V2Constants.LAYER_PLAYER

	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.42
	cap.height = 1.5
	col.shape = cap
	col.position = Vector3(0.0, 0.75, 0.0)
	add_child(col)

	_visual = AssetManifest.load_glb_scene("res://assets/models/props/prop_maniqui.glb", "human", Color(0.68, 0.56, 0.40))
	add_child(_visual)


func _process(delta: float) -> void:
	if _wobble_t > 0.0:
		_wobble_t = maxf(0.0, _wobble_t - delta)
		if _visual != null:
			var sway: float = sin(_wobble_t * 36.0) * _wobble_t * 0.45
			_visual.rotation.z = sway * _wobble_dir.x
			_visual.rotation.x = sway * _wobble_dir.z
	elif _visual != null:
		_visual.rotation = Vector3.ZERO

	if _dps_reset_timer > 0.0:
		_dps_reset_timer = maxf(0.0, _dps_reset_timer - delta)
		if _dps_reset_timer <= 0.0:
			_recent_dmg = 0.0


func take_damage(amount: float, hit_dir: Vector3 = Vector3.ZERO, _knockback: float = 0.0, is_crit: bool = false) -> void:
	if amount <= 0.0:
		return
	_recent_dmg += amount
	_dps_reset_timer = 2.5
	_wobble_t = 0.42
	_wobble_dir = hit_dir.normalized() if hit_dir.length_squared() > 0.001 else Vector3(0.0, 0.0, 1.0)

	if _visual != null:
		HitFlashFX.flash_meshes_emissive(_visual, Color(1.0, 0.88, 0.65) if not is_crit else V2Constants.COLOR_SOLAR_GOLD, 0.08)
	HitFlashFX.spawn_damage_number(self, global_position + Vector3(0.0, 1.9, 0.0), maxi(1, int(round(amount))), V2Constants.COLOR_SOLAR_GOLD if is_crit else Color(1.0, 0.94, 0.80), is_crit)
	V2Constants.play_sfx(self, "sfx_enemy_hit")

	var rs: Node = V2Constants.find_run_state(self)
	if rs != null and rs.has_method("add_ult_charge"):
		rs.call("add_ult_charge", V2Constants.ULT_CHARGE_DUMMY_HIT)
	dummy_hit.emit(amount)


func apply_slow(_factor: float, _duration: float) -> void:
	pass


func apply_shadow_mark(burst_damage: float, delay: float = 0.45, _source: Node = null) -> void:
	await get_tree().create_timer(delay).timeout
	if is_inside_tree():
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.3, 2.0, V2Constants.COLOR_BLOOD_CRIMSON, 0.3, 0.4)
		take_damage(burst_damage, Vector3.ZERO, 0.0, true)

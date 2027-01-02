class_name ArticulatedRig
extends Node3D
## Loads articulated character .glb models and drives procedural walk, bob, jump pose, safe dash lean (never dips below Y=0), recoil, and weapon mounts.

var model_root: Node3D = null
var body_node: Node3D = null
var head_node: Node3D = null
var arm_l_node: Node3D = null
var arm_r_node: Node3D = null
var leg_l_node: Node3D = null
var leg_r_node: Node3D = null
var weapon_mount: Node3D = null
var equipped_weapon_node: Node3D = null
var equipped_weapon_id: String = ""

var _rest_pos: Dictionary[String, Vector3] = {}
var _rest_rot: Dictionary[String, Vector3] = {}
var _walk_phase: float = 0.0
var _recoil: float = 0.0
var _dash_lean_t: float = 0.0
var _dash_lean_dur: float = 0.0
var _swing_t: float = 0.0
var _swing_dur: float = 0.0
var _dying: bool = false
var _airborne: bool = false
var _air_vy: float = 0.0


func load_character(glb_path: String, fallback_kind: String = "human", accent_color: Color = Color(0.65, 0.52, 0.35)) -> void:
	if model_root != null and is_instance_valid(model_root):
		model_root.queue_free()
		model_root = null
	body_node = null
	head_node = null
	arm_l_node = null
	arm_r_node = null
	leg_l_node = null
	leg_r_node = null
	weapon_mount = null
	equipped_weapon_node = null
	_rest_pos.clear()
	_rest_rot.clear()

	model_root = AssetManifest.load_glb_scene(glb_path, fallback_kind, accent_color)
	model_root.name = "ModelRoot"
	model_root.position = Vector3.ZERO
	add_child(model_root)

	body_node = _find_part(model_root, "Body")
	head_node = _find_part(model_root, "Head")
	arm_l_node = _find_part(model_root, "ArmL")
	arm_r_node = _find_part(model_root, "ArmR")
	leg_l_node = _find_part(model_root, "LegL")
	leg_r_node = _find_part(model_root, "LegR")
	weapon_mount = _find_part(model_root, "WeaponMount")

	if weapon_mount == null:
		weapon_mount = Node3D.new()
		weapon_mount.name = "WeaponMount"
		if arm_r_node != null:
			arm_r_node.add_child(weapon_mount)
			weapon_mount.position = Vector3(0.0, -0.10, -0.24)
		else:
			model_root.add_child(weapon_mount)
			weapon_mount.position = Vector3(0.32, 0.72, -0.34)

	_cache_rest("Body", body_node)
	_cache_rest("Head", head_node)
	_cache_rest("ArmL", arm_l_node)
	_cache_rest("ArmR", arm_r_node)
	_cache_rest("LegL", leg_l_node)
	_cache_rest("LegR", leg_r_node)
	_cache_rest("WeaponMount", weapon_mount)

	if not equipped_weapon_id.is_empty():
		equip_weapon(equipped_weapon_id)


func _find_part(root_node: Node, target_name: String) -> Node3D:
	if root_node == null:
		return null
	var lower_target: String = target_name.to_lower()
	for child: Node in root_node.get_children():
		if child is Node3D:
			var cn: String = child.name.to_lower()
			if cn == lower_target or cn.begins_with(lower_target + "_"):
				return child as Node3D
		var found: Node3D = _find_part(child, target_name)
		if found != null:
			return found
	return null


func _cache_rest(key: String, node: Node3D) -> void:
	if node != null:
		_rest_pos[key] = node.position
		_rest_rot[key] = node.rotation


func equip_weapon(weapon_id: String) -> void:
	equipped_weapon_id = weapon_id
	if weapon_mount == null or not is_instance_valid(weapon_mount):
		return
	if equipped_weapon_node != null and is_instance_valid(equipped_weapon_node):
		equipped_weapon_node.queue_free()
		equipped_weapon_node = null

	var wdata: Dictionary = WeaponDB.get_weapon(weapon_id)
	var w_path: String = str(wdata.get("glb_path", ""))
	var w_col: Color = wdata.get("color", Color(0.95, 0.75, 0.35)) as Color
	equipped_weapon_node = AssetManifest.load_glb_scene(w_path, "weapon", w_col)
	equipped_weapon_node.name = "EquippedWeapon"
	weapon_mount.add_child(equipped_weapon_node)
	equipped_weapon_node.position = Vector3.ZERO
	equipped_weapon_node.rotation = Vector3.ZERO


func get_muzzle_global_position() -> Vector3:
	if weapon_mount != null and is_instance_valid(weapon_mount):
		return weapon_mount.to_global(Vector3(0.0, 0.05, -0.58))
	return global_position + (-global_transform.basis.z * 0.72) + Vector3(0.0, 0.75, 0.0)


func set_airborne(airborne: bool, vy: float = 0.0) -> void:
	_airborne = airborne
	_air_vy = vy


func update_locomotion(move_speed_ratio: float, delta: float, is_hovering: bool = false) -> void:
	if _dying or model_root == null:
		return
	var speed_r: float = clampf(move_speed_ratio, 0.0, 1.5)
	_walk_phase += delta * (2.6 if speed_r < 0.05 else 11.5 * speed_r)

	# Safe athletic dash lean: subtle forward tilt + tiny upward lift (feet NEVER dip below Y = 0!)
	if _dash_lean_t > 0.0:
		_dash_lean_t = maxf(0.0, _dash_lean_t - delta)
		var progress: float = 1.0 - (_dash_lean_t / maxf(0.01, _dash_lean_dur))
		var arch: float = sin(progress * PI)
		model_root.rotation.x = -0.34 * arch
		model_root.position.y = maxf(0.0, arch * 0.14)
	elif _airborne:
		var tilt: float = clampf(_air_vy * -0.025, -0.18, 0.18)
		model_root.rotation.x = lerpf(model_root.rotation.x, tilt, clampf(delta * 12.0, 0.0, 1.0))
		model_root.position.y = lerpf(model_root.position.y, 0.0, clampf(delta * 16.0, 0.0, 1.0))
	else:
		model_root.rotation.x = lerpf(model_root.rotation.x, 0.0, clampf(delta * 16.0, 0.0, 1.0))
		if is_hovering:
			model_root.position.y = maxf(0.0, lerpf(model_root.position.y, sin(_walk_phase * 0.9) * 0.16 + 0.18, clampf(delta * 8.0, 0.0, 1.0)))
		else:
			var bob: float = absf(sin(_walk_phase)) * 0.055 * speed_r + maxf(0.0, sin(_walk_phase * 0.65)) * 0.016 * (1.0 - minf(1.0, speed_r))
			model_root.position.y = maxf(0.0, lerpf(model_root.position.y, bob, clampf(delta * 14.0, 0.0, 1.0)))

	var leg_swing: float = sin(_walk_phase) * 0.56 * minf(1.0, speed_r)
	if _airborne:
		if leg_l_node != null and _rest_rot.has("LegL"):
			leg_l_node.rotation.x = lerpf(leg_l_node.rotation.x, _rest_rot["LegL"].x + 0.42, clampf(delta * 12.0, 0.0, 1.0))
		if leg_r_node != null and _rest_rot.has("LegR"):
			leg_r_node.rotation.x = lerpf(leg_r_node.rotation.x, _rest_rot["LegR"].x - 0.28, clampf(delta * 12.0, 0.0, 1.0))
	else:
		if leg_l_node != null and _rest_rot.has("LegL"):
			leg_l_node.rotation.x = _rest_rot["LegL"].x + leg_swing
		if leg_r_node != null and _rest_rot.has("LegR"):
			leg_r_node.rotation.x = _rest_rot["LegR"].x - leg_swing
	if arm_l_node != null and _rest_rot.has("ArmL"):
		arm_l_node.rotation.x = _rest_rot["ArmL"].x - (0.30 if _airborne else leg_swing * 0.65)

	_recoil = maxf(0.0, _recoil - delta * 6.5)
	var swing_rot: float = 0.0
	if _swing_t > 0.0:
		_swing_t = maxf(0.0, _swing_t - delta)
		var sp: float = 1.0 - (_swing_t / maxf(0.01, _swing_dur))
		swing_rot = sin(sp * PI) * 0.95

	if arm_r_node != null and _rest_rot.has("ArmR"):
		var aim_pitch: float = 0.08 * _recoil - swing_rot
		arm_r_node.rotation.x = _rest_rot["ArmR"].x + aim_pitch
		if _rest_pos.has("ArmR"):
			arm_r_node.position.z = _rest_pos["ArmR"].z + _recoil * 0.14

	if weapon_mount != null and _rest_pos.has("WeaponMount"):
		weapon_mount.position.z = _rest_pos["WeaponMount"].z + _recoil * 0.16
		weapon_mount.rotation.x = _rest_rot["WeaponMount"].x + _recoil * 0.24

	if head_node != null and _rest_rot.has("Head"):
		head_node.rotation.z = _rest_rot["Head"].z + sin(_walk_phase * 0.5) * 0.04 * speed_r


func trigger_recoil(amount: float = 1.0) -> void:
	_recoil = clampf(_recoil + amount * 0.75, 0.0, 1.35)


func trigger_dash_lean(duration: float) -> void:
	_dash_lean_dur = maxf(0.08, duration)
	_dash_lean_t = _dash_lean_dur


func trigger_dodge_spin(duration: float, _dir_local_z: float = -1.0) -> void:
	# Backwards-compatible alias routed to safe dash lean so character meshes never clip below floor
	trigger_dash_lean(duration)


func trigger_attack_swing(duration: float = 0.25) -> void:
	_swing_dur = maxf(0.06, duration)
	_swing_t = _swing_dur


func trigger_hit_flash(color: Color = Color(1.0, 0.85, 0.72), duration: float = 0.09) -> void:
	if model_root != null:
		HitFlashFX.flash_meshes_emissive(model_root, color, duration)


func play_death_collapse(duration: float = 0.45) -> void:
	if _dying or model_root == null:
		return
	_dying = true
	var tween: Tween = create_tween()
	tween.set_parallel(true)
	tween.tween_property(model_root, "rotation:x", deg_to_rad(-82.0), duration).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.tween_property(model_root, "position:y", 0.28, duration)

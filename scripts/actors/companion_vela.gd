class_name CompanionVela
extends CharacterBody3D
## Companion Vela: rescued in Room 3 alcove, follows player, shoots pale-gold bolts, restores +1 Shield/HP between rooms.

signal recruited
signal bark_emitted(text: String)

@export var is_recruited: bool = false

var rig: ArticulatedRig = null
var _follow_player: Node3D = null
var _fire_timer: float = 0.9
var _aura_ring: MeshInstance3D = null
var _lantern: OmniLight3D = null


func _ready() -> void:
	add_to_group(V2Constants.GROUP_COMPANION)
	if not is_recruited:
		add_to_group(V2Constants.GROUP_INTERACTABLE)
	collision_layer = V2Constants.LAYER_INTERACT
	collision_mask = V2Constants.LAYER_WORLD

	var col := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.32
	cap.height = 1.2
	col.shape = cap
	col.position = Vector3(0.0, 0.6, 0.0)
	add_child(col)

	rig = ArticulatedRig.new()
	rig.name = "Rig"
	add_child(rig)
	rig.load_character("res://assets/models/chars/npc_vela.glb", "npc", Color(0.45, 0.84, 0.80))

	_lantern = OmniLight3D.new()
	_lantern.light_color = Color(0.86, 0.92, 0.65)
	_lantern.light_energy = 1.6
	_lantern.omni_range = 6.0
	_lantern.position = Vector3(0.0, 1.3, 0.0)
	_lantern.shadow_enabled = false
	add_child(_lantern)

	_aura_ring = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.78
	torus.outer_radius = 0.92
	_aura_ring.mesh = torus
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.55, 0.94, 0.88, 0.9)
	mat.emission_enabled = true
	mat.emission = Color(0.55, 0.94, 0.88)
	mat.emission_energy_multiplier = 2.0
	_aura_ring.material_override = mat
	_aura_ring.position = Vector3(0.0, 0.08, 0.0)
	_aura_ring.visible = not is_recruited
	add_child(_aura_ring)

	if is_recruited:
		_follow_player = V2Constants.find_player(self)


func spawn_already_recruited(player: Node3D) -> void:
	is_recruited = true
	_follow_player = player
	if is_in_group(V2Constants.GROUP_INTERACTABLE):
		remove_from_group(V2Constants.GROUP_INTERACTABLE)
	if _aura_ring != null:
		_aura_ring.visible = false


func get_prompt_text() -> String:
	return "" if is_recruited else StringsEs.VELA_RESCUE_PROMPT


func interact(player: Node) -> void:
	if is_recruited:
		return
	is_recruited = true
	_follow_player = player as Node3D
	remove_from_group(V2Constants.GROUP_INTERACTABLE)
	if _aura_ring != null:
		_aura_ring.visible = false

	var rs: Node = V2Constants.find_run_state(self)
	if rs != null and rs.has_method("set_companion_recruited"):
		rs.call("set_companion_recruited", true)

	V2Constants.play_sfx(self, "sfx_shield_regen")
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.3, 2.8, Color(0.55, 0.94, 0.88), 0.45, 0.15)
	HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 1.9, 0.0), StringsEs.VELA_RECRUITED_BARK, Color(0.86, 0.96, 0.82), 2.4)
	bark_emitted.emit(StringsEs.VELA_RECRUITED_BARK)
	recruited.emit()


func on_room_cleared() -> void:
	if not is_recruited:
		return
	var rs: Node = V2Constants.find_run_state(self)
	var restored: bool = false
	if rs != null:
		if rs.has_method("regen_shield") and bool(rs.call("regen_shield", 1)):
			restored = true
		elif rs.has_method("heal_hp") and bool(rs.call("heal_hp", 1)):
			restored = true
	if restored:
		V2Constants.play_sfx(self, "sfx_shield_regen")
		HitFlashFX.spawn_shockwave_ring(self, global_position, 0.25, 2.6, Color(1.0, 0.88, 0.52), 0.45, 0.3)
		HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 1.95, 0.0), StringsEs.VELA_HEAL_BARK, Color(1.0, 0.92, 0.65), 2.2)
		bark_emitted.emit(StringsEs.VELA_HEAL_BARK)


func _physics_process(delta: float) -> void:
	if not is_recruited:
		if _aura_ring != null:
			_aura_ring.rotate_y(delta * 1.4)
		if rig != null:
			rig.update_locomotion(0.0, delta)
		return

	if _follow_player == null or not is_instance_valid(_follow_player):
		_follow_player = V2Constants.find_player(self)
	if _follow_player == null:
		return

	var target_pos: Vector3 = _follow_player.global_position + Vector3(-2.1, 0.0, 1.6)
	var to_target: Vector3 = target_pos - global_position
	to_target.y = 0.0
	var dist: float = to_target.length()
	if dist > 11.0:
		global_position = target_pos
		velocity = Vector3.ZERO
	elif dist > 0.75:
		velocity = to_target.normalized() * minf(6.6, dist * 3.0)
	else:
		velocity = velocity.move_toward(Vector3.ZERO, 18.0 * delta)
	velocity.y = 0.0
	move_and_slide()

	var enemy: Node3D = _find_nearest_enemy(13.0)
	if enemy != null:
		var look: Vector3 = enemy.global_position - global_position
		look.y = 0.0
		if look.length_squared() > 0.01:
			rotation.y = lerp_angle(rotation.y, atan2(-look.x, -look.z), clampf(delta * 14.0, 0.0, 1.0))
		_fire_timer -= delta
		if _fire_timer <= 0.0:
			_fire_arcane_bolt(look.normalized())
			_fire_timer = 1.15
	elif velocity.length_squared() > 0.1:
		rotation.y = lerp_angle(rotation.y, atan2(-velocity.x, -velocity.z), clampf(delta * 10.0, 0.0, 1.0))

	if rig != null:
		rig.update_locomotion(Vector2(velocity.x, velocity.z).length() / 6.0, delta)


func _find_nearest_enemy(max_dist: float) -> Node3D:
	var tree: SceneTree = get_tree()
	if tree == null:
		return null
	var best: Node3D = null
	var best_sq: float = max_dist * max_dist
	for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
		if n is Node3D and is_instance_valid(n):
			var dsq: float = global_position.distance_squared_to((n as Node3D).global_position)
			if dsq < best_sq:
				best_sq = dsq
				best = n as Node3D
	return best


func _fire_arcane_bolt(dir: Vector3) -> void:
	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node == null:
		return
	var bolt := Projectile3D.new()
	bolt.configure({
		"is_player": true,
		"direction": dir,
		"speed": 22.0,
		"damage": 11.0,
		"lifetime": 1.35,
		"homing": 1.8,
		"color": Color(1.0, 0.90, 0.56, 1.0),
		"proj_scale": 0.85,
		"source": self,
	})
	parent_node.add_child(bolt)
	bolt.global_position = global_position + dir * 0.55 + Vector3(0.0, 0.9, 0.0)
	if rig != null:
		rig.trigger_recoil(0.45)

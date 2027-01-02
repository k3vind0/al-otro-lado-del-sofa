class_name TreasureChest3D
extends Area3D
## Purchasable (or free) dungeon treasure chest that opens its 3D lid and pops a random WeaponDB pickup.

signal chest_opened(weapon_id: String, pickup: Node3D)

@export var cost_gold: int = 15
@export var rare_bias: bool = false
@export var forced_weapon_id: String = ""
@export var opened: bool = false

var _model: Node3D = null
var _lid_node: Node3D = null
var _price_label: Label3D = null
var _glow_light: OmniLight3D = null
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	add_to_group(V2Constants.GROUP_INTERACTABLE)
	collision_layer = V2Constants.LAYER_INTERACT
	collision_mask = V2Constants.LAYER_PLAYER
	monitoring = true

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(1.5, 1.0, 1.1)
	col.shape = box
	col.position = Vector3(0.0, 0.5, 0.0)
	add_child(col)

	_model = AssetManifest.load_glb_scene("res://assets/models/props/prop_cofre.glb", "chest", Color(0.56, 0.36, 0.16))
	add_child(_model)
	_lid_node = _find_lid(_model)

	_glow_light = OmniLight3D.new()
	_glow_light.light_color = Color(0.86, 0.62, 1.0) if rare_bias else V2Constants.COLOR_SOLAR_GOLD
	_glow_light.light_energy = 1.65
	_glow_light.omni_range = 4.5
	_glow_light.position = Vector3(0.0, 1.1, 0.0)
	_glow_light.shadow_enabled = false
	add_child(_glow_light)

	_price_label = Label3D.new()
	_price_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_price_label.no_depth_test = true
	_price_label.font_size = 34
	_price_label.outline_size = 8
	_price_label.pixel_size = 0.0075
	_price_label.position = Vector3(0.0, 1.55, 0.0)
	_price_label.modulate = Color(0.90, 0.72, 1.0) if rare_bias else V2Constants.COLOR_SOLAR_GOLD
	_price_label.text = "Gratis" if cost_gold <= 0 else "%d oro" % cost_gold
	add_child(_price_label)


func _find_lid(node: Node) -> Node3D:
	if node == null:
		return null
	for child: Node in node.get_children():
		if child is Node3D and child.name.to_lower().contains("lid"):
			return child as Node3D
		var found: Node3D = _find_lid(child)
		if found != null:
			return found
	return null


func get_effective_cost() -> int:
	if cost_gold <= 0:
		return 0
	var rs: Node = V2Constants.find_run_state(self)
	if rs != null and rs.has_method("get_chest_cost_multiplier"):
		var mult: float = float(rs.call("get_chest_cost_multiplier"))
		return maxi(1, int(round(float(cost_gold) * mult)))
	return cost_gold


func get_prompt_text() -> String:
	if opened:
		return ""
	var eff: int = get_effective_cost()
	if eff <= 0:
		return StringsEs.PROMPT_CHEST_FREE
	var rs: Node = V2Constants.find_run_state(self)
	var cur_gold: int = int(rs.get("gold")) if rs != null else 0
	if cur_gold >= eff:
		return StringsEs.PROMPT_CHEST_GOLD_FMT % eff
	return StringsEs.PROMPT_CHEST_LOCKED_FMT % eff


func interact(player: Node) -> bool:
	if opened:
		return false
	var rs: Node = null
	if player != null and player.has_method("get_run_state"):
		rs = player.call("get_run_state") as Node
	if rs == null:
		rs = V2Constants.find_run_state(self)
	var eff: int = get_effective_cost()
	if eff > 0:
		if rs == null or not rs.has_method("spend_gold") or not bool(rs.call("spend_gold", eff)):
			HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 1.85, 0.0), "Falta oro (%d)" % eff, V2Constants.COLOR_BLOOD_CRIMSON, 1.2)
			return false

	opened = true
	remove_from_group(V2Constants.GROUP_INTERACTABLE)
	if _price_label != null:
		_price_label.visible = false

	V2Constants.play_sfx(self, "sfx_chest_open")
	if _lid_node != null:
		var tw: Tween = create_tween()
		tw.tween_property(_lid_node, "rotation_degrees:x", -105.0, 0.42).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

	var weapon_id: String = forced_weapon_id
	if weapon_id.is_empty():
		var excludes: Array = []
		if rs != null and rs.has_method("get_held_weapon_ids"):
			excludes = rs.call("get_held_weapon_ids") as Array
		weapon_id = WeaponDB.roll_random_chest_weapon(_rng, rare_bias, excludes)

	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	var pickup: WeaponPickup3D = null
	if parent_node != null:
		pickup = WeaponPickup3D.new()
		pickup.weapon_id = weapon_id
		pickup.tier = 1
		parent_node.add_child(pickup)
		var spawn_pos: Vector3 = global_position + Vector3(0.0, 0.55, 0.0)
		var end_pos: Vector3 = global_position + Vector3(0.0, 0.15, 1.55)
		pickup.global_position = spawn_pos
		var ptw: Tween = pickup.create_tween()
		ptw.tween_property(pickup, "global_position", end_pos, 0.48).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)

	HitFlashFX.spawn_burst_particles(self, global_position + Vector3(0.0, 0.9, 0.0), V2Constants.COLOR_SOLAR_GOLD, 16, 4.8)
	chest_opened.emit(weapon_id, pickup)
	return true

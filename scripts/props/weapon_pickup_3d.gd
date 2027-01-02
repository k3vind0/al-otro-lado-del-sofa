class_name WeaponPickup3D
extends Area3D
## Floating spinning 3D weapon pickup with rarity aura ring and clean Spanish tooltip.

signal picked_up(weapon_id: String, tier: int)

@export var weapon_id: String = "escopeta_cobre"
@export var tier: int = 1

var _weapon_node: Node3D = null
var _aura_ring: MeshInstance3D = null
var _bob_phase: float = 0.0
var _consumed: bool = false


func _ready() -> void:
	add_to_group(V2Constants.GROUP_INTERACTABLE)
	collision_layer = V2Constants.LAYER_INTERACT
	collision_mask = V2Constants.LAYER_PLAYER
	monitoring = true

	var col := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.9
	col.shape = sph
	col.position = Vector3(0.0, 0.7, 0.0)
	add_child(col)

	var wdata: Dictionary = WeaponDB.get_weapon(weapon_id)
	var rarity: String = str(wdata.get("rarity", "common"))
	var rcolor: Color = WeaponDB.get_rarity_color(rarity)

	_weapon_node = AssetManifest.load_glb_scene(str(wdata.get("glb_path", "")), "weapon", rcolor)
	_weapon_node.position = Vector3(0.0, 0.85, 0.0)
	_weapon_node.scale = Vector3.ONE * 1.45
	add_child(_weapon_node)

	_aura_ring = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.56
	torus.outer_radius = 0.70
	_aura_ring.mesh = torus
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = rcolor
	mat.emission_enabled = true
	mat.emission = rcolor
	mat.emission_energy_multiplier = 2.4
	_aura_ring.material_override = mat
	_aura_ring.position = Vector3(0.0, 0.08, 0.0)
	add_child(_aura_ring)

	var light := OmniLight3D.new()
	light.light_color = rcolor
	light.light_energy = 1.9
	light.omni_range = 4.2
	light.position = Vector3(0.0, 1.0, 0.0)
	light.shadow_enabled = false
	add_child(light)

	var lbl := Label3D.new()
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.no_depth_test = true
	lbl.font_size = 30
	lbl.outline_size = 8
	lbl.pixel_size = 0.0068
	lbl.position = Vector3(0.0, 1.55, 0.0)
	lbl.modulate = rcolor.lightened(0.22)
	var stars: String = "" if tier <= 1 else (" " + "★".repeat(tier))
	lbl.text = str(wdata.get("name", weapon_id)) + stars
	add_child(lbl)


func _process(delta: float) -> void:
	_bob_phase += delta * 2.6
	if _weapon_node != null:
		_weapon_node.rotate_y(delta * 1.8)
		_weapon_node.position.y = 0.85 + sin(_bob_phase) * 0.14
	if _aura_ring != null:
		_aura_ring.rotate_y(-delta * 1.2)


func get_prompt_text() -> String:
	var wdata: Dictionary = WeaponDB.get_weapon(weapon_id)
	var wname: String = str(wdata.get("name", weapon_id))
	var rlabel: String = WeaponDB.get_rarity_label(str(wdata.get("rarity", "common")))
	return StringsEs.PROMPT_EQUIP_FMT % [wname, rlabel]


func interact(player: Node) -> bool:
	if _consumed:
		return false
	var rs: Node = null
	if player != null and player.has_method("get_run_state"):
		rs = player.call("get_run_state") as Node
	if rs == null:
		rs = V2Constants.find_run_state(self)
	if rs == null or not rs.has_method("add_or_replace_weapon"):
		return false

	_consumed = true
	var dropped: Dictionary = rs.call("add_or_replace_weapon", weapon_id, tier) as Dictionary
	V2Constants.play_sfx(self, "sfx_upgrade")
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.2, 2.0, WeaponDB.get_rarity_color(str(WeaponDB.get_weapon(weapon_id).get("rarity", "common"))), 0.35, 0.18)

	if not dropped.is_empty():
		var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
		if parent_node != null:
			var old_pickup := WeaponPickup3D.new()
			old_pickup.weapon_id = str(dropped.get("id", "pistola_chispa"))
			old_pickup.tier = int(dropped.get("tier", 1))
			parent_node.add_child(old_pickup)
			old_pickup.global_position = global_position + Vector3(0.0, 0.0, 0.35)

	picked_up.emit(weapon_id, tier)
	queue_free()
	return true

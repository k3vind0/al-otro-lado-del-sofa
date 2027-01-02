class_name StatueAltar3D
extends Area3D
## Ancient hooded statue blessing altar: pay gold to bind a passive Ulti blessing for the rest of the run!

signal blessing_granted(blessing_id: String, name: String)

@export var cost_gold: int = V2Constants.STATUE_BLESSING_COST
@export var blessing_id: String = ""

var used: bool = false
var _glow: OmniLight3D = null
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	if blessing_id.is_empty():
		var keys: Array = StringsEs.STATUE_BLESSINGS.keys()
		if not keys.is_empty():
			blessing_id = str(keys[_rng.randi_range(0, keys.size() - 1)])

	add_to_group(V2Constants.GROUP_INTERACTABLE)
	collision_layer = V2Constants.LAYER_INTERACT
	collision_mask = V2Constants.LAYER_PLAYER
	monitoring = true

	var col := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 1.4
	col.shape = sph
	col.position = Vector3(0.0, 1.0, 0.0)
	add_child(col)

	var model: Node3D = AssetManifest.load_glb_scene("res://assets/models/props/prop_estatua_eco.glb", "statue", Color(0.68, 0.62, 0.56))
	add_child(model)

	_glow = OmniLight3D.new()
	_glow.light_color = V2Constants.COLOR_SOLAR_GOLD
	_glow.light_energy = 1.9
	_glow.omni_range = 5.5
	_glow.position = Vector3(0.0, 1.65, 0.45)
	_glow.shadow_enabled = false
	add_child(_glow)


func get_prompt_text() -> String:
	if used:
		return ""
	return StringsEs.STATUE_PROMPT_FMT % cost_gold


func interact(player: Node) -> bool:
	if used:
		return false
	var rs: Node = null
	if player != null and player.has_method("get_run_state"):
		rs = player.call("get_run_state") as Node
	if rs == null:
		rs = V2Constants.find_run_state(self)
	if rs == null or not rs.has_method("spend_gold") or not bool(rs.call("spend_gold", cost_gold)):
		HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 2.3, 0.0), "Falta oro (%d)" % cost_gold, V2Constants.COLOR_BLOOD_CRIMSON, 1.3)
		return false

	used = true
	if is_in_group(V2Constants.GROUP_INTERACTABLE):
		remove_from_group(V2Constants.GROUP_INTERACTABLE)
	if rs.has_method("set_statue_blessing"):
		rs.call("set_statue_blessing", blessing_id)

	var binfo: Dictionary = StringsEs.STATUE_BLESSINGS.get(blessing_id, {"name": "Bendición", "desc": ""}) as Dictionary
	var bname: String = str(binfo.get("name", "Bendición"))
	V2Constants.play_sfx(self, "sfx_statue_blessing")
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.5, 4.6, V2Constants.COLOR_SOLAR_GOLD, 0.55, 0.25)
	HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 2.4, 0.0), "¡%s!" % bname, V2Constants.COLOR_SOLAR_GOLD, 2.2)
	if _glow != null:
		_glow.light_energy = 3.2
	blessing_granted.emit(blessing_id, bname)
	return true

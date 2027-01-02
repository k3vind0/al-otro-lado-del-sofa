class_name CrystalResonator3D
extends StaticBody3D
## Interactive turquoise storm crystal pedestal: shooting or [F] unleashes chain lightning on 3 enemies!

signal discharged(hit_count: int)

const COOLDOWN_SEC: float = 4.2
const RANGE_M: float = 12.0
const DAMAGE: float = 42.0

var _cooldown: float = 0.0
var _glow: OmniLight3D = null
var _visual: Node3D = null


func _ready() -> void:
	add_to_group(V2Constants.GROUP_DAMAGEABLE)
	add_to_group(V2Constants.GROUP_INTERACTABLE)
	collision_layer = V2Constants.LAYER_ENEMY
	collision_mask = 0

	var col := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = 0.55
	cyl.height = 1.9
	col.shape = cyl
	col.position = Vector3(0.0, 0.95, 0.0)
	add_child(col)

	_visual = AssetManifest.load_glb_scene("res://assets/models/props/prop_resonador_cristal.glb", "crystal", V2Constants.COLOR_LIGHTNING_CYAN)
	add_child(_visual)

	_glow = OmniLight3D.new()
	_glow.light_color = V2Constants.COLOR_LIGHTNING_CYAN
	_glow.light_energy = 2.0
	_glow.omni_range = 5.5
	_glow.position = Vector3(0.0, 1.4, 0.0)
	_glow.shadow_enabled = false
	add_child(_glow)


func _process(delta: float) -> void:
	if _cooldown > 0.0:
		_cooldown = maxf(0.0, _cooldown - delta)
		if _glow != null:
			_glow.light_energy = 0.5
	elif _glow != null:
		_glow.light_energy = 1.95 + sin(Time.get_ticks_msec() * 0.005) * 0.35


func get_prompt_text() -> String:
	return "" if _cooldown > 0.0 else "[F] Activar Resonador"


func interact(_player: Node) -> void:
	trigger_discharge()


func take_damage(_amount: float, _hit_dir: Vector3 = Vector3.ZERO, _knockback: float = 0.0, _is_crit: bool = false) -> void:
	trigger_discharge()


func trigger_discharge() -> int:
	if _cooldown > 0.0:
		return 0
	var tree: SceneTree = get_tree()
	if tree == null:
		return 0

	var candidates: Array[Node3D] = []
	for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
		if n is Node3D and is_instance_valid(n):
			var en: Node3D = n as Node3D
			if global_position.distance_to(en.global_position) <= RANGE_M:
				candidates.append(en)
	if candidates.is_empty():
		return 0

	_cooldown = COOLDOWN_SEC
	V2Constants.play_sfx(self, "sfx_crystal_chain")
	V2Constants.add_camera_trauma(self, 0.28)
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 4.5, V2Constants.COLOR_LIGHTNING_CYAN, 0.4, 0.9)

	var hits: int = 0
	var prev_pos: Vector3 = global_position + Vector3(0.0, 1.45, 0.0)
	for en: Node3D in candidates:
		if hits >= 3:
			break
		HitFlashFX.spawn_lightning_arc(self, prev_pos, en.global_position + Vector3(0.0, 0.9, 0.0), V2Constants.COLOR_LIGHTNING_CYAN, 0.32)
		if en.has_method("take_damage"):
			en.call("take_damage", DAMAGE, (en.global_position - global_position).normalized(), 4.5, true)
		prev_pos = en.global_position + Vector3(0.0, 0.9, 0.0)
		hits += 1

	discharged.emit(hits)
	return hits

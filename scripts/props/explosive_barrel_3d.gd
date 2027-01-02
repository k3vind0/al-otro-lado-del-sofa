class_name ExplosiveBarrel3D
extends StaticBody3D
## Shootable ember barrel that explodes with fire AoE, camera shake, and chain reactions!

signal exploded(world_pos: Vector3)

const BLAST_RADIUS: float = 4.8
const ENEMY_DAMAGE: float = 78.0

var hp: float = 20.0
var _detonated: bool = false
var _visual: Node3D = null


func _ready() -> void:
	add_to_group(V2Constants.GROUP_DAMAGEABLE)
	add_to_group("explosive_barrel")
	collision_layer = V2Constants.LAYER_ENEMY
	collision_mask = 0

	var col := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = 0.46
	cyl.height = 1.08
	col.shape = cyl
	col.position = Vector3(0.0, 0.54, 0.0)
	add_child(col)

	_visual = AssetManifest.load_glb_scene("res://assets/models/props/prop_barril_brasa.glb", "barrel", V2Constants.COLOR_EMBER_ORANGE)
	add_child(_visual)

	var glow := OmniLight3D.new()
	glow.light_color = V2Constants.COLOR_EMBER_ORANGE
	glow.light_energy = 1.2
	glow.omni_range = 3.2
	glow.position = Vector3(0.0, 0.85, 0.0)
	glow.shadow_enabled = false
	add_child(glow)


func take_damage(amount: float, _hit_dir: Vector3 = Vector3.ZERO, _knockback: float = 0.0, _is_crit: bool = false) -> void:
	if _detonated:
		return
	hp -= amount
	if _visual != null:
		HitFlashFX.flash_meshes_emissive(_visual, V2Constants.COLOR_SOLAR_GOLD, 0.08)
	if hp <= 0.0:
		detonate()


func detonate() -> void:
	if _detonated:
		return
	_detonated = true
	var pos: Vector3 = global_position
	set_deferred("collision_layer", 0)
	visible = false

	V2Constants.play_sfx(self, "sfx_barrel_explode")
	V2Constants.add_camera_trauma(self, 0.55)
	HitFlashFX.spawn_shockwave_ring(self, pos, 0.4, BLAST_RADIUS, V2Constants.COLOR_EMBER_ORANGE, 0.42, 0.22)
	HitFlashFX.spawn_burst_particles(self, pos + Vector3(0.0, 0.65, 0.0), V2Constants.COLOR_EMBER_ORANGE, 24, 7.6)

	var tree: SceneTree = get_tree()
	if tree != null:
		for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
			if n is Node3D and is_instance_valid(n):
				var en: Node3D = n as Node3D
				if pos.distance_to(en.global_position) <= BLAST_RADIUS and en.has_method("take_damage"):
					en.call("take_damage", ENEMY_DAMAGE, (en.global_position - pos).normalized(), 9.0, true)
		# Chain reaction into adjacent barrels!
		for b: Node in tree.get_nodes_in_group("explosive_barrel"):
			if b != self and b is ExplosiveBarrel3D and is_instance_valid(b):
				var other: ExplosiveBarrel3D = b as ExplosiveBarrel3D
				if not other._detonated and pos.distance_to(other.global_position) <= BLAST_RADIUS:
					other.call_deferred("detonate")
		var player: Node3D = V2Constants.find_player(self)
		if player != null and player.global_position.y < 0.85 and pos.distance_to(player.global_position) <= 2.4:
			if player.has_method("take_damage"):
				player.call("take_damage", 1, pos)

	exploded.emit(pos)
	queue_free()

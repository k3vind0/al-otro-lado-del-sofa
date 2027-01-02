class_name DestructibleCrate3D
extends StaticBody3D
## Shootable slatted wooden supply crate that breaks cleanly into gold or small heart drops.

signal broken(world_pos: Vector3)

var hp: float = 18.0
var _broken: bool = false
var _visual: Node3D = null
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	add_to_group(V2Constants.GROUP_DAMAGEABLE)
	collision_layer = V2Constants.LAYER_ENEMY
	collision_mask = 0

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(1.0, 1.0, 1.0)
	col.shape = box
	col.position = Vector3(0.0, 0.5, 0.0)
	add_child(col)

	_visual = AssetManifest.load_glb_scene("res://assets/models/props/prop_caja_madera.glb", "crate", Color(0.58, 0.39, 0.20))
	add_child(_visual)


func take_damage(amount: float, _hit_dir: Vector3 = Vector3.ZERO, _knockback: float = 0.0, _is_crit: bool = false) -> void:
	if _broken:
		return
	hp -= amount
	if _visual != null:
		HitFlashFX.flash_meshes_emissive(_visual, Color(0.95, 0.82, 0.58), 0.06)
	if hp <= 0.0:
		_shatter()


func _shatter() -> void:
	if _broken:
		return
	_broken = true
	var pos: Vector3 = global_position
	V2Constants.play_sfx(self, "sfx_crate_break")
	HitFlashFX.spawn_burst_particles(self, pos + Vector3(0.0, 0.5, 0.0), Color(0.62, 0.42, 0.22), 12, 4.8)

	var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
	if parent_node != null:
		var coins: int = _rng.randi_range(1, 3)
		for i: int in coins:
			var coin := GoldCoin3D.new()
			coin.kind = "gold"
			coin.value = 1
			parent_node.add_child(coin)
			coin.global_position = pos + Vector3(0.0, 0.6, 0.0)
			coin.launch_random(_rng)
		if _rng.randf() <= 0.22:
			var heart := GoldCoin3D.new()
			heart.kind = "heart"
			heart.value = 1
			parent_node.add_child(heart)
			heart.global_position = pos + Vector3(0.0, 0.65, 0.0)
			heart.launch_random(_rng)

	broken.emit(pos)
	queue_free()

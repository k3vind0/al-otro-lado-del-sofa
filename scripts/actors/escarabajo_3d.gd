class_name Escarabajo3D
extends EnemyBase3D
## Ash beetle swarm mob: rushes aggressively and detonates in a volcanic chain-blast on death!

const BLAST_RADIUS: float = 3.2
var _blast_done: bool = false


func _init() -> void:
	enemy_id = "escarabajo"
	display_name = "Escarabajo de Ceniza"
	glb_path = "res://assets/models/chars/mob_escarabajo.glb"
	max_hp = 34.0
	move_speed = 5.4
	contact_damage = 1
	attack_range = 2.0
	gold_drop_min = 1
	gold_drop_max = 3
	shard_drop_chance = 0.16
	heart_drop_chance = 0.10
	knockback_resist = 0.05
	accent_color = Color(1.0, 0.42, 0.14, 1.0)


func _setup_collision() -> void:
	var col := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.42
	col.shape = sph
	col.position = Vector3(0.0, 0.42, 0.0)
	add_child(col)


func _ai_step(delta: float) -> void:
	var to_p: Vector3 = _dir_to_player()
	if to_p == Vector3.ZERO:
		velocity = Vector3.ZERO
		return
	var weave := Vector3(-to_p.z, 0.0, to_p.x) * sin(Time.get_ticks_msec() * 0.008) * 0.35
	velocity = (to_p + weave).normalized() * _get_effective_speed()
	_face_direction(to_p, delta, 14.0)


func _die() -> void:
	if not _blast_done:
		_blast_done = true
		_trigger_death_explosion()
	super._die()


func _trigger_death_explosion() -> void:
	var pos: Vector3 = global_position
	V2Constants.play_sfx(self, "sfx_barrel_explode")
	V2Constants.add_camera_trauma(self, 0.25)
	HitFlashFX.spawn_shockwave_ring(self, pos, 0.3, BLAST_RADIUS, V2Constants.COLOR_EMBER_ORANGE, 0.36, 0.18)
	HitFlashFX.spawn_burst_particles(self, pos + Vector3(0.0, 0.45, 0.0), V2Constants.COLOR_EMBER_ORANGE, 16, 6.2)

	var tree: SceneTree = get_tree()
	if tree == null:
		return
	# Damages nearby mobs in chain reaction!
	for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
		if n == self or not (n is Node3D) or not is_instance_valid(n):
			continue
		var en: Node3D = n as Node3D
		if pos.distance_to(en.global_position) <= BLAST_RADIUS and en.has_method("take_damage"):
			en.call("take_damage", 28.0, (en.global_position - pos).normalized(), 6.5, true)
	# Also hurt grounded player if caught too close
	if target_player != null and is_instance_valid(target_player):
		if target_player.global_position.y < 0.72 and pos.distance_to(target_player.global_position) <= BLAST_RADIUS * 0.78:
			if target_player.has_method("take_damage"):
				target_player.call("take_damage", 1, pos)

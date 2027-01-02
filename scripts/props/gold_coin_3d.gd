class_name GoldCoin3D
extends Area3D
## Bouncy magnetic pickup for gold coins, memory shards, and small vitality hearts.

signal collected(kind: String, value: int)

@export_enum("gold", "shard", "heart") var kind: String = "gold"
@export var value: int = 1

var _vel: Vector3 = Vector3.ZERO
var _grounded: bool = false
var _spin_phase: float = 0.0
var _collected: bool = false
var _visual: Node3D = null


func _ready() -> void:
	collision_layer = V2Constants.LAYER_PICKUP
	collision_mask = V2Constants.LAYER_PLAYER
	monitoring = true
	monitorable = false
	_spin_phase = randf_range(0.0, TAU)

	var col := CollisionShape3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.45
	col.shape = sph
	add_child(col)

	match kind:
		"gold":
			_visual = AssetManifest.load_glb_scene("res://assets/models/props/prop_moneda.glb", "coin", V2Constants.COLOR_SOLAR_GOLD)
		"shard":
			_visual = _build_gem_mesh(V2Constants.COLOR_VOID_VIOLET)
		"heart":
			_visual = _build_gem_mesh(V2Constants.COLOR_BLOOD_CRIMSON)
	add_child(_visual)

	var glow := OmniLight3D.new()
	glow.light_color = _get_color()
	glow.light_energy = 1.05
	glow.omni_range = 2.4
	glow.shadow_enabled = false
	add_child(glow)


func _build_gem_mesh(color: Color) -> Node3D:
	var holder := Node3D.new()
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.24, 0.34, 0.24)
	mi.mesh = bm
	mi.rotation_degrees = Vector3(22.0, 45.0, 22.0)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 2.2
	mat.roughness = 0.2
	mi.material_override = mat
	holder.add_child(mi)
	return holder


func _get_color() -> Color:
	match kind:
		"shard":
			return V2Constants.COLOR_VOID_VIOLET
		"heart":
			return V2Constants.COLOR_BLOOD_CRIMSON
		_:
			return V2Constants.COLOR_SOLAR_GOLD


func launch_random(rng: RandomNumberGenerator = null) -> void:
	var gen: RandomNumberGenerator = rng
	if gen == null:
		gen = RandomNumberGenerator.new()
		gen.randomize()
	var angle: float = gen.randf_range(0.0, TAU)
	var horiz: float = gen.randf_range(1.6, 4.2)
	_vel = Vector3(cos(angle) * horiz, gen.randf_range(3.8, 5.8), sin(angle) * horiz)
	_grounded = false


func _physics_process(delta: float) -> void:
	if _collected:
		return

	_spin_phase += delta * 4.2
	if _visual != null:
		_visual.rotate_y(delta * 3.8)
		_visual.position.y = sin(_spin_phase) * 0.08

	if not _grounded:
		_vel.y -= 16.0 * delta
		global_position += _vel * delta
		if global_position.y <= 0.30:
			global_position.y = 0.30
			if absf(_vel.y) > 1.8:
				_vel.y = -_vel.y * 0.35
				_vel.x *= 0.55
				_vel.z *= 0.55
			else:
				_vel = Vector3.ZERO
				_grounded = true

	var player: Node3D = V2Constants.find_player(self)
	if player == null:
		return
	var to_p: Vector3 = player.global_position + Vector3(0.0, 0.5, 0.0) - global_position
	var dist: float = to_p.length()
	if dist <= V2Constants.PICKUP_COLLECT_RADIUS:
		_collect()
	elif dist <= V2Constants.PICKUP_MAGNET_RADIUS:
		var pull_spd: float = lerpf(15.0, 5.5, dist / V2Constants.PICKUP_MAGNET_RADIUS)
		global_position += to_p.normalized() * pull_spd * delta


func _collect() -> void:
	if _collected:
		return
	_collected = true
	var rs: Node = V2Constants.find_run_state(self)
	match kind:
		"gold":
			if rs != null and rs.has_method("add_gold"):
				rs.call("add_gold", value)
			V2Constants.play_sfx(self, "sfx_coin")
		"shard":
			if rs != null and rs.has_method("add_shards_earned"):
				rs.call("add_shards_earned", value)
			V2Constants.play_sfx(self, "sfx_shield_regen")
			HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 0.6, 0.0), "+%d Frag." % value, V2Constants.COLOR_VOID_VIOLET, 1.0)
		"heart":
			if rs != null and rs.has_method("heal_hp"):
				rs.call("heal_hp", value)
			V2Constants.play_sfx(self, "sfx_shield_regen")
			HitFlashFX.spawn_floating_text(self, global_position + Vector3(0.0, 0.6, 0.0), "+%d HP" % value, V2Constants.COLOR_BLOOD_CRIMSON, 1.0)
	collected.emit(kind, value)
	HitFlashFX.spawn_impact_sparks(self, global_position, _get_color(), 4, 0.4)
	queue_free()

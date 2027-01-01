class_name LupaBeam
extends Node3D

var light_zone: LightZone = null

var _registry: LightZoneRegistry = null
var _elapsed: float = 0.0
var _active: bool = false
var _disc: MeshInstance3D = null


func _init() -> void:
	_disc = MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = GameConstants.LUPA_BEAM_RADIUS
	cyl.bottom_radius = GameConstants.LUPA_BEAM_RADIUS
	cyl.height = 0.03
	cyl.radial_segments = 24
	_disc.mesh = cyl
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(Palette.LAMP_YELLOW.r, Palette.LAMP_YELLOW.g, Palette.LAMP_YELLOW.b, 0.34)
	mat.emission_enabled = true
	mat.emission = Palette.SOLAR_OCHRE
	mat.emission_energy_multiplier = 0.85
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_disc.material_override = mat
	_disc.position = Vector3(0.0, 0.04, 0.0)
	add_child(_disc)


func setup(world_pos: Vector3, registry: LightZoneRegistry) -> void:
	_registry = registry
	_elapsed = 0.0
	_active = true
	if is_inside_tree():
		global_position = world_pos
	else:
		position = world_pos
	if light_zone == null:
		light_zone = LightZone.new()
		light_zone.position = Vector3(0.0, 0.9, 0.0)
		add_child(light_zone)
	light_zone.setup_cylinder(GameConstants.LUPA_BEAM_RADIUS, 2.8, true, LightZone.ZoneSource.LUPA_BEAM)
	if _registry != null:
		_registry.register_zone(light_zone)


func tick(delta: float, sticker_mgr: StickerManager, players: Array[PlayerController]) -> void:
	if not _active:
		return
	_elapsed += delta
	if _elapsed >= GameConstants.LUPA_BEAM_DURATION:
		clear_and_remove()
		return
	if sticker_mgr != null:
		var origin := global_position if is_inside_tree() else position
		for p: PlayerController in players:
			if p == null or not is_instance_valid(p):
				continue
			var p_pos := p.global_position if p.is_inside_tree() else p.position
			if p_pos.distance_to(origin) <= GameConstants.LUPA_BEAM_RADIUS + 0.5:
				sticker_mgr.reduce_cooldown(p.player_slot, delta * 0.65)


func is_active() -> bool:
	return _active


func clear_and_remove() -> void:
	if not _active:
		return
	_active = false
	if light_zone != null:
		light_zone.set_lit(false)
		if _registry != null:
			_registry.unregister_zone(light_zone)
	queue_free()

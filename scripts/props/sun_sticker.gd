class_name SunSticker
extends Node3D

var light_zone: LightZone = null

var _registry: LightZoneRegistry = null
var _active: bool = false
var _decal: Sprite3D = null
var _glow_disc: MeshInstance3D = null


func _init() -> void:
	_glow_disc = MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = GameConstants.STICKER_RADIUS
	cyl.bottom_radius = GameConstants.STICKER_RADIUS
	cyl.height = 0.02
	cyl.radial_segments = 24
	_glow_disc.mesh = cyl
	var gmat := StandardMaterial3D.new()
	gmat.albedo_color = Color(Palette.SUN_GOLD.r, Palette.SUN_GOLD.g, Palette.SUN_GOLD.b, 0.24)
	gmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_glow_disc.material_override = gmat
	_glow_disc.position = Vector3(0.0, 0.015, 0.0)
	add_child(_glow_disc)

	_decal = Sprite3D.new()
	var tex := AssetManifest.get_ui_texture("sticker_sol")
	if tex == null:
		var frames := CutoutSpriteFactory.get_frames(&"sun_sticker")
		if not frames.is_empty():
			tex = frames[0]
	if tex != null:
		_decal.texture = tex
		if tex.get_height() > 0:
			_decal.pixel_size = 2.1 / float(tex.get_height())
		else:
			_decal.pixel_size = 0.032
	_decal.rotation_degrees = Vector3(-90.0, 0.0, 0.0)
	_decal.position = Vector3(0.0, 0.035, 0.0)
	_decal.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	_decal.alpha_scissor_threshold = 0.25
	add_child(_decal)


func setup(world_pos: Vector3, registry: LightZoneRegistry) -> void:
	_registry = registry
	_active = true
	if is_inside_tree():
		global_position = world_pos
	else:
		position = world_pos
	if light_zone == null:
		light_zone = LightZone.new()
		light_zone.position = Vector3(0.0, 0.8, 0.0)
		add_child(light_zone)
	light_zone.setup_cylinder(GameConstants.STICKER_RADIUS, 2.5, true, LightZone.ZoneSource.STICKER_SUN)
	if _registry != null:
		_registry.register_zone(light_zone)


func is_active() -> bool:
	return _active


func peel_and_remove() -> void:
	if not _active:
		return
	_active = false
	if light_zone != null:
		light_zone.set_lit(false)
		if _registry != null:
			_registry.unregister_zone(light_zone)
	queue_free()

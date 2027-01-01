class_name LampSwitch
extends Area3D

signal lit_changed(is_lit: bool)

var is_lit: bool = false
var light_zone: LightZone = null

var _cap_mat: StandardMaterial3D = null
var _cap_mesh: MeshInstance3D = null


func _init() -> void:
	collision_layer = GameConstants.LAYER_INTERACTABLES
	collision_mask = GameConstants.LAYER_PLAYERS
	monitoring = true
	monitorable = true

	var cs := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = 0.55
	cyl.height = 1.1
	cs.shape = cyl
	cs.position = Vector3(0.0, 0.5, 0.0)
	add_child(cs)

	var base := MeshInstance3D.new()
	var base_mesh := CylinderMesh.new()
	base_mesh.top_radius = 0.24
	base_mesh.bottom_radius = 0.28
	base_mesh.height = 0.08
	base.mesh = base_mesh
	var base_mat := StandardMaterial3D.new()
	base_mat.albedo_color = Palette.KRAFT_DARK
	base_mat.roughness = 0.85
	base.material_override = base_mat
	base.position = Vector3(0.0, 0.04, 0.0)
	add_child(base)

	_cap_mesh = MeshInstance3D.new()
	var cap_cyl := CylinderMesh.new()
	cap_cyl.top_radius = 0.17
	cap_cyl.bottom_radius = 0.20
	cap_cyl.height = 0.12
	_cap_mesh.mesh = cap_cyl
	_cap_mat = StandardMaterial3D.new()
	_cap_mat.albedo_color = Palette.TERRACOTTA
	_cap_mat.roughness = 0.65
	_cap_mesh.material_override = _cap_mat
	_cap_mesh.position = Vector3(0.0, 0.13, 0.0)
	add_child(_cap_mesh)


func setup(pos: Vector3, zone: LightZone) -> void:
	if is_inside_tree():
		global_position = pos
	else:
		position = pos
	light_zone = zone
	is_lit = false
	if light_zone != null:
		light_zone.set_lit(false)
	_refresh_visuals()


func interact() -> bool:
	if is_lit:
		return false
	is_lit = true
	if light_zone != null:
		light_zone.set_lit(true)
	_refresh_visuals()
	lit_changed.emit(true)
	return true


func reset_off() -> void:
	is_lit = false
	if light_zone != null:
		light_zone.set_lit(false)
	_refresh_visuals()
	lit_changed.emit(false)


func extinguish() -> bool:
	if not is_lit:
		return false
	reset_off()
	return true


func _refresh_visuals() -> void:
	if _cap_mat == null or _cap_mesh == null:
		return
	if is_lit:
		_cap_mat.albedo_color = Palette.LAMP_YELLOW
		_cap_mat.emission_enabled = true
		_cap_mat.emission = Palette.SOLAR_OCHRE
		_cap_mat.emission_energy_multiplier = 1.6
		_cap_mesh.position = Vector3(0.0, 0.10, 0.0)
	else:
		_cap_mat.albedo_color = Palette.TERRACOTTA
		_cap_mat.emission_enabled = false
		_cap_mesh.position = Vector3(0.0, 0.14, 0.0)

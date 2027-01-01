class_name AmbientParticles
extends Node3D


static func create_dust_motes(center: Vector3, extents: Vector3, color: Color = Palette.LAMP_YELLOW, count: int = 24) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.position = center
	p.amount = count
	p.lifetime = 5.5
	p.preprocess = 2.0
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = extents
	p.direction = Vector3(0.1, 1.0, 0.05)
	p.spread = 35.0
	p.gravity = Vector3(0.0, 0.05, 0.0)
	p.initial_velocity_min = 0.08
	p.initial_velocity_max = 0.25
	p.scale_amount_min = 0.04
	p.scale_amount_max = 0.09
	var sphere := SphereMesh.new()
	sphere.radius = 0.5
	sphere.height = 1.0
	sphere.radial_segments = 6
	sphere.rings = 4
	p.mesh = sphere
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(color.r, color.g, color.b, 0.72)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 1.4
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	p.material_override = mat
	return p


static func create_burst(world_pos: Vector3, color: Color = Palette.SUN_GOLD, count: int = 16) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.position = world_pos
	p.amount = count
	p.one_shot = true
	p.explosiveness = 0.92
	p.lifetime = 0.75
	p.direction = Vector3(0.0, 1.0, 0.0)
	p.spread = 70.0
	p.gravity = Vector3(0.0, -4.5, 0.0)
	p.initial_velocity_min = 1.8
	p.initial_velocity_max = 3.8
	p.scale_amount_min = 0.06
	p.scale_amount_max = 0.14
	var mesh := BoxMesh.new()
	mesh.size = Vector3(0.8, 0.8, 0.8)
	p.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 1.6
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	p.material_override = mat
	p.emitting = true
	return p

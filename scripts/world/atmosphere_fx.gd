class_name AtmosphereFX
extends RefCounted
## Shared 3D atmospheric lighting, volumetric fog, torch flicker, particles,
## runic door barriers, and GLB anchor/collider helpers for Godot 4.8 Forward+.


static func build_dark_environment(
	fog_color: Color = Color("#16141e"),
	fog_density: float = 0.011,
	ambient_color: Color = Color("#343044"),
	ambient_energy: float = 0.42,
	use_volumetric: bool = true,
	vol_density: float = 0.018
) -> WorldEnvironment:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	# Never pure #000000; rich dark obsidian-indigo base.
	env.background_color = Color("#111018")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = ambient_color
	env.ambient_light_energy = ambient_energy

	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.08
	env.glow_enabled = true
	env.glow_intensity = 0.45
	env.glow_strength = 0.92
	env.glow_bloom = 0.08
	env.glow_hdr_threshold = 1.05

	env.ssao_enabled = true
	env.ssao_radius = 1.55
	env.ssao_intensity = 1.85
	env.ssao_power = 1.45
	env.ssao_light_affect = 0.25

	env.fog_enabled = true
	env.fog_light_color = fog_color
	env.fog_density = fog_density
	env.fog_aerial_perspective = 0.35

	if use_volumetric:
		env.volumetric_fog_enabled = true
		env.volumetric_fog_density = vol_density
		env.volumetric_fog_albedo = fog_color.lightened(0.28)
		env.volumetric_fog_emission = Color("#1b1726")
		env.volumetric_fog_emission_energy = 0.14
		env.volumetric_fog_anisotropy = 0.38
		env.volumetric_fog_length = 48.0

	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = env
	return we


static func create_key_dir_light(
	rot_deg: Vector3 = Vector3(-56.0, -32.0, 0.0),
	color: Color = Color("#8f9ac2"),
	energy: float = 0.62,
	shadows: bool = true
) -> DirectionalLight3D:
	var sun := DirectionalLight3D.new()
	sun.name = "RimDirectionalLight"
	sun.rotation_degrees = rot_deg
	sun.light_color = color
	sun.light_energy = energy
	sun.shadow_enabled = shadows
	sun.shadow_bias = 0.06
	sun.directional_shadow_max_distance = 55.0
	return sun


static func spawn_torch_light(
	parent: Node3D,
	world_pos: Vector3,
	color: Color = Color("#ff9c42"),
	energy: float = 2.8,
	range_m: float = 11.5,
	cast_shadow: bool = false,
	add_flame: bool = true
) -> Dictionary:
	var holder := Node3D.new()
	holder.name = "TorchFX"
	parent.add_child(holder)
	holder.global_position = world_pos

	var omni := OmniLight3D.new()
	omni.light_color = color
	omni.light_energy = energy
	omni.omni_range = range_m
	omni.omni_attenuation = 1.25
	omni.shadow_enabled = cast_shadow
	holder.add_child(omni)

	if add_flame:
		var flame_shader := Shader.new()
		flame_shader.code = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		MAIN_CAM_INV_VIEW_MATRIX[0],
		MAIN_CAM_INV_VIEW_MATRIX[1],
		MAIN_CAM_INV_VIEW_MATRIX[2],
		MODEL_MATRIX[3]
	);
	MODELVIEW_MATRIX = MODELVIEW_MATRIX * mat4(
		vec4(length(MODEL_MATRIX[0].xyz), 0.0, 0.0, 0.0),
		vec4(0.0, length(MODEL_MATRIX[1].xyz), 0.0, 0.0),
		vec4(0.0, 0.0, length(MODEL_MATRIX[2].xyz), 0.0),
		vec4(0.0, 0.0, 0.0, 1.0)
	);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	p.y = -p.y;
	float sway = sin(TIME * 9.0 + p.y * 5.0) * 0.08 * clamp(p.y + 0.6, 0.0, 1.2);
	p.x += sway;
	float taper = mix(1.0, 0.28, clamp((p.y + 0.85) * 0.58, 0.0, 1.0));
	float d = length(vec2(p.x / max(taper, 0.12), (p.y + 0.12) * 0.92));
	float shape = smoothstep(0.88, 0.14, d);
	float core = smoothstep(0.45, 0.02, d);
	vec3 col = mix(vec3(1.0, 0.36, 0.06), vec3(1.0, 0.88, 0.52), core);
	ALBEDO = col * (2.6 + core * 2.2);
	ALPHA = clamp(shape * smoothstep(-1.0, -0.55, p.y) * 0.92, 0.0, 1.0);
}
"""
		var flame_mat := ShaderMaterial.new()
		flame_mat.shader = flame_shader

		var flame_mesh := QuadMesh.new()
		flame_mesh.size = Vector2(0.32, 0.48)
		var flame := MeshInstance3D.new()
		flame.mesh = flame_mesh
		flame.material_override = flame_mat
		flame.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		flame.position = Vector3(0.0, 0.18, 0.0)
		holder.add_child(flame)

	return {
		"light": omni,
		"base_energy": energy,
		"phase": float(absi(int(world_pos.x * 37.0 + world_pos.z * 19.0)) % 100) * 0.17,
		"speed": 5.5 + float(absi(int(world_pos.z * 13.0)) % 5) * 0.55,
	}


static func update_torch_flickers(flickers: Array[Dictionary], elapsed: float) -> void:
	for entry in flickers:
		var light := entry.get("light") as OmniLight3D
		if not is_instance_valid(light):
			continue
		var base_e: float = float(entry.get("base_energy", 2.5))
		var phase: float = float(entry.get("phase", 0.0))
		var spd: float = float(entry.get("speed", 6.0))
		var wave: float = (
			sin(elapsed * spd + phase) * 0.11
			+ sin(elapsed * spd * 2.17 + phase * 1.9) * 0.06
		)
		light.light_energy = maxf(0.2, base_e * (1.0 + wave))


static func spawn_crystal_light(
	parent: Node3D,
	world_pos: Vector3,
	color: Color = Color("#46d6c3"),
	energy: float = 2.6,
	range_m: float = 12.0
) -> Dictionary:
	var omni := OmniLight3D.new()
	omni.light_color = color
	omni.light_energy = energy
	omni.omni_range = range_m
	omni.omni_attenuation = 1.2
	omni.shadow_enabled = false
	parent.add_child(omni)
	omni.global_position = world_pos
	return {
		"light": omni,
		"base_energy": energy,
		"phase": world_pos.x * 0.6 + world_pos.z * 0.3,
		"speed": 1.6,
	}


static func spawn_floating_embers(
	parent: Node3D,
	center: Vector3,
	box_extents: Vector3,
	amount: int = 48,
	color: Color = Color("#ffae4a"),
	rise_speed: float = 0.65
) -> GPUParticles3D:
	var p := GPUParticles3D.new()
	p.name = "FloatingEmbers"
	p.amount = amount
	p.lifetime = 4.6
	p.preprocess = 2.2
	p.randomness = 0.55
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = box_extents
	pm.direction = Vector3(0.0, 1.0, 0.0)
	pm.spread = 28.0
	pm.initial_velocity_min = rise_speed * 0.35
	pm.initial_velocity_max = rise_speed
	pm.gravity = Vector3(0.0, 0.08, 0.0)
	pm.scale_min = 0.55
	pm.scale_max = 1.35
	pm.color = color
	p.process_material = pm

	var quad := QuadMesh.new()
	quad.size = Vector2(0.11, 0.11)
	var ember_shader := Shader.new()
	ember_shader.code = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;

uniform vec4 spark_color : source_color = vec4(1.0, 0.68, 0.28, 1.0);

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		MAIN_CAM_INV_VIEW_MATRIX[0],
		MAIN_CAM_INV_VIEW_MATRIX[1],
		MAIN_CAM_INV_VIEW_MATRIX[2],
		MODEL_MATRIX[3]
	);
	MODELVIEW_MATRIX = MODELVIEW_MATRIX * mat4(
		vec4(length(MODEL_MATRIX[0].xyz), 0.0, 0.0, 0.0),
		vec4(0.0, length(MODEL_MATRIX[1].xyz), 0.0, 0.0),
		vec4(0.0, 0.0, length(MODEL_MATRIX[2].xyz), 0.0),
		vec4(0.0, 0.0, 0.0, 1.0)
	);
}

void fragment() {
	float d = length(UV * 2.0 - 1.0);
	float glow = smoothstep(0.95, 0.08, d);
	float core = smoothstep(0.45, 0.0, d);
	ALBEDO = mix(spark_color.rgb, vec3(1.0, 0.96, 0.85), core) * 3.0;
	ALPHA = glow * 0.88;
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = ember_shader
	mat.set_shader_parameter("spark_color", color)
	quad.material = mat
	p.draw_pass_1 = quad

	parent.add_child(p)
	p.global_position = center
	return p


static func create_runic_seal_shader(color: Color = Color("#e38b47")) -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;

uniform vec4 barrier_color : source_color = vec4(0.92, 0.52, 0.22, 1.0);
uniform float intensity : hint_range(0.0, 3.0) = 1.5;

void fragment() {
	float bars = smoothstep(0.35, 0.65, abs(sin((UV.x * 8.0) * 3.14159)));
	float scan = sin(UV.y * 28.0 - TIME * 4.5) * 0.2 + 0.8;
	float edge = pow(1.0 - abs(UV.x * 2.0 - 1.0), 0.7) * (1.0 - smoothstep(0.85, 1.0, UV.y));
	float runes = smoothstep(0.78, 0.92, sin(UV.x * 22.0 + TIME * 1.1) * cos(UV.y * 16.0 - TIME * 1.8));
	float alpha = (bars * 0.28 + runes * 0.65 + (1.0 - edge) * 0.22) * scan * 0.72;
	ALBEDO = barrier_color.rgb * intensity;
	ALPHA = clamp(alpha, 0.0, 0.85);
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("barrier_color", color)
	mat.set_shader_parameter("intensity", 1.85)
	return mat


static func create_floor_sigil(radius: float, color: Color) -> MeshInstance3D:
	var shader := Shader.new()
	shader.code = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;

uniform vec4 ring_color : source_color = vec4(0.85, 0.66, 0.32, 1.0);
uniform float pulse_speed = 2.1;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float d = length(p);
	float outer = smoothstep(0.94, 0.90, d) * smoothstep(0.79, 0.83, d);
	float inner = smoothstep(0.60, 0.57, d) * smoothstep(0.50, 0.53, d);
	float angle = atan(p.y, p.x) + TIME * 0.45;
	float ticks = step(0.35, sin(angle * 12.0)) * smoothstep(0.82, 0.78, d) * smoothstep(0.60, 0.64, d);
	float glow = smoothstep(0.95, 0.15, d) * 0.16;
	float pulse = 0.78 + 0.22 * sin(TIME * pulse_speed);
	ALBEDO = ring_color.rgb * (1.25 + pulse * 0.55);
	ALPHA = clamp((outer * 0.95 + inner * 0.75 + ticks * 0.7 + glow) * pulse, 0.0, 0.92);
}
"""
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("ring_color", color)
	var mesh := PlaneMesh.new()
	mesh.size = Vector2(radius * 2.0, radius * 2.0)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func find_node_ci(root: Node, target_name: String) -> Node3D:
	var needle: String = target_name.to_lower()
	return _find_node_ci_recursive(root, needle)


static func _find_node_ci_recursive(node: Node, needle: String) -> Node3D:
	if node is Node3D and node.name.to_lower() == needle:
		return node as Node3D
	for child in node.get_children():
		var found: Node3D = _find_node_ci_recursive(child, needle)
		if found != null:
			return found
	return null


static func find_anchors_by_prefix(root: Node, prefix: String) -> Array[Node3D]:
	var found: Array[Node3D] = []
	var lower_prefix: String = prefix.to_lower()
	_collect_prefix(root, lower_prefix, found)
	found.sort_custom(func(a: Node3D, b: Node3D) -> bool:
		return a.name.naturalnocasecmp_to(b.name) < 0
	)
	return found


static func _collect_prefix(node: Node, lower_prefix: String, out: Array[Node3D]) -> void:
	if node is Node3D and node.name.to_lower().begins_with(lower_prefix):
		out.append(node as Node3D)
	for child in node.get_children():
		_collect_prefix(child, lower_prefix, out)


static func configure_world_colliders(root: Node, world_layer: int = 1) -> int:
	var count: int = 0
	count += _configure_colliders_recursive(root, world_layer)
	return count


static func _configure_colliders_recursive(node: Node, world_layer: int) -> int:
	var count: int = 0
	if node is StaticBody3D:
		var sb := node as StaticBody3D
		sb.collision_layer = world_layer
		sb.collision_mask = 0
		count += 1
	elif node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var lower_name: String = mi.name.to_lower()
		# Hide Godot raw collision proxy meshes if any survived naming.
		if lower_name.ends_with("-convcolonly") or lower_name.ends_with("-colonly"):
			mi.visible = false
	for child in node.get_children():
		count += _configure_colliders_recursive(child, world_layer)
	return count

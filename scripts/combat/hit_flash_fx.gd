class_name HitFlashFX
extends RefCounted
## Procedural 3D juice helpers: sparks, muzzle flashes, shockwaves, lightning arcs, translucent telegraph rings, safe token hit-stop.

static var _hit_stop_until_usec: int = 0
static var _hit_stop_prev_scale: float = 1.0
static var _hit_stop_active: bool = false
static var _hit_stop_token: int = 0
static var _telegraph_shader: Shader = null
static var _solar_ray_shader: Shader = null


static func _get_solar_ray_shader() -> Shader:
	if _solar_ray_shader == null:
		_solar_ray_shader = Shader.new()
		_solar_ray_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back;

uniform vec4 ray_color : source_color = vec4(1.0, 0.84, 0.34, 1.0);
uniform float ray_alpha : hint_range(0.0, 1.0) = 0.30;

void fragment() {
	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float edge_fade = pow(ndv, 1.65);
	float height_fade = smoothstep(0.0, 0.14, UV.y) * pow(max(1.0 - UV.y, 0.0), 1.35);
	float alpha = edge_fade * height_fade * ray_alpha;
	ALBEDO = ray_color.rgb * (1.25 + 0.45 * edge_fade);
	ALPHA = clamp(alpha, 0.0, 0.65);
}
"""
	return _solar_ray_shader


static func _get_telegraph_shader() -> Shader:
	if _telegraph_shader == null:
		_telegraph_shader = Shader.new()
		_telegraph_shader.code = """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix;

uniform vec4 ring_color : source_color = vec4(0.92, 0.22, 0.26, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	float r = length(UV - vec2(0.5)) * 2.0;
	if (r > 1.0) {
		discard;
	}
	float pulse = 0.88 + 0.12 * sin(TIME * 20.0);
	float outer_rim = smoothstep(0.84, 0.91, r) * (1.0 - smoothstep(0.96, 1.0, r));
	float sweep_rim = smoothstep(progress - 0.09, progress - 0.015, r) * (1.0 - smoothstep(progress, progress + 0.035, r));
	float inner_fill = smoothstep(progress + 0.02, progress - 0.04, r) * (0.14 + 0.08 * progress);
	float faint_base = 0.07 * (1.0 - smoothstep(0.86, 1.0, r));

	float rim_mask = clamp(outer_rim * 0.95 + sweep_rim * 0.72, 0.0, 1.0) * pulse;
	float fill_mask = clamp(inner_fill + faint_base, 0.0, 0.24);
	float alpha = clamp(max(rim_mask * 0.92, fill_mask), 0.0, 0.94);

	vec3 col = mix(ring_color.rgb * 0.72, ring_color.rgb * 1.45 + vec3(0.18, 0.14, 0.14), clamp(rim_mask, 0.0, 1.0));
	ALBEDO = col;
	ALPHA = alpha;
}
"""
	return _telegraph_shader


static func apply_hit_stop(node: Node, duration: float = 0.042, slow_scale: float = 0.12) -> void:
	if node == null or duration <= 0.0 or not node.is_inside_tree():
		return
	var tree: SceneTree = node.get_tree()
	if tree == null:
		return
	var clamped_dur: float = minf(duration, 0.12)
	var now: int = Time.get_ticks_usec()
	if not _hit_stop_active:
		# Never capture an already slowed scale as baseline
		_hit_stop_prev_scale = 1.0 if Engine.time_scale < 0.85 else Engine.time_scale
		_hit_stop_active = true
	_hit_stop_token += 1
	var my_token: int = _hit_stop_token
	_hit_stop_until_usec = maxi(_hit_stop_until_usec, now + ceili(clamped_dur * 1_000_000.0))
	Engine.time_scale = minf(Engine.time_scale, clampf(slow_scale, 0.08, 0.95))
	var timer: SceneTreeTimer = tree.create_timer(clamped_dur, true, false, true)
	timer.timeout.connect(func() -> void:
		_try_restore_hit_stop(my_token)
	, CONNECT_ONE_SHOT)


static func _try_restore_hit_stop(token: int) -> void:
	if not _hit_stop_active:
		Engine.time_scale = 1.0
		return
	if token == _hit_stop_token or Time.get_ticks_usec() >= _hit_stop_until_usec:
		Engine.time_scale = _hit_stop_prev_scale if _hit_stop_prev_scale >= 0.85 else 1.0
		_hit_stop_active = false
		_hit_stop_until_usec = 0


static func reset_hit_stop() -> void:
	_hit_stop_token += 1
	_hit_stop_active = false
	_hit_stop_until_usec = 0
	_hit_stop_prev_scale = 1.0
	Engine.time_scale = 1.0


static func _get_fx_root(node: Node) -> Node:
	if node == null or not node.is_inside_tree():
		return null
	var tree: SceneTree = node.get_tree()
	if tree == null:
		return null
	if tree.current_scene != null:
		return tree.current_scene
	return tree.root


static func spawn_impact_sparks(context: Node, world_pos: Vector3, color: Color, count: int = 8, radius: float = 0.7) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var holder := Node3D.new()
	holder.name = "ImpactSparks"
	root.add_child(holder)
	holder.global_position = world_pos

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 2.6

	var mesh := BoxMesh.new()
	mesh.size = Vector3(0.06, 0.06, 0.20)

	var tween: Tween = holder.create_tween()
	tween.set_parallel(true)
	for i: int in count:
		var spark := MeshInstance3D.new()
		spark.mesh = mesh
		spark.material_override = mat
		holder.add_child(spark)
		var angle: float = (TAU / maxf(1.0, float(count))) * float(i) + randf_range(-0.3, 0.3)
		var pitch: float = randf_range(0.15, 0.85)
		var dist: float = randf_range(radius * 0.55, radius * 1.35)
		var target := Vector3(cos(angle) * dist, sin(pitch) * dist * 0.8, sin(angle) * dist)
		spark.look_at_from_position(Vector3.ZERO, target, Vector3.UP)
		tween.tween_property(spark, "position", target, randf_range(0.16, 0.26)).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(spark, "scale", Vector3.ONE * 0.05, 0.24)
	tween.set_parallel(false)
	tween.tween_callback(holder.queue_free)


static func spawn_lightning_arc(context: Node, from_pos: Vector3, to_pos: Vector3, color: Color = Color(0.42, 0.96, 1.0), duration: float = 0.22) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var holder := Node3D.new()
	holder.name = "LightningArc"
	root.add_child(holder)

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color.lightened(0.35)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 3.2

	var segments: int = 5
	var prev: Vector3 = from_pos
	for i: int in range(1, segments + 1):
		var t: float = float(i) / float(segments)
		var pt: Vector3 = from_pos.lerp(to_pos, t)
		if i < segments:
			pt += Vector3(randf_range(-0.35, 0.35), randf_range(-0.22, 0.28), randf_range(-0.35, 0.35))
		var seg_vec: Vector3 = pt - prev
		var seg_len: float = seg_vec.length()
		if seg_len > 0.02:
			var beam := MeshInstance3D.new()
			var bm := BoxMesh.new()
			bm.size = Vector3(0.065, 0.065, seg_len)
			beam.mesh = bm
			beam.material_override = mat
			holder.add_child(beam)
			beam.global_position = (prev + pt) * 0.5
			beam.look_at(pt, Vector3.UP)
		prev = pt

	var tween: Tween = holder.create_tween()
	tween.tween_property(holder, "scale", Vector3(1.0, 0.15, 1.0), duration)
	tween.tween_callback(holder.queue_free)


static func spawn_solar_rays(context: Node, center_pos: Vector3, count: int = 8, radius: float = 5.5, duration: float = 0.55) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var holder := Node3D.new()
	holder.name = "SolarRays"
	root.add_child(holder)
	holder.global_position = center_pos

	var mat := ShaderMaterial.new()
	mat.shader = _get_solar_ray_shader()
	mat.set_shader_parameter("ray_color", V2Constants.COLOR_SOLAR_GOLD)
	mat.set_shader_parameter("ray_alpha", 0.32)

	var tw: Tween = holder.create_tween()
	tw.set_parallel(true)
	for i: int in count:
		var ang: float = (TAU / float(count)) * float(i)
		var pillar := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.09
		cyl.bottom_radius = 0.24
		cyl.height = 6.8
		cyl.radial_segments = 16
		pillar.mesh = cyl
		pillar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		pillar.material_override = mat
		pillar.position = Vector3(cos(ang) * radius * 0.58, 3.25, sin(ang) * radius * 0.58)
		holder.add_child(pillar)
		tw.tween_property(pillar, "position", Vector3(cos(ang) * radius, 3.25, sin(ang) * radius), duration).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tw.tween_property(pillar, "scale", Vector3(0.45, 1.18, 0.45), duration)
	tw.tween_method(func(a: float) -> void:
		if is_instance_valid(mat):
			mat.set_shader_parameter("ray_alpha", a)
	, 0.32, 0.0, duration)
	tw.set_parallel(false)
	tw.tween_callback(holder.queue_free)


static func spawn_muzzle_flash(context: Node, world_pos: Vector3, color: Color, energy: float = 3.2) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var holder := Node3D.new()
	holder.name = "MuzzleFlash"
	root.add_child(holder)
	holder.global_position = world_pos

	var orb := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.16
	sm.height = 0.32
	orb.mesh = sm
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 3.5
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	orb.material_override = mat
	holder.add_child(orb)

	var light := OmniLight3D.new()
	light.light_color = color
	light.light_energy = energy
	light.omni_range = 4.6
	light.shadow_enabled = false
	holder.add_child(light)

	var tween: Tween = holder.create_tween()
	tween.set_parallel(true)
	tween.tween_property(orb, "scale", Vector3.ONE * 0.1, 0.085)
	tween.tween_property(light, "light_energy", 0.0, 0.085)
	tween.set_parallel(false)
	tween.tween_callback(holder.queue_free)


static func spawn_shockwave_ring(context: Node, world_pos: Vector3, start_r: float, end_r: float, color: Color, duration: float = 0.38, y_offset: float = 0.08) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var ring := MeshInstance3D.new()
	ring.name = "ShockwaveRing"
	var torus := TorusMesh.new()
	torus.inner_radius = 0.86
	torus.outer_radius = 1.0
	torus.rings = 32
	torus.ring_segments = 10
	ring.mesh = torus

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = Color(color.r, color.g, color.b, 0.90)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 2.6
	ring.material_override = mat

	root.add_child(ring)
	ring.global_position = Vector3(world_pos.x, world_pos.y + y_offset, world_pos.z)
	var s0: float = maxf(0.1, start_r)
	var s1: float = maxf(s0 + 0.1, end_r)
	ring.scale = Vector3(s0, 0.35, s0)

	var tween: Tween = ring.create_tween()
	tween.set_parallel(true)
	tween.tween_property(ring, "scale", Vector3(s1, 0.15, s1), duration).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tween.tween_property(mat, "albedo_color:a", 0.0, duration).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.set_parallel(false)
	tween.tween_callback(ring.queue_free)


static func spawn_damage_number(context: Node, world_pos: Vector3, amount: int, color: Color = Color(1.0, 0.92, 0.68), is_crit: bool = false) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var lbl := Label3D.new()
	lbl.name = "DmgNum"
	lbl.text = str(amount) if not is_crit else "%d!" % amount
	lbl.font_size = 54 if is_crit else 42
	lbl.outline_size = 10
	lbl.modulate = color
	lbl.outline_modulate = Color(0.08, 0.06, 0.10, 0.95)
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.no_depth_test = true
	lbl.pixel_size = 0.0085 if not is_crit else 0.011
	root.add_child(lbl)
	var jitter := Vector3(randf_range(-0.35, 0.35), 0.15, randf_range(-0.25, 0.25))
	lbl.global_position = world_pos + jitter
	var tween: Tween = lbl.create_tween()
	tween.set_parallel(true)
	tween.tween_property(lbl, "global_position:y", lbl.global_position.y + 1.15, 0.62).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tween.tween_property(lbl, "modulate:a", 0.0, 0.62).set_delay(0.18)
	tween.set_parallel(false)
	tween.tween_callback(lbl.queue_free)


static func spawn_burst_particles(context: Node, world_pos: Vector3, color: Color, count: int = 12, speed: float = 5.5) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var holder := Node3D.new()
	holder.name = "BurstFX"
	root.add_child(holder)
	holder.global_position = world_pos

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 2.0

	var sm := SphereMesh.new()
	sm.radius = 0.09
	sm.height = 0.18

	var tween: Tween = holder.create_tween()
	tween.set_parallel(true)
	for i: int in count:
		var p := MeshInstance3D.new()
		p.mesh = sm
		p.material_override = mat
		holder.add_child(p)
		var a: float = randf_range(0.0, TAU)
		var h: float = randf_range(0.2, 1.0)
		var d: float = randf_range(0.45, 1.0) * speed * 0.34
		var target := Vector3(cos(a) * d, h * 1.4, sin(a) * d)
		var dur: float = randf_range(0.28, 0.52)
		tween.tween_property(p, "position", target, dur).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(p, "scale", Vector3.ONE * 0.04, dur)
	tween.set_parallel(false)
	tween.tween_callback(holder.queue_free)


static func spawn_floating_text(context: Node, world_pos: Vector3, text: String, color: Color = Color(0.95, 0.90, 0.72), duration: float = 1.4) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var lbl := Label3D.new()
	lbl.name = "FloatingText"
	lbl.text = text
	lbl.font_size = 38
	lbl.outline_size = 9
	lbl.modulate = color
	lbl.outline_modulate = Color(0.06, 0.06, 0.10, 0.92)
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.no_depth_test = true
	lbl.pixel_size = 0.008
	root.add_child(lbl)
	lbl.global_position = world_pos
	var tween: Tween = lbl.create_tween()
	tween.set_parallel(true)
	tween.tween_property(lbl, "global_position:y", world_pos.y + 1.0, duration).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tween.tween_property(lbl, "modulate:a", 0.0, duration * 0.55).set_delay(duration * 0.45)
	tween.set_parallel(false)
	tween.tween_callback(lbl.queue_free)


static func spawn_afterimage(context: Node, world_pos: Vector3, color: Color, height: float = 1.15, duration: float = 0.28) -> void:
	var root: Node = _get_fx_root(context)
	if root == null:
		return
	var ghost := MeshInstance3D.new()
	var cap := CapsuleMesh.new()
	cap.radius = 0.28
	cap.height = height
	ghost.mesh = cap
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = Color(color.r, color.g, color.b, 0.46)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 1.8
	ghost.material_override = mat
	root.add_child(ghost)
	ghost.global_position = Vector3(world_pos.x, maxf(0.0, world_pos.y) + height * 0.5, world_pos.z)
	var tw: Tween = ghost.create_tween()
	tw.set_parallel(true)
	tw.tween_property(mat, "albedo_color:a", 0.0, duration)
	tw.tween_property(ghost, "scale", Vector3(0.75, 1.08, 0.75), duration)
	tw.set_parallel(false)
	tw.tween_callback(ghost.queue_free)


static func create_telegraph_disc(context: Node, world_pos: Vector3, radius: float, color: Color, duration: float) -> MeshInstance3D:
	var root: Node = _get_fx_root(context)
	if root == null:
		return null
	var disc := MeshInstance3D.new()
	disc.name = "TelegraphDisc"
	var plane := PlaneMesh.new()
	var diameter: float = maxf(0.4, radius * 2.0)
	plane.size = Vector2(diameter, diameter)
	disc.mesh = plane
	disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var smat := ShaderMaterial.new()
	smat.shader = _get_telegraph_shader()
	smat.set_shader_parameter("ring_color", color)
	smat.set_shader_parameter("progress", 0.08)
	disc.material_override = smat

	root.add_child(disc)
	disc.global_position = Vector3(world_pos.x, 0.065, world_pos.z)

	var dur: float = maxf(0.1, duration)
	var tween: Tween = disc.create_tween()
	tween.tween_method(func(p: float) -> void:
		if is_instance_valid(smat):
			smat.set_shader_parameter("progress", p)
	, 0.08, 0.96, dur).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	return disc


static func flash_meshes_emissive(root_node: Node, flash_color: Color = Color(1.0, 0.85, 0.72), duration: float = 0.09) -> void:
	if root_node == null or not root_node.is_inside_tree():
		return
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(root_node, meshes)
	if meshes.is_empty():
		return
	var overlay := StandardMaterial3D.new()
	overlay.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	overlay.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	overlay.albedo_color = Color(flash_color.r, flash_color.g, flash_color.b, 0.68)
	overlay.emission_enabled = true
	overlay.emission = flash_color
	overlay.emission_energy_multiplier = 2.4

	var prev_overlays: Array[Material] = []
	for m: MeshInstance3D in meshes:
		prev_overlays.append(m.material_overlay)
		m.material_overlay = overlay

	var tree: SceneTree = root_node.get_tree()
	if tree == null:
		return
	var timer: SceneTreeTimer = tree.create_timer(duration, true, false, true)
	timer.timeout.connect(func() -> void:
		for i: int in meshes.size():
			if is_instance_valid(meshes[i]):
				meshes[i].material_overlay = prev_overlays[i]
	, CONNECT_ONE_SHOT)


static func _collect_meshes(node: Node, out: Array[MeshInstance3D]) -> void:
	if node is MeshInstance3D:
		out.append(node as MeshInstance3D)
	for child: Node in node.get_children():
		_collect_meshes(child, out)

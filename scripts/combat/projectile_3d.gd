class_name Projectile3D
extends Area3D
## Player & enemy 3D projectile supporting pierce, wall bounce, homing, chain lightning, burn DoT,
## explosive AoE, luminous layered enemy orbs, and per-projectile time slow (zero Engine.time_scale!).

signal impacted(world_pos: Vector3, hit_body: Node)

static var _orb_shell_shader: Shader = null
static var _orb_halo_shader: Shader = null

var is_player_projectile: bool = true
var direction: Vector3 = Vector3(0.0, 0.0, -1.0)
var speed: float = 24.0
var damage: float = 16.0
var lifetime: float = 1.6
var pierce: int = 0
var bounces: int = 0
var explosive_radius: float = 0.0
var homing: float = 0.0
var chain_count: int = 0
var burn_dps: float = 0.0
var knockback: float = 3.2
var proj_color: Color = Color(1.0, 0.78, 0.34, 1.0)
var proj_scale: float = 1.0
var source_weapon_id: String = ""
var is_void_crescent: bool = false
var slow_on_hit: float = 0.0
var is_crit: bool = false
var source_node: Node = null

var _age: float = 0.0
var _pierce_left: int = 0
var _bounces_left: int = 0
var _hit_ids: Array[int] = []
var _alive: bool = true
var _trail_timer: float = 0.0
var _mesh: MeshInstance3D = null
var _time_slow_mult: float = 1.0
var _time_slow_timer: float = 0.0


static func _get_orb_shell_shader() -> Shader:
	if _orb_shell_shader == null:
		_orb_shell_shader = Shader.new()
		_orb_shell_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_back;

uniform vec4 shell_color : source_color = vec4(0.68, 0.42, 1.0, 1.0);
uniform float intensity : hint_range(0.2, 4.0) = 1.35;

void fragment() {
	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fresnel = pow(1.0 - ndv, 2.0);
	float core_soft = pow(ndv, 1.8) * 0.45;
	float pulse = 0.90 + 0.10 * sin(TIME * 14.0);
	float alpha = clamp((fresnel * 0.85 + core_soft) * pulse, 0.0, 0.95);
	ALBEDO = mix(shell_color.rgb * 0.72, shell_color.rgb * 1.35 + vec3(0.16), fresnel) * intensity;
	ALPHA = alpha;
}
"""
	return _orb_shell_shader


static func _get_orb_halo_shader() -> Shader:
	if _orb_halo_shader == null:
		_orb_halo_shader = Shader.new()
		_orb_halo_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;

uniform vec4 halo_color : source_color = vec4(0.58, 0.34, 0.98, 1.0);
uniform float halo_alpha : hint_range(0.0, 1.0) = 0.42;

void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		vec4(normalize(INV_VIEW_MATRIX[0].xyz) * length(MODEL_MATRIX[0].xyz), 0.0),
		vec4(normalize(INV_VIEW_MATRIX[1].xyz) * length(MODEL_MATRIX[1].xyz), 0.0),
		vec4(normalize(INV_VIEW_MATRIX[2].xyz) * length(MODEL_MATRIX[2].xyz), 0.0),
		MODEL_MATRIX[3]
	);
}

void fragment() {
	float r = length(UV - vec2(0.5)) * 2.0;
	if (r >= 1.0) {
		discard;
	}
	float glow = pow(max(1.0 - r, 0.0), 2.35);
	float ring = exp(-pow((r - 0.36) * 5.2, 2.0)) * 0.35;
	float pulse = 0.90 + 0.10 * sin(TIME * 11.0);
	ALBEDO = halo_color.rgb * (1.2 + ring);
	ALPHA = clamp((glow + ring * 0.6) * halo_alpha * pulse, 0.0, 0.85);
}
"""
	return _orb_halo_shader


func configure(params: Dictionary) -> void:
	is_player_projectile = bool(params.get("is_player", true))
	var dir_val: Vector3 = params.get("direction", Vector3(0.0, 0.0, -1.0)) as Vector3
	dir_val.y = 0.0
	direction = dir_val.normalized() if dir_val.length_squared() > 0.0001 else Vector3(0.0, 0.0, -1.0)
	speed = float(params.get("speed", 24.0))
	damage = float(params.get("damage", 16.0))
	lifetime = float(params.get("lifetime", 1.5))
	pierce = int(params.get("pierce", 0))
	bounces = int(params.get("bounces", 0))
	explosive_radius = float(params.get("explosive_radius", 0.0))
	homing = float(params.get("homing", 0.0))
	chain_count = int(params.get("chain_count", 0))
	burn_dps = float(params.get("burn_dps", 0.0))
	knockback = float(params.get("knockback", 3.2))
	proj_color = params.get("color", Color(1.0, 0.78, 0.34, 1.0)) as Color
	proj_scale = float(params.get("proj_scale", 1.0))
	source_weapon_id = str(params.get("weapon_id", ""))
	is_void_crescent = bool(params.get("is_void_crescent", source_weapon_id == "revolver_vacio"))
	slow_on_hit = float(params.get("slow_on_hit", 0.0))
	is_crit = bool(params.get("is_crit", false))
	source_node = params.get("source", null) as Node


func set_time_slow(speed_mult: float, duration: float) -> void:
	if is_player_projectile:
		return
	_time_slow_mult = clampf(speed_mult, 0.15, 1.0)
	_time_slow_timer = maxf(_time_slow_timer, duration)


func _ready() -> void:
	_pierce_left = pierce
	_bounces_left = bounces
	monitoring = true
	monitorable = true

	if is_player_projectile:
		collision_layer = V2Constants.LAYER_PLAYER_PROJ
		collision_mask = V2Constants.LAYER_WORLD | V2Constants.LAYER_ENEMY
		add_to_group(V2Constants.GROUP_PLAYER_PROJ)
	else:
		collision_layer = V2Constants.LAYER_ENEMY_PROJ
		collision_mask = V2Constants.LAYER_WORLD | V2Constants.LAYER_PLAYER
		add_to_group(V2Constants.GROUP_ENEMY_PROJ)

	_build_collision_and_visuals()
	body_entered.connect(_on_body_entered)
	area_entered.connect(_on_area_entered)
	_orient_to_direction()


func _build_collision_and_visuals() -> void:
	var shape := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = (0.20 if is_player_projectile else 0.24) * proj_scale
	shape.shape = sphere
	add_child(shape)

	_mesh = MeshInstance3D.new()
	if not is_player_projectile:
		var core_sphere := SphereMesh.new()
		core_sphere.radius = 0.125 * proj_scale
		core_sphere.height = 0.25 * proj_scale
		core_sphere.radial_segments = 16
		core_sphere.rings = 10
		_mesh.mesh = core_sphere

		var core_mat := StandardMaterial3D.new()
		core_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		core_mat.albedo_color = proj_color.lightened(0.62)
		core_mat.emission_enabled = true
		core_mat.emission = proj_color.lightened(0.45)
		core_mat.emission_energy_multiplier = 2.4
		_mesh.material_override = core_mat
		add_child(_mesh)

		var shell := MeshInstance3D.new()
		shell.name = "VoidShell"
		var s_mesh := SphereMesh.new()
		s_mesh.radius = 0.23 * proj_scale
		s_mesh.height = 0.46 * proj_scale
		s_mesh.radial_segments = 20
		s_mesh.rings = 12
		shell.mesh = s_mesh
		shell.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var shell_mat := ShaderMaterial.new()
		shell_mat.shader = _get_orb_shell_shader()
		shell_mat.set_shader_parameter("shell_color", proj_color.darkened(0.18))
		shell_mat.set_shader_parameter("intensity", 1.25)
		shell.material_override = shell_mat
		add_child(shell)

		var halo := MeshInstance3D.new()
		halo.name = "VoidHalo"
		var h_mesh := QuadMesh.new()
		var h_size: float = 0.92 * proj_scale
		h_mesh.size = Vector2(h_size, h_size)
		halo.mesh = h_mesh
		halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var halo_mat := ShaderMaterial.new()
		halo_mat.shader = _get_orb_halo_shader()
		halo_mat.set_shader_parameter("halo_color", proj_color.darkened(0.14))
		halo_mat.set_shader_parameter("halo_alpha", 0.42)
		halo.material_override = halo_mat
		add_child(halo)
	else:
		if is_void_crescent:
			var torus := TorusMesh.new()
			torus.inner_radius = 0.14 * proj_scale
			torus.outer_radius = 0.25 * proj_scale
			torus.rings = 16
			torus.ring_segments = 8
			_mesh.mesh = torus
			_mesh.rotation_degrees = Vector3(0.0, 0.0, 90.0)
		elif explosive_radius > 0.0 or source_weapon_id == "grimorio_eco":
			var orb := SphereMesh.new()
			orb.radius = 0.20 * proj_scale
			orb.height = 0.40 * proj_scale
			_mesh.mesh = orb
		else:
			var cap := CapsuleMesh.new()
			cap.radius = 0.10 * proj_scale
			cap.height = 0.38 * proj_scale
			_mesh.mesh = cap
			_mesh.rotation_degrees = Vector3(90.0, 0.0, 0.0)

		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = proj_color.lightened(0.22)
		mat.emission_enabled = true
		mat.emission = proj_color
		mat.emission_energy_multiplier = 2.8
		_mesh.material_override = mat
		add_child(_mesh)

	var core_glow := OmniLight3D.new()
	core_glow.light_color = proj_color
	core_glow.light_energy = 1.25 if is_player_projectile else 1.75
	core_glow.omni_range = 2.8 if is_player_projectile else 3.8
	core_glow.shadow_enabled = false
	add_child(core_glow)


func _orient_to_direction() -> void:
	if direction.length_squared() > 0.0001:
		look_at(global_position + direction, Vector3.UP)


func _physics_process(delta: float) -> void:
	if not _alive:
		return

	if _time_slow_timer > 0.0:
		_time_slow_timer = maxf(0.0, _time_slow_timer - delta)
		if _time_slow_timer <= 0.0:
			_time_slow_mult = 1.0

	var eff_delta: float = delta * _time_slow_mult
	_age += eff_delta
	if _age >= lifetime:
		if explosive_radius > 0.0:
			_trigger_explosion()
		despawn()
		return

	if homing > 0.0:
		_apply_homing(eff_delta)

	var step: Vector3 = direction * speed * eff_delta
	var cur_pos: Vector3 = global_position
	var next_pos: Vector3 = cur_pos + step

	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	var q: PhysicsRayQueryParameters3D = PhysicsRayQueryParameters3D.create(cur_pos, next_pos)
	q.collision_mask = V2Constants.LAYER_WORLD
	var hit: Dictionary = space.intersect_ray(q)
	if not hit.is_empty():
		var hit_pos: Vector3 = hit.get("position", next_pos) as Vector3
		var normal: Vector3 = hit.get("normal", -direction) as Vector3
		normal.y = 0.0
		if normal.length_squared() < 0.001:
			normal = -direction
		normal = normal.normalized()

		if _bounces_left > 0:
			_bounces_left -= 1
			direction = direction.bounce(normal).normalized()
			direction.y = 0.0
			if direction.length_squared() > 0.001:
				direction = direction.normalized()
			global_position = hit_pos + normal * 0.14
			_orient_to_direction()
			HitFlashFX.spawn_impact_sparks(self, hit_pos, proj_color, 5, 0.45)
			if explosive_radius > 0.0:
				_trigger_explosion(false)
			return
		else:
			global_position = hit_pos
			HitFlashFX.spawn_impact_sparks(self, hit_pos, proj_color, 6, 0.55)
			if explosive_radius > 0.0:
				_trigger_explosion()
			impacted.emit(hit_pos, hit.get("collider", null) as Node)
			despawn()
			return

	global_position = next_pos
	if is_void_crescent and _mesh != null:
		_mesh.rotate_x(eff_delta * 14.0)

	_trail_timer += delta
	if _trail_timer >= 0.055:
		_trail_timer = 0.0
		HitFlashFX.spawn_impact_sparks(self, global_position, proj_color, 1, 0.16)


func _apply_homing(delta: float) -> void:
	var target: Node3D = _find_homing_target()
	if target == null:
		return
	var to_t: Vector3 = target.global_position - global_position
	to_t.y = 0.0
	if to_t.length_squared() < 0.04:
		return
	var desired: Vector3 = to_t.normalized()
	direction = direction.lerp(desired, clampf(homing * delta, 0.0, 0.25)).normalized()
	direction.y = 0.0
	if direction.length_squared() > 0.001:
		direction = direction.normalized()
		_orient_to_direction()


func _find_homing_target() -> Node3D:
	var tree: SceneTree = get_tree()
	if tree == null:
		return null
	var best: Node3D = null
	var best_sq: float = 13.0 * 13.0
	if is_player_projectile:
		for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
			if n is Node3D and is_instance_valid(n):
				var nd: Node3D = n as Node3D
				var dsq: float = global_position.distance_squared_to(nd.global_position)
				if dsq < best_sq:
					best_sq = dsq
					best = nd
	else:
		var p: Node3D = tree.get_first_node_in_group(V2Constants.GROUP_PLAYER) as Node3D
		if p != null and global_position.distance_squared_to(p.global_position) < best_sq:
			best = p
	return best


func _on_area_entered(area: Area3D) -> void:
	if not _alive or area == null:
		return
	if not is_player_projectile and area.is_in_group("shield_dome"):
		HitFlashFX.spawn_impact_sparks(self, global_position, V2Constants.COLOR_RUNE_TEAL, 6, 0.5)
		clear_enemy_projectile()


func _on_body_entered(body: Node3D) -> void:
	if not _alive or body == null:
		return
	if body == source_node:
		return

	var body_id: int = body.get_instance_id()
	if _hit_ids.has(body_id):
		return

	if is_player_projectile:
		if body.is_in_group(V2Constants.GROUP_PLAYER) or body.is_in_group(V2Constants.GROUP_COMPANION):
			return
		if body.is_in_group(V2Constants.GROUP_DAMAGEABLE) or body.has_method("take_damage"):
			_hit_ids.append(body_id)
			var eff_dmg: float = damage
			if burn_dps > 0.0 and body.is_in_group("explosive_barrel"):
				eff_dmg = 999.0  # Balas de Brasa detonate barrels instantaneously!
			if body.has_method("take_damage"):
				body.call("take_damage", eff_dmg, direction, knockback, is_crit)
			if slow_on_hit > 0.0 and body.has_method("apply_slow"):
				body.call("apply_slow", slow_on_hit, 1.5)
			if burn_dps > 0.0 and body.has_method("apply_burn"):
				body.call("apply_burn", burn_dps, 3.0)
			if chain_count > 0 and body.is_in_group(V2Constants.GROUP_ENEMIES):
				_trigger_chain_lightning(body)
			HitFlashFX.spawn_impact_sparks(self, global_position, proj_color, 7, 0.65)
			impacted.emit(global_position, body)
			if explosive_radius > 0.0:
				_trigger_explosion(false)
			if _pierce_left > 0:
				_pierce_left -= 1
			else:
				despawn()
			return
	else:
		if body.is_in_group(V2Constants.GROUP_ENEMIES) or body.is_in_group(V2Constants.GROUP_BOSS):
			return
		if body.is_in_group(V2Constants.GROUP_PLAYER):
			# Allow player to jump cleanly over low shots if high enough, else take hit
			_hit_ids.append(body_id)
			if body.has_method("take_damage"):
				body.call("take_damage", maxi(1, int(round(damage))), global_position)
			HitFlashFX.spawn_impact_sparks(self, global_position, proj_color, 6, 0.55)
			impacted.emit(global_position, body)
			despawn()
			return

	if _bounces_left > 0:
		_bounces_left -= 1
		direction = -direction
		_orient_to_direction()
	else:
		HitFlashFX.spawn_impact_sparks(self, global_position, proj_color, 5, 0.45)
		if explosive_radius > 0.0:
			_trigger_explosion()
		despawn()


func _trigger_chain_lightning(first_target: Node3D) -> void:
	var tree: SceneTree = get_tree()
	if tree == null:
		return
	var visited: Array[int] = [first_target.get_instance_id()]
	var current: Node3D = first_target
	var jumps: int = chain_count
	var jump_dmg: float = damage * 0.72
	V2Constants.play_sfx(self, "sfx_crystal_chain")

	while jumps > 0:
		var best: Node3D = null
		var best_sq: float = 8.0 * 8.0
		for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_ENEMIES):
			if n is Node3D and is_instance_valid(n):
				var nd: Node3D = n as Node3D
				if visited.has(nd.get_instance_id()):
					continue
				var dsq: float = current.global_position.distance_squared_to(nd.global_position)
				if dsq < best_sq:
					best_sq = dsq
					best = nd
		if best == null:
			break
		visited.append(best.get_instance_id())
		HitFlashFX.spawn_lightning_arc(self, current.global_position + Vector3(0.0, 0.9, 0.0), best.global_position + Vector3(0.0, 0.9, 0.0), V2Constants.COLOR_LIGHTNING_CYAN, 0.22)
		if best.has_method("take_damage"):
			best.call("take_damage", jump_dmg, (best.global_position - current.global_position).normalized(), 2.5, is_crit)
		current = best
		jump_dmg *= 0.85
		jumps -= 1


func _trigger_explosion(play_fx: bool = true) -> void:
	if explosive_radius <= 0.0:
		return
	var tree: SceneTree = get_tree()
	if tree == null:
		return
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.25, explosive_radius, proj_color, 0.34, 0.12)
	HitFlashFX.spawn_burst_particles(self, global_position, proj_color, 12, 4.8)
	if play_fx:
		V2Constants.add_camera_trauma(self, 0.24)
	var radius_sq: float = explosive_radius * explosive_radius
	if is_player_projectile:
		for n: Node in tree.get_nodes_in_group(V2Constants.GROUP_DAMAGEABLE):
			if n is Node3D and is_instance_valid(n):
				var nd: Node3D = n as Node3D
				if nd.is_in_group(V2Constants.GROUP_PLAYER) or _hit_ids.has(nd.get_instance_id()):
					continue
				if global_position.distance_squared_to(nd.global_position) <= radius_sq:
					var push_dir: Vector3 = (nd.global_position - global_position)
					push_dir.y = 0.0
					if push_dir.length_squared() < 0.001:
						push_dir = direction
					if nd.has_method("take_damage"):
						nd.call("take_damage", damage * 0.72, push_dir.normalized(), knockback * 1.2, is_crit)
					_hit_ids.append(nd.get_instance_id())


func clear_enemy_projectile() -> void:
	if not _alive or is_player_projectile:
		return
	HitFlashFX.spawn_impact_sparks(self, global_position, V2Constants.COLOR_SOLAR_GOLD, 4, 0.38)
	despawn()


func despawn() -> void:
	if not _alive:
		return
	_alive = false
	set_deferred("monitoring", false)
	set_deferred("monitorable", false)
	queue_free()

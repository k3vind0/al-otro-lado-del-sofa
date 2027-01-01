class_name FoldableFlap
extends Node3D

enum FlapState { OPEN, CLOSED }

signal state_changed(state: FlapState)

var state: FlapState = FlapState.OPEN
var interact_zone: Area3D = null
var bridge_body: StaticBody3D = null
var light_zone: LightZone = null

var _bridge_col: CollisionShape3D = null
var _hinge: Node3D = null
var _safe_left: Vector3 = GameConstants.FLAP_SAFE_LEFT
var _safe_right: Vector3 = GameConstants.FLAP_SAFE_RIGHT
var _registry: LightZoneRegistry = null
var _hinge_tween: Tween = null


func _init() -> void:
	bridge_body = StaticBody3D.new()
	bridge_body.add_to_group("foldable_surface")
	bridge_body.collision_layer = GameConstants.LAYER_WORLD
	bridge_body.collision_mask = 0
	_bridge_col = CollisionShape3D.new()
	var bshape := BoxShape3D.new()
	bshape.size = Vector3(1.6, 0.16, 2.2)
	_bridge_col.shape = bshape
	_bridge_col.position = Vector3(0.8, -0.08, 0.0)
	bridge_body.add_child(_bridge_col)
	add_child(bridge_body)

	_hinge = Node3D.new()
	add_child(_hinge)
	var board := MeshInstance3D.new()
	var bmesh := BoxMesh.new()
	bmesh.size = Vector3(1.6, 0.12, 2.2)
	board.mesh = bmesh
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Palette.KRAFT
	bmat.roughness = 0.88
	board.material_override = bmat
	board.position = Vector3(0.8, -0.06, 0.0)
	_hinge.add_child(board)

	var stripe := MeshInstance3D.new()
	var smesh := BoxMesh.new()
	smesh.size = Vector3(1.52, 0.135, 0.24)
	stripe.mesh = smesh
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Palette.TERRACOTTA
	smat.roughness = 0.86
	stripe.material_override = smat
	stripe.position = Vector3(0.8, -0.058, 0.0)
	_hinge.add_child(stripe)

	var ridge := MeshInstance3D.new()
	var rmesh := BoxMesh.new()
	rmesh.size = Vector3(0.14, 0.18, 2.24)
	ridge.mesh = rmesh
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Palette.KRAFT_DARK
	rmat.roughness = 0.88
	ridge.material_override = rmat
	ridge.position = Vector3(0.0, -0.04, 0.0)
	add_child(ridge)

	interact_zone = Area3D.new()
	interact_zone.collision_layer = GameConstants.LAYER_INTERACTABLES
	interact_zone.collision_mask = GameConstants.LAYER_PLAYERS
	var iz_col := CollisionShape3D.new()
	var iz_box := BoxShape3D.new()
	iz_box.size = Vector3(4.0, 2.5, 4.0)
	iz_col.shape = iz_box
	iz_col.position = Vector3(0.8, 0.8, 0.0)
	interact_zone.add_child(iz_col)
	add_child(interact_zone)


func setup(
	anchor_pos: Vector3,
	safe_left: Vector3,
	safe_right: Vector3,
	registry: LightZoneRegistry,
	initial_state: FlapState = FlapState.OPEN
) -> void:
	if is_inside_tree():
		global_position = anchor_pos
	else:
		position = anchor_pos
	_safe_left = safe_left
	_safe_right = safe_right
	_registry = registry
	state = initial_state

	if light_zone == null:
		light_zone = LightZone.new()
		light_zone.position = Vector3(1.55, 1.0, 0.0)
		add_child(light_zone)
	light_zone.setup_box(Vector3(3.1, 2.5, 2.8), state == FlapState.OPEN, LightZone.ZoneSource.FLAP_OPENING)
	if _registry != null:
		_registry.register_zone(light_zone)
	_apply_state(false)


func toggle(actors_to_push: Array[Node3D] = []) -> FlapState:
	state = FlapState.CLOSED if state == FlapState.OPEN else FlapState.OPEN
	_apply_state(true)
	if state == FlapState.CLOSED:
		_push_overlapping_actors(actors_to_push)
	state_changed.emit(state)
	return state


func is_actor_in_interact_range(actor: Node3D) -> bool:
	if actor == null:
		return false
	var world_pos := actor.global_position if actor.is_inside_tree() else actor.position
	var local := to_local(world_pos) if is_inside_tree() else (world_pos - position)
	return absf(local.x - 0.8) <= 2.0 and absf(local.y - 0.8) <= 1.25 and absf(local.z) <= 2.0


func _apply_state(animate: bool) -> void:
	var is_open := (state == FlapState.OPEN)
	if _bridge_col != null:
		_bridge_col.disabled = not is_open
	if light_zone != null:
		light_zone.set_lit(is_open)
	var target_z := 0.0 if is_open else deg_to_rad(85.0)
	if _hinge == null:
		return
	if animate and is_inside_tree():
		if _hinge_tween != null and _hinge_tween.is_valid():
			_hinge_tween.kill()
		_hinge_tween = create_tween()
		_hinge_tween.tween_property(_hinge, "rotation:z", target_z, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	else:
		_hinge.rotation.z = target_z


func _push_overlapping_actors(actors: Array[Node3D]) -> void:
	var anchor := global_position if is_inside_tree() else position
	for actor: Node3D in actors:
		if actor == null or not is_instance_valid(actor):
			continue
		var pos := actor.global_position if actor.is_inside_tree() else actor.position
		var inside_x := pos.x >= anchor.x - 0.1 and pos.x <= anchor.x + 1.75
		var inside_z := absf(pos.z - anchor.z) <= 1.25
		var inside_y := pos.y >= anchor.y - 0.6 and pos.y <= anchor.y + 1.8
		if not (inside_x and inside_z and inside_y):
			continue
		var dist_left := absf(pos.x - _safe_left.x)
		var dist_right := absf(pos.x - _safe_right.x)
		var target := _safe_left if dist_left <= dist_right else _safe_right
		if actor.is_inside_tree():
			actor.global_position = Vector3(target.x, target.y, pos.z if absf(pos.z - anchor.z) <= 1.0 else target.z)
		else:
			actor.position = Vector3(target.x, target.y, pos.z if absf(pos.z - anchor.z) <= 1.0 else target.z)
		if actor is CharacterBody3D:
			(actor as CharacterBody3D).velocity = Vector3.ZERO
		if actor.has_method("apply_flap_stun"):
			actor.call("apply_flap_stun", GameConstants.FLAP_STUN_DURATION)

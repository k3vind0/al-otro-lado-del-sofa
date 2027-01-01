extends RefCounted

var root: Window
var tree: SceneTree


class StunSpyActor:
	extends CharacterBody3D

	var was_stunned: bool = false
	var stun_duration: float = 0.0

	func apply_flap_stun(duration: float = GameConstants.FLAP_STUN_DURATION) -> void:
		was_stunned = true
		stun_duration = duration


func _make_floor_stage(min_x: float, max_x: float) -> Dictionary:
	var holder := Node3D.new()
	root.add_child(holder)
	var body := StaticBody3D.new()
	body.collision_layer = GameConstants.LAYER_WORLD
	body.collision_mask = 0
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(max_x - min_x, 0.4, 6.0)
	cs.shape = box
	body.add_child(cs)
	holder.add_child(body)
	body.global_position = Vector3((min_x + max_x) * 0.5, -0.2, 0.0)

	var reg := LightZoneRegistry.new()
	holder.add_child(reg)
	var mgr := StickerManager.new()
	holder.add_child(mgr)
	mgr.setup(reg)
	return {"root": holder, "reg": reg, "mgr": mgr}


func test_flap_close_pushes_actors_out_safely(t: TestAssert) -> void:
	var reg := LightZoneRegistry.new()
	var flap := FoldableFlap.new()
	root.add_child(reg)
	root.add_child(flap)
	flap.setup(
		GameConstants.FLAP_ANCHOR_POS,
		GameConstants.FLAP_SAFE_LEFT,
		GameConstants.FLAP_SAFE_RIGHT,
		reg,
		FoldableFlap.FlapState.OPEN
	)
	var p := PlayerController.new()
	root.add_child(p)
	p.setup(0, PlayerController.CharacterId.PINTA, ScriptedInputSource.new(), Vector3(2.2, 0.05, 0.0))
	var enemy := StunSpyActor.new()
	root.add_child(enemy)
	enemy.global_position = Vector3(2.6, 0.05, 0.0)

	var actors: Array[Node3D] = [p, enemy]
	var next_state := flap.toggle(actors)
	t.eq(next_state, FoldableFlap.FlapState.CLOSED)
	t.is_false(flap.light_zone.is_lit, "closed flap turns off opening light")
	t.is_true(flap.bridge_body.is_in_group("foldable_surface"), "bridge must carry foldable_surface group")
	t.near(p.global_position.x, GameConstants.FLAP_SAFE_LEFT.x, 0.15, "player pushed to nearest safe anchor")
	t.near(enemy.global_position.x, GameConstants.FLAP_SAFE_RIGHT.x, 0.15, "enemy pushed to nearest safe anchor")
	t.is_true(enemy.was_stunned, "enemy caught in closing flap must be stunned")
	enemy.free()
	p.free()
	flap.free()
	reg.free()


func test_sticker_clamps_to_ground_and_rejects_void_without_cooldown(t: TestAssert) -> void:
	var stage: Dictionary = _make_floor_stage(-2.0, 2.0)
	var mgr := stage.mgr as StickerManager
	await tree.physics_frame
	await tree.physics_frame
	var space := (stage.root as Node3D).get_world_3d().direct_space_state
	var s1 := mgr.try_stamp_for_player(0, Vector3(1.6, 0.2, 0.0), Vector3.RIGHT, space)
	t.is_true(s1 != null, "edge stamp falls back to grounded player position")
	if s1 != null:
		t.is_true(s1.global_position.x <= 2.0, "sticker must stay on floor, never over void")
	var s2 := mgr.try_stamp_for_player(1, Vector3(4.0, 1.0, 0.0), Vector3.RIGHT, space)
	t.is_true(s2 == null, "void stamp must be rejected")
	t.near(mgr.get_cooldown_remaining(1), 0.0, 0.001, "rejected stamp must not spend cooldown")
	(stage.root as Node).free()


func test_sticker_room_cap_evicts_oldest(t: TestAssert) -> void:
	var stage: Dictionary = _make_floor_stage(-10.0, 10.0)
	var mgr := stage.mgr as StickerManager
	var reg := stage.reg as LightZoneRegistry
	await tree.physics_frame
	await tree.physics_frame
	var space := (stage.root as Node3D).get_world_3d().direct_space_state
	var first := mgr.try_stamp_for_player(0, Vector3(-8.0, 0.2, 0.0), Vector3.RIGHT, space)
	var first_pos := first.global_position
	mgr.try_stamp_for_player(1, Vector3(-3.5, 0.2, 0.0), Vector3.RIGHT, space)
	mgr.try_stamp_for_player(2, Vector3(1.0, 0.2, 0.0), Vector3.RIGHT, space)
	t.eq(mgr.active_sticker_count(), 3)
	t.eq(reg.active_zone_count(), 3)
	mgr.try_stamp_for_player(3, Vector3(5.5, 0.2, 0.0), Vector3.RIGHT, space)
	t.eq(mgr.active_sticker_count(), 3, "room cap must stay at MAX_ACTIVE_STICKERS")
	t.eq(reg.active_zone_count(), 3, "evicted sticker zone must be unregistered")
	t.is_false(is_instance_valid(first) and first.is_active(), "oldest evicted")
	t.is_false(reg.is_point_lit(first_pos), "evicted sticker light zone unregistered")
	(stage.root as Node).free()

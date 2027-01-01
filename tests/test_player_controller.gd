extends RefCounted

var root: Window
var tree: SceneTree


func _make_box_floor(parent: Node, pos: Vector3, size: Vector3, foldable: bool = false) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.collision_layer = GameConstants.LAYER_WORLD
	body.collision_mask = 0
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	cs.shape = box
	body.add_child(cs)
	parent.add_child(body)
	body.global_position = pos
	if foldable:
		body.add_to_group("foldable_surface")
	return body


func _make_stage(spawn_pos: Vector3) -> Dictionary:
	var holder := Node3D.new()
	root.add_child(holder)
	_make_box_floor(holder, Vector3(0.0, -0.2, 0.0), Vector3(12.0, 0.4, 8.0), false)
	var p := PlayerController.new()
	holder.add_child(p)
	p.setup(0, PlayerController.CharacterId.PINTA, ScriptedInputSource.new(), spawn_pos)
	return {"root": holder, "player": p}


func _make_stage_with_solid_and_foldable_bridge() -> Dictionary:
	var holder := Node3D.new()
	root.add_child(holder)
	_make_box_floor(holder, Vector3(0.0, -0.2, 0.0), Vector3(2.4, 0.4, 4.0), false)
	_make_box_floor(holder, Vector3(2.2, -0.2, 0.0), Vector3(2.0, 0.4, 2.4), true)
	var p := PlayerController.new()
	holder.add_child(p)
	p.setup(0, PlayerController.CharacterId.PINTA, ScriptedInputSource.new(), Vector3(0.0, 0.05, 0.0))
	return {"root": holder, "player": p}


func test_short_jump_clears_book_step_height(t: TestAssert) -> void:
	var stage: Dictionary = _make_stage(Vector3(0.0, 0.05, 0.0))
	var p := stage.player as PlayerController
	await tree.physics_frame
	await tree.physics_frame
	# Settle onto floor first
	for _s in 6:
		p.step_physics(1.0 / 60.0, InputCommand.new())
	var peak := 0.0
	var first := InputCommand.new()
	first.jump_pressed = true
	for i in 45:
		p.step_physics(1.0 / 60.0, first if i == 0 else InputCommand.new())
		peak = maxf(peak, p.global_position.y)
	t.gt(peak, 0.9, "short jump apex must clear 0.65m book platform")
	(stage.root as Node).free()


func test_fall_recovery_never_respawns_on_foldable_bridge(t: TestAssert) -> void:
	var stage: Dictionary = _make_stage_with_solid_and_foldable_bridge()
	var p := stage.player as PlayerController
	await tree.physics_frame
	await tree.physics_frame
	p.last_safe_position = Vector3(0.0, 0.05, 0.0)
	p.global_position = Vector3(2.2, 0.05, 0.0)
	for _i in 6:
		p.step_physics(1.0 / 60.0, InputCommand.new())
	t.near(p.last_safe_position.x, 0.0, 0.1, "foldable_surface must NOT overwrite last_safe_position")
	p.global_position = Vector3(2.2, GameConstants.FALL_LIMIT_Y - 0.5, 0.0)
	p.step_physics(1.0 / 60.0, InputCommand.new())
	t.eq(p.folds, GameConstants.MAX_FOLDS - 1, "fall costs 1 fold")
	t.near(p.global_position.x, 0.0, 0.1, "respawn returns to permanent ledge")
	(stage.root as Node).free()


func test_zero_folds_enters_invulnerable_paper_airplane_and_revives(t: TestAssert) -> void:
	var stage: Dictionary = _make_stage(Vector3(0.0, 0.05, 0.0))
	var p := stage.player as PlayerController
	await tree.physics_frame
	t.is_true(p.apply_damage(3))
	t.is_true(p.is_folded)
	t.is_false(p.apply_damage(1), "folded airplane is invulnerable")
	p.global_position = Vector3(0.0, GameConstants.FALL_LIMIT_Y - 1.0, 0.0)
	p.step_physics(1.0 / 60.0, InputCommand.new())
	t.near(p.global_position.y, 0.05, 0.1, "folded airplane snaps back cleanly")
	t.eq(p.folds, 0)
	p.revive()
	t.is_false(p.is_folded)
	t.eq(p.folds, GameConstants.REVIVE_FOLDS)
	(stage.root as Node).free()

extends RefCounted

var root: Window
var tree: SceneTree


func _make_stage_with_floor() -> Node3D:
	var holder := Node3D.new()
	root.add_child(holder)
	var body := StaticBody3D.new()
	body.collision_layer = GameConstants.LAYER_WORLD
	body.collision_mask = 0
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(12.0, 0.4, 8.0)
	cs.shape = box
	body.add_child(cs)
	holder.add_child(body)
	body.global_position = Vector3(0.0, -0.2, 0.0)
	return holder


func _make_player(parent: Node, pos: Vector3) -> PlayerController:
	var p := PlayerController.new()
	parent.add_child(p)
	p.setup(0, PlayerController.CharacterId.PINTA, ScriptedInputSource.new(), pos)
	return p


func test_pinza_hard_in_shadow_and_calmable_in_light(t: TestAssert) -> void:
	var stage := _make_stage_with_floor()
	var reg := LightZoneRegistry.new()
	var lz := LightZone.new()
	lz.setup_cylinder(2.0, 2.5, false, LightZone.ZoneSource.STICKER_SUN)
	stage.add_child(reg)
	stage.add_child(lz)
	reg.register_zone(lz)
	var pinza := PinzaEnemy.new()
	stage.add_child(pinza)
	pinza.setup(Vector3(0.0, 0.05, 0.0), reg)
	var p := _make_player(stage, Vector3(1.5, 0.05, 0.0))
	await tree.physics_frame
	await tree.physics_frame

	var players: Array[PlayerController] = [p]
	pinza.step_ai(1.0 / 60.0, players)
	t.eq(pinza.state, PinzaEnemy.State.SHADOW_AGGRO)
	t.is_false(pinza.receive_artisanal_hit(Vector3.LEFT), "armored in shadow")
	t.eq(pinza.remaining_clips, GameConstants.PINZA_MAX_CLIPS)

	lz.set_lit(true)
	pinza.step_ai(1.0 / 60.0, players)
	t.eq(pinza.state, PinzaEnemy.State.LIT_STUNNED)
	t.is_true(pinza.receive_artisanal_hit(Vector3.LEFT))
	t.eq(pinza.remaining_clips, 1)

	lz.set_lit(false)
	for _i in 90:
		pinza.step_ai(1.0 / 60.0, players)
	t.eq(pinza.state, PinzaEnemy.State.SHADOW_AGGRO, "returns to shadow aggro after leaving light")
	t.eq(pinza.remaining_clips, 1, "partial unpin progress preserved")

	lz.set_lit(true)
	pinza.step_ai(1.0 / 60.0, players)
	t.is_true(pinza.receive_artisanal_hit(Vector3.LEFT))
	t.eq(pinza.state, PinzaEnemy.State.CALMED)
	t.is_false(pinza.receive_artisanal_hit(Vector3.LEFT), "calmed pinza ignores extra hits")
	stage.free()


func test_pinza_fall_returns_to_spawn_not_lost(t: TestAssert) -> void:
	var reg := LightZoneRegistry.new()
	root.add_child(reg)
	var pinza := PinzaEnemy.new()
	root.add_child(pinza)
	pinza.setup(GameConstants.PINZA_SPAWN_2, reg)
	pinza.global_position = Vector3(4.8, GameConstants.FALL_LIMIT_Y - 1.0, 1.6)
	pinza.step_ai(1.0 / 60.0, [])
	t.near(pinza.global_position.x, GameConstants.PINZA_SPAWN_2.x, 0.05)
	t.near(pinza.global_position.y, GameConstants.PINZA_SPAWN_2.y, 0.05)
	t.is_true(pinza.state != PinzaEnemy.State.CALMED, "falling must not falsely calm or delete enemy")
	pinza.free()
	reg.free()


func test_pinza_flap_stun_makes_it_calmable_in_shadow(t: TestAssert) -> void:
	var stage := _make_stage_with_floor()
	var reg := LightZoneRegistry.new()
	stage.add_child(reg)
	var pinza := PinzaEnemy.new()
	stage.add_child(pinza)
	pinza.setup(Vector3(0.0, 0.05, 0.0), reg)
	await tree.physics_frame
	await tree.physics_frame
	pinza.apply_flap_stun(2.0)
	pinza.step_ai(1.0 / 60.0, [])
	t.eq(pinza.state, PinzaEnemy.State.LIT_STUNNED)
	t.is_true(pinza.receive_artisanal_hit(Vector3.RIGHT))
	stage.free()

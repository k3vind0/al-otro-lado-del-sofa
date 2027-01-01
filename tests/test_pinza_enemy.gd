extends RefCounted

var root: Window
var tree: SceneTree


func _make_player(pos: Vector3) -> PlayerController:
	var p := PlayerController.new()
	root.add_child(p)
	p.setup(0, PlayerController.CharacterId.PINTA, ScriptedInputSource.new(), pos)
	return p


func test_pinza_hard_in_shadow_and_calmable_in_light(t: TestAssert) -> void:
	var reg := LightZoneRegistry.new()
	var lz := LightZone.new()
	lz.setup_cylinder(2.0, 2.5, false, LightZone.ZoneSource.STICKER_SUN)
	root.add_child(reg)
	root.add_child(lz)
	reg.register_zone(lz)
	var pinza := PinzaEnemy.new()
	root.add_child(pinza)
	pinza.setup(Vector3(0.0, 0.05, 0.0), reg)
	var p := _make_player(Vector3(2.0, 0.05, 0.0))
	var players: Array[PlayerController] = [p]
	pinza.step_ai(0.1, players)
	t.eq(pinza.state, PinzaEnemy.State.SHADOW_AGGRO)
	t.is_false(pinza.receive_artisanal_hit(Vector3.LEFT), "armored in shadow")
	t.eq(pinza.remaining_clips, GameConstants.PINZA_MAX_CLIPS)
	lz.set_lit(true)
	pinza.step_ai(0.1, players)
	t.eq(pinza.state, PinzaEnemy.State.LIT_STUNNED)
	t.is_true(pinza.receive_artisanal_hit(Vector3.LEFT))
	t.eq(pinza.remaining_clips, 1)
	lz.set_lit(false)
	pinza.step_ai(1.5, players)
	t.eq(pinza.state, PinzaEnemy.State.SHADOW_AGGRO, "returns to shadow aggro after leaving light")
	t.eq(pinza.remaining_clips, 1, "partial unpin progress preserved")
	lz.set_lit(true)
	pinza.step_ai(0.1, players)
	t.is_true(pinza.receive_artisanal_hit(Vector3.LEFT))
	t.eq(pinza.state, PinzaEnemy.State.CALMED)
	t.is_false(pinza.receive_artisanal_hit(Vector3.LEFT), "calmed pinza ignores extra hits")
	p.free()
	pinza.free()
	lz.free()
	reg.free()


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
	var reg := LightZoneRegistry.new()
	root.add_child(reg)
	var pinza := PinzaEnemy.new()
	root.add_child(pinza)
	pinza.setup(Vector3(0.0, 0.05, 0.0), reg)
	pinza.apply_flap_stun(2.0)
	pinza.step_ai(0.1, [])
	t.eq(pinza.state, PinzaEnemy.State.LIT_STUNNED)
	t.is_true(pinza.receive_artisanal_hit(Vector3.RIGHT))
	pinza.free()
	reg.free()

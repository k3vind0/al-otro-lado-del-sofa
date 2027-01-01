extends RefCounted

var root: Window
var tree: SceneTree


class SpeedSpyEnemy:
	extends CharacterBody3D

	var speed_multiplier: float = 1.0
	var hit_count: int = 0

	func set_speed_multiplier(mult: float) -> void:
		speed_multiplier = mult

	func receive_artisanal_hit(_dir: Vector3) -> bool:
		hit_count += 1
		return true


func _make_player(pos: Vector3, slot: int = 0, char_id: PlayerController.CharacterId = PlayerController.CharacterId.PINTA) -> PlayerController:
	var p := PlayerController.new()
	root.add_child(p)
	p.setup(slot, char_id, ScriptedInputSource.new(), pos)
	return p


func test_action1_attacks_instead_of_reinteracting_lit_lamp(t: TestAssert) -> void:
	var p := _make_player(GameConstants.LAMP_SWITCH_POS)
	var lamp := LampSwitch.new()
	var lz := LightZone.new()
	root.add_child(lz)
	root.add_child(lamp)
	lz.setup_cylinder(3.8, 3.0, false, LightZone.ZoneSource.LAMP)
	lamp.setup(GameConstants.LAMP_SWITCH_POS, lz)
	t.eq(ActionResolver.resolve_action1(p, [], lamp), ActionResolver.Action1Kind.INTERACT_LAMP)
	t.is_true(lamp.interact())
	t.is_true(lamp.is_lit)
	t.eq(ActionResolver.resolve_action1(p, [], lamp), ActionResolver.Action1Kind.ATTACK, "lit lamp must not steal Action 1")
	t.is_false(lamp.interact(), "lit lamp stays ON idempotently")
	lz.free()
	lamp.free()
	p.free()


func test_action1_prioritizes_revive_over_lamp_and_action2_flap_over_sticker(t: TestAssert) -> void:
	var p1 := _make_player(GameConstants.LAMP_SWITCH_POS)
	var p2 := _make_player(GameConstants.LAMP_SWITCH_POS + Vector3(0.6, 0.0, 0.0), 1, PlayerController.CharacterId.CLIP)
	p2.apply_damage(GameConstants.MAX_FOLDS)
	var lamp := LampSwitch.new()
	var lz := LightZone.new()
	root.add_child(lz)
	root.add_child(lamp)
	lz.setup_cylinder(3.8, 3.0, false, LightZone.ZoneSource.LAMP)
	lamp.setup(GameConstants.LAMP_SWITCH_POS, lz)
	var allies: Array[PlayerController] = [p2]
	t.eq(ActionResolver.resolve_action1(p1, allies, lamp), ActionResolver.Action1Kind.REVIVE_ALLY)
	var flap := FoldableFlap.new()
	var reg := LightZoneRegistry.new()
	root.add_child(reg)
	root.add_child(flap)
	flap.setup(GameConstants.FLAP_ANCHOR_POS, GameConstants.FLAP_SAFE_LEFT, GameConstants.FLAP_SAFE_RIGHT, reg)
	p1.global_position = GameConstants.FLAP_SAFE_LEFT
	t.eq(ActionResolver.resolve_action2(p1, flap), ActionResolver.Action2Kind.TOGGLE_FLAP)
	p1.global_position = Vector3(-3.0, 0.05, 1.5)
	t.eq(ActionResolver.resolve_action2(p1, flap), ActionResolver.Action2Kind.STAMP_STICKER)
	flap.free()
	reg.free()
	lz.free()
	lamp.free()
	p1.free()
	p2.free()


func test_pinta_trail_slows_enemy_and_boosts_ally(t: TestAssert) -> void:
	var ally := _make_player(Vector3(1.0, 0.05, 0.0))
	var enemy := SpeedSpyEnemy.new()
	root.add_child(enemy)
	enemy.global_position = Vector3(1.2, 0.05, 0.0)
	var trail := WatercolorTrail.new()
	root.add_child(trail)
	trail.setup(Vector3(0.0, 0.05, 0.0), Vector3.RIGHT, 0)
	var players: Array[PlayerController] = [ally]
	var enemies: Array[Node3D] = [enemy]
	trail.tick(0.1, players, enemies)
	t.near(ally.speed_multiplier, GameConstants.TRAIL_ALLY_BOOST, 0.01)
	t.near(enemy.speed_multiplier, GameConstants.TRAIL_ENEMY_SLOW, 0.01)
	trail.tick(GameConstants.TRAIL_DURATION, players, enemies)
	t.is_true(trail.is_expired())
	t.near(ally.speed_multiplier, 1.0, 0.01, "multiplier resets on expire")
	t.near(enemy.speed_multiplier, 1.0, 0.01)
	trail.free()
	enemy.free()
	ally.free()


func test_clip_tether_toggles_flap_or_pulls_ally(t: TestAssert) -> void:
	var clip := _make_player(Vector3(-1.0, 0.05, 0.0), 1, PlayerController.CharacterId.CLIP)
	clip.facing = Vector3.RIGHT
	var reg := LightZoneRegistry.new()
	var flap := FoldableFlap.new()
	root.add_child(reg)
	root.add_child(flap)
	flap.setup(GameConstants.FLAP_ANCHOR_POS, GameConstants.FLAP_SAFE_LEFT, GameConstants.FLAP_SAFE_RIGHT, reg, FoldableFlap.FlapState.OPEN)
	var actors_for_flap: Array[Node3D] = [clip]
	t.eq(TetherEffect.execute_clip_tether(clip, flap, [], actors_for_flap), TetherEffect.TetherResult.PULLED_FLAP)
	t.eq(flap.state, FoldableFlap.FlapState.CLOSED)
	clip.facing = Vector3.LEFT
	var ally := _make_player(Vector3(-3.5, 0.05, 0.0), 0, PlayerController.CharacterId.PINTA)
	var allies: Array[PlayerController] = [ally]
	t.eq(TetherEffect.execute_clip_tether(clip, flap, allies, []), TetherEffect.TetherResult.PULLED_ALLY)
	t.gt(ally.global_position.x, -2.5, "ally pulled closer to Clip")
	ally.free()
	flap.free()
	reg.free()
	clip.free()

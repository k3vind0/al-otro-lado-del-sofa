extends RefCounted

var root: Window
var tree: SceneTree


func test_p2_drop_in_idempotent_and_safe_spawn(t: TestAssert) -> void:
	var packed := load("res://scenes/room_mesita.tscn") as PackedScene
	t.is_true(packed != null, "room_mesita.tscn must load")
	if packed == null:
		return
	var room := packed.instantiate() as RoomController
	root.add_child(room)
	t.is_false(room.p2_active, "starts solo-safe in 1P")
	t.eq(room.players.size(), 1)
	t.is_true(room.activate_p2())
	t.is_true(room.p2_active)
	t.eq(room.players.size(), 2)
	t.is_false(room.activate_p2(), "repeated P2 key must not duplicate Clip")
	t.eq(room.players.size(), 2)
	room.free()


func test_solo_win_condition_and_retry_reset(t: TestAssert) -> void:
	var packed := load("res://scenes/room_mesita.tscn") as PackedScene
	t.is_true(packed != null, "room_mesita.tscn must load")
	if packed == null:
		return
	var room := packed.instantiate() as RoomController
	root.add_child(room)
	room.lamp_switch.interact()
	for pinza: PinzaEnemy in room.pinzas:
		pinza.apply_flap_stun(2.0)
		pinza.step_ai(1.0 / 60.0, [])
		for _hit in GameConstants.PINZA_MAX_CLIPS:
			pinza.receive_artisanal_hit(Vector3.RIGHT)
	room.check_room_state()
	t.is_true(room.is_cleared, "1P solo must reach victory with lamp lit + all pinzas calmed")
	room.restart_room()
	t.is_false(room.is_cleared)
	t.is_false(room.lamp_switch.is_lit)
	for pinza: PinzaEnemy in room.pinzas:
		t.eq(pinza.state, PinzaEnemy.State.SHADOW_AGGRO)
	room.free()


func test_wipe_resets_to_lit_lamp_checkpoint(t: TestAssert) -> void:
	var packed := load("res://scenes/room_mesita.tscn") as PackedScene
	t.is_true(packed != null, "room_mesita.tscn must load")
	if packed == null:
		return
	var room := packed.instantiate() as RoomController
	root.add_child(room)
	room.lamp_switch.interact()
	room.players[0].apply_damage(GameConstants.MAX_FOLDS)
	t.is_true(room.players[0].is_folded)
	room.reset_from_checkpoint()
	t.is_true(room.lamp_switch.is_lit, "lit lamp checkpoint stays ON after wipe")
	t.is_false(room.players[0].is_folded)
	t.eq(room.players[0].folds, GameConstants.MAX_FOLDS)
	room.free()


func test_camera_frames_split_active_players(t: TestAssert) -> void:
	var cam := DioramaCamera.new()
	var close_tf := cam.compute_target_transform([Vector3(-1.0, 0.0, 0.5), Vector3(-0.2, 0.0, 0.5)])
	var wide_tf := cam.compute_target_transform([Vector3(-4.5, 0.0, 1.0), Vector3(4.8, 0.0, 1.0)])
	t.gt(wide_tf.origin.z, close_tf.origin.z, "camera pulls back when players split across room")
	t.near(wide_tf.origin.x, 0.15, 0.5, "midpoint tracks both sides")
	cam.free()

extends RefCounted
## Mandatory v3 regression tests for all 3 user-reported bugs + procedural 1-1..1-5,
## 8 Relics, 9 Weapons, 5 Mobs, 5 NPCs, and interactive hazards.


func run_suite(t: SceneTree) -> bool:
	await test_ult_never_leaves_engine_timescale_stuck(t)
	await test_combat_room_locks_rear_and_exit_doors_until_cleared(t)
	await test_jump_parabola_and_never_clips_below_floor(t)
	await test_procedural_subchapters_1_1_to_1_5_and_relic_synergies(t)
	await test_entering_combat_room_via_trigger_spawns_mobs_and_unlocks_on_clear(t)
	await test_subchapter_transition_never_preseals_rooms_from_old_player_pos(t)
	return true


func test_ult_never_leaves_engine_timescale_stuck(t: SceneTree) -> void:
	Engine.time_scale = 1.0
	var rs := RunStateNode.new()
	var meta := MetaSave.new("user://umbra_test_reg_tmp.json")
	meta.reset_save(true)
	t.root.add_child(rs)
	rs.start_new_run(meta)

	var p := Player3D.new()
	t.root.add_child(p)
	p.set_run_state(rs)
	p.switch_hero("nilo")
	var enemy := Acechador3D.new()
	t.root.add_child(enemy)
	enemy.global_position = Vector3(2.0, 0.05, 0.0)
	await t.process_frame

	# Trigger Nilo Sobrecarga Solar — Engine.time_scale MUST remain 1.0!
	rs.add_ult_charge(100.0)
	t.assert_true(p.trigger_ultimate(), "nilo ult triggered")
	t.assert_near(Engine.time_scale, 1.0, 0.001, "Engine.time_scale stays 1.0 during Nilo Ulti")
	t.assert_true(p.is_solar_overcharge_active(), "Solar overcharge active")

	# Micro hit-stop with ignore_time_scale timer + teardown safety
	HitFlashFX.apply_hit_stop(p, 0.05, 0.15)
	await t.create_timer(0.14, true, false, true).timeout
	t.assert_near(Engine.time_scale, 1.0, 0.001, "Engine.time_scale recovers to 1.0 after hit-stop")

	HitFlashFX.apply_hit_stop(p, 0.08, 0.10)
	p.queue_free()
	enemy.queue_free()
	rs.queue_free()
	await t.process_frame
	await t.process_frame
	t.assert_near(Engine.time_scale, 1.0, 0.001, "Engine.time_scale == 1.0 after Player3D teardown")
	meta.reset_save(true)


func test_combat_room_locks_rear_and_exit_doors_until_cleared(t: SceneTree) -> void:
	var floor_data: Dictionary = FloorGenerator.generate_floor(1, 777)
	var rooms: Array = floor_data.get("rooms", []) as Array
	var combat_data: Dictionary = {}
	for r in rooms:
		if r is Dictionary and String((r as Dictionary).get("type", "")) == "COMBAT":
			combat_data = r as Dictionary
			break
	t.assert_true(not combat_data.is_empty(), "found COMBAT room on floor 1-1")

	var room := RoomInstance3D.new()
	t.root.add_child(room)
	room.setup(combat_data)
	await t.physics_frame
	await t.physics_frame

	t.assert_true(not room.is_sealed(), "doors start open before entering combat")
	room.seal_all_doors()
	await t.physics_frame
	t.assert_true(room.is_sealed(), "seal_all_doors locks room")
	t.assert_true(room.get_door_count() >= 1, "combat room has connected doors")

	# Verify physical StaticBody3D collision blocks raycast across ALL doors (including rear!)
	var space: PhysicsDirectSpaceState3D = room.get_world_3d().direct_space_state
	var blocked_count: int = 0
	for entry_raw in room.get_door_nodes().values():
		var entry := entry_raw as Dictionary
		var pivot := entry.get("pivot") as Node3D
		if pivot == null:
			continue
		var dpos: Vector3 = pivot.global_position + Vector3(0.0, 1.2, 0.0)
		var dir_out: Vector3 = (dpos - (room.get_world_center() + Vector3(0.0, 1.2, 0.0))).normalized()
		var q := PhysicsRayQueryParameters3D.create(dpos - dir_out * 2.0, dpos + dir_out * 2.0, V2Constants.LAYER_WORLD)
		if not space.intersect_ray(q).is_empty():
			blocked_count += 1
	t.assert_eq(blocked_count, room.get_door_count(), "ALL rear+exit portcullises physically collide when sealed")

	room.mark_cleared()
	await t.physics_frame
	t.assert_true(not room.is_sealed(), "doors unlock cleanly after room cleared")
	var still_blocked: int = 0
	for entry_raw2 in room.get_door_nodes().values():
		var entry2 := entry_raw2 as Dictionary
		var pivot2 := entry2.get("pivot") as Node3D
		if pivot2 == null:
			continue
		var dpos2: Vector3 = pivot2.global_position + Vector3(0.0, 1.2, 0.0)
		var dir_out2: Vector3 = (dpos2 - (room.get_world_center() + Vector3(0.0, 1.2, 0.0))).normalized()
		var q2 := PhysicsRayQueryParameters3D.create(dpos2 - dir_out2 * 2.0, dpos2 + dir_out2 * 2.0, V2Constants.LAYER_WORLD)
		if not space.intersect_ray(q2).is_empty():
			still_blocked += 1
	t.assert_eq(still_blocked, 0, "ALL portcullises open to raycast after room cleared")
	room.queue_free()
	await t.process_frame


func test_jump_parabola_and_never_clips_below_floor(t: SceneTree) -> void:
	# Ground plane so CharacterBody3D stands properly on Y = 0.0
	var ground := StaticBody3D.new()
	ground.collision_layer = V2Constants.LAYER_WORLD
	var gcol := CollisionShape3D.new()
	var gbox := BoxShape3D.new()
	gbox.size = Vector3(30.0, 1.0, 30.0)
	gcol.shape = gbox
	gcol.position = Vector3(0.0, -0.5, 0.0)
	ground.add_child(gcol)
	t.root.add_child(ground)

	var p := Player3D.new()
	p.input_enabled = false
	t.root.add_child(p)
	p.global_position = Vector3(0.0, 0.02, 0.0)
	await t.physics_frame
	await t.physics_frame

	var jumped: bool = p.trigger_jump()
	t.assert_true(jumped, "trigger_jump() succeeds on floor")
	var peak_y: float = 0.0
	var min_y: float = 99.0
	for _i in range(60):
		await t.physics_frame
		peak_y = maxf(peak_y, p.global_position.y)
		min_y = minf(min_y, p.global_position.y)
	t.assert_true(peak_y >= 1.15, "jump reached parabolic apex >= 1.15m (got %.2f)" % peak_y)
	t.assert_true(min_y >= -0.005, "jump never clipped below Y=0 (min %.4f)" % min_y)

	# Dodge dash never pushes hero below Y = 0
	p.trigger_dodge(Vector3(1.0, 0.0, 0.0))
	for _j in range(25):
		await t.physics_frame
		min_y = minf(min_y, p.global_position.y)
	t.assert_true(min_y >= -0.005, "dodge dash never clipped below Y=0 (min %.4f)" % min_y)

	p.queue_free()
	ground.queue_free()
	await t.process_frame


func test_procedural_subchapters_1_1_to_1_5_and_relic_synergies(t: SceneTree) -> void:
	t.assert_eq(RelicDB.get_all_ids().size(), 8, "8 Pactos del Eco relics defined")
	t.assert_eq(WeaponDB.get_all_ids().size(), 9, "9 weapons defined (incl. lanza_rayo & grimorio_eco)")

	for sub in range(1, 6):
		var fd: Dictionary = FloorGenerator.generate_floor(sub, 1000 + sub)
		var errs: Array[String] = FloorGenerator.validate_floor(fd)
		t.assert_eq(errs.size(), 0, "floor 1-%d graph valid (%s)" % [sub, str(errs)])

	# Confirm 1-1 -> 1-2 -> ... -> 1-5 -> 2-1 carry-over preserves weapons, relics, gold
	var rs := RunStateNode.new()
	var meta := MetaSave.new("user://umbra_test_sub_tmp.json")
	meta.reset_save(true)
	t.root.add_child(rs)
	rs.start_new_run(meta)
	rs.add_or_replace_weapon("lanza_rayo", 2)
	rs.add_relic("eco_dividido")
	rs.add_relic("salto_sismico")
	rs.add_gold(55)
	for _s in range(4):
		rs.advance_sub_chapter()
	t.assert_eq(rs.sub_chapter, 5, "reached sub-chapter 1-5")
	t.assert_eq(rs.active_relics.size(), 2, "relics preserved into 1-5")
	t.assert_eq(rs.get_active_weapon_id(), "lanza_rayo", "weapon preserved into 1-5")
	rs.advance_to_next_chapter()
	t.assert_eq(rs.chapter, 2, "advanced to chapter 2")
	t.assert_eq(rs.active_relics.size(), 2, "relics preserved into chapter 2")
	rs.queue_free()

	# Spawn new v3 hazards + NPCs + mob cleanly
	var barrel := ExplosiveBarrel3D.new()
	var crate := DestructibleCrate3D.new()
	var res_crystal := CrystalResonator3D.new()
	var beetle := Escarabajo3D.new()
	var oraculo := NpcOraculo.new()
	var taro := NpcTaro.new()
	var statue := StatueAltar3D.new()
	for n in [barrel, crate, res_crystal, beetle, oraculo, taro, statue]:
		t.root.add_child(n)
	await t.process_frame
	for n in [barrel, crate, res_crystal, beetle, oraculo, taro, statue]:
		t.assert_true(is_instance_valid(n), "v3 entity instanced: %s" % n.get_class())
		n.queue_free()
	await t.process_frame
	meta.reset_save(true)


func test_entering_combat_room_via_trigger_spawns_mobs_and_unlocks_on_clear(t: SceneTree) -> void:
	# Exact live-play regression test: RoomInstance3D seals doors BEFORE emitting room_entered!
	var dung_scene: PackedScene = load("res://scenes/cap1_mazmorra.tscn") as PackedScene
	var dung := dung_scene.instantiate() as Node3D
	t.root.add_child(dung)
	await t.process_frame
	await t.process_frame

	dung.call("build_subchapter", 1, 1337)
	await t.physics_frame
	await t.physics_frame

	var c_room := dung.call("find_room_by_type", "COMBAT") as RoomInstance3D
	t.assert_true(c_room != null, "1-1 has COMBAT room for trigger regression")
	if c_room != null:
		c_room.call("_deferred_handle_player_entry")
		await t.process_frame
		await t.physics_frame
		t.assert_true(c_room.is_sealed(), "COMBAT room seals all doors on player entry")
		var spawned: Array = (dung.call("get_active_enemies") as Array).duplicate()
		t.assert_true(spawned.size() >= 3, "entering sealed COMBAT room via trigger spawns >= 3 mobs (got %d)" % spawned.size())

		var count_before: int = (dung.call("get_active_enemies") as Array).size()
		dung.call("_on_room_entered", c_room)
		await t.process_frame
		t.assert_eq((dung.call("get_active_enemies") as Array).size(), count_before, "re-entering combat room does not duplicate wave")

		var safety: int = 0
		while not c_room.is_cleared() and safety < 5:
			safety += 1
			var list_now: Array = (dung.call("get_active_enemies") as Array).duplicate()
			if list_now.is_empty():
				break
			for e in list_now:
				if is_instance_valid(e) and e is EnemyBase3D:
					(e as EnemyBase3D).take_damage(9999.0)
			await t.process_frame
			await t.process_frame
		t.assert_true(c_room.is_cleared(), "COMBAT room marks cleared after defeating all waves")
		t.assert_true(not c_room.is_sealed(), "portcullises reopen cleanly after defeating all waves")

	dung.call("build_subchapter", 5, 2029)
	await t.physics_frame
	await t.physics_frame
	var b_room := dung.call("find_room_by_type", "BOSS") as RoomInstance3D
	t.assert_true(b_room != null, "1-5 has BOSS room for trigger regression")
	if b_room != null:
		b_room.call("_deferred_handle_player_entry")
		await t.process_frame
		await t.physics_frame
		t.assert_true(b_room.is_sealed(), "BOSS room seals door on real trigger entry")
		t.assert_true(dung.call("get_boss") != null, "BOSS El Hombre Vacio spawns on real trigger entry")

	var autoload_rs := t.root.get_node_or_null("RunState") as RunStateNode
	if autoload_rs != null:
		autoload_rs.sub_chapter = 1
	dung.queue_free()
	await t.process_frame
	await t.process_frame


func test_subchapter_transition_never_preseals_rooms_from_old_player_pos(t: SceneTree) -> void:
	# Exact live-play bug reproduction: player standing on the world coordinate of 1-2's first COMBAT room
	# when transitioning from 1-1 -> 1-2 must NOT trigger/seal any room on 1-2!
	var preview_1_2: Dictionary = FloorGenerator.generate_floor(2, 4242)
	var target_combat_pos := Vector3.ZERO
	for r in (preview_1_2.get("rooms", []) as Array):
		if r is Dictionary and String((r as Dictionary).get("type", "")) == "COMBAT":
			var grid_pos: Vector2i = (r as Dictionary).get("grid_pos", Vector2i.ZERO) as Vector2i
			target_combat_pos = FloorGenerator.grid_to_world(grid_pos)
			break

	var dung_scene: PackedScene = load("res://scenes/cap1_mazmorra.tscn") as PackedScene
	var dung := dung_scene.instantiate() as Node3D
	t.root.add_child(dung)
	await t.process_frame
	await t.process_frame

	dung.call("build_subchapter", 1, 1111)
	await t.physics_frame
	await t.physics_frame

	# Park player right over 1-2's future COMBAT room center!
	var player := dung.call("get_player") as Player3D
	player.global_position = target_combat_pos + Vector3(0.0, 0.05, 0.0)
	await t.physics_frame

	# Transition to 1-2 using seed 4242.
	dung.call("build_subchapter", 2, 4242)
	for _i in range(4):
		await t.physics_frame

	var start_r := dung.call("find_room_by_type", "START") as RoomInstance3D
	t.assert_true(start_r != null, "1-2 has START room")
	if start_r != null:
		t.assert_true(player.global_position.distance_to(start_r.get_world_center()) < 4.8, "player safely placed in 1-2 START room")

	var sealed_count: int = 0
	for r in (dung.call("get_rooms") as Dictionary).values():
		if r is RoomInstance3D and (r as RoomInstance3D).is_sealed():
			sealed_count += 1
	t.assert_eq(sealed_count, 0, "NO rooms pre-sealed after 1-1 -> 1-2 transition")
	t.assert_eq((dung.call("get_active_enemies") as Array).size(), 0, "NO phantom enemies spawned before entering combat room")

	# Now actually enter 1-2's COMBAT room -> doors MUST seal and spawn >= 3 mobs!
	var c_room := dung.call("find_room_by_type", "COMBAT") as RoomInstance3D
	t.assert_true(c_room != null, "1-2 has COMBAT room")
	if c_room != null:
		player.global_position = c_room.get_world_center() + Vector3(0.0, 0.05, 0.0)
		await t.physics_frame
		await t.physics_frame
		c_room.call("_deferred_handle_player_entry")
		await t.process_frame
		await t.physics_frame
		t.assert_true(c_room.is_sealed(), "1-2 COMBAT room seals properly when actually entered")
		t.assert_true((dung.call("get_active_enemies") as Array).size() >= 3, "1-2 COMBAT room spawns >= 3 mobs on real entry")

	var autoload_rs := t.root.get_node_or_null("RunState") as RunStateNode
	if autoload_rs != null:
		autoload_rs.sub_chapter = 1
	dung.queue_free()
	await t.process_frame
	await t.process_frame

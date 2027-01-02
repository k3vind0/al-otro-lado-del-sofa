extends RefCounted
## Tests AssetManifest, Player3D (all 3 heroes + Ultimates), all 4 cavern mobs,
## 3-phase BossHombreVacio, CompanionVela, NpcMarek, and TreasureChest3D.


func run_suite(t: SceneTree) -> bool:
	var rs := RunStateNode.new()
	var tmp_meta := MetaSave.new("user://umbra_test_gs_tmp.json")
	tmp_meta.reset_save(true)
	tmp_meta.add_shards(50)
	t.root.add_child(rs)
	rs.start_new_run(tmp_meta)

	# 1. AssetManifest integrity check
	var all_paths: Array[String] = AssetManifest.all_paths()
	t.assert_true(all_paths.size() >= 60, "manifest lists >= 60 assets (%d)" % all_paths.size())
	var missing: Array[String] = AssetManifest.missing_assets()
	print("AssetManifest missing count: %d / %d" % [missing.size(), all_paths.size()])
	t.assert_eq(missing.size(), 0, "AssetManifest missing_assets() == 0")

	# 2. Player3D + 3 Hero Ultimates
	var player := Player3D.new()
	t.root.add_child(player)
	player.set_run_state(rs)
	await t.process_frame
	for hid in ["nilo", "sera", "bram"]:
		player.switch_hero(hid)
		rs.add_ult_charge(100.0)
		t.assert_true(rs.is_ult_ready(), "%s ult charged" % hid)
		t.assert_true(player.trigger_ultimate(), "%s trigger_ultimate()" % hid)
		t.assert_true(not rs.is_ult_ready(), "%s ult consumed" % hid)
	player.trigger_dodge(Vector3(0, 0, -1))
	t.assert_true(player.is_invulnerable(), "dodge grants i-frames")
	player.queue_free()

	# 3. All 4 cavern mobs spawn & take damage
	var mobs: Array[EnemyBase3D] = [Acechador3D.new(), Escupidor3D.new(), Golem3D.new(), Tejedor3D.new()]
	for m in mobs:
		t.root.add_child(m)
		await t.process_frame
		var hp0: float = m.hp
		m.take_damage(12.0, Vector3.FORWARD, 2.0, false)
		t.assert_true(m.hp < hp0, "%s takes damage" % m.enemy_id)
		m.queue_free()

	# 4. BossHombreVacio 3-phase transitions + boss_defeated signal
	var boss := BossHombreVacio.new()
	t.root.add_child(boss)
	await t.process_frame
	var phases_seen: Array[int] = [1]
	var defeated_flag: Array[bool] = [false]
	var adds_requested: Array[int] = [0]
	boss.phase_changed.connect(func(p: int, _w: String) -> void:
		if not phases_seen.has(p):
			phases_seen.append(p)
	)
	boss.summon_adds_requested.connect(func(pos_list: Array[Vector3]) -> void: adds_requested[0] = pos_list.size())
	boss.boss_defeated.connect(func(_dp: Vector3) -> void: defeated_flag[0] = true)

	boss.take_damage(boss.max_hp * 0.40) # -> ~60% HP (Phase 2)
	t.assert_true(phases_seen.has(2), "boss entered Phase 2")
	t.assert_eq(adds_requested[0], 2, "boss requested 2 Phase 2 adds")
	boss.take_damage(boss.max_hp * 0.35) # -> ~25% HP (Phase 3)
	t.assert_true(phases_seen.has(3), "boss entered Phase 3")
	boss.take_damage(boss.max_hp * 0.50) # -> defeated!
	t.assert_true(defeated_flag[0], "boss emitted boss_defeated")
	boss.queue_free()

	# 5. Blacksmith Marek lobby + dungeon upgrades
	var marek := NpcMarek.new()
	marek.mode = "lobby"
	t.root.add_child(marek)
	await t.process_frame
	var up_lobby: Dictionary = marek.purchase_lobby_upgrade(tmp_meta, "hp_level")
	t.assert_true(bool(up_lobby["ok"]), "Marek lobby upgrade succeeded")
	rs.add_gold(40)
	var up_wpn: Dictionary = marek.purchase_dungeon_weapon_upgrade(rs)
	t.assert_true(bool(up_wpn["ok"]), "Marek dungeon weapon upgrade succeeded")
	t.assert_eq(rs.get_active_weapon_tier(), 2, "weapon upgraded to Tier 2")
	marek.queue_free()

	# 6. Companion Vela rescue
	var vela := CompanionVela.new()
	t.root.add_child(vela)
	await t.process_frame
	vela.interact(null)
	t.assert_true(vela.is_recruited, "Vela recruited on interact")
	vela.queue_free()

	# 7. TreasureChest3D open + spawn WeaponPickup3D (uses autoload /root/RunState)
	var autoload_rs := t.root.get_node_or_null("RunState") as RunStateNode
	var chest_rs: RunStateNode = autoload_rs if autoload_rs != null else rs
	var prev_gold: int = chest_rs.gold
	chest_rs.gold = 30
	var chest := TreasureChest3D.new()
	chest.cost_gold = 15
	t.root.add_child(chest)
	await t.process_frame
	var opened_wpn: Array[String] = [""]
	chest.chest_opened.connect(func(wid: String, pickup: Node3D) -> void:
		opened_wpn[0] = wid
		if pickup != null:
			pickup.queue_free()
	)
	chest.interact(null)
	t.assert_true(chest.opened, "chest opened cleanly")
	t.assert_true(WeaponDB.has_weapon(opened_wpn[0]), "chest spawned valid weapon: %s" % opened_wpn[0])
	chest_rs.gold = prev_gold
	chest.queue_free()

	tmp_meta.reset_save(true)
	rs.queue_free()
	await t.process_frame
	return true

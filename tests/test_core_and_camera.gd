extends RefCounted
## Tests MetaSave persistence, RunState permadeath/Chapter 2 carry-over,
## WeaponDB randomizer & tiers, HeroDB, and ActionCamera3D frame-rate-independent follow.

const TMP_SAVE_PATH: String = "user://umbra_test_meta_tmp.json"


func run_suite(t: SceneTree) -> bool:
	# 1. MetaSave persistence & permanent upgrade math.
	var meta := MetaSave.new(TMP_SAVE_PATH)
	meta.reset_save(true)
	t.assert_eq(meta.memory_shards, 0, "meta starts 0 shards")
	meta.add_shards(100)
	t.assert_true(meta.purchase_upgrade("hp_level"), "buy hp upgrade lv1")
	t.assert_true(meta.purchase_upgrade("shield_level"), "buy shield upgrade lv1")
	t.assert_true(meta.purchase_upgrade("damage_level"), "buy damage upgrade lv1")
	meta.set_selected_hero("sera")
	meta.mark_codex_seen()
	t.assert_true(meta.save_to_disk(), "meta save to disk")

	var reloaded := MetaSave.new(TMP_SAVE_PATH)
	t.assert_true(reloaded.load_save(), "meta reload from disk")
	t.assert_eq(reloaded.hp_level, 1, "reloaded hp_level")
	t.assert_eq(reloaded.shield_level, 1, "reloaded shield_level")
	t.assert_eq(reloaded.damage_level, 1, "reloaded damage_level")
	t.assert_eq(reloaded.selected_hero_id, "sera", "reloaded hero sera")
	t.assert_true(reloaded.codex_seen, "reloaded codex_seen")
	t.assert_eq(reloaded.memory_shards, 50, "reloaded remaining shards (100-15-15-20)")
	reloaded.reset_save(true)

	# 2. RunState permadeath reset & Chapter 2 carry-over.
	var rs_script: GDScript = load("res://scripts/core/run_state.gd") as GDScript
	var rs := rs_script.new() as Node
	t.root.add_child(rs)
	rs.call("start_new_run", meta)
	t.assert_eq(rs.get("max_hp"), 4, "run max_hp = 3 + hp_level(1)")
	t.assert_eq(rs.get("max_shield"), 4, "run max_shield = 3 + shield_level(1)")
	t.assert_eq(rs.get("gold"), 0, "run gold starts 0")
	t.assert_eq(rs.call("get_active_weapon_id"), "pistola_chispa", "starter weapon")

	rs.call("add_gold", 40)
	rs.call("add_or_replace_weapon", "escopeta_cobre", 1)
	rs.call("upgrade_active_weapon")
	rs.call("set_companion_recruited", true)
	rs.call("add_shards_earned", 25)
	rs.call("add_ult_charge", 100.0)
	t.assert_true(bool(rs.call("is_ult_ready")), "ult ready at 100%")
	t.assert_true(bool(rs.call("consume_ult")), "ult consumed")
	t.assert_true(not bool(rs.call("is_ult_ready")), "ult drained after consume")

	# Shield absorbs first, then overflows into HP.
	var dmg_res: Dictionary = rs.call("apply_damage", 5) as Dictionary
	t.assert_true(bool(dmg_res["shield_broken"]), "shield broken flag")
	t.assert_eq(int(dmg_res["shield"]), 0, "shield depleted")
	t.assert_eq(int(dmg_res["hp"]), 3, "overflow hit HP")
	t.assert_true(not bool(dmg_res["died"]), "still alive")

	# Advance to Chapter 2 -> preserves weapons, tiers, gold, companion, max stats!
	rs.call("advance_to_next_chapter")
	var snap: Dictionary = rs.call("serialize_for_next_chapter") as Dictionary
	t.assert_eq(int(snap["chapter"]), 2, "chapter advanced to 2")
	t.assert_eq(int(snap["gold"]), 40, "gold preserved into chapter 2")
	t.assert_true(bool(snap["companion_recruited"]), "Vela preserved into chapter 2")
	t.assert_eq((snap["weapons"] as Array).size(), 2, "2 weapons preserved into chapter 2")
	var second_wpn: Dictionary = (snap["weapons"] as Array)[1] as Dictionary
	t.assert_eq(str(second_wpn["id"]), "escopeta_cobre", "escopeta preserved")
	t.assert_eq(int(second_wpn["tier"]), 2, "escopeta tier 2 preserved")

	# Permadeath reset wipes gold, weapons, companion, chapter back to 1.
	rs.call("start_new_run", meta)
	t.assert_eq(rs.get("chapter"), 1, "permadeath resets chapter to 1")
	t.assert_eq(rs.get("gold"), 0, "permadeath wipes gold")
	t.assert_eq((rs.get("weapons") as Array).size(), 1, "permadeath resets to starter weapon")
	t.assert_true(not bool(rs.get("companion_recruited")), "permadeath resets companion")
	rs.queue_free()

	# 3. HeroDB & WeaponDB completeness + chest roll sanity.
	t.assert_eq(HeroDB.get_all_ids().size(), 3, "3 heroes defined")
	t.assert_eq(WeaponDB.get_all_ids().size(), 9, "9 weapons defined")
	var rng := RandomNumberGenerator.new()
	rng.seed = 42
	for i in range(25):
		var rolled: String = WeaponDB.roll_random_chest_weapon(rng, i % 2 == 0, ["pistola_chispa"])
		t.assert_true(WeaponDB.has_weapon(rolled) and rolled != "revolver_vacio" and rolled != "pistola_chispa", "valid chest roll #%d: %s" % [i, rolled])

	var t1: Dictionary = WeaponDB.compute_scaled_stats("escopeta_cobre", 1, 0)
	var t3: Dictionary = WeaponDB.compute_scaled_stats("escopeta_cobre", 3, 2)
	t.assert_true(float(t3["damage"]) > float(t1["damage"]) * 1.6, "tier 3 + meta dmg scales up")

	# 4. ActionCamera3D frame-rate-independent smoothing check (30 Hz vs 144 Hz).
	var cam_a := ActionCamera3D.new()
	var cam_b := ActionCamera3D.new()
	t.root.add_child(cam_a)
	t.root.add_child(cam_b)
	cam_a.set_world_bounds(Vector2(-10, -140), Vector2(10, 12))
	cam_b.set_world_bounds(Vector2(-10, -140), Vector2(10, 12))
	cam_a.snap_to(Vector3.ZERO)
	cam_b.snap_to(Vector3.ZERO)
	var target_x: float = 0.0
	for _i in range(60): # 2.0 s at 30 Hz
		target_x += 6.0 / 30.0
		cam_a.step_follow(1.0 / 30.0, Vector3(target_x, 0.0, 0.0), Vector3(target_x, 0.05, 0.0))
	target_x = 0.0
	for _j in range(288): # 2.0 s at 144 Hz
		target_x += 6.0 / 144.0
		cam_b.step_follow(1.0 / 144.0, Vector3(target_x, 0.0, 0.0), Vector3(target_x, 0.05, 0.0))
	var pos_a: float = cam_a.get_camera().global_position.x
	var pos_b: float = cam_b.get_camera().global_position.x
	t.assert_near(pos_a, pos_b, 0.35, "camera follow framerate-independent (30Hz vs 144Hz)")
	cam_a.queue_free()
	cam_b.queue_free()

	return true

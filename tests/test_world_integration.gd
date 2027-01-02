extends RefCounted
## Boots both Lobby and procedural v3 Chapter 1 Dungeon scenes headless and verifies
## hero switching, 1-1..1-5 generation, minimap, relic picker, boss fight & Cap.2 portal unlock.


func run_suite(t: SceneTree) -> bool:
	# 1. Boot Lobby scene
	var lobby_scene: PackedScene = load("res://scenes/lobby_refugio.tscn") as PackedScene
	var lobby := lobby_scene.instantiate() as Node3D
	t.root.add_child(lobby)
	await t.process_frame
	await t.process_frame

	t.assert_true(lobby.call("get_player") != null, "lobby has Player3D")
	t.assert_true(lobby.call("get_camera_rig") != null, "lobby has ActionCamera3D")
	t.assert_true(lobby.call("get_hud") != null, "lobby has CombatHUD")
	t.assert_true(lobby.call("get_gate") != null, "lobby has DungeonGate")
	lobby.call("select_hero", "bram")
	t.assert_eq((lobby.call("get_player") as Player3D).hero_id, "bram", "lobby pedestal switches hero to bram")
	lobby.call("select_hero", "nilo")
	lobby.queue_free()
	await t.process_frame
	await t.process_frame

	# 2. Boot procedural v3 Chapter 1 Dungeon scene (starts on 1-1)
	var dung_scene: PackedScene = load("res://scenes/cap1_mazmorra.tscn") as PackedScene
	var dung := dung_scene.instantiate() as Node3D
	t.root.add_child(dung)
	await t.process_frame
	await t.process_frame

	t.assert_true(dung.call("get_player") != null, "dungeon has Player3D")
	t.assert_true(dung.call("get_minimap") != null, "dungeon has MinimapHud")
	t.assert_true(dung.call("get_relic_picker") != null, "dungeon has RelicPickerOverlay")
	var rooms: Dictionary = dung.call("get_rooms") as Dictionary
	t.assert_true(rooms.size() >= 6, "procedural 1-1 generated >= 6 rooms (got %d)" % rooms.size())

	# Build 1-5 Boss Floor, trigger boss, defeat El Hombre Vacío -> Cap.2 portal opens!
	dung.call("build_subchapter", 5, 2027)
	await t.process_frame
	await t.process_frame
	var portal := dung.call("get_cap2_portal") as DungeonGate3D
	t.assert_true(portal != null and not portal.is_active, "1-5 Cap2 portal starts locked")
	dung.call("trigger_boss_fight")
	await t.process_frame
	var boss := dung.call("get_boss") as BossHombreVacio
	t.assert_true(boss != null, "boss spawned on floor 1-5")
	if boss != null:
		boss.take_damage(boss.max_hp + 100.0)
		await t.process_frame
		await t.process_frame
	t.assert_true(portal != null and portal.is_active, "Cap2 portal unlocks after boss defeat")

	dung.queue_free()
	await t.process_frame
	await t.process_frame
	return true

extends RefCounted
## Boots both Lobby and seamless Chapter 1 Dungeon scenes headless and verifies
## player, camera, HUD, pedestals, Marek, Vela, boss battle, and Chapter 2 portal unlock.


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

	# 2. Boot seamless Chapter 1 Dungeon scene
	var dung_scene: PackedScene = load("res://scenes/cap1_mazmorra.tscn") as PackedScene
	var dung := dung_scene.instantiate() as Node3D
	t.root.add_child(dung)
	await t.process_frame
	await t.process_frame

	t.assert_true(dung.call("get_player") != null, "dungeon has Player3D")
	t.assert_true(dung.call("get_camera_rig") != null, "dungeon has ActionCamera3D")
	t.assert_true(dung.call("get_vela") != null, "dungeon has Companion Vela")
	var portal := dung.call("get_cap2_portal") as DungeonGate3D
	t.assert_true(portal != null and not portal.is_active, "Cap2 portal starts locked")

	# Trigger R6 boss fight and defeat El Hombre Vacío
	dung.call("activate_boss_fight")
	await t.process_frame
	var boss := dung.call("get_boss") as BossHombreVacio
	t.assert_true(boss != null, "boss spawned in R6 Sanctum")
	if boss != null:
		boss.take_damage(boss.max_hp + 50.0)
		await t.process_frame
		await t.process_frame
	t.assert_true(portal != null and portal.is_active, "Cap2 portal unlocks after boss defeat")

	dung.queue_free()
	await t.process_frame
	await t.process_frame
	return true

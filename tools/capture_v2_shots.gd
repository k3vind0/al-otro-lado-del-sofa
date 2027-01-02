extends SceneTree
## Captures 10 real Godot 4.8 Forward+ screenshots (1280x720) into the coordinator's shots_v2 folder.
## Usage (non-headless GPU):
##   Godot_v4.8-stable_win64.exe --path . --script res://tools/capture_v2_shots.gd

const OUT_DIR: String = "C:/Users/LENOVO/.gemini/antigravity/brain/db93e273-c9a3-4d85-b871-2be1a73fb27a/scratch/shots_v2"


func _initialize() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	root.size = Vector2i(1280, 720)
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _wait_frames(4)

	# 1. Interactive 3D Main Menu
	await _capture_scene("res://scenes/main_menu.tscn", "v2_01_menu.png", 10)

	# 2. Ancient Hieroglyphic Codex Book Intro (Page 2: El Hombre Vacío)
	var codex_node: Node = await _load_active("res://scenes/codex_intro.tscn")
	if codex_node.has_method("show_page"):
		codex_node.call("show_page", 1, true)
	await _save_shot("v2_02_codex.png", 8)
	_free_active(codex_node)

	# 3. Walkable 3D Sanctuary Lobby
	var lobby: Node = await _load_active("res://scenes/lobby_refugio.tscn")
	var lobby_rs: Node = root.get_node_or_null("RunState")
	if lobby_rs != null:
		lobby_rs.set("gold", 35)
		lobby_rs.call("add_ult_charge", 65.0)
	var lobby_player := lobby.call("get_player") as Player3D
	var lobby_cam := lobby.call("get_camera_rig") as ActionCamera3D
	if lobby_player != null:
		lobby_player.input_enabled = false
		lobby_player.global_position = Vector3(0.0, 0.05, 0.6)
	if lobby_cam != null:
		lobby_cam.set_target(null, false)
		lobby_cam.set_world_bounds(Vector2(-7.8, -6.5), Vector2(7.8, 9.2))
		lobby_cam.base_offset = Vector3(0.0, 12.8, 12.6)
		lobby_cam.set_zoom_factor(1.18, true)
		lobby_cam.snap_to(Vector3(0.0, 0.0, 2.0))
		lobby_cam.set_aim_override(Vector3(0.0, 0.05, -2.5), true)
	var lobby_hud := lobby.call("get_hud") as CombatHUD
	if lobby_hud != null:
		lobby_hud.hide_room_banner()
	await _save_shot("v2_03_lobby.png", 12)
	if lobby_cam != null and lobby_player != null:
		lobby_cam.set_target(lobby_player, false)
	_free_active(lobby)

	# 4..10 inside ONE seamless Chapter 1 Dungeon instance!
	var dung: Node = await _load_active("res://scenes/cap1_mazmorra.tscn")
	var rs := root.get_node_or_null("RunState") as RunStateNode
	if rs != null:
		var m := rs.get_save_meta()
		rs.start_new_run(m)
		rs.add_gold(42)
		rs.add_shards_earned(12)
	var player := dung.call("get_player") as Player3D
	var cam := dung.call("get_camera_rig") as ActionCamera3D
	var hud := dung.call("get_hud") as CombatHUD
	if player != null:
		player.input_enabled = false

	# 4. R1 Entrada
	dung.call("teleport_player", Vector3(0.0, 0.05, 9.2), true)
	if cam != null:
		cam.set_zoom_factor(1.08, true)
		cam.set_aim_override(Vector3(-2.0, 0.05, 4.2), true)
		cam.snap_to(Vector3(-0.6, 0.0, 5.8))
	await _wait_frames(2)
	if hud != null:
		hud.set_room_label(StringsEs.ROOM_TITLES.get("R1", "I · Entrada"))
		hud.hide_room_banner()
	await _save_shot("v2_04_r1_entrada.png", 10)

	# 5. R2 Combat (live enemies, coins, hero firing, Ult 100% READY!)
	if rs != null:
		rs.add_or_replace_weapon("escopeta_cobre", 2)
		rs.add_ult_charge(100.0)
	dung.call("teleport_player", Vector3(-1.2, 0.05, -13.0), true)
	dung.call("_start_room_combat", "R2")
	for i in range(3):
		var coin := GoldCoin3D.new()
		coin.kind = "gold"
		dung.add_child(coin)
		coin.global_position = Vector3(-0.4 + float(i) * 0.9, 0.2, -14.8 + float(i) * 0.35)
	if cam != null:
		cam.set_zoom_factor(1.12, true)
		cam.set_aim_override(Vector3(2.2, 0.05, -17.5), true)
		cam.snap_to(Vector3(0.0, 0.0, -15.5))
	if player != null:
		player.set_aim_world_point(Vector3(2.2, 0.05, -17.5))
		player.fire_active_weapon()
	await _wait_frames(2)
	if hud != null:
		hud.set_room_label(StringsEs.ROOM_TITLES.get("R2", "II · Antorchas"))
		hud.hide_room_banner()
		hud.update_ult(100.0, 100.0)
	await _save_shot("v2_05_r2_combat.png", 10)

	# 6. R3 Crystal Gallery + Companion Vela + Chest
	var vela := dung.call("get_vela") as CompanionVela
	if vela != null:
		vela.interact(player)
		vela.global_position = Vector3(2.0, 0.05, -42.6)
	dung.call("teleport_player", Vector3(-0.6, 0.05, -42.2), true)
	var r3_pickup := WeaponPickup3D.new()
	r3_pickup.weapon_id = "rifle_runico"
	r3_pickup.tier = 1
	dung.add_child(r3_pickup)
	r3_pickup.global_position = Vector3(-4.2, 0.05, -44.2)
	if cam != null:
		cam.set_zoom_factor(1.18, true)
		cam.set_aim_override(Vector3(-3.0, 0.05, -45.0), true)
		cam.snap_to(Vector3(-1.2, 0.0, -44.0))
	await _wait_frames(2)
	if hud != null:
		hud.set_room_label(StringsEs.ROOM_TITLES.get("R3", "III · Cristales"))
		hud.hide_room_banner()
		hud.set_companion_active(true)
		hud.set_prompt("[F] Abrir Cofre · 20 Oro")
	await _save_shot("v2_06_r3_cristales.png", 8)
	r3_pickup.queue_free()

	# 7. R4 Blacksmith Marek Camp + Upgrade UI
	dung.call("teleport_player", Vector3(-2.4, 0.05, -67.5), true)
	if cam != null:
		cam.set_zoom_factor(1.06, true)
		cam.snap_to(Vector3(-1.5, 0.0, -68.5))
	if hud != null:
		hud.set_prompt("")
		hud.set_room_label(StringsEs.ROOM_TITLES.get("R4", "IV · Forjador"))
	dung.call("open_marek_shop")
	await _save_shot("v2_07_r4_forjador.png", 10)
	var shop_node := dung.find_child("ShopOverlay", true, false) as ShopOverlay
	if shop_node != null:
		shop_node.close_shop()
	if player != null:
		player.input_enabled = false

	# 8. R5 Abyssal Cavern Bridge
	dung.call("teleport_player", Vector3(0.0, 0.05, -88.2), true)
	dung.call("_start_room_combat", "R5")
	if cam != null:
		cam.set_zoom_factor(1.26, true)
		cam.set_aim_override(Vector3(0.0, 0.05, -96.0), true)
		cam.snap_to(Vector3(0.0, 0.0, -93.0))
	await _wait_frames(2)
	if hud != null:
		hud.set_room_label(StringsEs.ROOM_TITLES.get("R5", "V · Puente"))
		hud.hide_room_banner()
	await _save_shot("v2_08_r5_puente.png", 4)

	# 9. R6 Boss Sanctum — El Hombre Vacío! (dead-center framing below BossBar, well inside Z=-110 wall!)
	dung.call("teleport_player", Vector3(0.0, 0.05, -119.2), true)
	dung.call("activate_boss_fight")
	var boss := dung.call("get_boss") as BossHombreVacio
	if boss != null:
		boss.global_position = Vector3(0.0, 0.05, -125.6)
		boss.take_damage(boss.max_hp * 0.12)
		# Spawn an eerie ring of void orbs around El Hombre Vacío for dramatic boss-fight frame.
		for k in range(10):
			var ang: float = (TAU / 10.0) * float(k)
			var orb := Projectile3D.new()
			orb.is_player_projectile = false
			orb.speed = 2.4
			orb.damage = 1
			orb.proj_color = Color("#b88cff")
			orb.proj_scale = 1.35
			orb.lifetime = 3.0
			dung.add_child(orb)
			orb.global_position = Vector3(cos(ang) * 3.8, 1.35, -125.6 + sin(ang) * 3.8)
			orb.direction = Vector3(cos(ang), 0.0, sin(ang))
	if cam != null:
		cam.set_target(null, false)
		cam.set_world_bounds(Vector2(-13.0, -138.0), Vector2(13.0, -120.0))
		cam.base_offset = Vector3(0.0, 9.6, 10.4)
		cam.set_zoom_factor(1.06, true)
		cam.set_aim_override(Vector3(0.0, 0.05, -125.6), true)
		cam.snap_to(Vector3(0.0, 0.0, -126.2))
	if hud != null:
		hud.set_room_label(StringsEs.ROOM_TITLES.get("R6", "VI · Santuario"))
		hud.show_boss_bar(StringsEs.BOSS_NAME, 0.88)
		hud.show_boss_whisper(StringsEs.BOSS_WHISPER_P1, 5.0)
	await _save_shot("v2_09_r6_boss.png", 10)
	if cam != null and player != null:
		cam.set_target(player, false)

	# 10. Victory state: Legendary Revólver del Vacío + Chapter 2 Portal!
	if boss != null and is_instance_valid(boss):
		boss.take_damage(boss.max_hp + 100.0)
	await create_timer(1.25).timeout
	for node in get_nodes_in_group(V2Constants.GROUP_INTERACTABLE):
		if node is WeaponPickup3D and (node as WeaponPickup3D).weapon_id == "revolver_vacio":
			(node as WeaponPickup3D).global_position = Vector3(1.1, 0.05, -135.4)
			break
	dung.call("teleport_player", Vector3(-0.9, 0.05, -136.4), true)
	if cam != null:
		cam.base_offset = Vector3(0.0, 7.6, 10.0)
		cam.set_zoom_factor(1.06, true)
		cam.set_aim_override(Vector3(0.0, 0.05, -138.2), true)
		cam.snap_to(Vector3(0.0, 0.0, -136.2))
	await _save_shot("v2_10_victory_portal.png", 10)

	_free_active(dung)
	print("CAPTURE_DONE: 10 screenshots saved to %s" % OUT_DIR)
	quit(0)


func _capture_scene(scene_path: String, file_name: String, settle_frames: int) -> void:
	var n: Node = await _load_active(scene_path)
	await _save_shot(file_name, settle_frames)
	_free_active(n)


func _load_active(scene_path: String) -> Node:
	var packed := load(scene_path) as PackedScene
	var inst: Node = packed.instantiate()
	root.add_child(inst)
	await _wait_frames(3)
	return inst


func _free_active(node: Node) -> void:
	if node != null and is_instance_valid(node):
		node.queue_free()
	await _wait_frames(2)


func _wait_frames(count: int) -> void:
	for _i in range(count):
		await process_frame


func _save_shot(file_name: String, settle_frames: int) -> void:
	await _wait_frames(settle_frames)
	await RenderingServer.frame_post_draw
	var img: Image = root.get_texture().get_image()
	var full_path: String = OUT_DIR.path_join(file_name)
	var err: Error = img.save_png(full_path)
	print("SHOT %s -> err=%d size=%dx%d" % [file_name, err, img.get_width(), img.get_height()])

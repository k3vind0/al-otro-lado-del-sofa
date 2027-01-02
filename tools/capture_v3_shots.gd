extends SceneTree
## Captures 10 real Godot 4.8 Forward+ v3 screenshots (1280x720) showcasing PBR studio models,
## 5-page Codex, locked rear portcullis, Jump + Solar Ulti (time_scale==1.0), Relic Picker,
## Taro Merchant, Oraculo/Elites, 1-5 Boss, and Chapter 2 Victory Portal.

const OUT_DIR: String = "C:/Users/LENOVO/.gemini/antigravity/brain/db93e273-c9a3-4d85-b871-2be1a73fb27a/scratch/shots_v3"


func _initialize() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	root.size = Vector2i(1280, 720)
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _wait_frames(4)

	# 1. Codex page 2: Los 4 Reinos Subterráneos
	var codex: Node = await _load_active("res://scenes/codex_intro.tscn")
	if codex.has_method("show_page"):
		codex.call("show_page", 1, true)
	await _save_shot("v3_01_codex_reinos.png", 8)
	_free_active(codex)

	# 2. Detailed PBR Lobby
	var lobby: Node = await _load_active("res://scenes/lobby_refugio.tscn")
	var lp := lobby.call("get_player") as Player3D
	var lc := lobby.call("get_camera_rig") as ActionCamera3D
	var lhud := lobby.call("get_hud") as CombatHUD
	if lp != null:
		lp.input_enabled = false
		lp.global_position = Vector3(0.0, 0.05, 0.6)
	if lc != null:
		lc.set_target(null, false)
		lc.set_world_bounds(Vector2(-7.8, -6.5), Vector2(7.8, 9.2))
		lc.base_offset = Vector3(0.0, 12.6, 12.2)
		lc.set_zoom_factor(1.18, true)
		lc.snap_to(Vector3(0.0, 0.0, 2.0))
	if lhud != null:
		lhud.hide_room_banner()
	await _save_shot("v3_02_lobby_detail.png", 10)

	# 3. Dramatic Hero Closeup (Nilo, Sera, Bram facing camera showing hood, buttons, lantern, porcelain mask, goggles & gauge!)
	if lp != null:
		lp.global_position = Vector3(-1.25, 0.05, 1.4)
		lp.rotation.y = deg_to_rad(162.0)
	var sera_rig := ArticulatedRig.new()
	lobby.add_child(sera_rig)
	sera_rig.load_character("res://assets/models/chars/hero_sera.glb", "human", Color("#d94352"))
	sera_rig.global_position = Vector3(0.0, 0.05, 1.25)
	sera_rig.rotation.y = deg_to_rad(180.0)
	sera_rig.equip_weapon("lanza_rayo")
	var bram_rig := ArticulatedRig.new()
	lobby.add_child(bram_rig)
	bram_rig.load_character("res://assets/models/chars/hero_bram.glb", "human", Color("#4fd9c6"))
	bram_rig.global_position = Vector3(1.25, 0.05, 1.4)
	bram_rig.rotation.y = deg_to_rad(-162.0)
	bram_rig.equip_weapon("grimorio_eco")
	if lhud != null:
		lhud.get_node("HUDRoot").visible = false
	var close_cam := Camera3D.new()
	close_cam.fov = 38.0
	lobby.add_child(close_cam)
	close_cam.global_position = Vector3(0.0, 1.85, 5.1)
	close_cam.look_at(Vector3(0.0, 0.72, 1.35), Vector3.UP)
	close_cam.make_current()
	var key_l := OmniLight3D.new()
	key_l.light_color = Color("#ffdfb0")
	key_l.light_energy = 3.2
	key_l.omni_range = 9.0
	lobby.add_child(key_l)
	key_l.global_position = Vector3(-1.4, 2.2, 4.2)
	var fill_l := OmniLight3D.new()
	fill_l.light_color = Color("#88d0f2")
	fill_l.light_energy = 2.0
	fill_l.omni_range = 9.0
	lobby.add_child(fill_l)
	fill_l.global_position = Vector3(2.2, 2.0, 3.8)
	var rim_l := OmniLight3D.new()
	rim_l.light_color = Color("#ffd599")
	rim_l.light_energy = 2.8
	rim_l.omni_range = 9.0
	lobby.add_child(rim_l)
	rim_l.global_position = Vector3(0.0, 2.4, -0.4)
	await _save_shot("v3_03_hero_closeup.png", 8)
	_free_active(lobby)

	# 4..10 inside procedural Chapter 1 Dungeon!
	var dung: Node = await _load_active("res://scenes/cap1_mazmorra.tscn")
	var rs := root.get_node_or_null("RunState") as RunStateNode
	if rs != null:
		rs.start_new_run(rs.get_save_meta())
		rs.add_gold(65)
		rs.add_shards_earned(18)
		rs.add_or_replace_weapon("lanza_rayo", 2)
		rs.add_relic("eco_dividido")
		rs.add_relic("salto_sismico")
	dung.call("build_subchapter", 1, 4242)
	await _wait_frames(3)
	var player := dung.call("get_player") as Player3D
	var cam := dung.call("get_camera_rig") as ActionCamera3D
	var hud := dung.call("get_hud") as CombatHUD
	if player != null:
		player.input_enabled = false

	# 4. 1-1 Combat Room with REAR PORTCULLIS PHYSICALLY LOCKED + minimap + explosive barrels!
	var c_room := dung.call("find_room_by_type", "COMBAT") as RoomInstance3D
	if c_room != null:
		var cpos: Vector3 = c_room.get_world_center()
		var barrel := ExplosiveBarrel3D.new()
		c_room.add_child(barrel)
		barrel.global_position = cpos + Vector3(2.8, 0.05, 1.2)
		var barrel2 := ExplosiveBarrel3D.new()
		c_room.add_child(barrel2)
		barrel2.global_position = cpos + Vector3(-3.2, 0.05, -0.8)
		dung.call("teleport_player", cpos + Vector3(0.0, 0.05, 5.2), true)
		dung.call("_on_room_entered", c_room)
		await _wait_frames(3)
		if cam != null:
			cam.set_target(null, false)
			cam.base_offset = Vector3(0.0, 11.4, 11.0)
			cam.set_zoom_factor(1.18, true)
			cam.snap_to(cpos + Vector3(0.0, 0.0, 1.5))
		if hud != null:
			hud.hide_room_banner()
			hud.update_relics(rs.active_relics, RelicDB.get_relic)
	await _save_shot("v3_04_1_1_combat_locked.png", 10)

	# 5. Jump Parabola + Nilo Solar Overcharge Ulti (time_scale == 1.0!)
	if c_room != null and player != null:
		var cp5: Vector3 = c_room.get_world_center()
		player.global_position = cp5 + Vector3(0.0, 0.05, 2.0)
		rs.add_ult_charge(100.0)
		player.trigger_ultimate()
		player.trigger_jump()
		for _f in range(9):
			await physics_frame
		if cam != null:
			cam.base_offset = Vector3(0.0, 9.8, 8.6)
			cam.set_zoom_factor(1.04, true)
			cam.snap_to(cp5 + Vector3(0.0, 0.4, 1.2))
		if hud != null:
			hud.hide_room_banner()
			hud.update_ult(100.0, 100.0)
	await _save_shot("v3_05_jump_and_ult.png", 1)

	# 6. Relic Picker ("Pactos del Eco" 3 cards between 1-1 -> 1-2!)
	dung.call("open_relic_picker")
	await _save_shot("v3_06_relic_picker.png", 8)
	var rp := dung.call("get_relic_picker") as RelicPickerOverlay
	if rp != null:
		rp.visible = false
	paused = false

	# 7. Sub-chapter 1-2 with Taro the Merchant + Crystal Resonator!
	dung.call("build_subchapter", 2, 5151)
	await _wait_frames(3)
	var npc_r := dung.call("find_room_by_type", "NPC") as RoomInstance3D
	if npc_r != null:
		# Clear any pre-spawned Oracle so Taro's prompt is clean.
		for ch in npc_r.get_children():
			if ch is NpcOraculo or ch is NpcMarek or ch is StatueAltar3D or ch is CompanionVela:
				ch.queue_free()
		var np: Vector3 = npc_r.get_world_center()
		var taro := NpcTaro.new()
		npc_r.add_child(taro)
		taro.global_position = np + Vector3(0.0, 0.05, -2.5)
		var res_c := CrystalResonator3D.new()
		npc_r.add_child(res_c)
		res_c.global_position = np + Vector3(4.2, 0.05, 0.5)
		dung.call("teleport_player", np + Vector3(-1.4, 0.05, 2.2), true)
		if cam != null:
			cam.set_target(null, false)
			cam.base_offset = Vector3(0.0, 8.6, 9.6)
			cam.set_zoom_factor(1.06, true)
			cam.snap_to(np + Vector3(0.4, 0.0, -0.5))
		dung.call("open_taro_shop", taro)
		await _wait_frames(3)
		if hud != null:
			hud.hide_room_banner()
			hud.set_prompt("")
		await _save_shot("v3_07_1_2_merchant_taro.png", 6)
		var shop := dung.call("get_shop") as ShopOverlay
		if shop != null:
			shop.close_shop()
		if player != null:
			player.input_enabled = false

	# 8. Sub-chapter 1-3 Crystal Grotto w/ Oráculo + Elite + Escarabajo!
	dung.call("build_subchapter", 3, 6262)
	await _wait_frames(3)
	var r3 := dung.call("find_room_by_type", "COMBAT") as RoomInstance3D
	if r3 != null:
		var c3: Vector3 = r3.get_world_center()
		var oracle := NpcOraculo.new()
		r3.add_child(oracle)
		oracle.global_position = c3 + Vector3(-3.8, 0.05, -2.4)
		var elite := Golem3D.new()
		r3.add_child(elite)
		elite.global_position = c3 + Vector3(3.6, 0.05, -2.2)
		elite.apply_elite_variant()
		var bug1 := Escarabajo3D.new()
		r3.add_child(bug1)
		bug1.global_position = c3 + Vector3(1.6, 0.05, 1.5)
		var bug2 := Escarabajo3D.new()
		r3.add_child(bug2)
		bug2.global_position = c3 + Vector3(3.4, 0.05, 1.8)
		dung.call("teleport_player", c3 + Vector3(-1.4, 0.05, 3.0), true)
		if cam != null:
			cam.set_target(null, false)
			cam.base_offset = Vector3(0.0, 10.6, 10.4)
			cam.set_zoom_factor(1.12, true)
			cam.snap_to(c3 + Vector3(0.2, 0.0, -0.4))
		if hud != null:
			hud.hide_room_banner()
			hud.set_room_label("Cap. I · 1-3")
	await _save_shot("v3_08_1_3_oracle_elites.png", 10)

	# 9. Sub-chapter 1-5 Boss Sanctum — Studio El Hombre Vacío!
	dung.call("build_subchapter", 5, 9999)
	await _wait_frames(3)
	for lbl_node in root.find_children("*", "Label3D", true, false):
		if lbl_node is Label3D and (lbl_node as Label3D).text.contains("SOLAR"):
			lbl_node.queue_free()
	var b_room := dung.call("find_room_by_type", "BOSS") as RoomInstance3D
	var boss: BossHombreVacio = null
	if b_room != null:
		var bc: Vector3 = b_room.get_world_center()
		dung.call("teleport_player", bc + Vector3(0.0, 0.05, 6.2), true)
		dung.call("trigger_boss_fight")
		boss = dung.call("get_boss") as BossHombreVacio
		if boss != null:
			boss.global_position = bc + Vector3(0.0, 0.05, 0.0)
			boss.take_damage(boss.max_hp * 0.14)
		if cam != null:
			cam.set_target(null, false)
			cam.base_offset = Vector3(0.0, 9.8, 10.8)
			cam.set_zoom_factor(1.06, true)
			cam.snap_to(bc + Vector3(0.0, 0.0, -0.6))
		if hud != null:
			hud.show_boss_bar(StringsEs.BOSS_NAME, 0.86)
			hud.show_boss_whisper(StringsEs.BOSS_WHISPER_P1, 5.0)
	await _save_shot("v3_09_1_5_boss_v3.png", 10)

	# 10. Victory 1-5: Legendary Revólver del Vacío + Chapter 2 Portal!
	if boss != null and is_instance_valid(boss):
		boss.take_damage(boss.max_hp + 200.0)
	await create_timer(1.25).timeout
	if b_room != null:
		var portal_p: Vector3 = b_room.get_portal_anchor()
		for node in get_nodes_in_group(V2Constants.GROUP_INTERACTABLE):
			if node is WeaponPickup3D and (node as WeaponPickup3D).weapon_id == "revolver_vacio":
				(node as WeaponPickup3D).global_position = portal_p + Vector3(1.5, 0.05, 2.8)
				break
		dung.call("teleport_player", portal_p + Vector3(-1.2, 0.05, 2.4), true)
		if cam != null:
			cam.set_target(null, false)
			cam.base_offset = Vector3(0.0, 7.8, 10.2)
			cam.set_zoom_factor(1.06, true)
			cam.snap_to(portal_p + Vector3(0.0, 0.0, 2.0))
	await _save_shot("v3_10_victory_cap2.png", 10)

	_free_active(dung)
	print("CAPTURE_V3_DONE: 10 screenshots saved to %s" % OUT_DIR)
	quit(0)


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

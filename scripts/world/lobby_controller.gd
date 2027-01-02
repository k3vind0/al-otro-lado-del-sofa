extends Node3D
## Walkable 3D Sanctuary Lobby ("El Refugio"):
## Hero selection pedestals (Nilo, Sera, Bram), Blacksmith Marek permanent forge,
## live Training Dummy, and glowing Runic Dungeon Gate to Chapter 1.

const DUNGEON_SCENE: String = "res://scenes/cap1_mazmorra.tscn"
const MENU_SCENE: String = "res://scenes/main_menu.tscn"
const LOBBY_GLB: String = "res://assets/models/worlds/lobby_refugio.glb"

var _world_root: Node3D
var _player: Player3D
var _camera_rig: ActionCamera3D
var _hud: CombatHUD
var _shop: ShopOverlay
var _overlays: EndOverlays
var _marek: NpcMarek
var _dummy: TrainingDummy3D
var _gate: DungeonGate3D
var _pedestals: Array[Dictionary] = []
var _flickers: Array[Dictionary] = []
var _elapsed: float = 0.0
var _nearest_interactable: Node3D = null
var _shield_regen_vis_timer: float = 0.0


func _ready() -> void:
	_setup_environment()
	_load_world_geometry()
	_spawn_player_and_camera()
	_spawn_lobby_interactables()
	_setup_ui()
	_sync_hud_all()
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_lobby_forge", 1.2)
	_hud.show_room_banner("EL REFUGIO · Santuario de la Forja", 2.8)


func _setup_environment() -> void:
	var we: WorldEnvironment = AtmosphereFX.build_dark_environment(
		Color("#1a1521"), 0.012, Color("#3a3248"), 0.50, true, 0.018
	)
	add_child(we)
	add_child(AtmosphereFX.create_key_dir_light(Vector3(-54, -30, 0), Color("#9da6cc"), 0.62, true))
	AtmosphereFX.spawn_floating_embers(self, Vector3(-5.8, 1.4, -2.0), Vector3(2.8, 1.8, 2.8), 44, Color("#ff983d"), 0.85)
	AtmosphereFX.spawn_floating_embers(self, Vector3(0.0, 1.6, 0.0), Vector3(9.0, 2.4, 8.0), 36, Color("#e8c37c"), 0.35)


func _load_world_geometry() -> void:
	_world_root = AssetManifest.load_glb_scene(LOBBY_GLB, "box", Color("#2a2632"))
	_world_root.name = "LobbyWorld"
	if _world_root.name.begins_with("Fallback") or not ResourceLoader.exists(LOBBY_GLB):
		_build_fallback_lobby_floor(_world_root)
	add_child(_world_root)
	AtmosphereFX.configure_world_colliders(_world_root, V2Constants.LAYER_WORLD)

	var torches: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(_world_root, "Torch_")
	for i in range(torches.size()):
		_flickers.append(
			AtmosphereFX.spawn_torch_light(
				self, torches[i].global_position, Color("#ff9b42"), 3.1, 12.5, i < 2, true
			)
		)


func _build_fallback_lobby_floor(parent: Node3D) -> void:
	var sb := StaticBody3D.new()
	sb.collision_layer = V2Constants.LAYER_WORLD
	sb.collision_mask = 0
	var cs := CollisionShape3D.new()
	var bm := BoxShape3D.new()
	bm.size = Vector3(24.0, 0.5, 22.0)
	cs.shape = bm
	cs.position = Vector3(0.0, -0.25, 0.0)
	sb.add_child(cs)
	parent.add_child(sb)

	var floor_mi := MeshInstance3D.new()
	var fm := BoxMesh.new()
	fm.size = Vector3(24.0, 0.5, 22.0)
	floor_mi.mesh = fm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#2a2632")
	mat.roughness = 0.88
	floor_mi.material_override = mat
	floor_mi.position = Vector3(0.0, -0.25, 0.0)
	parent.add_child(floor_mi)


func _anchor_pos(anchor_name: String, fallback: Vector3) -> Vector3:
	if _world_root != null:
		var node: Node3D = AtmosphereFX.find_node_ci(_world_root, anchor_name)
		if node != null:
			return node.global_position
	return fallback


func _spawn_player_and_camera() -> void:
	var rs: RunStateNode = _get_run_state()
	if rs != null:
		var meta: MetaSave = _get_meta_save()
		if meta != null:
			rs.hero_id = meta.selected_hero_id
			rs.max_hp = V2Constants.BASE_MAX_HP + meta.hp_level
			rs.hp = rs.max_hp
			rs.max_shield = V2Constants.BASE_MAX_SHIELD + meta.shield_level
			rs.shield = rs.max_shield
			rs.weapons = [{"id": "pistola_chispa", "tier": 1}]
			rs.active_weapon_idx = 0

	_player = Player3D.new()
	_player.name = "Player3D"
	_player.allow_combat_in_lobby = true
	add_child(_player)
	_player.global_position = _anchor_pos("Spawn_Lobby", Vector3(0.0, 0.05, 3.2))
	if rs != null:
		_player.set_run_state(rs)
	_player.interact_requested.connect(_on_player_interact)
	_player.player_damaged.connect(_on_player_damaged)
	_player.shield_regenerated.connect(func(_s: int) -> void: _shield_regen_vis_timer = 0.0)

	_camera_rig = ActionCamera3D.new()
	_camera_rig.name = "ActionCamera3D"
	_camera_rig.base_offset = Vector3(0.0, 11.4, 10.8)
	add_child(_camera_rig)
	_camera_rig.set_world_bounds(Vector2(-7.8, -6.5), Vector2(7.8, 8.8))
	_camera_rig.set_target(_player, true)


func _spawn_lobby_interactables() -> void:
	# 1. Blacksmith Marek forge alcove
	var marek_pos: Vector3 = _anchor_pos("NPC_Marek_Anchor", Vector3(-6.2, 0.05, -2.0))
	_marek = NpcMarek.new()
	_marek.name = "NpcMarek"
	_marek.mode = "lobby"
	add_child(_marek)
	_marek.global_position = marek_pos
	_marek.rotation.y = deg_to_rad(-65.0)
	_marek.shop_requested.connect(func(_m: String, _n: NpcMarek) -> void: open_marek_shop())
	_flickers.append(
		AtmosphereFX.spawn_torch_light(self, marek_pos + Vector3(-1.2, 1.4, -0.4), Color("#ff7c2e"), 3.8, 12.0, false, false)
	)

	# 2. Training Dummy
	var dummy_pos: Vector3 = _anchor_pos("Dummy_Anchor", Vector3(6.2, 0.05, 0.5))
	_dummy = TrainingDummy3D.new()
	_dummy.name = "TrainingDummy3D"
	add_child(_dummy)
	_dummy.global_position = dummy_pos
	var d_sigil := AtmosphereFX.create_floor_sigil(1.4, Color("#c69753"))
	d_sigil.position = dummy_pos + Vector3(0.0, 0.03, 0.0)
	add_child(d_sigil)

	# 3. Runic Dungeon Gate to Chapter 1 (hide duplicate prop arch when GLB provides the monumental stone gate!)
	var gate_pos: Vector3 = _anchor_pos("Gate_Dungeon_Anchor", Vector3(0.0, 0.05, -7.2))
	_gate = DungeonGate3D.new()
	_gate.name = "DungeonGate"
	_gate.gate_mode = DungeonGate3D.GateMode.LOBBY_TO_DUNGEON
	_gate.is_active = true
	add_child(_gate)
	_gate.global_position = gate_pos
	_gate.gate_activated.connect(_on_gate_activated)
	if not _world_root.name.begins_with("Fallback") and ResourceLoader.exists(LOBBY_GLB):
		for child in _gate.get_children():
			if not (child is CollisionShape3D) and not (child is OmniLight3D):
				(child as Node3D).visible = false
	var g_sigil := AtmosphereFX.create_floor_sigil(2.4, V2Constants.COLOR_RUNE_TEAL)
	g_sigil.position = gate_pos + Vector3(0.0, 0.04, 1.2)
	add_child(g_sigil)

	# 4. Three Hero Selection Pedestals
	var pedestal_defs: Array[Dictionary] = [
		{"id": "nilo", "anchor": "Hero_Pedestal_Nilo", "fallback": Vector3(-4.0, 0.05, 4.2)},
		{"id": "sera", "anchor": "Hero_Pedestal_Sera", "fallback": Vector3(0.0, 0.05, 5.8)},
		{"id": "bram", "anchor": "Hero_Pedestal_Bram", "fallback": Vector3(4.0, 0.05, 4.2)},
	]
	for pdef in pedestal_defs:
		var hid: String = String(pdef["id"])
		var hinfo: Dictionary = HeroDB.get_hero(hid)
		var pos: Vector3 = _anchor_pos(String(pdef["anchor"]), pdef["fallback"] as Vector3)
		var accent: Color = hinfo.get("accent_color", UiTheme.BRONZE) as Color

		var holder := _HeroPedestal.new()
		holder.name = "Pedestal_" + hid
		holder.setup(hid, String(hinfo.get("name", hid)), accent, Callable(self, "select_hero"))
		add_child(holder)
		holder.global_position = pos

		var sigil := AtmosphereFX.create_floor_sigil(1.25, accent)
		sigil.position = Vector3(0.0, 0.03, 0.0)
		holder.add_child(sigil)

		var statue := ArticulatedRig.new()
		statue.name = "StatueRig"
		holder.add_child(statue)
		statue.load_character(String(hinfo.get("glb_path", "")), "human", accent)
		statue.rotation.y = deg_to_rad(180.0)

		var lbl := Label3D.new()
		lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		lbl.no_depth_test = true
		lbl.font_size = 30
		lbl.outline_size = 8
		lbl.pixel_size = 0.0068
		lbl.position = Vector3(0.0, 2.25, -0.35)
		lbl.modulate = accent.lightened(0.30)
		lbl.text = String(hinfo.get("name", hid)).to_upper()
		holder.add_child(lbl)

		var spot := OmniLight3D.new()
		spot.light_color = accent
		spot.light_energy = 1.65
		spot.omni_range = 4.5
		spot.position = Vector3(0.0, 1.7, 0.2)
		spot.shadow_enabled = false
		holder.add_child(spot)

		_pedestals.append({"id": hid, "node": holder, "statue": statue, "label": lbl, "light": spot})

	_refresh_pedestal_states()


func _setup_ui() -> void:
	_hud = CombatHUD.new()
	_hud.name = "CombatHUD"
	add_child(_hud)

	_shop = ShopOverlay.new()
	_shop.name = "ShopOverlay"
	add_child(_shop)
	_shop.buy_meta_upgrade.connect(_on_buy_meta_upgrade)
	_shop.closed.connect(_on_shop_closed)

	_overlays = EndOverlays.new()
	_overlays.name = "EndOverlays"
	add_child(_overlays)
	_overlays.resume_requested.connect(func() -> void: _set_player_input(true))
	_overlays.retry_lobby_requested.connect(func() -> void: get_tree().reload_current_scene())
	_overlays.main_menu_requested.connect(func() -> void: get_tree().change_scene_to_file(MENU_SCENE))

	var rs: RunStateNode = _get_run_state()
	if rs != null:
		rs.hp_shield_changed.connect(func(hp: int, mhp: int, sh: int, msh: int) -> void:
			_hud.update_vitals(hp, mhp, sh, msh)
		)
		rs.currency_changed.connect(func(_g: int, _s: int) -> void:
			_sync_currencies()
		)
		rs.ult_changed.connect(func(c: float, mc: float, _r: bool) -> void:
			_hud.update_ult(c, mc)
		)
		rs.weapons_changed.connect(func(ws: Array, idx: int) -> void:
			_hud.update_weapons(ws, idx, WeaponDB.get_weapon)
		)


func _sync_hud_all() -> void:
	var rs: RunStateNode = _get_run_state()
	var meta: MetaSave = _get_meta_save()
	var hid: String = meta.selected_hero_id if meta != null else "nilo"
	var hinfo: Dictionary = HeroDB.get_hero(hid)
	_hud.set_hero(
		hid,
		String(hinfo.get("name", hid)),
		String(hinfo.get("ult_name", "Definitiva")),
		String(hinfo.get("portrait_path", "")),
		String(hinfo.get("ult_icon_path", ""))
	)
	_hud.set_room_label("El Refugio")
	if rs != null:
		_hud.update_vitals(rs.hp, rs.max_hp, rs.shield, rs.max_shield)
		_hud.update_ult(rs.ult_charge, V2Constants.ULT_MAX_CHARGE)
		_hud.update_weapons(rs.weapons, rs.active_weapon_idx, WeaponDB.get_weapon)
	_sync_currencies()


func _sync_currencies() -> void:
	var rs: RunStateNode = _get_run_state()
	var meta: MetaSave = _get_meta_save()
	var g: int = rs.gold if rs != null else 0
	var s: int = meta.memory_shards if meta != null else 0
	_hud.update_currencies(g, s)


func _refresh_pedestal_states() -> void:
	var meta: MetaSave = _get_meta_save()
	var selected: String = meta.selected_hero_id if meta != null else "nilo"
	for entry in _pedestals:
		var hid: String = String(entry["id"])
		var is_sel: bool = hid == selected
		var statue := entry["statue"] as Node3D
		var lbl := entry["label"] as Label3D
		var light := entry["light"] as OmniLight3D
		var hinfo: Dictionary = HeroDB.get_hero(hid)
		if statue != null:
			statue.visible = not is_sel
		if lbl != null:
			lbl.text = (String(hinfo.get("name", hid)).to_upper() + (" · ACTIVO" if is_sel else ""))
		if light != null:
			light.light_energy = 0.65 if is_sel else 1.85


func select_hero(hero_id: String) -> void:
	if not HeroDB.has_hero(hero_id):
		return
	var meta: MetaSave = _get_meta_save()
	if meta != null:
		meta.set_selected_hero(hero_id)
		meta.save_to_disk()
	var rs: RunStateNode = _get_run_state()
	if rs != null:
		rs.hero_id = hero_id
	if _player != null:
		_player.switch_hero(hero_id)
		HitFlashFX.spawn_shockwave_ring(self, _player.global_position, 0.3, 2.8, HeroDB.get_hero(hero_id).get("accent_color", UiTheme.BRONZE) as Color, 0.45, 0.2)
	_refresh_pedestal_states()
	_sync_hud_all()
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_sfx", "shield_regen", -2.0)

	var hinfo: Dictionary = HeroDB.get_hero(hero_id)
	_overlays.show_hero_bio(
		"%s · %s" % [String(hinfo.get("name", "")), String(hinfo.get("title", ""))],
		"%s\nDefinitiva: %s — %s" % [
			String(hinfo.get("bio", "")),
			String(hinfo.get("ult_name", "")),
			String(hinfo.get("ult_desc", "")),
		],
		4.2
	)


func open_marek_shop() -> void:
	var meta: MetaSave = _get_meta_save()
	if meta == null:
		return
	_set_player_input(false)
	var rows: Array[Dictionary] = []
	for key in MetaSave.UPGRADE_KEYS:
		var lbl_d: Dictionary = StringsEs.UPGRADE_LABELS.get(key, {}) as Dictionary
		var lvl: int = meta.get_upgrade_level(key)
		var cost: int = meta.get_upgrade_cost(key)
		var maxed: bool = lvl >= V2Constants.MAX_UPGRADE_LEVEL
		rows.append({
			"key": key,
			"title": String(lbl_d.get("name", key)),
			"desc": String(lbl_d.get("desc", "")),
			"level_text": "Nv. %d / %d" % [lvl, V2Constants.MAX_UPGRADE_LEVEL],
			"cost": maxi(cost, 0),
			"maxed": maxed,
			"can_buy": (not maxed) and meta.memory_shards >= cost,
		})
	_shop.open_lobby_shop(meta.memory_shards, rows)


func _on_buy_meta_upgrade(upgrade_key: String) -> void:
	var meta: MetaSave = _get_meta_save()
	if meta == null or _marek == null:
		return
	var res: Dictionary = _marek.purchase_lobby_upgrade(meta, upgrade_key)
	if bool(res.get("ok", false)):
		var rs: RunStateNode = _get_run_state()
		if rs != null:
			rs.max_hp = V2Constants.BASE_MAX_HP + meta.hp_level
			rs.hp = rs.max_hp
			rs.max_shield = V2Constants.BASE_MAX_SHIELD + meta.shield_level
			rs.shield = rs.max_shield
			rs.hp_shield_changed.emit(rs.hp, rs.max_hp, rs.shield, rs.max_shield)
		_sync_currencies()
		open_marek_shop()


func _on_shop_closed() -> void:
	_set_player_input(true)


func _on_gate_activated(_mode: int, _gate_node: DungeonGate3D) -> void:
	var rs: RunStateNode = _get_run_state()
	var meta: MetaSave = _get_meta_save()
	if rs != null:
		rs.start_new_run(meta)
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_sfx", "door_open", -1.5)
	get_tree().change_scene_to_file(DUNGEON_SCENE)


func _on_player_interact() -> void:
	if _nearest_interactable != null and is_instance_valid(_nearest_interactable):
		if _nearest_interactable.has_method("interact"):
			_nearest_interactable.call("interact", _player)


func _on_player_damaged(result: Dictionary) -> void:
	_shield_regen_vis_timer = V2Constants.SHIELD_REGEN_DELAY
	if _hud != null:
		_hud.flash_damage(int(result.get("hp_lost", 0)) == 0)


func _set_player_input(enabled: bool) -> void:
	if _player != null:
		_player.input_enabled = enabled


func _process(dt: float) -> void:
	_elapsed += dt
	AtmosphereFX.update_torch_flickers(_flickers, _elapsed)

	if _player != null and _camera_rig != null:
		_player.set_aim_world_point(_camera_rig.get_aim_world_pos())
		_update_nearest_interactable()

	var rs: RunStateNode = _get_run_state()
	if rs != null and _hud != null:
		if rs.shield < rs.max_shield:
			_shield_regen_vis_timer = maxf(0.0, _shield_regen_vis_timer - dt)
			var ratio: float = 1.0 - (_shield_regen_vis_timer / V2Constants.SHIELD_REGEN_DELAY)
			_hud.set_shield_regen_progress(ratio, true)
		else:
			_hud.set_shield_regen_progress(1.0, false)


func _update_nearest_interactable() -> void:
	var best: Node3D = null
	var best_d: float = V2Constants.INTERACT_RADIUS
	for node in get_tree().get_nodes_in_group(V2Constants.GROUP_INTERACTABLE):
		if not (node is Node3D) or not is_instance_valid(node):
			continue
		var n3 := node as Node3D
		if not n3.visible:
			continue
		var d: float = n3.global_position.distance_to(_player.global_position)
		if d < best_d:
			var prompt: String = str(n3.call("get_prompt_text")) if n3.has_method("get_prompt_text") else ""
			if not prompt.is_empty():
				best_d = d
				best = n3
	_nearest_interactable = best
	if _hud != null:
		_hud.set_prompt(str(best.call("get_prompt_text")) if best != null else "")


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		if _shop != null and _shop.visible:
			return
		get_viewport().set_input_as_handled()
		if _overlays.is_modal_open():
			_overlays.hide_modal()
			_set_player_input(true)
		else:
			_set_player_input(false)
			_overlays.show_pause()


func _get_run_state() -> RunStateNode:
	if has_node("/root/RunState"):
		return get_node("/root/RunState") as RunStateNode
	return null


func _get_meta_save() -> MetaSave:
	if has_node("/root/MetaSaveNode"):
		return get_node("/root/MetaSaveNode").call("get_save_meta") as MetaSave
	var rs: RunStateNode = _get_run_state()
	if rs != null:
		return rs.get_save_meta()
	return null


func get_player() -> Player3D:
	return _player


func get_camera_rig() -> ActionCamera3D:
	return _camera_rig


func get_hud() -> CombatHUD:
	return _hud


func get_shop() -> ShopOverlay:
	return _shop


func get_gate() -> DungeonGate3D:
	return _gate


class _HeroPedestal extends Node3D:
	var hero_id: String = "nilo"
	var display_name: String = "Nilo"
	var on_pick: Callable

	func setup(hid: String, dname: String, _accent: Color, cb: Callable) -> void:
		hero_id = hid
		display_name = dname
		on_pick = cb
		add_to_group(V2Constants.GROUP_INTERACTABLE)

	func get_prompt_text() -> String:
		return StringsEs.PROMPT_HERO_FMT % display_name

	func interact(_player: Node) -> void:
		if on_pick.is_valid():
			on_pick.call(hero_id)

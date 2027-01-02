extends Node3D
## Procedural multi-subchapter Chapter 1 Dungeon Controller (1-1 -> 1-2 -> 1-3 -> 1-4 -> 1-5 Boss).
## Uses FloorGenerator + RoomInstance3D with physical rear+exit portcullis locking,
## MinimapHud, RelicPickerOverlay, 5 NPC types, 5 mobs (+ Elites), and El Hombre Vacío.

const LOBBY_SCENE: String = "res://scenes/lobby_refugio.tscn"
const MENU_SCENE: String = "res://scenes/main_menu.tscn"

var _floor_root: Node3D
var _world_env: WorldEnvironment
var _rim_light: DirectionalLight3D
var _player: Player3D
var _camera_rig: ActionCamera3D
var _hud: CombatHUD
var _minimap: MinimapHud
var _shop: ShopOverlay
var _relic_picker: RelicPickerOverlay
var _overlays: EndOverlays
var _vela: CompanionVela
var _boss: BossHombreVacio
var _cap2_portal: DungeonGate3D
var _floor_portal: DungeonGate3D

var _floor_data: Dictionary = {}
var _rooms: Dictionary = {} # room_id -> RoomInstance3D
var _active_room: RoomInstance3D = null
var _active_enemies: Array[EnemyBase3D] = []
var _started_combat_rooms: Dictionary = {}
var _floor_build_token: int = 0
var _room_waves_left: int = 0
var _active_combat_room_id: String = ""
var _active_marek: NpcMarek
var _active_taro: NpcTaro
var _active_oracle: NpcOraculo

var _elapsed: float = 0.0
var _nearest_interactable: Node3D = null
var _shield_regen_vis_timer: float = 0.0
var _death_handled: bool = false
var _boss_defeated_flag: bool = false
var _local_run_state: RunStateNode = null
var _base_seed: int = 0
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	_base_seed = int(_rng.randi())
	var rs: RunStateNode = _ensure_run_state()
	if not rs.active:
		rs.start_new_run(_get_meta_save())

	_setup_environment()
	_setup_ui()
	_spawn_player_and_camera()
	build_subchapter(clampi(rs.sub_chapter, 1, 5), _base_seed + rs.sub_chapter * 101)
	_sync_hud_all()

	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_dungeon_combat", 1.2)


func _ensure_run_state() -> RunStateNode:
	if has_node("/root/RunState"):
		return get_node("/root/RunState") as RunStateNode
	if _local_run_state == null:
		_local_run_state = RunStateNode.new()
		add_child(_local_run_state)
	return _local_run_state


func _get_meta_save() -> MetaSave:
	if has_node("/root/MetaSaveNode"):
		return get_node("/root/MetaSaveNode").call("get_save_meta") as MetaSave
	return _ensure_run_state().get_save_meta()


func _setup_environment() -> void:
	_world_env = AtmosphereFX.build_dark_environment(
		Color("#15141f"), 0.011, Color("#35324a"), 0.45, true, 0.016
	)
	add_child(_world_env)
	_rim_light = AtmosphereFX.create_key_dir_light(Vector3(-56, -30, 0), Color("#8f9ec9"), 0.66, true)
	add_child(_rim_light)


func _setup_ui() -> void:
	_hud = CombatHUD.new()
	_hud.name = "CombatHUD"
	add_child(_hud)

	_minimap = MinimapHud.new()
	_minimap.name = "MinimapHud"
	_hud.mount_minimap(_minimap)

	_shop = ShopOverlay.new()
	_shop.name = "ShopOverlay"
	add_child(_shop)
	_shop.buy_dungeon_action.connect(_on_buy_marek_action)
	_shop.custom_action_chosen.connect(_on_custom_npc_action)
	_shop.closed.connect(func() -> void: _set_player_input(true))

	_relic_picker = RelicPickerOverlay.new()
	_relic_picker.name = "RelicPickerOverlay"
	add_child(_relic_picker)
	_relic_picker.relic_selected.connect(_on_relic_selected)

	_overlays = EndOverlays.new()
	_overlays.name = "EndOverlays"
	add_child(_overlays)
	_overlays.resume_requested.connect(func() -> void: _set_player_input(true))
	_overlays.retry_lobby_requested.connect(_return_to_lobby)
	_overlays.new_run_requested.connect(_restart_new_run)
	_overlays.main_menu_requested.connect(func() -> void: get_tree().change_scene_to_file(MENU_SCENE))

	var rs: RunStateNode = _ensure_run_state()
	rs.hp_shield_changed.connect(func(hp: int, mhp: int, sh: int, msh: int) -> void:
		_hud.update_vitals(hp, mhp, sh, msh)
	)
	rs.currency_changed.connect(func(g: int, s: int) -> void:
		_hud.update_currencies(g, s)
	)
	rs.ult_changed.connect(func(c: float, mc: float, _r: bool) -> void:
		_hud.update_ult(c, mc)
	)
	rs.weapons_changed.connect(func(ws: Array, idx: int) -> void:
		_hud.update_weapons(ws, idx, WeaponDB.get_weapon)
	)
	rs.companion_status_changed.connect(func(rec: bool) -> void:
		_hud.set_companion_active(rec)
	)
	if rs.has_signal("relics_changed"):
		rs.connect("relics_changed", func(rids: Array) -> void:
			_hud.update_relics(rids, RelicDB.get_relic)
		)


func _spawn_player_and_camera() -> void:
	var rs: RunStateNode = _ensure_run_state()
	_player = Player3D.new()
	_player.name = "Player3D"
	_player.allow_combat_in_lobby = true
	add_child(_player)
	_player.set_run_state(rs)
	_player.interact_requested.connect(_on_player_interact)
	_player.player_damaged.connect(_on_player_damaged)
	_player.player_died.connect(_on_player_died)
	_player.shield_regenerated.connect(func(_s: int) -> void: _shield_regen_vis_timer = 0.0)

	_camera_rig = ActionCamera3D.new()
	_camera_rig.name = "ActionCamera3D"
	_camera_rig.base_offset = Vector3(0.0, 12.2, 8.6)
	add_child(_camera_rig)
	_camera_rig.set_target(_player, true)


func build_subchapter(sub_chapter: int, seed_val: int) -> void:
	_floor_build_token += 1
	var my_token: int = _floor_build_token
	_clear_floor()
	var rs: RunStateNode = _ensure_run_state()
	rs.sub_chapter = clampi(sub_chapter, 1, 5)
	_boss_defeated_flag = false
	_active_combat_room_id = ""
	_room_waves_left = 0

	# Move player & recruited companion to safe origin BEFORE instancing ANY new floor rooms
	# so old portal coordinates can NEVER overlap a new floor's COMBAT InnerTrigger!
	if _player != null and is_instance_valid(_player):
		_player.global_position = Vector3(0.0, 0.05, 2.5)
		_player.velocity = Vector3.ZERO
	if _vela != null and is_instance_valid(_vela) and _vela.is_recruited:
		_vela.global_position = Vector3(-2.0, 0.05, 3.9)
		_vela.velocity = Vector3.ZERO

	_floor_root = Node3D.new()
	_floor_root.name = "FloorRoot_%d_%d" % [rs.chapter, rs.sub_chapter]
	add_child(_floor_root)

	_floor_data = FloorGenerator.generate_floor(rs.sub_chapter, seed_val)
	var rooms_list: Array = _floor_data.get("rooms", []) as Array
	var corridors_list: Array = _floor_data.get("corridors", []) as Array

	for c_data in corridors_list:
		if c_data is Dictionary:
			var corr_node: Node3D = RoomInstance3D.build_corridor(c_data as Dictionary)
			_floor_root.add_child(corr_node)

	var start_room: RoomInstance3D = null
	for r_raw in rooms_list:
		if not (r_raw is Dictionary):
			continue
		var rdata: Dictionary = r_raw as Dictionary
		var room := RoomInstance3D.new()
		room.name = "Room_" + String(rdata.get("id", "x"))
		room.set_triggers_armed(false)
		_floor_root.add_child(room)
		room.setup(rdata)
		room.room_entered.connect(_on_room_entered)
		room.room_cleared.connect(_on_room_cleared)
		_rooms[room.get_room_id()] = room
		_populate_room_contents(room, rdata, rs)
		if room.get_room_type() == "START":
			start_room = room

	if _minimap != null:
		_minimap.set_floor(_floor_data)
		_minimap.set_floor_label(rs.get_floor_label())

	if start_room != null:
		_active_room = start_room
		start_room.set_visited(true)
		var spawn_pt: Vector3 = start_room.get_world_center() + Vector3(0.0, 0.05, 2.5)
		_player.global_position = spawn_pt
		_player.velocity = Vector3.ZERO
		_camera_rig.clear_world_bounds()
		_camera_rig.base_offset = Vector3(0.0, 12.2, 8.6)
		_camera_rig.set_zoom_factor(1.06, true)
		_camera_rig.snap_to(spawn_pt)
		if _minimap != null:
			_minimap.set_current_room(start_room.get_room_id())

		if rs.companion_recruited:
			_spawn_vela_following(_player.global_position + Vector3(-2.0, 0.0, 1.4))

	if _hud != null:
		_hud.hide_boss_bar()
		_hud.set_room_label(rs.get_floor_label())
		_hud.show_room_banner("CAPÍTULO %d · %s" % [rs.chapter, rs.get_floor_label()], 2.6)
		_hud.update_relics(rs.active_relics, RelicDB.get_relic)

	if rs.sub_chapter == 5 and _world_env != null and _world_env.environment != null:
		_world_env.environment.fog_light_color = Color("#181224")

	call_deferred("_arm_floor_triggers", my_token)


func _arm_floor_triggers(token: int) -> void:
	if token != _floor_build_token or not is_inside_tree():
		return
	for r in _rooms.values():
		if r is RoomInstance3D and is_instance_valid(r):
			(r as RoomInstance3D).set_triggers_armed(true)


func _clear_floor() -> void:
	for e in _active_enemies:
		if is_instance_valid(e):
			e.queue_free()
	_active_enemies.clear()
	_rooms.clear()
	_started_combat_rooms.clear()
	_boss = null
	_cap2_portal = null
	_floor_portal = null
	_active_marek = null
	_active_taro = null
	_active_oracle = null
	_active_room = null
	_nearest_interactable = null
	if _vela != null and is_instance_valid(_vela) and not _vela.is_recruited:
		_vela.queue_free()
		_vela = null
	if _floor_root != null and is_instance_valid(_floor_root):
		if _floor_root.get_parent() == self:
			remove_child(_floor_root)
		_floor_root.queue_free()
		_floor_root = null
	# Clear transient floating text/shockwave/beam FX attached directly to controller.
	for ch in get_children():
		if ch is Label3D or ch is MeshInstance3D or (ch is Node3D and ch.name.begins_with("HitFlash")):
			ch.queue_free()


func _populate_room_contents(room: RoomInstance3D, rdata: Dictionary, rs: RunStateNode) -> void:
	var rtype: String = room.get_room_type()
	var center: Vector3 = room.get_special_anchor()
	var sub_ch: int = rs.sub_chapter

	match rtype:
		"START":
			if bool(rdata.get("has_free_supply_chest", false)):
				_spawn_chest(room, center + Vector3(4.2, 0.05, -2.0), 0, true)
			if String(rdata.get("npc_kind", "")) == "marek":
				_spawn_marek(room, center + Vector3(-4.2, 0.05, -2.0))
			AtmosphereFX.spawn_floating_embers(room, center + Vector3(0.0, 2.0, 0.0), Vector3(9.0, 2.6, 9.0), 28, Color("#f2c26d"), 0.35)
		"TREASURE":
			var cost: int = 0 if sub_ch == 1 else (15 + sub_ch * 4)
			_spawn_chest(room, center, cost, sub_ch >= 2)
			AtmosphereFX.spawn_crystal_light(room, center + Vector3(0.0, 2.0, 0.0), Color("#f0be55"), 2.8, 12.0)
		"NPC":
			var npc_kind: String = String(rdata.get("npc_kind", "marek"))
			_spawn_npc_by_kind(room, npc_kind, center, rs)
		"PORTAL":
			_floor_portal = DungeonGate3D.new()
			_floor_portal.name = "SubchapterPortal"
			_floor_portal.gate_mode = DungeonGate3D.GateMode.LOBBY_TO_DUNGEON
			_floor_portal.is_active = true
			room.add_child(_floor_portal)
			_floor_portal.global_position = center
			_floor_portal.gate_activated.connect(_on_subchapter_portal_entered)
			var sigil := AtmosphereFX.create_floor_sigil(2.1, V2Constants.COLOR_RUNE_TEAL)
			sigil.position = room.to_local(center) + Vector3(0.0, 0.04, 0.0)
			room.add_child(sigil)
		"BOSS":
			_cap2_portal = DungeonGate3D.new()
			_cap2_portal.name = "Chapter2Portal"
			_cap2_portal.gate_mode = DungeonGate3D.GateMode.CHAPTER_2_PORTAL
			_cap2_portal.is_active = false
			room.add_child(_cap2_portal)
			_cap2_portal.global_position = room.get_portal_anchor()
			_cap2_portal.gate_activated.connect(_on_cap2_portal_entered)
			AtmosphereFX.spawn_crystal_light(room, room.get_world_center() + Vector3(0.0, 6.5, -2.0), Color("#a89cff"), 4.6, 32.0)
			AtmosphereFX.spawn_floating_embers(room, room.get_world_center() + Vector3(0.0, 2.8, 0.0), Vector3(13.0, 4.0, 13.0), 48, Color("#b89aff"), 0.25)


func _spawn_npc_by_kind(room: RoomInstance3D, npc_kind: String, pos: Vector3, rs: RunStateNode) -> void:
	match npc_kind:
		"marek":
			_spawn_marek(room, pos)
		"taro":
			var taro := NpcTaro.new()
			taro.name = "NpcTaro"
			room.add_child(taro)
			taro.global_position = pos
			taro.generate_stock(rs.sub_chapter, rs)
			taro.shop_requested.connect(func(n: NpcTaro) -> void: open_taro_shop(n))
			_active_taro = taro
		"oraculo":
			var oracle := NpcOraculo.new()
			oracle.name = "NpcOraculo"
			room.add_child(oracle)
			oracle.global_position = pos
			oracle.pact_requested.connect(func(n: NpcOraculo) -> void: open_oracle_pact(n))
			_active_oracle = oracle
		"estatua":
			var altar := StatueAltar3D.new()
			altar.name = "StatueAltar3D"
			room.add_child(altar)
			altar.global_position = pos
			altar.blessing_granted.connect(func(_bid: String, bname: String) -> void:
				_hud.show_room_banner("Bendición recibida: %s" % bname, 2.8)
			)
		"vela":
			if not rs.companion_recruited:
				_vela = CompanionVela.new()
				_vela.name = "CompanionVela"
				room.add_child(_vela)
				_vela.global_position = pos
				_vela.recruited.connect(func() -> void: _hud.show_room_banner("Vela se une a tu descenso", 2.4))
			else:
				_spawn_chest(room, pos, 0, true)
		_:
			_spawn_marek(room, pos)


func _spawn_marek(room: RoomInstance3D, pos: Vector3) -> void:
	var marek := NpcMarek.new()
	marek.name = "NpcMarekCamp"
	marek.mode = "dungeon"
	room.add_child(marek)
	marek.global_position = pos
	marek.shop_requested.connect(func(_m: String, _n: NpcMarek) -> void: open_marek_shop())
	_active_marek = marek


func _spawn_vela_following(pos: Vector3) -> void:
	if _vela != null and is_instance_valid(_vela):
		_vela.global_position = pos
		return
	_vela = CompanionVela.new()
	_vela.name = "CompanionVela"
	add_child(_vela)
	_vela.global_position = pos
	_vela.spawn_already_recruited(_player)


func _spawn_chest(room: RoomInstance3D, pos: Vector3, cost: int, rare: bool) -> TreasureChest3D:
	var chest := TreasureChest3D.new()
	chest.cost_gold = cost
	chest.rare_bias = rare
	room.add_child(chest)
	chest.global_position = pos
	return chest


func _on_room_entered(room: RoomInstance3D) -> void:
	_active_room = room
	room.set_visited(true)
	if _minimap != null:
		_minimap.set_current_room(room.get_room_id())
		_minimap.set_room_state(room.get_room_id(), true, room.is_cleared())

	var rtype: String = room.get_room_type()
	if rtype == "COMBAT" and not room.is_cleared() and not _started_combat_rooms.has(room.get_room_id()):
		_start_room_combat(room)
	elif rtype == "BOSS" and not room.is_cleared() and not _boss_defeated_flag:
		_start_boss_in_room(room)
	elif rtype == "TREASURE":
		_hud.show_room_banner("Bóveda del Tesoro", 1.8)
	elif rtype == "NPC":
		_hud.show_room_banner("Encuentro en la Sombra", 1.8)
	elif rtype == "PORTAL":
		_hud.show_room_banner("Portal al Siguiente Piso", 2.0)


func _on_room_cleared(room: RoomInstance3D) -> void:
	if _minimap != null:
		_minimap.set_room_state(room.get_room_id(), true, true)


func _start_room_combat(room: RoomInstance3D) -> void:
	_started_combat_rooms[room.get_room_id()] = true
	if not room.is_sealed():
		room.seal_all_doors(true)
	_active_combat_room_id = room.get_room_id()
	var rdata: Dictionary = room.get_room_data()
	var sub_ch: int = _ensure_run_state().sub_chapter
	var wave_count: int = int(rdata.get("wave_count", 1 if sub_ch == 1 else 2))
	_room_waves_left = maxi(0, wave_count - 1)
	_spawn_wave_for_room(room, rdata, false)
	if _active_enemies.is_empty():
		room.mark_cleared()
		_active_combat_room_id = ""
		return
	_hud.show_room_banner("¡EMBOSCADA! · Rejas selladas", 1.8)


func _spawn_wave_for_room(room: RoomInstance3D, rdata: Dictionary, is_second_wave: bool) -> void:
	var pts: Array[Vector3] = room.get_spawn_points()
	if pts.is_empty():
		pts = [room.get_world_center() + Vector3(-4, 0.05, -2), room.get_world_center() + Vector3(4, 0.05, -2)]
	var sub_ch: int = _ensure_run_state().sub_chapter
	var elite_chance: float = float(rdata.get("elite_chance", 0.0))
	var count: int = clampi(3 + sub_ch + (0 if not is_second_wave else -1), 3, pts.size())
	var pool: Array[String] = ["acechador", "escupidor", "escarabajo"]
	if sub_ch >= 2:
		pool.append("golem")
	if sub_ch >= 3:
		pool.append("tejedor")

	for i in range(count):
		var kind: String = pool[(i + _rng.randi()) % pool.size()]
		var make_elite: bool = elite_chance > 0.0 and _rng.randf() < elite_chance
		var e: EnemyBase3D = _spawn_enemy(kind, pts[i % pts.size()], sub_ch, make_elite)
		if e != null:
			e.target_player = _player


func _spawn_enemy(kind: String, world_pos: Vector3, sub_ch: int = 1, is_elite: bool = false) -> EnemyBase3D:
	var enemy: EnemyBase3D
	match kind:
		"escupidor":
			enemy = Escupidor3D.new()
		"golem":
			enemy = Golem3D.new()
		"tejedor":
			enemy = Tejedor3D.new()
		"escarabajo":
			enemy = Escarabajo3D.new()
		_:
			enemy = Acechador3D.new()
	add_child(enemy)
	enemy.global_position = world_pos
	if enemy.has_method("scale_for_subchapter"):
		enemy.call("scale_for_subchapter", sub_ch)
	if is_elite and enemy.has_method("apply_elite_variant"):
		enemy.call("apply_elite_variant")
	enemy.enemy_died.connect(_on_enemy_died)
	_active_enemies.append(enemy)
	return enemy


func _on_enemy_died(enemy: EnemyBase3D, _world_pos: Vector3) -> void:
	_active_enemies.erase(enemy)
	if enemy == _boss or _active_combat_room_id.is_empty():
		return

	var alive: int = 0
	for e in _active_enemies:
		if is_instance_valid(e) and e != _boss:
			alive += 1
	if alive > 0:
		return

	var room: RoomInstance3D = _rooms.get(_active_combat_room_id) as RoomInstance3D
	if room == null:
		_active_combat_room_id = ""
		return

	if _room_waves_left > 0:
		_room_waves_left -= 1
		_spawn_wave_for_room(room, room.get_room_data(), true)
		_hud.show_room_banner("¡SEGUNDA OLEADA!", 1.5)
		return

	# Room fully cleared: physically reopen rear + exit portcullises!
	room.mark_cleared()
	_active_combat_room_id = ""
	var rs: RunStateNode = _ensure_run_state()
	rs.rooms_cleared += 1
	if _vela != null and _vela.is_recruited:
		_vela.on_room_cleared()
	_hud.show_room_banner("SALA DESPEJADA · Rejas abiertas", 1.8)


func _start_boss_in_room(room: RoomInstance3D) -> void:
	if _boss != null and is_instance_valid(_boss):
		return
	if not room.is_sealed():
		room.seal_all_doors(true)
	_active_room = room
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_boss_hombre_vacio", 1.1)

	var center: Vector3 = room.get_world_center()
	_camera_rig.base_offset = Vector3(0.0, 11.4, 8.8)
	_camera_rig.set_zoom_factor(1.12, false)
	_camera_rig.set_world_bounds(Vector2(center.x - 13.0, center.z - 12.0), Vector2(center.x + 13.0, center.z + 6.0))

	_boss = BossHombreVacio.new()
	_boss.name = "BossHombreVacio"
	add_child(_boss)
	_boss.global_position = room.get_boss_spawn_point()
	_boss.set_arena_bounds(center, 12.2)
	_boss.hp_updated.connect(func(hp_v: float, max_v: float) -> void:
		_hud.update_boss_ratio(hp_v / maxf(1.0, max_v))
	)
	_boss.phase_changed.connect(func(_p: int, whisper: String) -> void:
		_hud.show_boss_whisper(whisper, 3.4)
	)
	_boss.arena_mood_requested.connect(_on_boss_arena_mood)
	_boss.summon_adds_requested.connect(func(positions: Array[Vector3]) -> void:
		for p in positions:
			_spawn_enemy("acechador", p, 5, false)
	)
	_boss.boss_defeated.connect(_on_boss_defeated)
	_hud.show_boss_bar(StringsEs.BOSS_NAME, 1.0)
	_hud.show_boss_whisper(StringsEs.BOSS_WHISPER_P1, 3.4)


func _on_boss_arena_mood(phase: int) -> void:
	if _world_env == null or _world_env.environment == null:
		return
	var env: Environment = _world_env.environment
	if phase == 2:
		env.fog_light_color = Color("#1e132d")
		env.ambient_light_color = Color("#34244d")
	elif phase >= 3:
		env.fog_light_color = Color("#210f29")
		env.ambient_light_color = Color("#241936")
		if _rim_light != null:
			_rim_light.light_energy = 0.34
			_rim_light.light_color = Color("#b392ff")


func _on_boss_defeated(drop_pos: Vector3) -> void:
	if _boss_defeated_flag:
		return
	_boss_defeated_flag = true
	if _active_room != null:
		_active_room.mark_cleared()
	_hud.hide_boss_bar()
	_hud.show_room_banner("EL HOMBRE VACÍO CAYÓ · PORTAL ABIERTO", 3.6)

	var rs: RunStateNode = _ensure_run_state()
	rs.rooms_cleared += 1
	rs.boss_defeated = true
	_camera_rig.clear_world_bounds()
	_camera_rig.set_zoom_factor(1.06, false)

	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_lobby_forge", 1.8)

	var has_revolver := false
	for node in get_tree().get_nodes_in_group(V2Constants.GROUP_INTERACTABLE):
		if node is WeaponPickup3D and (node as WeaponPickup3D).weapon_id == "revolver_vacio":
			has_revolver = true
			break
	if not has_revolver:
		var pickup := WeaponPickup3D.new()
		pickup.weapon_id = "revolver_vacio"
		pickup.tier = 1
		add_child(pickup)
		pickup.global_position = _active_room.get_boss_drop_point() if _active_room != null else drop_pos

	if _cap2_portal != null:
		_cap2_portal.set_portal_active(true)


func _on_subchapter_portal_entered(_mode: int, _gate: DungeonGate3D) -> void:
	open_relic_picker()


func open_relic_picker() -> void:
	var rs: RunStateNode = _ensure_run_state()
	var next_label: String = "%d-%d" % [rs.chapter, mini(rs.sub_chapter + 1, 5)]
	var rolled_ids: Array[String] = RelicDB.roll_three_relics(_rng, rs.active_relics)
	var rows: Array[Dictionary] = []
	for rid in rolled_ids:
		rows.append(RelicDB.get_relic(rid))
	_set_player_input(false)
	_relic_picker.open_picker(next_label, rows)


func _on_relic_selected(relic_id: String) -> void:
	var rs: RunStateNode = _ensure_run_state()
	rs.add_relic(relic_id)
	rs.advance_sub_chapter()
	build_subchapter(rs.sub_chapter, _base_seed + rs.sub_chapter * 137)
	_sync_hud_all()
	_set_player_input(true)


func _on_cap2_portal_entered(_mode: int, _gate: DungeonGate3D) -> void:
	var rs: RunStateNode = _ensure_run_state()
	rs.advance_to_next_chapter()
	var weapon_parts: Array[String] = []
	for w in rs.weapons:
		var wid: String = String(w.get("id", "pistola_chispa"))
		var tier: int = int(w.get("tier", 1))
		weapon_parts.append("%s %s" % [String(WeaponDB.get_weapon(wid).get("name", wid)), "★".repeat(clampi(tier, 1, 3))])
	var relic_parts: Array[String] = []
	for rid in rs.active_relics:
		relic_parts.append(String(RelicDB.get_relic(rid).get("name", rid)))

	var shards_banked: int = rs.shards_earned
	rs.end_run_and_bank_shards(_get_meta_save(), true)

	_set_player_input(false)
	_overlays.show_chapter_victory({
		"next_chapter": rs.chapter,
		"weapons_text": " + ".join(weapon_parts),
		"relics_text": ", ".join(relic_parts) if not relic_parts.is_empty() else "Ninguno",
		"gold": rs.gold,
		"shards_earned": shards_banked,
		"max_hp": rs.max_hp,
		"max_shield": rs.max_shield,
		"companion_recruited": rs.companion_recruited,
		"enemies_killed": rs.enemies_killed,
	})


func open_marek_shop() -> void:
	var rs: RunStateNode = _ensure_run_state()
	_set_player_input(false)
	var active_w: Dictionary = rs.get_active_weapon()
	var wname: String = String(WeaponDB.get_weapon(String(active_w.get("id", "pistola_chispa"))).get("name", "Arma"))
	var wtier: int = int(active_w.get("tier", 1))
	var up_cost: int = rs.get_upgrade_cost_for_active_weapon()
	var maxed_w: bool = wtier >= V2Constants.MAX_WEAPON_TIER
	var rows: Array[Dictionary] = [
		{
			"key": "upgrade_weapon",
			"title": "Forjar %s" % wname,
			"desc": "Aumenta +25%% daño y +12%% cadencia (%s → %s)." % ["★".repeat(wtier), "★".repeat(mini(wtier + 1, 3))],
			"level_text": "★".repeat(wtier),
			"cost": maxi(up_cost, 0),
			"maxed": maxed_w,
			"can_buy": (not maxed_w) and rs.gold >= up_cost,
		},
		{
			"key": "restore_shield",
			"title": "Recargar Égida Rúnica",
			"desc": "Restaura tu escudo al máximo al instante.",
			"level_text": "%d / %d" % [rs.shield, rs.max_shield],
			"cost": V2Constants.MAREK_SHIELD_COST,
			"maxed": rs.shield >= rs.max_shield,
			"can_buy": rs.shield < rs.max_shield and rs.gold >= V2Constants.MAREK_SHIELD_COST,
		},
		{
			"key": "heal_hp",
			"title": "Templar Vitalidad (+1 Vida)",
			"desc": "Recupera 1 gema de vida en la brasa.",
			"level_text": "%d / %d" % [rs.hp, rs.max_hp],
			"cost": V2Constants.MAREK_HEAL_COST,
			"maxed": rs.hp >= rs.max_hp,
			"can_buy": rs.hp < rs.max_hp and rs.gold >= V2Constants.MAREK_HEAL_COST,
		},
	]
	_shop.open_dungeon_shop(rs.gold, rows)


func open_taro_shop(taro: NpcTaro) -> void:
	if taro == null:
		return
	_active_taro = taro
	var rs: RunStateNode = _ensure_run_state()
	_set_player_input(false)
	var rows: Array[Dictionary] = []
	var stock: Array[Dictionary] = taro.get_stock()
	for i in range(stock.size()):
		var item: Dictionary = stock[i]
		var sold: bool = bool(item.get("sold", false))
		var cost: int = int(item.get("cost", 20))
		rows.append({
			"key": "taro:%d" % i,
			"title": String(item.get("name", "Artículo")),
			"desc": String(item.get("desc", "")),
			"level_text": "AGOTADO" if sold else "",
			"cost": cost,
			"maxed": sold,
			"can_buy": (not sold) and rs.gold >= cost,
		})
	_shop.open_taro_shop(rs.gold, rows)


func open_oracle_pact(oracle: NpcOraculo) -> void:
	if oracle == null or oracle.pact_used:
		return
	_active_oracle = oracle
	_set_player_input(false)
	var rows: Array[Dictionary] = []
	for offer in oracle.get_offers():
		rows.append({
			"key": "oracle:%s" % String(offer.get("id", "")),
			"title": "%s  [%s]" % [String(offer.get("title", "")), String(offer.get("cost_label", ""))],
			"desc": "%s — Recompensa: %s" % [String(offer.get("desc", "")), String(offer.get("reward_label", ""))],
			"cost": 0,
			"maxed": oracle.pact_used,
			"can_buy": not oracle.pact_used,
			"btn_text": "SELLAR",
		})
	_shop.open_oracle_pact(oracle.get_greeting(), rows)


func _on_buy_marek_action(action_key: String) -> void:
	var rs: RunStateNode = _ensure_run_state()
	if _active_marek == null:
		return
	match action_key:
		"upgrade_weapon":
			_active_marek.purchase_dungeon_weapon_upgrade(rs)
		"restore_shield":
			_active_marek.purchase_dungeon_shield(rs)
		"heal_hp":
			_active_marek.purchase_dungeon_heal(rs)
	open_marek_shop()


func _on_custom_npc_action(action_key: String) -> void:
	var rs: RunStateNode = _ensure_run_state()
	if action_key.begins_with("taro:") and _active_taro != null:
		var slot_idx: int = int(action_key.split(":")[1])
		_active_taro.buy_item(slot_idx, rs, _player)
		open_taro_shop(_active_taro)
	elif action_key.begins_with("oracle:") and _active_oracle != null:
		var pid: String = action_key.split(":")[1]
		var res: Dictionary = _active_oracle.accept_pact(pid, _player, rs)
		_hud.show_room_banner(String(res.get("message", "Pacto sellado.")), 2.8)
		_shop.close_shop()
		_sync_hud_all()


func _sync_hud_all() -> void:
	var rs: RunStateNode = _ensure_run_state()
	var hinfo: Dictionary = HeroDB.get_hero(rs.hero_id)
	_hud.set_hero(
		rs.hero_id,
		String(hinfo.get("name", rs.hero_id)),
		String(hinfo.get("ult_name", "Definitiva")),
		String(hinfo.get("portrait_path", "")),
		String(hinfo.get("ult_icon_path", ""))
	)
	_hud.set_room_label(rs.get_floor_label())
	_hud.update_vitals(rs.hp, rs.max_hp, rs.shield, rs.max_shield)
	_hud.update_currencies(rs.gold, rs.shards_earned)
	_hud.update_ult(rs.ult_charge, V2Constants.ULT_MAX_CHARGE)
	_hud.update_weapons(rs.weapons, rs.active_weapon_idx, WeaponDB.get_weapon)
	_hud.set_companion_active(rs.companion_recruited)
	_hud.update_relics(rs.active_relics, RelicDB.get_relic)


func _process(dt: float) -> void:
	_elapsed += dt
	for r in _rooms.values():
		if r is RoomInstance3D and is_instance_valid(r):
			(r as RoomInstance3D).update_fx(_elapsed)

	if _player != null and _camera_rig != null:
		_player.set_aim_world_point(_camera_rig.get_aim_world_pos())
		_update_nearest_interactable()

	var rs: RunStateNode = _ensure_run_state()
	if _hud != null and rs.shield < rs.max_shield:
		_shield_regen_vis_timer = maxf(0.0, _shield_regen_vis_timer - dt)
		var ratio: float = 1.0 - (_shield_regen_vis_timer / V2Constants.SHIELD_REGEN_DELAY)
		_hud.set_shield_regen_progress(ratio, true)
	elif _hud != null:
		_hud.set_shield_regen_progress(1.0, false)


func _on_player_interact() -> void:
	if _nearest_interactable != null and is_instance_valid(_nearest_interactable):
		if _nearest_interactable.has_method("interact"):
			_nearest_interactable.call("interact", _player)


func _on_player_damaged(result: Dictionary) -> void:
	_shield_regen_vis_timer = V2Constants.SHIELD_REGEN_DELAY
	if _hud != null:
		_hud.flash_damage(int(result.get("hp_lost", 0)) == 0)


func _on_player_died() -> void:
	if _death_handled:
		return
	_death_handled = true
	HitFlashFX.reset_hit_stop()
	_set_player_input(false)
	var rs: RunStateNode = _ensure_run_state()
	var summary := {
		"rooms_cleared": rs.rooms_cleared,
		"enemies_killed": rs.enemies_killed,
		"gold": rs.gold,
		"shards_earned": rs.shards_earned,
	}
	rs.end_run_and_bank_shards(_get_meta_save(), false)
	if DisplayServer.get_name() != "headless":
		Engine.time_scale = 0.35
		await get_tree().create_timer(0.50, true, false, true).timeout
		Engine.time_scale = 1.0
	_overlays.show_game_over(summary)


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


func _set_player_input(enabled: bool) -> void:
	if _player != null:
		_player.input_enabled = enabled


func _return_to_lobby() -> void:
	HitFlashFX.reset_hit_stop()
	Engine.time_scale = 1.0
	get_tree().paused = false
	get_tree().change_scene_to_file(LOBBY_SCENE)


func _restart_new_run() -> void:
	HitFlashFX.reset_hit_stop()
	Engine.time_scale = 1.0
	get_tree().paused = false
	_ensure_run_state().start_new_run(_get_meta_save())
	get_tree().reload_current_scene()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		if (_shop != null and _shop.visible) or (_relic_picker != null and _relic_picker.visible):
			return
		get_viewport().set_input_as_handled()
		if _overlays.is_modal_open():
			_overlays.hide_modal()
			_set_player_input(true)
		else:
			_set_player_input(false)
			_overlays.show_pause()


# Public helpers for automated testing & capture_v3_shots.gd
func teleport_player(world_pos: Vector3, snap_cam: bool = true) -> void:
	if _player != null:
		_player.global_position = world_pos
	if snap_cam and _camera_rig != null:
		_camera_rig.snap_to(world_pos)


func find_room_by_type(room_type: String) -> RoomInstance3D:
	for r in _rooms.values():
		if r is RoomInstance3D and (r as RoomInstance3D).get_room_type() == room_type:
			return r as RoomInstance3D
	return null


func trigger_boss_fight() -> void:
	var boss_room: RoomInstance3D = find_room_by_type("BOSS")
	if boss_room != null:
		_start_boss_in_room(boss_room)


func get_rooms() -> Dictionary:
	return _rooms


func get_current_room() -> RoomInstance3D:
	return _active_room


func get_player() -> Player3D:
	return _player


func get_camera_rig() -> ActionCamera3D:
	return _camera_rig


func get_hud() -> CombatHUD:
	return _hud


func get_minimap() -> MinimapHud:
	return _minimap


func get_relic_picker() -> RelicPickerOverlay:
	return _relic_picker


func get_shop() -> ShopOverlay:
	return _shop


func get_boss() -> BossHombreVacio:
	return _boss


func get_cap2_portal() -> DungeonGate3D:
	return _cap2_portal


func get_active_enemies() -> Array[EnemyBase3D]:
	return _active_enemies


func get_vela() -> CompanionVela:
	return _vela

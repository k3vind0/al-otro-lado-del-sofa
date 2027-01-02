extends Node3D
## Seamless 6-Room Chapter 1 Underground Dungeon ("cap1_mazmorra.glb"):
## R1 Entrada -> R2 Antorchas -> R3 Cristales (Vela rescue) -> R4 Forjador (Marek) ->
## R5 Puente (abyssal bridge) -> R6 Santuario (Boss El Hombre Vacío + Revolver drop + Cap.2 Portal).

const LOBBY_SCENE: String = "res://scenes/lobby_refugio.tscn"
const MENU_SCENE: String = "res://scenes/main_menu.tscn"
const DUNGEON_GLB: String = "res://assets/models/worlds/cap1_mazmorra.glb"

var _world_root: Node3D
var _world_env: WorldEnvironment
var _rim_light: DirectionalLight3D
var _player: Player3D
var _camera_rig: ActionCamera3D
var _hud: CombatHUD
var _shop: ShopOverlay
var _overlays: EndOverlays
var _marek: NpcMarek
var _vela: CompanionVela
var _boss: BossHombreVacio
var _cap2_portal: DungeonGate3D

var _flickers: Array[Dictionary] = []
var _room_doors: Dictionary = {} # room_id -> Array[DungeonGate3D]
var _room_state: Dictionary = {"R2": "idle", "R3": "idle", "R5": "idle", "R6": "idle"}
var _room_waves: Dictionary = {"R2": 0, "R3": 0, "R5": 0}
var _active_combat_room: String = ""
var _current_room_tag: String = "R1"
var _active_enemies: Array[EnemyBase3D] = []
var _elapsed: float = 0.0
var _nearest_interactable: Node3D = null
var _shield_regen_vis_timer: float = 0.0
var _death_handled: bool = false
var _boss_defeated_flag: bool = false
var _local_run_state: RunStateNode = null
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	var rs: RunStateNode = _ensure_run_state()
	if not rs.active:
		rs.start_new_run(_get_meta_save())

	_setup_environment()
	_load_world_geometry()
	_spawn_player_and_camera()
	_setup_rooms_and_actors()
	_setup_ui()
	_sync_hud_all()

	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_dungeon_combat", 1.2)
	_hud.show_room_banner(StringsEs.ROOM_TITLES.get("R1", "I · Entrada del Descenso"), 2.8)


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
		Color("#15141f"), 0.011, Color("#333149"), 0.44, true, 0.016
	)
	add_child(_world_env)
	_rim_light = AtmosphereFX.create_key_dir_light(Vector3(-58, -28, 0), Color("#8c9bc8"), 0.58, true)
	add_child(_rim_light)

	# Continuous drifting ash/dust/embers down the 6-room spine.
	AtmosphereFX.spawn_floating_embers(self, Vector3(0.0, 2.2, -16.0), Vector3(12.0, 3.0, 22.0), 42, Color("#ffaa55"), 0.35)
	AtmosphereFX.spawn_floating_embers(self, Vector3(0.0, 2.2, -52.0), Vector3(16.0, 3.2, 24.0), 48, Color("#57e0cf"), 0.30)
	AtmosphereFX.spawn_floating_embers(self, Vector3(0.0, 2.4, -108.0), Vector3(14.0, 4.0, 30.0), 54, Color("#b89aff"), 0.28)


func _load_world_geometry() -> void:
	_world_root = AssetManifest.load_glb_scene(DUNGEON_GLB, "box", Color("#25232e"))
	_world_root.name = "Cap1World"
	if _world_root.name.begins_with("Fallback") or not ResourceLoader.exists(DUNGEON_GLB):
		_build_fallback_dungeon_floor(_world_root)
	add_child(_world_root)
	AtmosphereFX.configure_world_colliders(_world_root, V2Constants.LAYER_WORLD)

	var torches: Array[Node3D] = AtmosphereFX.find_anchors_by_prefix(_world_root, "Torch_")
	for i in range(torches.size()):
		var t_pos: Vector3 = torches[i].global_position
		var is_sanctum: bool = t_pos.z < -108.0
		var col: Color = Color("#9d8dff") if is_sanctum else Color("#ff9c42")
		_flickers.append(
			AtmosphereFX.spawn_torch_light(self, t_pos, col, 3.0 if not is_sanctum else 2.5, 13.5, i < 2, true)
		)

	# Subtle welcoming warm light in the R1->R2 corridor mouth.
	_flickers.append(AtmosphereFX.spawn_torch_light(self, _anchor_pos("R1_Door_N", Vector3(0, 0, -3.0)) + Vector3(0.0, 2.8, 0.4), Color("#ffad5e"), 3.2, 12.0, false, false))

	# Room 3 crystal glow lights.
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R3_Center", Vector3(0, 0, -43)) + Vector3(-6.0, 2.0, 2.0), Color("#3fd8c8"), 3.4, 15.0))
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R3_Center", Vector3(0, 0, -43)) + Vector3(6.5, 2.0, -3.5), Color("#f0a642"), 2.9, 14.0))
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R3_Companion_Anchor", Vector3(19.5, 0.05, -43)) + Vector3(0.0, 2.2, 0.0), Color("#63e6d6"), 3.4, 12.0))

	# Room 4 forge camp hearth light.
	_flickers.append(AtmosphereFX.spawn_torch_light(self, _anchor_pos("R4_NPC_Marek", Vector3(-4.8, 0.05, -69)) + Vector3(-1.2, 1.5, -0.5), Color("#ff7e2e"), 4.2, 14.0, false, false))

	# Room 5 abyssal chasm glow far below bridge.
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R5_Center", Vector3(0, 0, -93)) + Vector3(-4.5, -6.5, 0.0), Color("#3da0d9"), 5.5, 28.0))
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R5_Center", Vector3(0, 0, -93)) + Vector3(4.5, -6.5, 4.0), Color("#7d62d9"), 5.0, 28.0))

	# Room 6 cold pale-moonlight rim over Sanctum + front boss silhouette backlight.
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R6_Center", Vector3(0, 0, -126)) + Vector3(0.0, 7.5, -4.0), Color("#a89cff"), 4.8, 32.0))
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, _anchor_pos("R6_Boss_Spawn", Vector3(0, 0, -129)) + Vector3(0.0, 3.2, 3.6), Color("#cbb8ff"), 2.4, 16.0))


func _build_fallback_dungeon_floor(parent: Node3D) -> void:
	var sb := StaticBody3D.new()
	sb.collision_layer = V2Constants.LAYER_WORLD
	sb.collision_mask = 0
	var cs := CollisionShape3D.new()
	var bm := BoxShape3D.new()
	bm.size = Vector3(54.0, 0.6, 175.0)
	cs.shape = bm
	cs.position = Vector3(2.0, -0.3, -64.0)
	sb.add_child(cs)
	parent.add_child(sb)

	var mi := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = Vector3(54.0, 0.6, 175.0)
	mi.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#24222c")
	mat.roughness = 0.90
	mi.material_override = mat
	mi.position = Vector3(2.0, -0.3, -64.0)
	parent.add_child(mi)


func _anchor_pos(anchor_name: String, fallback: Vector3) -> Vector3:
	if _world_root != null:
		var node: Node3D = AtmosphereFX.find_node_ci(_world_root, anchor_name)
		if node != null:
			return node.global_position
	return fallback


func _spawn_player_and_camera() -> void:
	var rs: RunStateNode = _ensure_run_state()
	_player = Player3D.new()
	_player.name = "Player3D"
	_player.allow_combat_in_lobby = true
	add_child(_player)
	_player.global_position = _anchor_pos("Spawn_Run", Vector3(0.0, 0.05, 10.5))
	_player.set_run_state(rs)
	_player.interact_requested.connect(_on_player_interact)
	_player.player_damaged.connect(_on_player_damaged)
	_player.player_died.connect(_on_player_died)
	_player.shield_regenerated.connect(func(_s: int) -> void: _shield_regen_vis_timer = 0.0)

	_camera_rig = ActionCamera3D.new()
	_camera_rig.name = "ActionCamera3D"
	_camera_rig.base_offset = Vector3(0.0, 12.2, 8.6)
	add_child(_camera_rig)
	_camera_rig.set_world_bounds(Vector2(-14.0, -138.0), Vector2(20.0, 13.0))
	_camera_rig.set_target(_player, true)


func _setup_rooms_and_actors() -> void:
	# Lore stele glow in R1 (tucked beside the relocated carved west-side stele)
	var stele_glow_pos := Vector3(-3.0, 0.05, 4.8)
	var lore_sigil := AtmosphereFX.create_floor_sigil(1.35, Color("#e3bc78"))
	lore_sigil.position = stele_glow_pos + Vector3(0.0, 0.03, 0.0)
	add_child(lore_sigil)
	_flickers.append(AtmosphereFX.spawn_crystal_light(self, Vector3(-3.2, 1.8, 5.2), Color("#f2c46b"), 2.4, 9.5))

	# Combat seal doors (unsealed until combat triggered)
	_room_doors["R2"] = [
		_spawn_seal_door("R2_Door_S", Vector3(0.0, 0.0, -6.0)),
		_spawn_seal_door("R2_Door_N", Vector3(0.0, 0.0, -24.0)),
	]
	_room_doors["R3"] = [
		_spawn_seal_door("R3_Door_S", Vector3(0.0, 0.0, -32.0)),
		_spawn_seal_door("R3_Door_N", Vector3(0.0, 0.0, -54.0)),
	]
	_room_doors["R5"] = [
		_spawn_seal_door("R5_Door_S", Vector3(0.0, 0.0, -82.0)),
		_spawn_seal_door("R5_Door_N", Vector3(0.0, 0.0, -104.0)),
	]
	_room_doors["R6"] = [
		_spawn_seal_door("R6_Door_S", Vector3(0.0, 0.0, -110.0)),
	]

	# Treasure chests across the seamless dungeon.
	_spawn_chest("R2_Chest_Gold", Vector3(7.5, 0.05, -20.0), 15, false)
	_spawn_chest("R3_Chest_Gold", Vector3(-8.5, 0.05, -49.0), 20, false)
	_spawn_chest("R4_Chest_Rare", Vector3(5.2, 0.05, -69.0), 30, true)
	_spawn_chest("R5_Chest_Gold", Vector3(0.0, 0.05, -100.0), 25, false)

	# Companion Vela waiting in Room 3 east alcove.
	_vela = CompanionVela.new()
	_vela.name = "CompanionVela"
	add_child(_vela)
	_vela.global_position = _anchor_pos("R3_Companion_Anchor", Vector3(19.5, 0.05, -43.0))
	_vela.recruited.connect(_on_vela_recruited)

	# Mid-dungeon Blacksmith Marek in Room 4 safe camp.
	_marek = NpcMarek.new()
	_marek.name = "NpcMarekCamp"
	_marek.mode = "dungeon"
	add_child(_marek)
	_marek.global_position = _anchor_pos("R4_NPC_Marek", Vector3(-4.8, 0.05, -69.0))
	_marek.rotation.y = deg_to_rad(-55.0)
	_marek.shop_requested.connect(func(_m: String, _n: NpcMarek) -> void: open_marek_shop())

	# Chapter 2 Portal in Room 6 northern altar (inactive until boss dies!).
	_cap2_portal = DungeonGate3D.new()
	_cap2_portal.name = "Chapter2Portal"
	_cap2_portal.gate_mode = DungeonGate3D.GateMode.CHAPTER_2_PORTAL
	_cap2_portal.is_active = false
	add_child(_cap2_portal)
	_cap2_portal.global_position = _anchor_pos("R6_Portal_Cap2", Vector3(0.0, 0.05, -138.5))
	_cap2_portal.gate_activated.connect(_on_cap2_portal_entered)


func _spawn_seal_door(anchor_name: String, fallback: Vector3) -> DungeonGate3D:
	var door := DungeonGate3D.new()
	door.name = "Seal_" + anchor_name
	door.gate_mode = DungeonGate3D.GateMode.COMBAT_SEAL_DOOR
	door.is_sealed = false
	add_child(door)
	door.global_position = _anchor_pos(anchor_name, fallback)
	return door


func _spawn_chest(anchor_name: String, fallback: Vector3, cost: int, rare: bool) -> TreasureChest3D:
	var chest := TreasureChest3D.new()
	chest.name = "Chest_" + anchor_name
	chest.cost_gold = cost
	chest.rare_bias = rare
	add_child(chest)
	chest.global_position = _anchor_pos(anchor_name, fallback)
	return chest


func _setup_ui() -> void:
	_hud = CombatHUD.new()
	_hud.name = "CombatHUD"
	add_child(_hud)

	_shop = ShopOverlay.new()
	_shop.name = "ShopOverlay"
	add_child(_shop)
	_shop.buy_dungeon_action.connect(_on_buy_dungeon_action)
	_shop.closed.connect(func() -> void: _set_player_input(true))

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
	_hud.set_room_label(StringsEs.ROOM_TITLES.get(_current_room_tag, "Capítulo I"))
	_hud.update_vitals(rs.hp, rs.max_hp, rs.shield, rs.max_shield)
	_hud.update_currencies(rs.gold, rs.shards_earned)
	_hud.update_ult(rs.ult_charge, V2Constants.ULT_MAX_CHARGE)
	_hud.update_weapons(rs.weapons, rs.active_weapon_idx, WeaponDB.get_weapon)
	_hud.set_companion_active(rs.companion_recruited)


func _process(dt: float) -> void:
	_elapsed += dt
	AtmosphereFX.update_torch_flickers(_flickers, _elapsed)

	if _player != null and _camera_rig != null:
		_player.set_aim_world_point(_camera_rig.get_aim_world_pos())
		_update_room_progression()
		_update_nearest_interactable()

	var rs: RunStateNode = _ensure_run_state()
	if _hud != null and rs.shield < rs.max_shield:
		_shield_regen_vis_timer = maxf(0.0, _shield_regen_vis_timer - dt)
		var ratio: float = 1.0 - (_shield_regen_vis_timer / V2Constants.SHIELD_REGEN_DELAY)
		_hud.set_shield_regen_progress(ratio, true)
	elif _hud != null:
		_hud.set_shield_regen_progress(1.0, false)


func _update_room_progression() -> void:
	var pz: float = _player.global_position.z
	var new_tag: String = "R1"
	if pz < -108.0:
		new_tag = "R6"
	elif pz < -80.0:
		new_tag = "R5"
	elif pz < -58.0:
		new_tag = "R4"
	elif pz < -30.0:
		new_tag = "R3"
	elif pz < -5.0:
		new_tag = "R2"

	if new_tag != _current_room_tag:
		_current_room_tag = new_tag
		var title: String = StringsEs.ROOM_TITLES.get(new_tag, new_tag)
		_hud.set_room_label(title)
		_hud.show_room_banner(title, 2.2)

	# Trigger combat waves once player steps inside each chamber.
	if _room_state["R2"] == "idle" and pz <= -9.5 and pz > -24.0:
		_start_room_combat("R2")
	elif _room_state["R3"] == "idle" and pz <= -35.5 and pz > -54.0:
		_start_room_combat("R3")
	elif _room_state["R5"] == "idle" and pz <= -85.5 and pz > -104.0:
		_start_room_combat("R5")
	elif _room_state["R6"] == "idle" and pz <= -114.5:
		activate_boss_fight()


func _set_doors_sealed(room_id: String, sealed: bool) -> void:
	var doors: Array = _room_doors.get(room_id, []) as Array
	for d in doors:
		if d is DungeonGate3D and is_instance_valid(d):
			(d as DungeonGate3D).set_sealed(sealed, true)


func _start_room_combat(room_id: String) -> void:
	_room_state[room_id] = "combat"
	_active_combat_room = room_id
	_room_waves[room_id] = 1
	_set_doors_sealed(room_id, true)
	_spawn_wave(room_id, 1)


func _spawn_wave(room_id: String, wave_num: int) -> void:
	var specs: Array[Dictionary] = []
	match room_id:
		"R2":
			if wave_num == 1:
				specs = [
					{"kind": "acechador", "pos": _anchor_pos("R2_Spawn_1", Vector3(-6.0, 0.05, -15.0))},
					{"kind": "acechador", "pos": _anchor_pos("R2_Spawn_2", Vector3(6.0, 0.05, -15.0))},
					{"kind": "escupidor", "pos": _anchor_pos("R2_Spawn_3", Vector3(-4.0, 0.05, -20.0))},
					{"kind": "acechador", "pos": _anchor_pos("R2_Spawn_4", Vector3(4.0, 0.05, -20.0))},
				]
			else:
				specs = [
					{"kind": "escupidor", "pos": _anchor_pos("R2_Spawn_1", Vector3(-7.0, 0.05, -16.0))},
					{"kind": "escupidor", "pos": _anchor_pos("R2_Spawn_2", Vector3(7.0, 0.05, -16.0))},
					{"kind": "acechador", "pos": _anchor_pos("R2_Spawn_5", Vector3(0.0, 0.05, -19.5))},
				]
		"R3":
			if wave_num == 1:
				specs = [
					{"kind": "golem", "pos": _anchor_pos("R3_Spawn_1", Vector3(0.0, 0.05, -44.0))},
					{"kind": "escupidor", "pos": _anchor_pos("R3_Spawn_2", Vector3(-7.5, 0.05, -42.0))},
					{"kind": "escupidor", "pos": _anchor_pos("R3_Spawn_3", Vector3(7.5, 0.05, -42.0))},
					{"kind": "tejedor", "pos": _anchor_pos("R3_Spawn_4", Vector3(-5.0, 0.05, -49.0))},
				]
			else:
				specs = [
					{"kind": "acechador", "pos": _anchor_pos("R3_Spawn_2", Vector3(-6.0, 0.05, -40.0))},
					{"kind": "acechador", "pos": _anchor_pos("R3_Spawn_3", Vector3(6.0, 0.05, -40.0))},
					{"kind": "golem", "pos": _anchor_pos("R3_Spawn_5", Vector3(5.0, 0.05, -48.0))},
					{"kind": "tejedor", "pos": _anchor_pos("R3_Spawn_6", Vector3(0.0, 0.05, -50.0))},
				]
		"R5":
			specs = [
				{"kind": "acechador", "pos": _anchor_pos("R5_Spawn_1", Vector3(-2.4, 0.05, -91.0))},
				{"kind": "acechador", "pos": _anchor_pos("R5_Spawn_2", Vector3(2.4, 0.05, -91.0))},
				{"kind": "escupidor", "pos": _anchor_pos("R5_Spawn_3", Vector3(-2.2, 0.05, -96.0))},
				{"kind": "tejedor", "pos": _anchor_pos("R5_Spawn_4", Vector3(2.2, 0.05, -96.0))},
				{"kind": "golem", "pos": _anchor_pos("R5_Spawn_5", Vector3(0.0, 0.05, -99.0))},
			]

	for s in specs:
		_spawn_enemy(String(s["kind"]), s["pos"] as Vector3)


func _spawn_enemy(kind: String, world_pos: Vector3) -> EnemyBase3D:
	var enemy: EnemyBase3D
	match kind:
		"escupidor":
			enemy = Escupidor3D.new()
		"golem":
			enemy = Golem3D.new()
		"tejedor":
			enemy = Tejedor3D.new()
		_:
			enemy = Acechador3D.new()
	add_child(enemy)
	enemy.global_position = world_pos
	enemy.enemy_died.connect(_on_enemy_died)
	_active_enemies.append(enemy)
	return enemy


func _on_enemy_died(enemy: EnemyBase3D, _world_pos: Vector3) -> void:
	_active_enemies.erase(enemy)
	if enemy == _boss:
		return
	if _active_combat_room.is_empty():
		return

	# Clean any freed refs.
	var alive_count: int = 0
	for e in _active_enemies:
		if is_instance_valid(e) and e != _boss:
			alive_count += 1
	if alive_count > 0:
		return

	if _active_combat_room in ["R2", "R3"] and int(_room_waves.get(_active_combat_room, 1)) < 2:
		_room_waves[_active_combat_room] = 2
		_spawn_wave(_active_combat_room, 2)
		return

	# Room cleared!
	var cleared_id: String = _active_combat_room
	_room_state[cleared_id] = "cleared"
	_active_combat_room = ""
	_set_doors_sealed(cleared_id, false)
	var rs: RunStateNode = _ensure_run_state()
	rs.rooms_cleared += 1
	if _vela != null and _vela.is_recruited:
		_vela.on_room_cleared()
	_hud.show_room_banner("SALA DESPEJADA · Sello abierto", 1.8)


func activate_boss_fight() -> void:
	if _room_state["R6"] != "idle":
		return
	_room_state["R6"] = "combat"
	_set_doors_sealed("R6", true)
	if _camera_rig != null:
		_camera_rig.base_offset = Vector3(0.0, 12.6, 8.2)
		_camera_rig.set_zoom_factor(1.12, false)
		_camera_rig.set_world_bounds(Vector2(-13.0, -138.0), Vector2(13.0, -120.0))
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_boss_hombre_vacio", 1.1)

	var center: Vector3 = _anchor_pos("R6_Center", Vector3(0.0, 0.0, -126.0))
	_boss = BossHombreVacio.new()
	_boss.name = "BossHombreVacio"
	add_child(_boss)
	_boss.global_position = _anchor_pos("R6_Boss_Spawn", Vector3(0.0, 0.05, -129.0))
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
			_spawn_enemy("acechador", p)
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
	_room_state["R6"] = "cleared"
	_set_doors_sealed("R6", false)
	_hud.hide_boss_bar()
	_hud.show_room_banner("EL HOMBRE VACÍO CAYÓ · PORTAL ABIERTO", 3.6)

	var rs: RunStateNode = _ensure_run_state()
	rs.rooms_cleared += 1
	rs.boss_defeated = true

	if _camera_rig != null:
		_camera_rig.set_zoom_factor(1.06, false)
		_camera_rig.set_world_bounds(Vector2(-14.0, -138.0), Vector2(20.0, 13.0))
	if has_node("/root/AudioManager"):
		get_node("/root/AudioManager").call("play_bgm", "bgm_lobby_forge", 1.8)

	# Ensure legendary Revólver del Vacío pickup exists even if boss was killed via helper test.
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
		pickup.global_position = _anchor_pos("R6_Boss_Drop_Anchor", drop_pos)

	if _cap2_portal != null:
		_cap2_portal.set_portal_active(true)


func _on_cap2_portal_entered(_mode: int, _gate: DungeonGate3D) -> void:
	var rs: RunStateNode = _ensure_run_state()
	rs.advance_to_next_chapter()
	var weapon_parts: Array[String] = []
	for w in rs.weapons:
		var wid: String = String(w.get("id", "pistola_chispa"))
		var tier: int = int(w.get("tier", 1))
		var wname: String = String(WeaponDB.get_weapon(wid).get("name", wid))
		weapon_parts.append("%s %s" % [wname, "★".repeat(clampi(tier, 1, 3))])

	var meta: MetaSave = _get_meta_save()
	var shards_banked: int = rs.shards_earned
	rs.end_run_and_bank_shards(meta, true)

	_set_player_input(false)
	_overlays.show_chapter_victory({
		"next_chapter": rs.chapter,
		"weapons_text": " + ".join(weapon_parts),
		"gold": rs.gold,
		"shards_earned": shards_banked,
		"max_hp": rs.max_hp,
		"max_shield": rs.max_shield,
		"companion_recruited": rs.companion_recruited,
		"enemies_killed": rs.enemies_killed,
	})


func _on_vela_recruited() -> void:
	_hud.show_room_banner("Vela se une a tu descenso", 2.2)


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
			"desc": "Recupera 1 gema de vida en la brasa del campamento.",
			"level_text": "%d / %d" % [rs.hp, rs.max_hp],
			"cost": V2Constants.MAREK_HEAL_COST,
			"maxed": rs.hp >= rs.max_hp,
			"can_buy": rs.hp < rs.max_hp and rs.gold >= V2Constants.MAREK_HEAL_COST,
		},
	]
	_shop.open_dungeon_shop(rs.gold, rows)


func _on_buy_dungeon_action(action_key: String) -> void:
	var rs: RunStateNode = _ensure_run_state()
	if _marek == null:
		return
	match action_key:
		"upgrade_weapon":
			_marek.purchase_dungeon_weapon_upgrade(rs)
		"restore_shield":
			_marek.purchase_dungeon_shield(rs)
		"heal_hp":
			_marek.purchase_dungeon_heal(rs)
	open_marek_shop()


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
		Engine.time_scale = 0.25
		await get_tree().create_timer(0.55, true, false, true).timeout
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
	Engine.time_scale = 1.0
	get_tree().paused = false
	get_tree().change_scene_to_file(LOBBY_SCENE)


func _restart_new_run() -> void:
	Engine.time_scale = 1.0
	get_tree().paused = false
	_ensure_run_state().start_new_run(_get_meta_save())
	get_tree().reload_current_scene()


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


# Public helpers for automated testing & screenshot choreography.
func teleport_player(world_pos: Vector3, snap_cam: bool = true) -> void:
	if _player != null:
		_player.global_position = world_pos
	if snap_cam and _camera_rig != null:
		_camera_rig.snap_to(world_pos)


func get_player() -> Player3D:
	return _player


func get_camera_rig() -> ActionCamera3D:
	return _camera_rig


func get_hud() -> CombatHUD:
	return _hud


func get_boss() -> BossHombreVacio:
	return _boss


func get_cap2_portal() -> DungeonGate3D:
	return _cap2_portal


func get_active_enemies() -> Array[EnemyBase3D]:
	return _active_enemies


func get_vela() -> CompanionVela:
	return _vela

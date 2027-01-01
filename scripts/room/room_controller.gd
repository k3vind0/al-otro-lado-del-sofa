class_name RoomController
extends Node3D

var is_cleared: bool = false
var p2_active: bool = false
var players: Array[PlayerController] = []
var pinzas: Array[PinzaEnemy] = []
var lamp_switch: LampSwitch = null
var flap: FoldableFlap = null
var sticker_manager: StickerManager = null
var light_registry: LightZoneRegistry = null

var _diorama: Node = null
var _camera: DioramaCamera = null
var _hud: RoomHud = null
var _lamp_light: OmniLight3D = null
var _lamp_pool: MeshInstance3D = null
var _lamp_bulb_mat: StandardMaterial3D = null
var _lamp_zone: LightZone = null
var _trails: Array[WatercolorTrail] = []
var _action1_cd: Dictionary[int, float] = {}
var _kit_cd: Dictionary[int, float] = {}
var _revive_dwell: Dictionary[int, float] = {}
var _last_emote_time: Dictionary[int, float] = {}
var _sim_time: float = 0.0
var _wipe_timer: float = -1.0
var _toast_timer: float = 0.0
var _toast_text: String = ""
var _prompt_sprites: Dictionary[String, Sprite3D] = {}

var _spawn_p1: Vector3 = GameConstants.SPAWN_P1
var _spawn_p2: Vector3 = GameConstants.SPAWN_P2
var _lamp_pos: Vector3 = GameConstants.LAMP_SWITCH_POS
var _flap_pos: Vector3 = GameConstants.FLAP_ANCHOR_POS
var _safe_left: Vector3 = GameConstants.FLAP_SAFE_LEFT
var _safe_right: Vector3 = GameConstants.FLAP_SAFE_RIGHT
var _pinza_spawns: Array[Vector3] = [GameConstants.PINZA_SPAWN_1, GameConstants.PINZA_SPAWN_2]


func _ready() -> void:
	InputMapSetup.ensure_default_bindings()
	_diorama = get_node_or_null("Diorama")
	_read_anchors()
	_setup_lighting_and_env()
	_setup_gameplay_nodes()
	_setup_prompts()
	_push_hud_state()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var key_ev := event as InputEventKey
		if key_ev.pressed and not key_ev.echo:
			if key_ev.physical_keycode == KEY_F2:
				toggle_p2()
				return
			if is_cleared and key_ev.physical_keycode == KEY_R:
				restart_room()
				return

	if not p2_active and _matches_p2_drop_in(event):
		activate_p2()


func _physics_process(delta: float) -> void:
	_sim_time += delta
	if sticker_manager != null:
		sticker_manager.tick(delta)

	for slot: int in _action1_cd.keys():
		_action1_cd[slot] = maxf(0.0, _action1_cd[slot] - delta)
	for slot: int in _kit_cd.keys():
		_kit_cd[slot] = maxf(0.0, _kit_cd[slot] - delta)

	if _toast_timer > 0.0:
		_toast_timer = maxf(0.0, _toast_timer - delta)
		if _toast_timer <= 0.0:
			_toast_text = ""

	var enemy_nodes: Array[Node3D] = []
	for pinza: PinzaEnemy in pinzas:
		if is_instance_valid(pinza):
			enemy_nodes.append(pinza)

	var kept_trails: Array[WatercolorTrail] = []
	for trail: WatercolorTrail in _trails:
		if is_instance_valid(trail):
			trail.tick(delta, players, enemy_nodes)
			if trail.is_expired():
				trail.queue_free()
			else:
				kept_trails.append(trail)
	_trails = kept_trails

	for pinza: PinzaEnemy in pinzas:
		if is_instance_valid(pinza):
			pinza.step_ai(delta, players)

	_tick_proximity_revive(delta)

	if _wipe_timer > 0.0:
		_wipe_timer -= delta
		if _wipe_timer <= 0.0:
			_wipe_timer = -1.0
			reset_from_checkpoint()

	if not is_cleared:
		check_room_state()

	_update_prompts()
	if _camera != null:
		var targets: Array[Vector3] = []
		for p: PlayerController in players:
			if is_instance_valid(p):
				targets.append(p.global_position if p.is_inside_tree() else p.position)
		_camera.frame_targets(targets, delta)

	_push_hud_state()


func activate_p2() -> bool:
	if p2_active:
		return false
	p2_active = true
	var spawn := _spawn_p2
	if not players.is_empty() and is_instance_valid(players[0]):
		var p1_safe := players[0].last_safe_position
		if p1_safe.distance_to(_spawn_p2) > 4.0:
			var offset_x := -0.65 if p1_safe.x > 4.8 else 0.65
			spawn = p1_safe + Vector3(offset_x, 0.0, 0.0)
	var p2 := PlayerController.new()
	add_child(p2)
	p2.setup(1, PlayerController.CharacterId.CLIP, LocalInputSource.new(1), spawn)
	p2.action_handler = Callable(self, "_handle_player_action")
	p2.folded_changed.connect(_on_player_folded_changed)
	p2.emoted.connect(_on_player_emoted)
	players.append(p2)
	_action1_cd[1] = 0.0
	_kit_cd[1] = 0.0
	_push_hud_state()
	return true


func toggle_p2() -> void:
	if p2_active:
		p2_active = false
		if players.size() > 1:
			var p2 := players.pop_back() as PlayerController
			if is_instance_valid(p2):
				_revive_dwell.erase(p2.player_slot)
				p2.queue_free()
		_action1_cd.erase(1)
		_kit_cd.erase(1)
		check_room_state()
		_push_hud_state()
	else:
		activate_p2()


func check_room_state() -> void:
	if is_cleared:
		return
	var calmed := _count_calmed_pinzas()
	if lamp_switch != null and lamp_switch.is_lit and not pinzas.is_empty() and calmed == pinzas.size():
		is_cleared = true
		_wipe_timer = -1.0
		_push_hud_state()
		return
	if not players.is_empty() and _wipe_timer < 0.0:
		var all_folded := true
		for p: PlayerController in players:
			if is_instance_valid(p) and not p.is_folded:
				all_folded = false
				break
		if all_folded:
			_wipe_timer = GameConstants.WIPE_RESET_DELAY
			_push_hud_state()


func reset_from_checkpoint() -> void:
	if lamp_switch == null or not lamp_switch.is_lit:
		restart_room()
		return
	_wipe_timer = -1.0
	_revive_dwell.clear()
	_clear_trails()
	if sticker_manager != null:
		sticker_manager.clear_all()
	for idx in players.size():
		var p := players[idx]
		if is_instance_valid(p):
			var offset := Vector3(0.55 * float(idx), 0.0, 0.55)
			p.reset_for_spawn(_lamp_pos + offset)
	for pinza: PinzaEnemy in pinzas:
		if is_instance_valid(pinza) and pinza.state != PinzaEnemy.State.CALMED:
			pinza.reset_to_spawn()
	_action1_cd.clear()
	_kit_cd.clear()
	_push_hud_state()


func restart_room() -> void:
	is_cleared = false
	_wipe_timer = -1.0
	_toast_text = ""
	_toast_timer = 0.0
	_revive_dwell.clear()
	_last_emote_time.clear()
	_action1_cd.clear()
	_kit_cd.clear()
	_clear_trails()
	if sticker_manager != null:
		sticker_manager.clear_all()
	if lamp_switch != null:
		lamp_switch.reset_off()
	_apply_lamp_visuals(false)
	if flap != null and flap.state != FoldableFlap.FlapState.OPEN:
		flap.toggle([])
	for idx in players.size():
		var p := players[idx]
		if is_instance_valid(p):
			p.reset_for_spawn(_spawn_p1 if idx == 0 else _spawn_p2)
	for pinza: PinzaEnemy in pinzas:
		if is_instance_valid(pinza):
			pinza.reset_to_spawn()
	_push_hud_state()


func _read_anchors() -> void:
	if _diorama == null:
		return
	_spawn_p1 = _anchor_pos("Spawn_P1", GameConstants.SPAWN_P1)
	_spawn_p2 = _anchor_pos("Spawn_P2", GameConstants.SPAWN_P2)
	_lamp_pos = _anchor_pos("Lamp_Switch_Anchor", GameConstants.LAMP_SWITCH_POS)
	_flap_pos = _anchor_pos("Flap_Anchor", GameConstants.FLAP_ANCHOR_POS)
	_safe_left = _anchor_pos("Flap_Safe_Left", GameConstants.FLAP_SAFE_LEFT)
	_safe_right = _anchor_pos("Flap_Safe_Right", GameConstants.FLAP_SAFE_RIGHT)
	_pinza_spawns = [
		_anchor_pos("Pinza_Spawn_1", GameConstants.PINZA_SPAWN_1),
		_anchor_pos("Pinza_Spawn_2", GameConstants.PINZA_SPAWN_2),
	]


func _anchor_pos(node_name: String, fallback: Vector3) -> Vector3:
	var n := _diorama.find_child(node_name, true, false) as Node3D
	if n == null:
		return fallback
	return n.global_position if n.is_inside_tree() else n.position


func _setup_lighting_and_env() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Palette.SOFT_INDIGO.lerp(Palette.NIGHT_WALL, 0.35)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Palette.LAVENDER_GRAY
	env.ambient_light_energy = 0.72
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.glow_enabled = true
	env.glow_intensity = 0.28
	env.glow_bloom = 0.08
	var world_env := WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)

	var moon := DirectionalLight3D.new()
	moon.light_color = Palette.LAVENDER_GRAY.lerp(Palette.CREAM_PAPER, 0.25)
	moon.light_energy = 0.62
	moon.rotation_degrees = Vector3(-42.0, 32.0, 0.0)
	moon.shadow_enabled = true
	moon.shadow_blur = 2.0
	add_child(moon)

	_lamp_light = OmniLight3D.new()
	_lamp_light.light_color = Palette.LAMP_YELLOW
	_lamp_light.omni_range = 8.8
	_lamp_light.omni_attenuation = 1.25
	_lamp_light.shadow_enabled = true
	_lamp_light.shadow_blur = 1.8
	_lamp_light.position = Vector3(-2.90, 2.48, -1.25)
	add_child(_lamp_light)

	var bulb := MeshInstance3D.new()
	var smesh := SphereMesh.new()
	smesh.radius = 0.24
	smesh.height = 0.42
	bulb.mesh = smesh
	_lamp_bulb_mat = StandardMaterial3D.new()
	_lamp_bulb_mat.albedo_color = Palette.LAMP_YELLOW
	_lamp_bulb_mat.emission_enabled = true
	_lamp_bulb_mat.emission = Palette.SOLAR_OCHRE
	bulb.material_override = _lamp_bulb_mat
	bulb.position = Vector3(-2.90, 2.52, -1.35)
	add_child(bulb)

	_lamp_pool = MeshInstance3D.new()
	var pmesh := CylinderMesh.new()
	pmesh.top_radius = GameConstants.LAMP_LIGHT_RADIUS
	pmesh.bottom_radius = GameConstants.LAMP_LIGHT_RADIUS
	pmesh.height = 0.02
	pmesh.radial_segments = 32
	_lamp_pool.mesh = pmesh
	var pmat := StandardMaterial3D.new()
	pmat.albedo_color = Color(Palette.LAMP_YELLOW.r, Palette.LAMP_YELLOW.g, Palette.LAMP_YELLOW.b, 0.14)
	pmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	pmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_lamp_pool.material_override = pmat
	_lamp_pool.position = Vector3(GameConstants.LAMP_LIGHT_CENTER.x, 0.03, GameConstants.LAMP_LIGHT_CENTER.z)
	add_child(_lamp_pool)

	_apply_lamp_visuals(false)

	_camera = DioramaCamera.new()
	add_child(_camera)
	var init_tf := _camera.compute_target_transform([_spawn_p1, Vector3(1.2, 0.2, 0.0)])
	_camera.global_transform = init_tf
	_camera.make_current()


func _setup_gameplay_nodes() -> void:
	light_registry = LightZoneRegistry.new()
	add_child(light_registry)

	_lamp_zone = LightZone.new()
	_lamp_zone.position = GameConstants.LAMP_LIGHT_CENTER
	add_child(_lamp_zone)
	_lamp_zone.setup_cylinder(GameConstants.LAMP_LIGHT_RADIUS, 3.6, false, LightZone.ZoneSource.LAMP)
	light_registry.register_zone(_lamp_zone)

	lamp_switch = LampSwitch.new()
	add_child(lamp_switch)
	lamp_switch.setup(_lamp_pos, _lamp_zone)
	lamp_switch.lit_changed.connect(_on_lamp_lit_changed)

	flap = FoldableFlap.new()
	add_child(flap)
	flap.setup(_flap_pos, _safe_left, _safe_right, light_registry, FoldableFlap.FlapState.OPEN)

	sticker_manager = StickerManager.new()
	add_child(sticker_manager)
	sticker_manager.setup(light_registry)

	var p1 := PlayerController.new()
	add_child(p1)
	p1.setup(0, PlayerController.CharacterId.PINTA, LocalInputSource.new(0), _spawn_p1)
	p1.action_handler = Callable(self, "_handle_player_action")
	p1.folded_changed.connect(_on_player_folded_changed)
	p1.emoted.connect(_on_player_emoted)
	players = [p1]
	_action1_cd[0] = 0.0
	_kit_cd[0] = 0.0

	pinzas.clear()
	for sp: Vector3 in _pinza_spawns:
		var pinza := PinzaEnemy.new()
		add_child(pinza)
		pinza.setup(sp, light_registry)
		pinza.calmed.connect(_on_pinza_calmed)
		pinzas.append(pinza)

	_hud = RoomHud.new()
	add_child(_hud)
	_hud.retry_requested.connect(restart_room)
	_hud.toggle_p2_requested.connect(toggle_p2)


func _setup_prompts() -> void:
	for key_name: String in ["lamp", "flap", "revive"]:
		var sp := Sprite3D.new()
		sp.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
		sp.pixel_size = 0.012
		sp.visible = false
		sp.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		sp.alpha_scissor_threshold = 0.25
		add_child(sp)
		_prompt_sprites[key_name] = sp


func _update_prompts() -> void:
	_update_single_prompt("lamp", lamp_switch != null and not lamp_switch.is_lit, _lamp_pos + Vector3(0.0, 1.35, 0.0), func(p: PlayerController) -> bool:
		return p.global_position.distance_to(_lamp_pos) <= GameConstants.INTERACT_RADIUS
	, true)

	_update_single_prompt("flap", flap != null, _flap_pos + Vector3(0.8, 1.5, 0.0), func(p: PlayerController) -> bool:
		return flap != null and flap.is_actor_in_interact_range(p)
	, false)

	var folded_target: PlayerController = null
	var helper: PlayerController = null
	for p: PlayerController in players:
		if is_instance_valid(p) and p.is_folded:
			for other: PlayerController in players:
				if other != p and is_instance_valid(other) and not other.is_folded:
					if other.global_position.distance_to(p.global_position) <= GameConstants.INTERACT_RADIUS:
						folded_target = p
						helper = other
						break
		if folded_target != null:
			break
	var rev_sp := _prompt_sprites.get("revive") as Sprite3D
	if rev_sp != null:
		if folded_target != null and helper != null:
			var kind := &"prompt_f" if helper.player_slot == 0 else &"prompt_j"
			rev_sp.texture = CutoutSpriteFactory.get_frames(kind)[0]
			rev_sp.global_position = folded_target.global_position + Vector3(0.0, 1.45, 0.0)
			rev_sp.visible = true
		else:
			rev_sp.visible = false


func _update_single_prompt(prompt_key: String, enabled: bool, world_pos: Vector3, matcher: Callable, is_action1: bool) -> void:
	var sp := _prompt_sprites.get(prompt_key) as Sprite3D
	if sp == null:
		return
	if not enabled:
		sp.visible = false
		return
	for p: PlayerController in players:
		if is_instance_valid(p) and not p.is_folded and bool(matcher.call(p)):
			var kind := &"prompt_f" if (is_action1 and p.player_slot == 0) else (&"prompt_j" if is_action1 else (&"prompt_g" if p.player_slot == 0 else &"prompt_k"))
			sp.texture = CutoutSpriteFactory.get_frames(kind)[0]
			sp.global_position = world_pos
			sp.visible = true
			return
	sp.visible = false


func _handle_player_action(player: PlayerController, cmd: InputCommand) -> void:
	if is_cleared or player.is_folded:
		return
	var enemy_nodes: Array[Node3D] = []
	for pinza: PinzaEnemy in pinzas:
		if is_instance_valid(pinza):
			enemy_nodes.append(pinza)
	var actors_for_flap: Array[Node3D] = []
	for p: PlayerController in players:
		if is_instance_valid(p):
			actors_for_flap.append(p)
	for en: Node3D in enemy_nodes:
		actors_for_flap.append(en)

	if cmd.action1_pressed and _action1_cd.get(player.player_slot, 0.0) <= 0.0:
		_action1_cd[player.player_slot] = GameConstants.ACTION1_COOLDOWN
		var kind := ActionResolver.resolve_action1(player, players, lamp_switch)
		match kind:
			ActionResolver.Action1Kind.REVIVE_ALLY:
				var ally := ActionResolver.find_nearest_folded_ally(player, players)
				if ally != null:
					ally.revive()
					_revive_dwell.erase(ally.player_slot)
			ActionResolver.Action1Kind.INTERACT_LAMP:
				if lamp_switch != null:
					lamp_switch.interact()
					check_room_state()
			ActionResolver.Action1Kind.ATTACK:
				if player.rig != null:
					player.rig.trigger_squash(Vector3(1.26, 0.86, 1.0), 0.14)
				ActionResolver.perform_attack(player, enemy_nodes)

	if cmd.action2_pressed:
		var a2 := ActionResolver.resolve_action2(player, flap)
		if a2 == ActionResolver.Action2Kind.TOGGLE_FLAP and flap != null:
			flap.toggle(actors_for_flap)
		elif a2 == ActionResolver.Action2Kind.STAMP_STICKER and sticker_manager != null:
			var space := get_world_3d().direct_space_state
			sticker_manager.try_stamp_for_player(player.player_slot, player.global_position, player.facing, space)

	if cmd.action3_pressed and _kit_cd.get(player.player_slot, 0.0) <= 0.0:
		if player.character_id == PlayerController.CharacterId.PINTA:
			_replace_pinta_trail(player.player_slot)
			var trail := WatercolorTrail.new()
			add_child(trail)
			trail.setup(player.global_position, player.facing, player.player_slot)
			_trails.append(trail)
			_kit_cd[player.player_slot] = GameConstants.PINTA_TRAIL_COOLDOWN
		else:
			var res := TetherEffect.execute_clip_tether(player, flap, players, actors_for_flap)
			if res != TetherEffect.TetherResult.NONE:
				_kit_cd[player.player_slot] = GameConstants.CLIP_TETHER_COOLDOWN


func _replace_pinta_trail(slot: int) -> void:
	var kept: Array[WatercolorTrail] = []
	for trail: WatercolorTrail in _trails:
		if is_instance_valid(trail) and trail.owner_slot == slot:
			trail.clear_effects()
			trail.queue_free()
		elif is_instance_valid(trail):
			kept.append(trail)
	_trails = kept


func _clear_trails() -> void:
	for trail: WatercolorTrail in _trails:
		if is_instance_valid(trail):
			trail.clear_effects()
			trail.queue_free()
	_trails.clear()


func _tick_proximity_revive(delta: float) -> void:
	for target: PlayerController in players:
		if not is_instance_valid(target) or not target.is_folded:
			_revive_dwell.erase(target.player_slot)
			continue
		var has_helper := false
		for ally: PlayerController in players:
			if ally == target or not is_instance_valid(ally) or ally.is_folded:
				continue
			if ally.global_position.distance_to(target.global_position) <= GameConstants.INTERACT_RADIUS:
				has_helper = true
				break
		if has_helper:
			var t_val: float = float(_revive_dwell.get(target.player_slot, 0.0)) + delta
			if t_val >= GameConstants.REVIVE_HOLD_DURATION:
				target.revive()
				_revive_dwell.erase(target.player_slot)
			else:
				_revive_dwell[target.player_slot] = t_val
		else:
			_revive_dwell.erase(target.player_slot)


func _matches_p2_drop_in(event: InputEvent) -> bool:
	if event is InputEventKey:
		var key_ev := event as InputEventKey
		if not key_ev.pressed or key_ev.echo:
			return false
		if key_ev.physical_keycode == KEY_SHIFT and key_ev.location == KEY_LOCATION_LEFT:
			return false
	for suffix: String in InputMapSetup.SUFFIXES:
		var act := InputMapSetup.action_name(1, suffix)
		if InputMap.has_action(act) and event.is_action_pressed(act):
			return true
	return false


func _on_lamp_lit_changed(lit: bool) -> void:
	_apply_lamp_visuals(lit)
	check_room_state()


func _apply_lamp_visuals(lit: bool) -> void:
	if _lamp_light != null:
		_lamp_light.light_energy = 5.8 if lit else 0.35
	if _lamp_bulb_mat != null:
		_lamp_bulb_mat.emission_energy_multiplier = 2.4 if lit else 0.25
	if _lamp_pool != null:
		_lamp_pool.visible = lit


func _on_player_folded_changed(_player: PlayerController, _folded: bool) -> void:
	check_room_state()


func _on_pinza_calmed(_enemy: PinzaEnemy) -> void:
	check_room_state()


func _on_player_emoted(player: PlayerController) -> void:
	_last_emote_time[player.player_slot] = _sim_time
	for other: PlayerController in players:
		if other == player or not is_instance_valid(other) or other.is_folded:
			continue
		var other_t: float = float(_last_emote_time.get(other.player_slot, -10.0))
		if _sim_time - other_t <= GameConstants.HIGH_FIVE_WINDOW and player.global_position.distance_to(other.global_position) <= GameConstants.HIGH_FIVE_RADIUS:
			_toast_text = UiStrings.HIGH_FIVE_TOAST
			_toast_timer = 1.4
			if player.rig != null:
				player.rig.trigger_squash(Vector3(1.24, 1.24, 1.0), 0.22)
			if other.rig != null:
				other.rig.trigger_squash(Vector3(1.24, 1.24, 1.0), 0.22)
			_last_emote_time.erase(other.player_slot)
			_last_emote_time.erase(player.player_slot)
			break


func _count_calmed_pinzas() -> int:
	var count := 0
	for pinza: PinzaEnemy in pinzas:
		if is_instance_valid(pinza) and pinza.state == PinzaEnemy.State.CALMED:
			count += 1
	return count


func _push_hud_state() -> void:
	if _hud == null:
		return
	var p1_folds := players[0].folds if (players.size() > 0 and is_instance_valid(players[0])) else 0
	var p2_folds := players[1].folds if (players.size() > 1 and is_instance_valid(players[1])) else GameConstants.MAX_FOLDS
	_hud.update_state({
		"p1_folds": p1_folds,
		"p1_sticker_cd": sticker_manager.get_cooldown_remaining(0) if sticker_manager != null else 0.0,
		"p1_trail_cd": float(_kit_cd.get(0, 0.0)),
		"p2_active": p2_active,
		"p2_folds": p2_folds,
		"p2_sticker_cd": sticker_manager.get_cooldown_remaining(1) if sticker_manager != null else 0.0,
		"p2_tether_cd": float(_kit_cd.get(1, 0.0)),
		"lamp_lit": lamp_switch.is_lit if lamp_switch != null else false,
		"calmed": _count_calmed_pinzas(),
		"total_pinzas": pinzas.size(),
		"cleared": is_cleared,
		"wiped": _wipe_timer > 0.0,
		"toast_text": _toast_text,
	})

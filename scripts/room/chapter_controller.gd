class_name ChapterController
extends Node3D

@export var chapter_id: int = 1
@export var bgm_key: StringName = &"explore"
@export var diorama_path: String = "res://assets/models/mesita_de_noche.glb"
@export var enemy_types: PackedStringArray = PackedStringArray(["pinza", "pelusin"])
@export var has_rey_pinza_boss: bool = false
@export var has_abrigo_boss: bool = false

var is_cleared: bool = false
var p2_active: bool = false
var players: Array[PlayerController] = []
var lamps: Array[LampSwitch] = []
var lamp_lights: Array[OmniLight3D] = []
var lamp_pools: Array[MeshInstance3D] = []
var flaps: Array[FoldableFlap] = []
var enemies: Array[Node3D] = []
var puddles: Array[StickyPuddle] = []
var lupa_beams: Array[LupaBeam] = []
var trails: Array[WatercolorTrail] = []
var rey_pinza: ReyPinzaBoss = null
var abrigo_boss: AbrigoVacioBoss = null
var sticker_manager: StickerManager = null
var light_registry: LightZoneRegistry = null
var hud: GameHud = null

var _diorama: Node = null
var _camera: DioramaCamera = null
var _exit_marker: Node3D = null
var _exit_pos: Vector3 = Vector3(5.0, 0.05, 0.0)
var _exit_unlocked: bool = false
var _spawn_p1: Vector3 = GameConstants.SPAWN_P1
var _spawn_p2: Vector3 = GameConstants.SPAWN_P2
var _guide_star: MeshInstance3D = null
var _prompts: Dictionary[String, DiegeticPrompt] = {}
var _action1_cd: Dictionary[int, float] = {}
var _kit_cd: Dictionary[int, float] = {}
var _revive_dwell: Dictionary[int, float] = {}
var _last_emote_time: Dictionary[int, float] = {}
var _sim_time: float = 0.0
var _wipe_timer: float = -1.0
var _toast_timer: float = 0.0
var _toast_text: String = ""
var _intro_bubble_done: bool = false


func _ready() -> void:
	InputMapSetup.ensure_default_bindings()
	_mount_diorama()
	_setup_env_and_camera()
	_setup_gameplay()
	_setup_prompts_and_guide()
	AudioManager.play_bgm(bgm_key, 0.9, -7.0)
	if GameSession.p2_enabled:
		activate_p2()
	_push_hud_state()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var key_ev := event as InputEventKey
		if key_ev.pressed and not key_ev.echo:
			if key_ev.physical_keycode == KEY_F2:
				toggle_p2()
				return
			if key_ev.physical_keycode == KEY_H and hud != null:
				hud.toggle_controls_card()
				return
			if key_ev.physical_keycode == KEY_TAB and not players.is_empty() and is_instance_valid(players[0]):
				var st := players[0].cycle_sticker()
				_show_toast(UiStrings.STICKER_SWAP_FMT % (UiStrings.STICKER_STAR_LABEL if st == GameConstants.STICKER_ESTRELLA else UiStrings.STICKER_LABEL), 1.4)
				return
			if key_ev.physical_keycode == KEY_U and players.size() > 1 and is_instance_valid(players[1]):
				var st2 := players[1].cycle_sticker()
				_show_toast(UiStrings.STICKER_SWAP_FMT % (UiStrings.STICKER_STAR_LABEL if st2 == GameConstants.STICKER_ESTRELLA else UiStrings.STICKER_LABEL), 1.4)
				return
			if is_cleared and key_ev.physical_keycode == KEY_R:
				restart_chapter()
				return
	if not p2_active and _matches_p2_drop_in(event):
		activate_p2()


func _physics_process(delta: float) -> void:
	_sim_time += delta
	if not _intro_bubble_done and _sim_time > 0.35:
		_intro_bubble_done = true
		_fire_intro_bubble()

	if sticker_manager != null:
		sticker_manager.tick(delta, players, enemies)
	for slot: int in _action1_cd.keys():
		_action1_cd[slot] = maxf(0.0, _action1_cd[slot] - delta)
	for slot: int in _kit_cd.keys():
		_kit_cd[slot] = maxf(0.0, _kit_cd[slot] - delta)
	if _toast_timer > 0.0:
		_toast_timer = maxf(0.0, _toast_timer - delta)
		if _toast_timer <= 0.0:
			_toast_text = ""

	# Tick trails, beams, puddles
	var kept_trails: Array[WatercolorTrail] = []
	for t: WatercolorTrail in trails:
		if is_instance_valid(t):
			t.tick(delta, players, enemies)
			if t.is_expired():
				t.queue_free()
			else:
				kept_trails.append(t)
	trails = kept_trails

	var kept_beams: Array[LupaBeam] = []
	for b: LupaBeam in lupa_beams:
		if is_instance_valid(b) and b.is_active():
			b.tick(delta, sticker_manager, players)
			if b.is_active():
				kept_beams.append(b)
	lupa_beams = kept_beams

	var kept_puddles: Array[StickyPuddle] = []
	for pd: StickyPuddle in puddles:
		if is_instance_valid(pd) and pd.is_active():
			pd.tick(delta, players)
			if pd.is_active():
				kept_puddles.append(pd)
	puddles = kept_puddles

	# Step enemies & bosses (brief opening grace prevents cheap intro hits)
	if _sim_time > 1.25 or is_cleared:
		for e: Node3D in enemies:
			if is_instance_valid(e) and e.has_method("step_ai"):
				e.call("step_ai", delta, players)
		if abr_boss_active():
			abrigo_boss.step_boss(delta, players)

	_tick_proximity_revive(delta)
	_tick_exit_check()
	_update_prompts()
	_update_guide_star()

	if _wipe_timer > 0.0:
		_wipe_timer -= delta
		if _wipe_timer <= 0.0:
			_wipe_timer = -1.0
			reset_from_checkpoint()

	if not is_cleared:
		check_room_state()

	if _camera != null:
		var pts: Array[Vector3] = []
		for p: PlayerController in players:
			if is_instance_valid(p):
				pts.append(p.global_position if p.is_inside_tree() else p.position)
		if rey_pinza != null and is_instance_valid(rey_pinza) and rey_pinza.state != ReyPinzaBoss.State.CALMED:
			pts.append(rey_pinza.global_position)
		if abrigo_boss != null and is_instance_valid(abrigo_boss):
			pts.append(abrigo_boss.global_position)
		_camera.frame_targets(pts, delta)

	_push_hud_state()


func activate_p2() -> bool:
	if p2_active:
		return false
	p2_active = true
	GameSession.p2_enabled = true
	var spawn := _spawn_p2
	if not players.is_empty() and is_instance_valid(players[0]):
		var p1_safe := players[0].last_safe_position
		if p1_safe.distance_to(_spawn_p2) > 4.0:
			var offset_x := -0.65 if p1_safe.x > 4.6 else 0.65
			spawn = p1_safe + Vector3(offset_x, 0.0, 0.0)
	var p2 := PlayerController.new()
	add_child(p2)
	var c2 := clampi(GameSession.p2_character, 0, 3)
	p2.setup(1, c2 as PlayerController.CharacterId, LocalInputSource.new(1), spawn)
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
		GameSession.p2_enabled = false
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
	var all_lamps_lit := _count_lit_lamps() == lamps.size() and not lamps.is_empty()
	var all_enemies_calmed := _count_calmed_enemies() == enemies.size()
	if has_abrigo_boss:
		if abrigo_boss != null and abrigo_boss.state == AbrigoVacioBoss.State.REVEALED:
			_unlock_exit_and_complete()
	elif has_rey_pinza_boss:
		if rey_pinza != null and rey_pinza.state == ReyPinzaBoss.State.CALMED and all_lamps_lit:
			_unlock_exit_and_complete()
	else:
		if all_lamps_lit and all_enemies_calmed:
			_unlock_exit_and_complete()

	if not is_cleared and not players.is_empty() and _wipe_timer < 0.0:
		var all_folded := true
		for p: PlayerController in players:
			if is_instance_valid(p) and not p.is_folded:
				all_folded = false
				break
		if all_folded:
			_wipe_timer = GameConstants.WIPE_RESET_DELAY
			_push_hud_state()


func reset_from_checkpoint() -> void:
	if _count_lit_lamps() == 0:
		restart_chapter()
		return
	_wipe_timer = -1.0
	_revive_dwell.clear()
	_clear_temp_effects()
	var cp := _spawn_p1
	for l: LampSwitch in lamps:
		if l.is_lit:
			cp = l.global_position
			break
	for idx in players.size():
		if is_instance_valid(players[idx]):
			players[idx].reset_for_spawn(cp + Vector3(0.5 * float(idx), 0.0, 0.4))
	for e: Node3D in enemies:
		if is_instance_valid(e) and e.get("state") != 2 and e.has_method("reset_to_spawn"):
			e.call("reset_to_spawn")
	_push_hud_state()


func restart_chapter() -> void:
	is_cleared = false
	_exit_unlocked = false
	if _exit_marker != null:
		_exit_marker.visible = false
	_wipe_timer = -1.0
	_toast_text = ""
	_toast_timer = 0.0
	_intro_bubble_done = false
	_revive_dwell.clear()
	_action1_cd.clear()
	_kit_cd.clear()
	_clear_temp_effects()
	for i in lamps.size():
		lamps[i].reset_off()
		_apply_lamp_visual(i, false)
	for f: FoldableFlap in flaps:
		if f.state != FoldableFlap.FlapState.OPEN:
			f.toggle([])
	for idx in players.size():
		if is_instance_valid(players[idx]):
			players[idx].reset_for_spawn(_spawn_p1 if idx == 0 else _spawn_p2)
	for e: Node3D in enemies:
		if is_instance_valid(e) and e.has_method("reset_to_spawn"):
			e.call("reset_to_spawn")
	if abrigo_boss != null:
		abrigo_boss.setup(_anchor_pos("Boss_Anchor", Vector3(0.0, 0.05, -2.0)), lamps)
	_push_hud_state()


func _unlock_exit_and_complete() -> void:
	is_cleared = true
	_exit_unlocked = true
	_wipe_timer = -1.0
	GameSession.complete_chapter(chapter_id, true)
	if _exit_marker != null:
		_exit_marker.visible = true
	AudioManager.play_sfx(&"victory_chime", 0.0, -1.0)
	if chapter_id == 1 and hud != null and not players.is_empty():
		hud.speech_bubble.show_line(AssetManifest.hero_name(int(players[0].character_id)), UiStrings.BUBBLE_CAP1_DONE, players[0], 3.8)
	elif chapter_id == 3 and hud != null and not players.is_empty():
		hud.speech_bubble.show_line(AssetManifest.hero_name(int(players[0].character_id)), UiStrings.BUBBLE_CAP3_DONE, players[0], 3.8)
	_push_hud_state()


func _mount_diorama() -> void:
	_diorama = get_node_or_null("Diorama")
	if _diorama == null and ResourceLoader.exists(diorama_path):
		var packed := load(diorama_path) as PackedScene
		if packed != null:
			_diorama = packed.instantiate()
			_diorama.name = "Diorama"
			add_child(_diorama)
	_spawn_p1 = _anchor_pos("Spawn_P1", GameConstants.SPAWN_P1)
	_spawn_p2 = _anchor_pos("Spawn_P2", GameConstants.SPAWN_P2)
	_exit_pos = _anchor_pos("Exit_Bookmark_Anchor", Vector3(5.0, 0.05, 0.0))


func _setup_env_and_camera() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Palette.SOFT_INDIGO.lerp(Palette.NIGHT_WALL, 0.42)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Palette.LAVENDER_GRAY.lerp(Palette.CREAM_PAPER, 0.22)
	env.ambient_light_energy = 0.85
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.glow_enabled = true
	env.glow_intensity = 0.28
	env.glow_bloom = 0.06
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	var moon := DirectionalLight3D.new()
	moon.light_color = Palette.LAVENDER_GRAY.lerp(Palette.CREAM_PAPER, 0.35)
	moon.light_energy = 0.72
	moon.rotation_degrees = Vector3(-42.0, 28.0, 0.0)
	moon.shadow_enabled = true
	moon.shadow_blur = 2.0
	add_child(moon)

	var dust := AmbientParticles.create_dust_motes(Vector3(0.0, 2.0, 0.0), Vector3(5.5, 1.8, 3.0), Palette.LAMP_YELLOW, 28)
	add_child(dust)

	_camera = DioramaCamera.new()
	add_child(_camera)
	var cam_a := _anchor_pos("Camera_Anchor", Vector3.ZERO)
	var cam_look := _anchor_pos("Camera_LookAt", Vector3(0.0, 0.8, 0.0))
	if _diorama != null and _diorama.find_child("Camera_Anchor", true, false) != null:
		_camera.configure_room_framing(cam_a, cam_look)
	_camera.global_transform = _camera.compute_target_transform([_spawn_p1])
	_camera.make_current()


func _setup_gameplay() -> void:
	light_registry = LightZoneRegistry.new()
	add_child(light_registry)

	# Lamps from standardized anchors (or v0 alias Lamp_Switch_Anchor)
	lamps.clear()
	lamp_lights.clear()
	lamp_pools.clear()
	var lamp_positions := _collect_indexed_anchors("Lamp_Anchor_", 4)
	if lamp_positions.is_empty():
		lamp_positions.append(_anchor_pos("Lamp_Switch_Anchor", GameConstants.LAMP_SWITCH_POS))
	for i in lamp_positions.size():
		var lp := lamp_positions[i]
		var lz := LightZone.new()
		lz.position = lp + Vector3(0.0, 0.5, 0.0)
		add_child(lz)
		lz.setup_cylinder(3.4 if lamp_positions.size() > 1 else GameConstants.LAMP_LIGHT_RADIUS, 3.6, false, LightZone.ZoneSource.LAMP)
		light_registry.register_zone(lz)
		var sw := LampSwitch.new()
		add_child(sw)
		sw.setup(lp, lz)
		var idx := i
		sw.lit_changed.connect(func(lit: bool) -> void:
			_apply_lamp_visual(idx, lit)
			check_room_state()
		)
		lamps.append(sw)

		var bulb_pos := _anchor_pos("Lamp_Bulb_%d" % (i + 1), lp + Vector3(0.0, 2.0, 0.0))
		var omni := OmniLight3D.new()
		omni.light_color = Palette.LAMP_YELLOW
		omni.omni_range = 8.4
		omni.omni_attenuation = 1.2
		omni.shadow_enabled = (i == 0)
		omni.position = bulb_pos
		add_child(omni)
		lamp_lights.append(omni)

		var pool := MeshInstance3D.new()
		var pmesh := CylinderMesh.new()
		var rad := 1.05
		pmesh.top_radius = rad
		pmesh.bottom_radius = rad
		pmesh.height = 0.02
		pmesh.radial_segments = 24
		pool.mesh = pmesh
		var pmat := StandardMaterial3D.new()
		pmat.albedo_color = Color(Palette.LAMP_YELLOW.r, Palette.LAMP_YELLOW.g, Palette.LAMP_YELLOW.b, 0.22)
		pmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		pmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		pool.material_override = pmat
		pool.position = Vector3(lp.x, maxf(0.025, lp.y + 0.02), lp.z)
		add_child(pool)
		lamp_pools.append(pool)
		_apply_lamp_visual(i, false)

	# Flaps from standardized anchors (or v0 alias Flap_Anchor)
	flaps.clear()
	var flap_anchors := _collect_indexed_anchors("Flap_Anchor_", 3)
	if flap_anchors.is_empty():
		var fa := _diorama.find_child("Flap_Anchor", true, false) if _diorama != null else null
		if fa != null:
			flap_anchors.append(_anchor_pos("Flap_Anchor", GameConstants.FLAP_ANCHOR_POS))
	for i in flap_anchors.size():
		var suffix := "_%d" % (i + 1)
		var sl := _anchor_pos("Flap_Safe_Left" + suffix, _anchor_pos("Flap_Safe_Left", flap_anchors[i] + Vector3(-0.6, 0.05, 0.0)))
		var sr := _anchor_pos("Flap_Safe_Right" + suffix, _anchor_pos("Flap_Safe_Right", flap_anchors[i] + Vector3(2.2, 0.05, 0.0)))
		var f := FoldableFlap.new()
		add_child(f)
		f.setup(flap_anchors[i], sl, sr, light_registry, FoldableFlap.FlapState.OPEN)
		flaps.append(f)

	sticker_manager = StickerManager.new()
	add_child(sticker_manager)
	sticker_manager.setup(light_registry)

	# Player 1
	var p1 := PlayerController.new()
	add_child(p1)
	var c1 := clampi(GameSession.p1_character, 0, 3)
	p1.setup(0, c1 as PlayerController.CharacterId, LocalInputSource.new(0), _spawn_p1)
	p1.action_handler = Callable(self, "_handle_player_action")
	p1.folded_changed.connect(_on_player_folded_changed)
	p1.emoted.connect(_on_player_emoted)
	players = [p1]
	_action1_cd[0] = 0.0
	_kit_cd[0] = 0.0

	# Enemies
	enemies.clear()
	var e_spawns := _collect_indexed_anchors("Enemy_Spawn_", 4)
	if e_spawns.is_empty():
		e_spawns = _collect_indexed_anchors("Pinza_Spawn_", 4)
	if e_spawns.is_empty():
		e_spawns = [GameConstants.PINZA_SPAWN_1, GameConstants.PINZA_SPAWN_2]
	for i in e_spawns.size():
		var e_type: String = enemy_types[i % enemy_types.size()] if not enemy_types.is_empty() else "pinza"
		var sp := e_spawns[i]
		if chapter_id == 3 and i == 3:
			sp = Vector3(sp.x, maxf(sp.y, 2.02), sp.z)
		var en := _spawn_enemy(e_type, sp)
		if en != null:
			enemies.append(en)

	if has_rey_pinza_boss:
		rey_pinza = ReyPinzaBoss.new()
		add_child(rey_pinza)
		rey_pinza.setup(_anchor_pos("Boss_Anchor", Vector3(0.5, 0.05, -0.8)), light_registry)
		rey_pinza.calmed.connect(func(_b: ReyPinzaBoss) -> void: check_room_state())
		rey_pinza.line_requested.connect(func(sp: String, tx: String, tg: Node3D) -> void:
			if hud != null:
				hud.speech_bubble.show_line(sp, tx, tg, 3.2, Vector3(0.0, 2.35, 0.0))
		)
		enemies.append(rey_pinza)

	if has_abrigo_boss:
		abrigo_boss = AbrigoVacioBoss.new()
		add_child(abrigo_boss)
		abrigo_boss.setup(_anchor_pos("Boss_Anchor", Vector3(0.0, 0.05, -2.0)), lamps)
		abrigo_boss.transformed.connect(func() -> void: check_room_state())
		abrigo_boss.line_requested.connect(func(sp: String, tx: String, tg: Node3D) -> void:
			if hud != null:
				hud.speech_bubble.show_line(sp, tx, tg, 4.0, Vector3(0.0, 2.5, 0.0))
		)

	# Glowing exit bookmark (hidden until chapter clear)
	_exit_marker = Node3D.new()
	var bm := MeshInstance3D.new()
	var bmesh := BoxMesh.new()
	bmesh.size = Vector3(0.95, 1.55, 0.14)
	bm.mesh = bmesh
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Palette.SUN_GOLD
	bmat.emission_enabled = true
	bmat.emission = Palette.SOLAR_OCHRE
	bmat.emission_energy_multiplier = 1.6
	bm.material_override = bmat
	bm.position = Vector3(0.0, 0.85, 0.0)
	_exit_marker.add_child(bm)
	_exit_marker.position = _exit_pos
	_exit_marker.visible = false
	add_child(_exit_marker)

	hud = GameHud.new()
	add_child(hud)
	hud.speech_bubble.set_camera(_camera)
	hud.retry_requested.connect(restart_chapter)
	hud.toggle_p2_requested.connect(toggle_p2)
	hud.hub_requested.connect(_go_hub)
	hud.next_chapter_requested.connect(_go_next_chapter)


func _spawn_enemy(kind: String, pos: Vector3) -> Node3D:
	match kind:
		"pelusin":
			var pel := PelusinEnemy.new()
			add_child(pel)
			pel.setup(pos, light_registry, lamps)
			pel.calmed.connect(func(_e: PelusinEnemy) -> void: check_room_state())
			pel.blew_out_lamp.connect(func(_l: LampSwitch) -> void:
				if hud != null:
					hud.speech_bubble.show_line("Pelusín", UiStrings.BUBBLE_PELUSIN_BLOW, pel, 2.2)
			)
			return pel
		"nota":
			var n := NotaEnemy.new()
			add_child(n)
			n.setup(pos, light_registry)
			n.calmed.connect(func(_e: NotaEnemy) -> void: check_room_state())
			n.puddle_requested.connect(_spawn_puddle)
			return n
		"tinta":
			var ti := TintaEnemy.new()
			add_child(ti)
			ti.setup(pos, light_registry)
			ti.calmed.connect(func(_e: TintaEnemy) -> void: check_room_state())
			return ti
		"boton":
			var bo := BotonEnemy.new()
			add_child(bo)
			bo.setup(pos, light_registry)
			bo.calmed.connect(func(_e: BotonEnemy) -> void: check_room_state())
			return bo
		_:
			var pz := PinzaEnemy.new()
			add_child(pz)
			pz.setup(pos, light_registry)
			pz.calmed.connect(func(_e: PinzaEnemy) -> void: check_room_state())
			return pz


func _spawn_puddle(pos: Vector3) -> void:
	if puddles.size() >= 6:
		var old := puddles.pop_front() as StickyPuddle
		if is_instance_valid(old):
			old.erase_and_remove()
	var pd := StickyPuddle.new()
	add_child(pd)
	pd.setup(pos)
	puddles.append(pd)


func _setup_prompts_and_guide() -> void:
	for k: String in ["lamp", "flap", "revive", "exit"]:
		var pr := DiegeticPrompt.new()
		add_child(pr)
		_prompts[k] = pr

	_guide_star = MeshInstance3D.new()
	var star_mesh := SphereMesh.new()
	star_mesh.radius = 0.16
	star_mesh.height = 0.32
	_guide_star.mesh = star_mesh
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Palette.SUN_GOLD
	gm.emission_enabled = true
	gm.emission = Palette.LAMP_YELLOW
	gm.emission_energy_multiplier = 2.0
	gm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_guide_star.material_override = gm
	add_child(_guide_star)


func _update_prompts() -> void:
	if is_cleared:
		_prompts["lamp"].hide_prompt()
		_prompts["flap"].hide_prompt()
		_prompts["revive"].hide_prompt()
		_prompts["exit"].show_prompt(_exit_pos + Vector3(0.0, 2.0, 0.0), "F", UiStrings.PROMPT_EXIT)
		return
	# Lamp prompt
	var lamp_shown := false
	for l: LampSwitch in lamps:
		if not l.is_lit:
			for p: PlayerController in players:
				if is_instance_valid(p) and not p.is_folded and p.global_position.distance_to(l.global_position) <= GameConstants.INTERACT_RADIUS:
					_prompts["lamp"].show_prompt(l.global_position + Vector3(0.0, 1.35, 0.0), "F" if p.player_slot == 0 else "J", UiStrings.PROMPT_TURN_ON_LAMP)
					lamp_shown = true
					break
		if lamp_shown:
			break
	if not lamp_shown:
		_prompts["lamp"].hide_prompt()

	# Flap prompt
	var flap_shown := false
	for f: FoldableFlap in flaps:
		for p: PlayerController in players:
			if is_instance_valid(p) and not p.is_folded and f.is_actor_in_interact_range(p):
				_prompts["flap"].show_prompt(f.global_position + Vector3(0.8, 1.35, 0.0), "G" if p.player_slot == 0 else "K", UiStrings.PROMPT_FOLD_FLAP)
				flap_shown = true
				break
		if flap_shown:
			break
	if not flap_shown:
		_prompts["flap"].hide_prompt()

	# Revive prompt
	var rev_shown := false
	for t: PlayerController in players:
		if is_instance_valid(t) and t.is_folded:
			for h: PlayerController in players:
				if h != t and is_instance_valid(h) and not h.is_folded and h.global_position.distance_to(t.global_position) <= GameConstants.INTERACT_RADIUS:
					_prompts["revive"].show_prompt(t.global_position + Vector3(0.0, 1.35, 0.0), "F" if h.player_slot == 0 else "J", UiStrings.PROMPT_REVIVE)
					rev_shown = true
					break
	if not rev_shown:
		_prompts["revive"].hide_prompt()

	# Exit bookmark prompt
	if _exit_unlocked:
		_prompts["exit"].show_prompt(_exit_pos + Vector3(0.0, 2.0, 0.0), "F", UiStrings.PROMPT_EXIT)
	else:
		_prompts["exit"].hide_prompt()


func _update_guide_star() -> void:
	if _guide_star == null:
		return
	var target: Vector3 = Vector3.ZERO
	var show := false
	if _exit_unlocked:
		target = _exit_pos + Vector3(0.0, 2.15 + sin(_sim_time * 4.0) * 0.14, 0.0)
		show = true
	else:
		for l: LampSwitch in lamps:
			if not l.is_lit:
				target = l.global_position + Vector3(0.0, 1.05 + sin(_sim_time * 4.0) * 0.12, 0.0)
				show = true
				break
	_guide_star.visible = show
	if show:
		_guide_star.global_position = target
		_guide_star.rotation.y += 0.04


func _handle_player_action(player: PlayerController, cmd: InputCommand) -> void:
	if player.is_folded:
		return
	var actors_for_flap: Array[Node3D] = []
	for p: PlayerController in players:
		if is_instance_valid(p):
			actors_for_flap.append(p)
	for en: Node3D in enemies:
		if is_instance_valid(en):
			actors_for_flap.append(en)

	if cmd.action1_pressed and _action1_cd.get(player.player_slot, 0.0) <= 0.0:
		_action1_cd[player.player_slot] = GameConstants.ACTION1_COOLDOWN
		if _exit_unlocked and player.global_position.distance_to(_exit_pos) <= GameConstants.EXIT_TRIGGER_RADIUS + 0.5:
			_go_next_chapter()
			return
		var nearest_unlit := _nearest_unlit_lamp(player.global_position)
		var kind := ActionResolver.resolve_action1(player, players, nearest_unlit)
		match kind:
			ActionResolver.Action1Kind.REVIVE_ALLY:
				var ally := ActionResolver.find_nearest_folded_ally(player, players)
				if ally != null:
					ally.revive()
					_revive_dwell.erase(ally.player_slot)
			ActionResolver.Action1Kind.INTERACT_LAMP:
				if nearest_unlit != null and nearest_unlit.interact():
					AudioManager.play_sfx(&"lamp_on", 0.04, -1.0)
					player.trigger_action_pose(0.28)
					check_room_state()
			ActionResolver.Action1Kind.ATTACK:
				AudioManager.play_sfx(&"attack", 0.08, -3.0)
				player.trigger_action_pose(0.25)
				if player.rig != null:
					player.rig.trigger_squash(Vector3(1.26, 0.86, 1.0), 0.14)
				ActionResolver.perform_attack(player, enemies)

	if cmd.action2_pressed:
		var near_flap := _nearest_flap_in_range(player)
		if near_flap != null:
			near_flap.toggle(actors_for_flap)
			AudioManager.play_sfx(&"flap_fold", 0.06, -2.0)
			player.trigger_action_pose(0.25)
		elif sticker_manager != null:
			var space := get_world_3d().direct_space_state
			if player.active_sticker_type == GameConstants.STICKER_ESTRELLA:
				sticker_manager.try_stamp_bounce_star(player.player_slot, player.global_position, player.facing, space)
			else:
				sticker_manager.try_stamp_for_player(player.player_slot, player.global_position, player.facing, space)
			player.trigger_action_pose(0.24)

	if cmd.action3_pressed and _kit_cd.get(player.player_slot, 0.0) <= 0.0:
		_trigger_hero_kit(player, actors_for_flap)


func _trigger_hero_kit(player: PlayerController, actors_for_flap: Array[Node3D]) -> void:
	match player.character_id:
		PlayerController.CharacterId.PINTA:
			_replace_pinta_trail(player.player_slot)
			var trail := WatercolorTrail.new()
			add_child(trail)
			trail.setup(player.global_position, player.facing, player.player_slot)
			trails.append(trail)
			_kit_cd[player.player_slot] = GameConstants.PINTA_TRAIL_COOLDOWN
			player.trigger_action_pose(0.32)
			AudioManager.play_sfx(&"pinta_trail")
		PlayerController.CharacterId.CLIP:
			var target_flap: FoldableFlap = flaps[0] if not flaps.is_empty() else null
			var res := TetherEffect.execute_clip_tether(player, target_flap, players, actors_for_flap)
			if res != TetherEffect.TetherResult.NONE:
				_kit_cd[player.player_slot] = GameConstants.CLIP_TETHER_COOLDOWN
				player.trigger_action_pose(0.30)
				AudioManager.play_sfx(&"clip_tether")
		PlayerController.CharacterId.BORRADOR:
			player.start_roll(player.facing)
			_erase_nearby_puddles(player.global_position)
			_kit_cd[player.player_slot] = GameConstants.BORRADOR_ROLL_COOLDOWN
			AudioManager.play_sfx(&"borrador_roll")
			for en: Node3D in enemies:
				if is_instance_valid(en) and en.global_position.distance_to(player.global_position) <= 1.8:
					if en.has_method("apply_flap_stun"):
						en.call("apply_flap_stun", 1.5)
		PlayerController.CharacterId.LUPA:
			var beam := LupaBeam.new()
			add_child(beam)
			var flat := Vector3(player.facing.x, 0.0, player.facing.z)
			if flat.length_squared() < 0.001:
				flat = Vector3.RIGHT
			beam.setup(player.global_position + flat.normalized() * GameConstants.LUPA_BEAM_RANGE, light_registry)
			lupa_beams.append(beam)
			_kit_cd[player.player_slot] = GameConstants.LUPA_BEAM_COOLDOWN
			player.trigger_action_pose(0.35)
			AudioManager.play_sfx(&"lupa_beam")


func _erase_nearby_puddles(origin: Vector3) -> void:
	for pd: StickyPuddle in puddles:
		if is_instance_valid(pd) and pd.is_active():
			if pd.global_position.distance_to(origin) <= GameConstants.BORRADOR_ERASE_RADIUS:
				pd.erase_and_remove()


func _replace_pinta_trail(slot: int) -> void:
	var kept: Array[WatercolorTrail] = []
	for t: WatercolorTrail in trails:
		if is_instance_valid(t) and t.owner_slot == slot:
			t.clear_effects()
			t.queue_free()
		elif is_instance_valid(t):
			kept.append(t)
	trails = kept


func _clear_temp_effects() -> void:
	for t: WatercolorTrail in trails:
		if is_instance_valid(t):
			t.clear_effects()
			t.queue_free()
	trails.clear()
	for b: LupaBeam in lupa_beams:
		if is_instance_valid(b):
			b.clear_and_remove()
	lupa_beams.clear()
	for pd: StickyPuddle in puddles:
		if is_instance_valid(pd):
			pd.erase_and_remove()
	puddles.clear()
	if sticker_manager != null:
		sticker_manager.clear_all()


func _tick_proximity_revive(delta: float) -> void:
	for target: PlayerController in players:
		if not is_instance_valid(target) or not target.is_folded:
			_revive_dwell.erase(target.player_slot)
			continue
		var has_helper := false
		for ally: PlayerController in players:
			if ally != target and is_instance_valid(ally) and not ally.is_folded and ally.global_position.distance_to(target.global_position) <= GameConstants.INTERACT_RADIUS:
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


func _tick_exit_check() -> void:
	if not _exit_unlocked:
		return
	for p: PlayerController in players:
		if is_instance_valid(p) and not p.is_folded and p.global_position.distance_to(_exit_pos) <= GameConstants.EXIT_TRIGGER_RADIUS:
			_go_next_chapter()
			return


func _on_player_folded_changed(_p: PlayerController, _folded: bool) -> void:
	check_room_state()


func _on_player_emoted(player: PlayerController) -> void:
	_last_emote_time[player.player_slot] = _sim_time
	for other: PlayerController in players:
		if other == player or not is_instance_valid(other) or other.is_folded:
			continue
		var other_t: float = float(_last_emote_time.get(other.player_slot, -10.0))
		if _sim_time - other_t <= GameConstants.HIGH_FIVE_WINDOW and player.global_position.distance_to(other.global_position) <= GameConstants.HIGH_FIVE_RADIUS:
			_show_toast(UiStrings.HIGH_FIVE_TOAST, 1.4)
			break


func _fire_intro_bubble() -> void:
	if hud == null or players.is_empty():
		return
	match chapter_id:
		1:
			hud.speech_bubble.show_line(AssetManifest.hero_name(int(players[0].character_id)), UiStrings.BUBBLE_CAP1_START, players[0], 3.8, Vector3(-0.2, 2.15, 0.0))
		2:
			if rey_pinza != null:
				hud.speech_bubble.show_line(UiStrings.BOSS_PINZA_NAME, UiStrings.BUBBLE_CAP2_START, rey_pinza, 3.8, Vector3(0.0, 2.65, 0.0))
		3:
			hud.speech_bubble.show_line(AssetManifest.hero_name(int(players[0].character_id)), UiStrings.BUBBLE_CAP3_START, players[0], 4.0, Vector3(-0.2, 2.15, 0.0))
		4:
			if abrigo_boss != null:
				hud.speech_bubble.show_line(UiStrings.BOSS_ABRIGO_NAME, UiStrings.BUBBLE_CAP4_START, abrigo_boss, 4.2, Vector3(0.0, 2.85, 0.0))


func _nearest_unlit_lamp(pos: Vector3) -> LampSwitch:
	var best: LampSwitch = null
	var best_d := GameConstants.INTERACT_RADIUS
	for l: LampSwitch in lamps:
		if is_instance_valid(l) and not l.is_lit:
			var d := pos.distance_to(l.global_position)
			if d <= best_d:
				best_d = d
				best = l
	return best


func _nearest_flap_in_range(player: PlayerController) -> FoldableFlap:
	for f: FoldableFlap in flaps:
		if is_instance_valid(f) and f.is_actor_in_interact_range(player):
			return f
	return null


func _apply_lamp_visual(idx: int, lit: bool) -> void:
	if idx < lamp_lights.size() and is_instance_valid(lamp_lights[idx]):
		lamp_lights[idx].light_energy = 5.4 if lit else 0.35
	if idx < lamp_pools.size() and is_instance_valid(lamp_pools[idx]):
		lamp_pools[idx].visible = lit


func _collect_indexed_anchors(prefix: String, max_count: int) -> Array[Vector3]:
	var out: Array[Vector3] = []
	if _diorama == null:
		return out
	for i in range(1, max_count + 1):
		var name_try := prefix + str(i)
		var n := _diorama.find_child(name_try, true, false) as Node3D
		if n != null:
			out.append(n.global_position if n.is_inside_tree() else n.position)
	return out


func _anchor_pos(node_name: String, fallback: Vector3) -> Vector3:
	if _diorama == null:
		return fallback
	var n := _diorama.find_child(node_name, true, false) as Node3D
	if n == null:
		return fallback
	return n.global_position if n.is_inside_tree() else n.position


func _count_lit_lamps() -> int:
	var c := 0
	for l: LampSwitch in lamps:
		if is_instance_valid(l) and l.is_lit:
			c += 1
	return c


func _count_calmed_enemies() -> int:
	var c := 0
	for e: Node3D in enemies:
		if is_instance_valid(e) and int(e.get("state")) == 2:
			c += 1
	return c


func abr_boss_active() -> bool:
	return has_abrigo_boss and abrigo_boss != null and is_instance_valid(abrigo_boss)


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


func _show_toast(text: String, duration: float) -> void:
	_toast_text = text
	_toast_timer = duration


func _current_objective() -> String:
	if _exit_unlocked:
		return UiStrings.OBJ_EXIT_READY
	if has_abrigo_boss:
		return "%s (%d/%d)" % [UiStrings.OBJ_BOSS_ABRIGO, _count_lit_lamps(), lamps.size()]
	if has_rey_pinza_boss:
		return UiStrings.OBJ_BOSS_PINZA
	return "%s · %s" % [
		UiStrings.LAMPS_COUNT_FMT % [_count_lit_lamps(), lamps.size()],
		UiStrings.TRICKS_STATUS_FMT % [_count_calmed_enemies(), enemies.size()],
	]


func _go_hub() -> void:
	AudioManager.play_sfx(&"page_turn")
	get_tree().change_scene_to_file("res://scenes/hub_desk.tscn")


func _go_next_chapter() -> void:
	AudioManager.play_sfx(&"page_turn")
	if chapter_id >= 4:
		get_tree().change_scene_to_file("res://scenes/finale_screen.tscn")
	else:
		GameSession.current_chapter = chapter_id + 1
		get_tree().change_scene_to_file(AssetManifest.get_chapter_scene_path(chapter_id + 1))


func _push_hud_state() -> void:
	if hud == null:
		return
	var p1 := players[0] if players.size() > 0 else null
	var p2 := players[1] if players.size() > 1 else null
	var b_name := ""
	var b_cur := 0
	var b_max := 1
	if has_rey_pinza_boss and rey_pinza != null and rey_pinza.state != ReyPinzaBoss.State.CALMED:
		b_name = UiStrings.BOSS_PINZA_NAME
		b_cur = rey_pinza.remaining_clips
		b_max = rey_pinza.max_clips
	elif has_abrigo_boss and abrigo_boss != null and abrigo_boss.state != AbrigoVacioBoss.State.REVEALED:
		b_name = UiStrings.BOSS_ABRIGO_NAME
		b_cur = _count_lit_lamps()
		b_max = maxi(1, lamps.size())
	hud.update_state({
		"p1_char": int(p1.character_id) if is_instance_valid(p1) else 0,
		"p1_folds": p1.folds if is_instance_valid(p1) else 0,
		"p1_sticker_type": p1.active_sticker_type if is_instance_valid(p1) else 0,
		"p1_sticker_cd": sticker_manager.get_cooldown_remaining(0) if sticker_manager != null else 0.0,
		"p1_kit_cd": float(_kit_cd.get(0, 0.0)),
		"p2_active": p2_active and is_instance_valid(p2),
		"p2_char": int(p2.character_id) if is_instance_valid(p2) else 1,
		"p2_folds": p2.folds if is_instance_valid(p2) else GameConstants.MAX_FOLDS,
		"p2_sticker_type": p2.active_sticker_type if is_instance_valid(p2) else 0,
		"p2_sticker_cd": sticker_manager.get_cooldown_remaining(1) if sticker_manager != null else 0.0,
		"p2_kit_cd": float(_kit_cd.get(1, 0.0)),
		"objective": _current_objective(),
		"boss_name": b_name,
		"boss_cur": b_cur,
		"boss_max": b_max,
		"wiped": _wipe_timer > 0.0,
		"toast_text": _toast_text,
		"show_victory": is_cleared,
		"victory_title": UiStrings.VICTORY_TITLE,
		"victory_sub": UiStrings.POSTCARD_TITLES[clampi(chapter_id - 1, 0, 3)],
	})

extends RefCounted

var root: Window
var tree: SceneTree


func _make_floor(parent: Node) -> void:
	var body := StaticBody3D.new()
	body.collision_layer = GameConstants.LAYER_WORLD
	body.collision_mask = 0
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(16.0, 0.4, 10.0)
	cs.shape = box
	body.add_child(cs)
	parent.add_child(body)
	body.global_position = Vector3(0.0, -0.2, 0.0)


func test_four_heroes_kits_and_bounce_star(t: TestAssert) -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	_make_floor(stage)
	var reg := LightZoneRegistry.new()
	stage.add_child(reg)
	var mgr := StickerManager.new()
	stage.add_child(mgr)
	mgr.setup(reg)

	var borrador := PlayerController.new()
	stage.add_child(borrador)
	borrador.setup(0, PlayerController.CharacterId.BORRADOR, ScriptedInputSource.new(), Vector3.ZERO)
	borrador.start_roll(Vector3.RIGHT, 0.34)
	t.is_true(borrador.is_rolling())
	t.is_true(borrador.is_invulnerable(), "Borrador roll must grant invulnerability")

	var lupa_beam := LupaBeam.new()
	stage.add_child(lupa_beam)
	lupa_beam.setup(Vector3(1.5, 0.05, 0.0), reg)
	t.is_true(reg.is_point_lit(Vector3(1.5, 0.5, 0.0)), "LupaBeam lights analytical zone")

	var puddle := StickyPuddle.new()
	stage.add_child(puddle)
	puddle.setup(Vector3(0.0, 0.02, 0.0))
	var players: Array[PlayerController] = [borrador]
	borrador.global_position = Vector3(0.0, 0.05, 0.0)
	puddle.tick(0.05, players)
	t.near(borrador.speed_multiplier, GameConstants.PUDDLE_SLOW, 0.02)
	puddle.erase_and_remove()
	t.near(borrador.speed_multiplier, 1.0, 0.02, "erased puddle restores speed")

	var star := BounceStar.new()
	stage.add_child(star)
	star.setup(Vector3(3.0, 0.02, 0.0))
	borrador.global_position = Vector3(3.0, 0.05, 0.0)
	star.tick(0.05, players, [])
	t.near(borrador.velocity.y, GameConstants.BOUNCE_VELOCITY, 0.1, "BounceStar launches hero upward")

	t.eq(borrador.cycle_sticker(), GameConstants.STICKER_ESTRELLA)
	t.eq(borrador.cycle_sticker(), GameConstants.STICKER_SOL)
	lupa_beam.clear_and_remove()
	stage.free()


func test_pelusin_nota_tinta_boton_behaviors(t: TestAssert) -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	_make_floor(stage)
	var reg := LightZoneRegistry.new()
	stage.add_child(reg)
	var lz := LightZone.new()
	lz.position = Vector3(-4.0, 1.0, 0.0)
	stage.add_child(lz)
	lz.setup_cylinder(1.0, 2.0, false, LightZone.ZoneSource.LAMP)
	var lamp := LampSwitch.new()
	stage.add_child(lamp)
	lamp.setup(Vector3(0.0, 0.05, 0.0), lz)
	lamp.interact()
	t.is_true(lamp.is_lit)
	var lamps: Array[LampSwitch] = [lamp]

	var pel := PelusinEnemy.new()
	stage.add_child(pel)
	pel.setup(Vector3(0.6, 0.05, 0.0), reg, lamps)
	await tree.physics_frame
	await tree.physics_frame
	for _i in 65:
		pel.step_ai(1.0 / 60.0, [])
	t.is_false(lamp.is_lit, "Pelusin blows out nearby lit lamp when in shadow")
	pel.apply_flap_stun(2.0)
	t.is_true(pel.receive_artisanal_hit(Vector3.RIGHT))
	t.is_true(pel.receive_artisanal_hit(Vector3.RIGHT))
	t.eq(pel.state, PelusinEnemy.State.CALMED)

	var nota := NotaEnemy.new()
	stage.add_child(nota)
	nota.setup(Vector3(2.0, 0.05, 0.0), reg)
	nota.apply_flap_stun(2.0)
	t.is_true(nota.receive_artisanal_hit(Vector3.RIGHT))
	t.is_true(nota.receive_artisanal_hit(Vector3.RIGHT))
	t.eq(nota.state, NotaEnemy.State.CALMED)

	var tinta := TintaEnemy.new()
	stage.add_child(tinta)
	tinta.setup(Vector3(3.0, 0.05, 0.0), reg)
	tinta.apply_flap_stun(2.0)
	t.is_true(tinta.receive_artisanal_hit(Vector3.RIGHT))
	t.eq(tinta.state, TintaEnemy.State.CALMED)

	var boton := BotonEnemy.new()
	stage.add_child(boton)
	boton.setup(Vector3(4.0, 0.05, 0.0), reg)
	boton.apply_flap_stun(2.0)
	t.is_true(boton.receive_artisanal_hit(Vector3.RIGHT))
	t.is_true(boton.receive_artisanal_hit(Vector3.RIGHT))
	t.eq(boton.state, BotonEnemy.State.CALMED)
	stage.free()


func test_rey_pinza_and_abrigo_vacio_boss_loops(t: TestAssert) -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	_make_floor(stage)
	var reg := LightZoneRegistry.new()
	stage.add_child(reg)

	var king := ReyPinzaBoss.new()
	stage.add_child(king)
	king.setup(Vector3(0.0, 0.05, 0.0), reg)
	t.is_false(king.receive_artisanal_hit(Vector3.RIGHT), "Rey Pinza armored in shadow")
	king.apply_flap_stun(2.0)
	await tree.physics_frame
	for _hit in GameConstants.REY_PINZA_MAX_BROCHES:
		t.is_true(king.receive_artisanal_hit(Vector3.RIGHT))
		for _s in 36:
			king.step_ai(1.0 / 60.0, [])
		if king.state != ReyPinzaBoss.State.CALMED:
			king.apply_flap_stun(2.0)
	t.eq(king.state, ReyPinzaBoss.State.CALMED)

	var lamps: Array[LampSwitch] = []
	for i in 4:
		var lz := LightZone.new()
		stage.add_child(lz)
		lz.setup_cylinder(1.5, 2.0, false, LightZone.ZoneSource.LAMP)
		var l := LampSwitch.new()
		stage.add_child(l)
		l.setup(Vector3(float(i) * 2.0 - 3.0, 0.05, 0.0), lz)
		lamps.append(l)

	var abrigo := AbrigoVacioBoss.new()
	stage.add_child(abrigo)
	abrigo.setup(Vector3(0.0, 0.05, -2.0), lamps)
	lamps[0].interact()
	lamps[1].interact()
	abrigo.step_boss(1.0 / 60.0, [])
	t.eq(abrigo.state, AbrigoVacioBoss.State.AWAKENING, "2 lamps awaken El Abrigo Vacio")
	lamps[2].interact()
	lamps[3].interact()
	abrigo.step_boss(1.0 / 60.0, [])
	t.eq(abrigo.state, AbrigoVacioBoss.State.REVEALED, "4 lit lamps reveal cozy sweater")
	stage.free()


func test_game_session_progression_and_save_roundtrip(t: TestAssert) -> void:
	var tmp_save := "user://test_sofa_save.json"
	GameSession.reset_new_adventure(false)
	t.is_true(GameSession.is_chapter_unlocked(1))
	t.is_false(GameSession.is_chapter_unlocked(2))
	GameSession.complete_chapter(1, false)
	t.is_true(GameSession.is_chapter_unlocked(2))
	t.is_true(GameSession.is_postcard_unlocked(1))
	GameSession.p1_character = 2
	GameSession.save_to_disk(tmp_save)
	GameSession.reset_new_adventure(false)
	t.eq(GameSession.unlocked_chapters, 1)
	GameSession.load_from_disk(tmp_save)
	t.eq(GameSession.unlocked_chapters, 2)
	t.eq(GameSession.p1_character, 2)
	if FileAccess.file_exists(tmp_save):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_save))
	GameSession.reset_new_adventure(false)


func test_all_v1_scenes_load_cleanly(t: TestAssert) -> void:
	for path: String in [
		"res://scenes/title_screen.tscn",
		"res://scenes/story_intro.tscn",
		"res://scenes/hub_desk.tscn",
		"res://scenes/postcard_album.tscn",
		"res://scenes/finale_screen.tscn",
		"res://scenes/chapters/chapter_1_mesita.tscn",
		"res://scenes/chapters/chapter_2_calcetines.tscn",
		"res://scenes/chapters/chapter_3_cojines.tscn",
		"res://scenes/chapters/chapter_4_ventana.tscn",
	]:
		var packed := load(path) as PackedScene
		t.is_true(packed != null, "scene failed to load: " + path)


func test_asset_manifest_has_zero_missing_assets(t: TestAssert) -> void:
	var missing := AssetManifest.missing_art_and_audio()
	t.eq(missing.size(), 0, "missing assets: " + ", ".join(missing))

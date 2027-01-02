extends RefCounted
## Verifies UI layout stays in-bounds at 1280x720 and ultrawide 1536x720,
## and confirms initial gamepad focus exists on menus and modals.


func run_suite(t: SceneTree) -> bool:
	var sizes: Array[Vector2i] = [Vector2i(1280, 720), Vector2i(1536, 720)]
	for sz in sizes:
		# Main Menu focus & bounds check
		var vp := SubViewport.new()
		vp.size = sz
		t.root.add_child(vp)
		var menu_scene: PackedScene = load("res://scenes/main_menu.tscn") as PackedScene
		var menu: Node = menu_scene.instantiate()
		vp.add_child(menu)
		await t.process_frame
		await t.process_frame
		await t.process_frame
		t.assert_true(vp.gui_get_focus_owner() != null, "main_menu has gamepad focus at %s" % str(sz))
		var menu_root := menu.find_child("MenuRoot", true, false) as Control
		if menu_root != null:
			_check_bounds(t, menu_root, sz, "main_menu")
		vp.queue_free()
		await t.process_frame

		# Codex Intro focus & bounds check
		var vp2 := SubViewport.new()
		vp2.size = sz
		t.root.add_child(vp2)
		var codex_scene: PackedScene = load("res://scenes/codex_intro.tscn") as PackedScene
		var codex: Control = codex_scene.instantiate() as Control
		vp2.add_child(codex)
		await t.process_frame
		await t.process_frame
		await t.process_frame
		t.assert_true(vp2.gui_get_focus_owner() != null, "codex_intro has gamepad focus at %s" % str(sz))
		_check_bounds(t, codex, sz, "codex_intro")
		vp2.queue_free()
		await t.process_frame

	# Combat HUD sanity check
	var vp3 := SubViewport.new()
	vp3.size = Vector2i(1280, 720)
	t.root.add_child(vp3)
	var hud := CombatHUD.new()
	vp3.add_child(hud)
	await t.process_frame
	hud.set_hero("nilo", "Nilo", "Sobrecarga Solar", "", "")
	hud.update_vitals(2, 3, 1, 3)
	hud.update_currencies(25, 10)
	hud.update_ult(100.0, 100.0)
	hud.set_prompt("[F] Abrir Cofre · 15 Oro")
	hud.show_boss_bar("El Hombre Vacío", 0.65)
	hud.show_boss_whisper("…Tus recuerdos pesan.")
	hud.update_weapons([{"id": "pistola_chispa", "tier": 1}, {"id": "escopeta_cobre", "tier": 2}], 1)
	await t.process_frame
	var hud_root := hud.find_child("HUDRoot", true, false) as Control
	t.assert_true(hud_root != null, "HUDRoot created")
	if hud_root != null:
		_check_bounds(t, hud_root, Vector2i(1280, 720), "combat_hud")
	vp3.queue_free()
	await t.process_frame

	return true


func _check_bounds(t: SceneTree, root_ctrl: Control, vp_size: Vector2i, label: String) -> void:
	var screen := Rect2(Vector2(-2, -2), Vector2(vp_size) + Vector2(4, 4))
	var offscreen: int = 0
	for node in root_ctrl.find_children("*", "Button", true, false):
		var c := node as Control
		if c.is_visible_in_tree() and not screen.encloses(c.get_global_rect()):
			offscreen += 1
			push_error("OFFSCREEN button %s in %s at %s: %s" % [c.name, label, str(vp_size), str(c.get_global_rect())])
	t.assert_eq(offscreen, 0, "%s buttons inside %s" % [label, str(vp_size)])

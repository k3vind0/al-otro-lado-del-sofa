extends RefCounted

var root: Window
var tree: SceneTree


func test_palette_has_no_pure_black(t: TestAssert) -> void:
	for color: Color in Palette.all_colors():
		t.is_false(
			color.r == 0.0 and color.g == 0.0 and color.b == 0.0,
			"pure black forbidden: %s" % color.to_html()
		)


func test_input_map_binds_p1_and_p2_keyboard_and_gamepads(t: TestAssert) -> void:
	InputMapSetup.ensure_default_bindings()
	t.is_true(InputMap.has_action("p0_jump"))
	t.is_true(InputMap.has_action("p1_jump"))
	t.is_true(InputMap.has_action("p2_action1"))
	t.is_true(InputMap.has_action("p3_emote"))
	t.is_true(InputMapSetup.has_key_binding("p0_action1", KEY_F))
	t.is_true(InputMapSetup.has_key_binding("p0_action2", KEY_G))
	t.is_true(InputMapSetup.has_key_binding("p0_action3", KEY_E))
	t.is_true(InputMapSetup.has_key_binding("p0_emote", KEY_Q))
	t.is_true(InputMapSetup.has_key_binding("p1_action1", KEY_J))
	t.is_true(InputMapSetup.has_key_binding("p1_action2", KEY_K))
	t.is_true(InputMapSetup.has_key_binding("p1_action3", KEY_L))
	t.is_true(InputMapSetup.has_key_binding("p1_emote", KEY_I))


func test_p2_jump_requires_right_shift_location(t: TestAssert) -> void:
	InputMapSetup.ensure_default_bindings()
	var right_ev := InputEventKey.new()
	right_ev.physical_keycode = KEY_SHIFT
	right_ev.location = KEY_LOCATION_RIGHT
	var left_ev := InputEventKey.new()
	left_ev.physical_keycode = KEY_SHIFT
	left_ev.location = KEY_LOCATION_LEFT
	t.is_true(InputMap.action_has_event("p1_jump", right_ev), "Right Shift must trigger p1_jump")
	t.is_false(InputMap.action_has_event("p1_jump", left_ev), "Left Shift must NOT trigger p1_jump")


func test_scripted_input_source_normalizes_diagonal(t: TestAssert) -> void:
	var src := ScriptedInputSource.new()
	var cmd := InputCommand.new()
	cmd.move = Vector2(1.0, 1.0)
	cmd.jump_pressed = true
	src.push_command(cmd)
	var out: InputCommand = src.sample()
	t.near(out.move.length(), 1.0, 0.001)
	t.is_true(out.jump_pressed)
	t.is_false(src.sample().jump_pressed, "command queue drains after sample")

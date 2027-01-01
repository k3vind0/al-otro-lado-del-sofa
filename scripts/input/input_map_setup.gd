class_name InputMapSetup
extends RefCounted

const SUFFIXES: Array[String] = [
	"move_left",
	"move_right",
	"move_up",
	"move_down",
	"jump",
	"action1",
	"action2",
	"action3",
	"emote",
]

const JOY_DEADZONE: float = 0.25


static func action_name(slot: int, suffix: String) -> String:
	return "p%d_%s" % [slot, suffix]


static func ensure_default_bindings() -> void:
	for slot in 4:
		for suffix: String in SUFFIXES:
			var act := action_name(slot, suffix)
			if not InputMap.has_action(act):
				InputMap.add_action(act, JOY_DEADZONE)
		_bind_gamepad(slot)

	# P1 keyboard (slot 0): WASD + Space + F/G/E + Q
	_add_key_once(action_name(0, "move_left"), KEY_A)
	_add_key_once(action_name(0, "move_right"), KEY_D)
	_add_key_once(action_name(0, "move_up"), KEY_W)
	_add_key_once(action_name(0, "move_down"), KEY_S)
	_add_key_once(action_name(0, "jump"), KEY_SPACE)
	_add_key_once(action_name(0, "action1"), KEY_F)
	_add_key_once(action_name(0, "action2"), KEY_G)
	_add_key_once(action_name(0, "action3"), KEY_E)
	_add_key_once(action_name(0, "emote"), KEY_Q)

	# P2 keyboard (slot 1): Arrows + Right Shift + J/K/L + I
	_add_key_once(action_name(1, "move_left"), KEY_LEFT)
	_add_key_once(action_name(1, "move_right"), KEY_RIGHT)
	_add_key_once(action_name(1, "move_up"), KEY_UP)
	_add_key_once(action_name(1, "move_down"), KEY_DOWN)
	_add_key_once(action_name(1, "jump"), KEY_SHIFT, KEY_LOCATION_RIGHT)
	_add_key_once(action_name(1, "action1"), KEY_J)
	_add_key_once(action_name(1, "action2"), KEY_K)
	_add_key_once(action_name(1, "action3"), KEY_L)
	_add_key_once(action_name(1, "emote"), KEY_I)


static func has_key_binding(action: String, keycode: Key, location: KeyLocation = KEY_LOCATION_UNSPECIFIED) -> bool:
	if not InputMap.has_action(action):
		return false
	for ev: InputEvent in InputMap.action_get_events(action):
		if ev is InputEventKey:
			var key_ev := ev as InputEventKey
			if key_ev.physical_keycode == keycode and (location == KEY_LOCATION_UNSPECIFIED or key_ev.location == location):
				return true
	return false


static func _add_key_once(action: String, keycode: Key, location: KeyLocation = KEY_LOCATION_UNSPECIFIED) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = keycode
	ev.location = location
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)


static func _bind_gamepad(slot: int) -> void:
	_add_joy_axis_once(action_name(slot, "move_left"), slot, JOY_AXIS_LEFT_X, -1.0)
	_add_joy_axis_once(action_name(slot, "move_right"), slot, JOY_AXIS_LEFT_X, 1.0)
	_add_joy_axis_once(action_name(slot, "move_up"), slot, JOY_AXIS_LEFT_Y, -1.0)
	_add_joy_axis_once(action_name(slot, "move_down"), slot, JOY_AXIS_LEFT_Y, 1.0)

	_add_joy_button_once(action_name(slot, "move_left"), slot, JOY_BUTTON_DPAD_LEFT)
	_add_joy_button_once(action_name(slot, "move_right"), slot, JOY_BUTTON_DPAD_RIGHT)
	_add_joy_button_once(action_name(slot, "move_up"), slot, JOY_BUTTON_DPAD_UP)
	_add_joy_button_once(action_name(slot, "move_down"), slot, JOY_BUTTON_DPAD_DOWN)

	_add_joy_button_once(action_name(slot, "jump"), slot, JOY_BUTTON_A)
	_add_joy_button_once(action_name(slot, "action1"), slot, JOY_BUTTON_X)
	_add_joy_button_once(action_name(slot, "action2"), slot, JOY_BUTTON_Y)
	_add_joy_button_once(action_name(slot, "action3"), slot, JOY_BUTTON_B)
	_add_joy_button_once(action_name(slot, "emote"), slot, JOY_BUTTON_LEFT_SHOULDER)
	_add_joy_button_once(action_name(slot, "emote"), slot, JOY_BUTTON_RIGHT_SHOULDER)


static func _add_joy_axis_once(action: String, device: int, axis: JoyAxis, axis_value: float) -> void:
	var ev := InputEventJoypadMotion.new()
	ev.device = device
	ev.axis = axis
	ev.axis_value = axis_value
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)


static func _add_joy_button_once(action: String, device: int, button_index: JoyButton) -> void:
	var ev := InputEventJoypadButton.new()
	ev.device = device
	ev.button_index = button_index
	if not InputMap.action_has_event(action, ev):
		InputMap.action_add_event(action, ev)

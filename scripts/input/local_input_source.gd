class_name LocalInputSource
extends PlayerInputSource

var _slot: int = 0


func _init(slot: int = 0) -> void:
	_slot = slot
	InputMapSetup.ensure_default_bindings()


func sample() -> InputCommand:
	var cmd := InputCommand.new()
	var left := InputMapSetup.action_name(_slot, "move_left")
	var right := InputMapSetup.action_name(_slot, "move_right")
	var up := InputMapSetup.action_name(_slot, "move_up")
	var down := InputMapSetup.action_name(_slot, "move_down")
	cmd.move = Input.get_vector(left, right, up, down).limit_length(1.0)
	cmd.jump_pressed = Input.is_action_just_pressed(InputMapSetup.action_name(_slot, "jump"))
	cmd.action1_pressed = Input.is_action_just_pressed(InputMapSetup.action_name(_slot, "action1"))
	cmd.action2_pressed = Input.is_action_just_pressed(InputMapSetup.action_name(_slot, "action2"))
	cmd.action3_pressed = Input.is_action_just_pressed(InputMapSetup.action_name(_slot, "action3"))
	cmd.emote_pressed = Input.is_action_just_pressed(InputMapSetup.action_name(_slot, "emote"))
	return cmd

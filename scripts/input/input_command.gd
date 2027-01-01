class_name InputCommand
extends RefCounted

var move: Vector2 = Vector2.ZERO
var jump_pressed: bool = false
var action1_pressed: bool = false
var action2_pressed: bool = false
var action3_pressed: bool = false
var emote_pressed: bool = false


func reset() -> void:
	move = Vector2.ZERO
	jump_pressed = false
	action1_pressed = false
	action2_pressed = false
	action3_pressed = false
	emote_pressed = false


func duplicate_normalized() -> InputCommand:
	var copy := InputCommand.new()
	copy.move = move.limit_length(1.0)
	copy.jump_pressed = jump_pressed
	copy.action1_pressed = action1_pressed
	copy.action2_pressed = action2_pressed
	copy.action3_pressed = action3_pressed
	copy.emote_pressed = emote_pressed
	return copy

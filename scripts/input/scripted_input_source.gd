class_name ScriptedInputSource
extends PlayerInputSource

var _queue: Array[InputCommand] = []


func push_command(cmd: InputCommand) -> void:
	_queue.append(cmd.duplicate_normalized())


func clear() -> void:
	_queue.clear()


func sample() -> InputCommand:
	if _queue.is_empty():
		return InputCommand.new()
	var next_cmd: InputCommand = _queue.pop_front()
	return next_cmd.duplicate_normalized()

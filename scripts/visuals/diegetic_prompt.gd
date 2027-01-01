class_name DiegeticPrompt
extends Node3D

var _label: Label3D
var _phase: float = 0.0
var _base_y: float = 0.0


func _init() -> void:
	_label = Label3D.new()
	_label.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	_label.no_depth_test = true
	_label.font_size = 26
	_label.pixel_size = 0.0085
	_label.modulate = Palette.CREAM_PAPER
	_label.outline_modulate = Palette.SOFT_INDIGO.darkened(0.28)
	_label.outline_size = 10
	_label.render_priority = 10
	add_child(_label)
	visible = false


func show_prompt(world_pos: Vector3, key_text: String, verb: String) -> void:
	_label.text = "[%s] %s" % [key_text, verb]
	_base_y = world_pos.y
	if is_inside_tree():
		global_position = world_pos
	else:
		position = world_pos
	visible = true


func hide_prompt() -> void:
	visible = false


func _process(delta: float) -> void:
	if not visible:
		return
	_phase += delta * 4.5
	var bob := sin(_phase) * 0.06
	if is_inside_tree():
		global_position.y = _base_y + bob
	else:
		position.y = _base_y + bob

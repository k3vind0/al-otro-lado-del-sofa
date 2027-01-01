class_name SpeechBubbleOverlay
extends Control

var _panel: PanelContainer
var _speaker_lbl: Label
var _text_lbl: Label
var _target_node: Node3D = null
var _world_offset: Vector3 = Vector3(0.0, 1.55, 0.0)
var _timer: float = 0.0
var _camera: Camera3D = null


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel = PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.96)
	sb.border_color = Palette.TERRACOTTA
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(14)
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	sb.shadow_color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.25)
	sb.shadow_size = 6
	_panel.add_theme_stylebox_override("panel", sb)
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.visible = false

	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 2)
	var ink := Palette.SOFT_INDIGO.darkened(0.24)
	_speaker_lbl = Label.new()
	_speaker_lbl.add_theme_font_size_override("font_size", 12)
	_speaker_lbl.add_theme_color_override("font_color", Palette.TERRACOTTA)
	_text_lbl = Label.new()
	_text_lbl.add_theme_font_size_override("font_size", 14)
	_text_lbl.add_theme_color_override("font_color", ink)
	_text_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_text_lbl.custom_minimum_size = Vector2(210, 0)
	vb.add_child(_speaker_lbl)
	vb.add_child(_text_lbl)
	_panel.add_child(vb)
	add_child(_panel)


func set_camera(cam: Camera3D) -> void:
	_camera = cam


func show_line(speaker: String, text: String, target: Node3D, duration: float = 3.6, offset: Vector3 = Vector3(0.0, 1.55, 0.0)) -> void:
	_speaker_lbl.text = speaker
	_text_lbl.text = text
	_target_node = target
	_world_offset = offset
	_timer = duration
	_panel.visible = true
	AudioManager.play_sfx(&"dialogue_blip", 0.10, -5.0)
	_reposition()


func hide_bubble() -> void:
	_timer = 0.0
	_panel.visible = false
	_target_node = null


func is_showing() -> bool:
	return _panel.visible


func _process(delta: float) -> void:
	if not _panel.visible:
		return
	_timer -= delta
	if _timer <= 0.0:
		hide_bubble()
		return
	_reposition()


func _reposition() -> void:
	var vp := get_viewport_rect().size
	var pos := Vector2(vp.x * 0.5 - 125.0, 92.0)
	if _camera != null and _target_node != null and is_instance_valid(_target_node) and _target_node.is_inside_tree():
		var world_pt := _target_node.global_position + _world_offset
		if not _camera.is_position_behind(world_pt):
			var screen_pt := _camera.unproject_position(world_pt)
			var size := _panel.size
			if size.x < 10.0:
				size = Vector2(240.0, 68.0)
			pos = Vector2(screen_pt.x - size.x * 0.5, screen_pt.y - size.y - 12.0)
			pos.x = clampf(pos.x, 18.0, maxf(18.0, vp.x - size.x - 18.0))
			pos.y = clampf(pos.y, 76.0, maxf(76.0, vp.y - size.y - 24.0))
	_panel.position = pos

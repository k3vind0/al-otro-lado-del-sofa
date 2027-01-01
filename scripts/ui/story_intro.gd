extends Control

const SLIDE_KEYS: Array[String] = ["intro_1", "intro_2", "intro_3"]

var _index: int = 0
var _art: TextureRect
var _line1: Label
var _line2: Label
var _dots: Label
var _next_btn: Button


func _ready() -> void:
	AudioManager.play_bgm(&"hub", 0.9, -6.0)
	_build_ui()
	_show_slide(0)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var k := event as InputEventKey
		if k.pressed and not k.echo:
			if k.physical_keycode in [KEY_SPACE, KEY_ENTER, KEY_F]:
				_advance()
			elif k.physical_keycode == KEY_ESCAPE:
				_go_hub()


func _build_ui() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Palette.SOFT_INDIGO
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	_art = TextureRect.new()
	_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_art.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_art)

	var ink := Palette.SOFT_INDIGO.darkened(0.24)
	var caption := PanelContainer.new()
	caption.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	caption.offset_bottom = -18
	caption.offset_top = -126
	caption.offset_left = -435
	caption.offset_right = 435
	caption.add_theme_stylebox_override("panel", _paper_style(Color(Palette.CREAM_PAPER.r, Palette.CREAM_PAPER.g, Palette.CREAM_PAPER.b, 0.93), Palette.HONEY))
	add_child(caption)

	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 6)
	caption.add_child(vb)

	_line1 = _make_label(17, ink)
	_line2 = _make_label(16, Palette.TERRACOTTA)
	vb.add_child(_line1)
	vb.add_child(_line2)

	var nav := HBoxContainer.new()
	nav.alignment = BoxContainer.ALIGNMENT_CENTER
	nav.add_theme_constant_override("separation", 22)
	var skip_btn := _make_btn(UiStrings.BTN_SKIP, Palette.CREAM_PAPER, ink)
	skip_btn.pressed.connect(_go_hub)
	_dots = _make_label(15, Palette.KRAFT_DARK)
	_dots.autowrap_mode = TextServer.AUTOWRAP_OFF
	_dots.custom_minimum_size = Vector2(76, 0)
	_next_btn = _make_btn(UiStrings.BTN_NEXT, Palette.HONEY, ink)
	_next_btn.pressed.connect(_advance)
	nav.add_child(skip_btn)
	nav.add_child(_dots)
	nav.add_child(_next_btn)
	vb.add_child(nav)


func _show_slide(idx: int) -> void:
	_index = idx
	_art.texture = AssetManifest.get_story_texture(SLIDE_KEYS[idx])
	var lines: Array = UiStrings.INTRO_SLIDES[idx]
	_line1.text = str(lines[0])
	_line2.text = str(lines[1])
	var dot_str := ""
	for i in 3:
		dot_str += "● " if i == idx else "○ "
	_dots.text = dot_str.strip_edges()
	_next_btn.text = UiStrings.BTN_PLAY_CHAPTER if idx == 2 else UiStrings.BTN_NEXT


func _advance() -> void:
	AudioManager.play_sfx(&"page_turn")
	if _index < 2:
		_show_slide(_index + 1)
	else:
		_go_hub()


func _go_hub() -> void:
	GameSession.has_seen_intro = true
	GameSession.save_to_disk()
	get_tree().change_scene_to_file("res://scenes/hub_desk.tscn")


func _make_label(size: int, color: Color) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


func _make_btn(text: String, fill: Color, ink: Color) -> Button:
	var btn := Button.new()
	btn.text = text
	btn.add_theme_font_size_override("font_size", 14)
	btn.add_theme_stylebox_override("normal", _paper_style(fill, Palette.KRAFT_DARK))
	btn.add_theme_stylebox_override("hover", _paper_style(Palette.LAMP_YELLOW, Palette.TERRACOTTA))
	btn.add_theme_color_override("font_color", ink)
	btn.add_theme_color_override("font_hover_color", ink)
	return btn


func _paper_style(fill: Color, border: Color) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = fill
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	return sb

class_name MinimapHud
extends Control
## Sleek translucent dark-parchment / hammered-bronze Soul Knight-style Minimap
## for the top-right corner of the combat HUD.
##
## Room readability:
##   - Unexplored adjacent neighbor: dimmed silhouette
##   - Visited room: lit slate with bronze frame
##   - Current room: pulsing gold border + subtle aura
##   - Combat room: ember sword/dot (muted emerald when cleared)
##   - Treasure room: gold chest icon
##   - NPC room: teal diamond
##   - Portal room: violet star
##   - Boss room: crowned violet-crimson star

const PANEL_WIDTH: float = 228.0
const PANEL_HEIGHT: float = 196.0
const MARGIN_RIGHT: float = 18.0
const MARGIN_TOP: float = 16.0

const COLOR_PANEL_BG: Color = Color(0.09, 0.075, 0.115, 0.84)
const COLOR_BORDER_BRONZE: Color = Color("#b88a4a")
const COLOR_BORDER_BRIGHT: Color = Color("#f4c44e")
const COLOR_UNEXPLORED_FILL: Color = Color(0.14, 0.13, 0.19, 0.62)
const COLOR_UNEXPLORED_BORDER: Color = Color(0.36, 0.31, 0.27, 0.45)
const COLOR_VISITED_FILL: Color = Color(0.24, 0.23, 0.32, 0.94)
const COLOR_CURRENT_FILL: Color = Color(0.32, 0.27, 0.21, 0.98)
const COLOR_CORRIDOR_VISITED: Color = Color(0.56, 0.45, 0.30, 0.85)
const COLOR_CORRIDOR_DIM: Color = Color(0.30, 0.27, 0.26, 0.40)

const COLOR_COMBAT: Color = Color("#ef6248")
const COLOR_CLEARED: Color = Color("#6be09a")
const COLOR_TREASURE: Color = Color("#f4c44e")
const COLOR_NPC: Color = Color("#4fd9c6")
const COLOR_PORTAL: Color = Color("#bc8fff")
const COLOR_BOSS: Color = Color("#d894ff")
const COLOR_BOSS_CORE: Color = Color("#de4354")
const COLOR_START: Color = Color("#eee0c3")

var _floor_data: Dictionary = {}
var _rooms_by_id: Dictionary = {}
var _corridors: Array = []
var _visited_map: Dictionary = {}
var _cleared_map: Dictionary = {}
var _current_room_id: String = ""
var _reveal_all: bool = false
var _floor_label_text: String = "CAPÍTULO I · 1-1"
var _pulse_time: float = 0.0

var _panel: PanelContainer = null
var _header_label: Label = null
var _canvas: Control = null


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	focus_mode = Control.FOCUS_NONE

	# Top-right anchor preset with explicit offsets (godot-ui-control safe).
	anchor_left = 1.0
	anchor_right = 1.0
	anchor_top = 0.0
	anchor_bottom = 0.0
	offset_left = -(PANEL_WIDTH + MARGIN_RIGHT)
	offset_right = -MARGIN_RIGHT
	offset_top = MARGIN_TOP
	offset_bottom = MARGIN_TOP + PANEL_HEIGHT
	custom_minimum_size = Vector2(PANEL_WIDTH, PANEL_HEIGHT)

	_panel = PanelContainer.new()
	_panel.name = "MinimapPanel"
	_panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var style := StyleBoxFlat.new()
	style.bg_color = COLOR_PANEL_BG
	style.border_color = COLOR_BORDER_BRONZE
	style.set_border_width_all(2)
	style.set_corner_radius_all(8)
	style.content_margin_left = 10.0
	style.content_margin_right = 10.0
	style.content_margin_top = 8.0
	style.content_margin_bottom = 8.0
	style.shadow_color = Color(0.03, 0.02, 0.05, 0.55)
	style.shadow_size = 8
	_panel.add_theme_stylebox_override("panel", style)
	add_child(_panel)

	var vbox := VBoxContainer.new()
	vbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_theme_constant_override("separation", 4)
	_panel.add_child(vbox)

	var header_row := HBoxContainer.new()
	header_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(header_row)

	_header_label = Label.new()
	_header_label.name = "FloorLabel"
	_header_label.text = _floor_label_text
	_header_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_header_label.add_theme_font_size_override("font_size", 12)
	_header_label.add_theme_color_override("font_color", Color("#eee0c3"))
	_header_label.add_theme_color_override("font_shadow_color", Color(0.04, 0.03, 0.06, 0.9))
	_header_label.add_theme_constant_override("shadow_offset_x", 1)
	_header_label.add_theme_constant_override("shadow_offset_y", 1)
	header_row.add_child(_header_label)

	var compass := Label.new()
	compass.text = "▲ N"
	compass.mouse_filter = Control.MOUSE_FILTER_IGNORE
	compass.add_theme_font_size_override("font_size", 11)
	compass.add_theme_color_override("font_color", Color("#c89852"))
	header_row.add_child(compass)

	var div := ColorRect.new()
	div.color = Color(0.78, 0.60, 0.32, 0.5)
	div.custom_minimum_size = Vector2(0.0, 1.0)
	div.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(div)

	_canvas = Control.new()
	_canvas.name = "MapCanvas"
	_canvas.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_canvas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_on_canvas_draw)
	vbox.add_child(_canvas)


func _process(dt: float) -> void:
	if not visible:
		return
	_pulse_time += dt
	if _canvas != null:
		_canvas.queue_redraw()


func set_floor(floor_data: Dictionary) -> void:
	_floor_data = floor_data
	_rooms_by_id.clear()
	_visited_map.clear()
	_cleared_map.clear()
	_corridors = floor_data.get("corridors", []) as Array

	for r_var in (floor_data.get("rooms", []) as Array):
		var r: Dictionary = r_var as Dictionary
		var rid: String = String(r.get("id", ""))
		_rooms_by_id[rid] = r
		_visited_map[rid] = bool(r.get("visited", false))
		_cleared_map[rid] = bool(r.get("cleared", false))

	_current_room_id = String(floor_data.get("start_id", "R0"))
	if _rooms_by_id.has(_current_room_id):
		_visited_map[_current_room_id] = true

	var lbl: String = String(floor_data.get("floor_label", "CAPÍTULO I · 1-%d" % int(floor_data.get("sub_chapter", 1))))
	set_floor_label(lbl)
	if _canvas != null:
		_canvas.queue_redraw()


func set_current_room(room_id: String) -> void:
	if not _rooms_by_id.has(room_id):
		return
	_current_room_id = room_id
	_visited_map[room_id] = true
	if _canvas != null:
		_canvas.queue_redraw()


func set_room_state(room_id: String, visited: bool, cleared: bool) -> void:
	if not _rooms_by_id.has(room_id):
		return
	_visited_map[room_id] = visited
	_cleared_map[room_id] = cleared
	if _canvas != null:
		_canvas.queue_redraw()


func set_reveal_all(reveal: bool) -> void:
	_reveal_all = reveal
	if _canvas != null:
		_canvas.queue_redraw()


func set_floor_label(text: String) -> void:
	_floor_label_text = text
	if _header_label != null:
		_header_label.text = text


func get_floor_label() -> String:
	return _floor_label_text


func get_current_room_id() -> String:
	return _current_room_id


func get_room_count() -> int:
	return _rooms_by_id.size()


func get_visited_count() -> int:
	var c: int = 0
	for k in _visited_map.keys():
		if bool(_visited_map[k]):
			c += 1
	return c


func _is_room_visible(rid: String) -> bool:
	if _reveal_all or bool(_visited_map.get(rid, false)):
		return true
	var r: Dictionary = _rooms_by_id.get(rid, {}) as Dictionary
	var neigh: Dictionary = r.get("neighbors", {}) as Dictionary
	for d_key in neigh.keys():
		var nid: String = String(neigh[d_key])
		if bool(_visited_map.get(nid, false)):
			return true
	return false


func _on_canvas_draw() -> void:
	if _canvas == null or _rooms_by_id.is_empty():
		return

	var csize: Vector2 = _canvas.size
	if csize.x < 16.0 or csize.y < 16.0:
		return

	# Subtle parchment frame grid dots behind map.
	_canvas.draw_rect(Rect2(Vector2.ZERO, csize), Color(0.06, 0.05, 0.08, 0.35), true)

	# Compute bounding box over all rooms so layout is centered neatly.
	var min_g := Vector2(999.0, 999.0)
	var max_g := Vector2(-999.0, -999.0)
	for rid in _rooms_by_id.keys():
		var g: Vector2i = (_rooms_by_id[rid] as Dictionary).get("grid", Vector2i.ZERO) as Vector2i
		min_g.x = minf(min_g.x, float(g.x))
		min_g.y = minf(min_g.y, float(g.y))
		max_g.x = maxf(max_g.x, float(g.x))
		max_g.y = maxf(max_g.y, float(g.y))

	var span: Vector2 = Vector2(maxf(1.0, max_g.x - min_g.x), maxf(1.0, max_g.y - min_g.y))
	var pad: float = 24.0
	var step_x: float = (csize.x - pad * 2.0) / span.x
	var step_y: float = (csize.y - pad * 2.0) / span.y
	var cell_step: float = clampf(minf(step_x, step_y), 24.0, 44.0)
	var room_px: float = clampf(cell_step * 0.62, 18.0, 28.0)

	var grid_center: Vector2 = (min_g + max_g) * 0.5
	var canvas_center: Vector2 = csize * 0.5

	var pos_by_id: Dictionary = {}
	for rid in _rooms_by_id.keys():
		var g: Vector2i = (_rooms_by_id[rid] as Dictionary).get("grid", Vector2i.ZERO) as Vector2i
		var rel: Vector2 = (Vector2(float(g.x), float(g.y)) - grid_center) * cell_step
		pos_by_id[rid] = canvas_center + rel

	# 1. Draw corridors first.
	for c_var in _corridors:
		var c: Dictionary = c_var as Dictionary
		var id_a: String = String(c.get("from", ""))
		var id_b: String = String(c.get("to", ""))
		if not (_is_room_visible(id_a) and _is_room_visible(id_b)):
			continue
		var pa: Vector2 = pos_by_id[id_a] as Vector2
		var pb: Vector2 = pos_by_id[id_b] as Vector2
		var lit: bool = bool(_visited_map.get(id_a, false)) or bool(_visited_map.get(id_b, false))
		var both_lit: bool = bool(_visited_map.get(id_a, false)) and bool(_visited_map.get(id_b, false))
		var line_col: Color = COLOR_CORRIDOR_VISITED if both_lit else (COLOR_CORRIDOR_DIM.lightened(0.18) if lit else COLOR_CORRIDOR_DIM)
		_canvas.draw_line(pa, pb, Color(0.06, 0.05, 0.08, line_col.a), 6.5)
		_canvas.draw_line(pa, pb, line_col, 3.2)

	# 2. Draw room tiles and icons.
	var pulse: float = 0.5 + 0.5 * sin(_pulse_time * 4.2)
	for rid_key in _rooms_by_id.keys():
		var rid: String = String(rid_key)
		if not _is_room_visible(rid):
			continue
		var r: Dictionary = _rooms_by_id[rid] as Dictionary
		var rtype: String = String(r.get("type", "COMBAT"))
		var visited: bool = bool(_visited_map.get(rid, false))
		var cleared: bool = bool(_cleared_map.get(rid, false))
		var is_cur: bool = (rid == _current_room_id)
		var center: Vector2 = pos_by_id[rid] as Vector2

		var tile_s: float = room_px * (1.16 if rtype == "BOSS" else 1.0)
		var rect := Rect2(center - Vector2(tile_s * 0.5, tile_s * 0.5), Vector2(tile_s, tile_s))

		var fill: Color = COLOR_CURRENT_FILL if is_cur else (COLOR_VISITED_FILL if visited else COLOR_UNEXPLORED_FILL)
		var border: Color = COLOR_UNEXPLORED_BORDER
		var b_width: float = 1.5
		if is_cur:
			# Soft gold pulse aura behind current room.
			var aura_r: float = tile_s * (0.64 + pulse * 0.14)
			_canvas.draw_circle(center, aura_r, Color(0.96, 0.77, 0.31, 0.18 + pulse * 0.14))
			border = COLOR_BORDER_BRIGHT.lerp(Color("#fff2c2"), pulse * 0.45)
			b_width = 2.6
		elif visited:
			border = COLOR_BORDER_BRONZE
			b_width = 1.8
		elif rtype == "BOSS":
			border = Color(0.78, 0.48, 0.98, 0.78)
			b_width = 2.0
		elif rtype == "TREASURE":
			border = Color(0.78, 0.60, 0.25, 0.56)
		elif rtype == "NPC":
			border = Color(0.28, 0.72, 0.66, 0.56)
		elif rtype == "PORTAL":
			border = Color(0.65, 0.46, 0.88, 0.56)

		_canvas.draw_rect(rect, fill, true)
		_canvas.draw_rect(rect, border, false, b_width)

		var icon_alpha: float = 1.0 if (visited or is_cur) else 0.58
		_draw_room_icon(center, tile_s * 0.32, rtype, cleared, icon_alpha)


func _draw_room_icon(center: Vector2, r: float, rtype: String, cleared: bool, alpha: float) -> void:
	match rtype:
		"START":
			_canvas.draw_circle(center, r * 0.62, Color(COLOR_START.r, COLOR_START.g, COLOR_START.b, alpha))
		"COMBAT":
			var col: Color = COLOR_CLEARED if cleared else COLOR_COMBAT
			col.a = alpha
			if cleared:
				_canvas.draw_circle(center, r * 0.50, col)
			else:
				# Crossed sword / ember glyph.
				var d: float = r * 0.85
				_canvas.draw_line(center + Vector2(-d, d), center + Vector2(d, -d), col, 2.0)
				_canvas.draw_line(center + Vector2(-d, -d), center + Vector2(d, d), col, 2.0)
				_canvas.draw_circle(center, r * 0.28, col)
		"TREASURE":
			var col: Color = Color(COLOR_TREASURE.r, COLOR_TREASURE.g, COLOR_TREASURE.b, alpha)
			var w: float = r * 1.55
			var h: float = r * 1.15
			var box := Rect2(center - Vector2(w * 0.5, h * 0.5), Vector2(w, h))
			_canvas.draw_rect(box, col, true)
			_canvas.draw_line(Vector2(box.position.x, center.y - 1.0), Vector2(box.end.x, center.y - 1.0), Color(0.18, 0.13, 0.08, alpha), 1.5)
			_canvas.draw_rect(Rect2(center - Vector2(1.5, 1.5), Vector2(3.0, 3.0)), Color(1.0, 0.96, 0.82, alpha), true)
		"NPC":
			var col: Color = Color(COLOR_NPC.r, COLOR_NPC.g, COLOR_NPC.b, alpha)
			var pts := PackedVector2Array([
				center + Vector2(0.0, -r * 0.95),
				center + Vector2(r * 0.90, 0.0),
				center + Vector2(0.0, r * 0.95),
				center + Vector2(-r * 0.90, 0.0),
			])
			_canvas.draw_colored_polygon(pts, col)
		"PORTAL":
			_draw_star(center, r * 1.05, r * 0.45, 4, Color(COLOR_PORTAL.r, COLOR_PORTAL.g, COLOR_PORTAL.b, alpha))
		"BOSS":
			_draw_star(center, r * 1.18, r * 0.50, 6, Color(COLOR_BOSS.r, COLOR_BOSS.g, COLOR_BOSS.b, alpha))
			_canvas.draw_circle(center, r * 0.36, Color(COLOR_BOSS_CORE.r, COLOR_BOSS_CORE.g, COLOR_BOSS_CORE.b, alpha))


func _draw_star(center: Vector2, outer_r: float, inner_r: float, spikes: int, col: Color) -> void:
	var pts := PackedVector2Array()
	var total: int = spikes * 2
	for i in range(total):
		var ang: float = -PI * 0.5 + (float(i) / float(total)) * TAU
		var rad: float = outer_r if (i % 2 == 0) else inner_r
		pts.append(center + Vector2(cos(ang), sin(ang)) * rad)
	_canvas.draw_colored_polygon(pts, col)

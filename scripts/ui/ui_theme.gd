class_name UiTheme
extends RefCounted
## Shared Dark-Fantasy Parchment / Hammered Bronze / Obsidian theme and UI helpers.
## Never uses pure #000000; preserves high contrast (>= 4.5:1) and distinct focus rings.

const BG_OBSIDIAN: Color = Color("#121016")
const BG_PANEL: Color = Color("#1a1620")
const BG_PANEL_ELEV: Color = Color("#241f2d")
const BG_SCRIM: Color = Color(0.06, 0.05, 0.08, 0.72)

const BRONZE: Color = Color("#c89852")
const BRONZE_BRIGHT: Color = Color("#f0cb82")
const BRONZE_DARK: Color = Color("#6f5027")

const PARCHMENT: Color = Color("#eee0c3")
const PARCHMENT_DIM: Color = Color("#c2af8f")
const INK_DARK: Color = Color("#231b15")

const CRIMSON_HP: Color = Color("#de4354")
const AZURE_SHIELD: Color = Color("#4eb0e8")
const GOLD_COIN: Color = Color("#f4c44e")
const VIOLET_SHARD: Color = Color("#bc8fff")
const TEAL_RUNE: Color = Color("#4fd9c6")
const EMERALD_READY: Color = Color("#72e088")

static var _cached_theme: Theme = null
static var _tex_cache: Dictionary = {}


static func get_theme() -> Theme:
	if _cached_theme != null:
		return _cached_theme

	var t := Theme.new()
	t.default_font_size = 16

	# Buttons — hammered obsidian + bronze trim, bright gold focus border for gamepad.
	var btn_normal := make_box(Color("#1f1a26", 0.94), BRONZE_DARK, 2, 6, 16, 10)
	var btn_hover := make_box(Color("#2d2534", 0.98), BRONZE, 2, 6, 16, 10)
	var btn_focus := make_box(Color("#322838", 1.0), BRONZE_BRIGHT, 3, 6, 16, 10)
	btn_focus.shadow_color = Color(0.92, 0.75, 0.42, 0.28)
	btn_focus.shadow_size = 6
	var btn_pressed := make_box(Color("#14111a", 1.0), BRONZE_BRIGHT, 2, 6, 16, 10)
	var btn_disabled := make_box(Color("#18151d", 0.65), Color("#463b33"), 1, 6, 16, 10)

	t.set_stylebox("normal", "Button", btn_normal)
	t.set_stylebox("hover", "Button", btn_hover)
	t.set_stylebox("focus", "Button", btn_focus)
	t.set_stylebox("pressed", "Button", btn_pressed)
	t.set_stylebox("disabled", "Button", btn_disabled)

	t.set_color("font_color", "Button", PARCHMENT)
	t.set_color("font_hover_color", "Button", BRONZE_BRIGHT)
	t.set_color("font_focus_color", "Button", BRONZE_BRIGHT)
	t.set_color("font_pressed_color", "Button", GOLD_COIN)
	t.set_color("font_disabled_color", "Button", Color("#6f675d"))

	t.set_color("font_color", "Label", PARCHMENT)
	t.set_color("font_shadow_color", "Label", Color(0.05, 0.04, 0.07, 0.85))
	t.set_constant("shadow_offset_x", "Label", 1)
	t.set_constant("shadow_offset_y", "Label", 2)

	t.set_stylebox("panel", "PanelContainer", make_box(Color("#17131d", 0.90), BRONZE_DARK, 2, 8, 16, 12))
	_cached_theme = t
	return t


static func make_box(
	bg: Color,
	border: Color,
	border_width: int = 2,
	radius: int = 6,
	pad_x: int = 12,
	pad_y: int = 8
) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(border_width)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = float(pad_x)
	sb.content_margin_right = float(pad_x)
	sb.content_margin_top = float(pad_y)
	sb.content_margin_bottom = float(pad_y)
	sb.anti_aliasing = true
	return sb


static func make_panel_style(alpha: float = 0.88, accent: Color = BRONZE_DARK, radius: int = 8) -> StyleBoxFlat:
	var sb := make_box(Color(BG_PANEL.r, BG_PANEL.g, BG_PANEL.b, alpha), accent, 2, radius, 14, 10)
	sb.shadow_color = Color(0.03, 0.02, 0.05, 0.45)
	sb.shadow_size = 10
	return sb


static func make_parchment_card_style() -> StyleBoxFlat:
	var sb := make_box(Color("#efe0c1", 0.97), Color("#6e4e2a"), 3, 6, 20, 14)
	sb.shadow_color = Color(0.04, 0.03, 0.05, 0.55)
	sb.shadow_size = 16
	return sb


static func make_label(text: String, font_size: int = 16, color: Color = PARCHMENT) -> Label:
	var lbl := Label.new()
	lbl.text = text
	lbl.add_theme_font_size_override("font_size", font_size)
	lbl.add_theme_color_override("font_color", color)
	lbl.add_theme_color_override("font_shadow_color", Color(0.04, 0.03, 0.06, 0.85))
	lbl.add_theme_constant_override("shadow_offset_x", 1)
	lbl.add_theme_constant_override("shadow_offset_y", 2)
	return lbl


static func make_button(text: String, min_size: Vector2 = Vector2(220, 44), font_size: int = 17) -> Button:
	var btn := Button.new()
	btn.text = text
	btn.custom_minimum_size = min_size
	btn.focus_mode = Control.FOCUS_ALL
	btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	btn.add_theme_font_size_override("font_size", font_size)
	return btn


static func make_divider(color: Color = BRONZE_DARK) -> ColorRect:
	var line := ColorRect.new()
	line.color = Color(color.r, color.g, color.b, 0.65)
	line.custom_minimum_size = Vector2(0, 2)
	line.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return line


static func load_texture_safe(path: String) -> Texture2D:
	if _tex_cache.has(path):
		return _tex_cache[path] as Texture2D
	if not ResourceLoader.exists(path):
		return null
	var res: Resource = load(path)
	var tex: Texture2D = res as Texture2D
	if tex != null:
		_tex_cache[path] = tex
	return tex


static func rarity_color(rarity: String) -> Color:
	var r: String = rarity.to_lower()
	if r.contains("legend"):
		return Color("#d9a3ff")
	if r.contains("epic") or r.contains("épic"):
		return Color("#7ec3ff")
	if r.contains("rar"):
		return Color("#76e3a8")
	return PARCHMENT_DIM

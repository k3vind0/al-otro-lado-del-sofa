class_name CutoutSpriteFactory
extends RefCounted

const SIZE: int = 64
const BORDER_RADIUS: int = 3

static var _cache: Dictionary = {}


static func get_frames(kind: StringName) -> Array[Texture2D]:
	if _cache.has(kind):
		var cached: Array[Texture2D] = _cache[kind]
		return cached
	var frames: Array[Texture2D] = []
	var frame_count := 3
	if kind in [&"prompt_f", &"prompt_g", &"prompt_j", &"prompt_k"]:
		frame_count = 2
	for idx in frame_count:
		var img := _render_frame(kind, idx)
		var bordered := _apply_sticker_border(img, BORDER_RADIUS)
		_apply_paper_grain(bordered, hash(String(kind)) + idx * 131)
		frames.append(ImageTexture.create_from_image(bordered))
	_cache[kind] = frames
	return frames


static func clear_cache() -> void:
	_cache.clear()


static func _render_frame(kind: StringName, frame_idx: int) -> Image:
	var img := Image.create(SIZE, SIZE, false, Image.FORMAT_RGBA8)
	img.fill(Color(0.0, 0.0, 0.0, 0.0))
	const BOBS: Array[int] = [0, -2, -1]
	const TILTS: Array[float] = [-1.0, 0.0, 1.0]
	var bob: int = BOBS[frame_idx % 3]
	var tilt: float = TILTS[frame_idx % 3]
	match kind:
		&"pinta_idle":
			_draw_pinta(img, bob, tilt)
		&"clip_idle":
			_draw_clip(img, bob, tilt)
		&"paper_plane":
			_draw_paper_plane(img, bob, frame_idx)
		&"pinza_shadow":
			_draw_pinza(img, bob, frame_idx, &"shadow")
		&"pinza_stunned":
			_draw_pinza(img, bob, frame_idx, &"stunned")
		&"pinza_calmed":
			_draw_pinza(img, bob, frame_idx, &"calmed")
		&"sun_sticker":
			_draw_sun_sticker(img, frame_idx)
		&"prompt_f":
			_draw_prompt_badge(img, "F", bob, Palette.PINTA_CORAL)
		&"prompt_g":
			_draw_prompt_badge(img, "G", bob, Palette.SOLAR_OCHRE)
		&"prompt_j":
			_draw_prompt_badge(img, "J", bob, Palette.CLIP_SKY)
		&"prompt_k":
			_draw_prompt_badge(img, "K", bob, Palette.SOLAR_OCHRE)
		_:
			_draw_circle(img, 32, 32 + bob, 14, Palette.CREAM_PAPER)
	return img


static func _draw_pinta(img: Image, bob: int, tilt: float) -> void:
	var cx := 32 + int(tilt)
	var ink := Palette.SOFT_INDIGO.darkened(0.18)
	# Boots
	_draw_ellipse(img, cx - 7, 54, 4, 3, Palette.KRAFT_DARK)
	_draw_ellipse(img, cx + 7, 54, 4, 3, Palette.KRAFT_DARK)
	# Wooden handle body
	_draw_rounded_rect(img, cx - 10, 28 + bob, 20, 24, 6, Palette.PINTA_CORAL)
	# Cream ferrule band
	_draw_rounded_rect(img, cx - 11, 23 + bob, 22, 8, 2, Palette.CREAM_PAPER)
	_draw_rect(img, cx - 10, 26 + bob, 20, 2, Palette.LAVENDER_GRAY)
	# Brush bristle hat (watercolor tip)
	for y in range(10 + bob, 25 + bob):
		var t := float(y - (10 + bob)) / 15.0
		var half_w := int(3.0 + t * 9.0)
		var tip_shift := int(tilt * (1.0 - t) * 2.5)
		var col := Palette.WATERCOLOR_TRAIL if y < 17 + bob else Palette.HONEY
		_draw_hline(img, cx + tip_shift - half_w, cx + tip_shift + half_w, y, col)
	# Cute scarf tail
	_draw_rounded_rect(img, cx - 16, 36 + bob, 8, 5, 2, Palette.SUN_GOLD)
	# Face
	_draw_circle(img, cx - 4, 38 + bob, 2, ink)
	_draw_circle(img, cx + 4, 38 + bob, 2, ink)
	_draw_circle(img, cx - 7, 42 + bob, 2, Palette.HONEY)
	_draw_circle(img, cx + 7, 42 + bob, 2, Palette.HONEY)
	_draw_hline(img, cx - 2, cx + 2, 43 + bob, ink)


static func _draw_clip(img: Image, bob: int, tilt: float) -> void:
	var cx := 32 + int(tilt)
	var ink := Palette.SOFT_INDIGO.darkened(0.18)
	var outer := Palette.CLIP_SKY
	var shine := Palette.CREAM_PAPER
	# Feet
	_draw_ellipse(img, cx - 6, 54, 4, 3, Palette.SOFT_INDIGO)
	_draw_ellipse(img, cx + 6, 54, 4, 3, Palette.SOFT_INDIGO)
	# Outer paperclip loop
	_draw_capsule_ring(img, cx, 32 + bob, 13, 19, 4, outer)
	# Inner loop
	_draw_capsule_ring(img, cx + 1, 34 + bob, 7, 11, 3, shine)
	# Highlight badge
	_draw_rect(img, cx - 11, 20 + bob, 3, 12, shine)
	# Little scarf band
	_draw_rounded_rect(img, cx - 12, 41 + bob, 24, 5, 2, Palette.TERRACOTTA)
	# Face
	_draw_rounded_rect(img, cx - 9, 26 + bob, 18, 12, 4, Palette.CREAM_PAPER)
	_draw_circle(img, cx - 4, 31 + bob, 2, ink)
	_draw_circle(img, cx + 4, 31 + bob, 2, ink)
	_draw_hline(img, cx - 2, cx + 2, 35 + bob, ink)


static func _draw_paper_plane(img: Image, bob: int, frame_idx: int) -> void:
	var cy := 34 + bob * 2
	const BANKS: Array[int] = [-2, 0, 2]
	var bank: int = BANKS[frame_idx % 3]
	# Main wing polygon (filled scanlines)
	for x in range(12, 54):
		var t := float(x - 12) / 41.0
		var y_top := int(lerpf(float(24 + bank), float(cy - 1), t))
		var y_mid := int(lerpf(float(35), float(cy + 1), t))
		var y_bot := int(lerpf(float(47 - bank), float(cy + 3), t))
		for y in range(mini(y_top, y_mid), maxi(y_top, y_mid) + 1):
			_set_px(img, x, y, Palette.CREAM_PAPER)
		for y in range(mini(y_mid, y_bot), maxi(y_mid, y_bot) + 1):
			_set_px(img, x, y, Palette.LAVENDER_GRAY if y > y_mid + 2 else Palette.HONEY)
	# Accent nose stripe
	_draw_line(img, 14, 33, 50, cy + 1, Palette.PINTA_CORAL, 2)


static func _draw_pinza(img: Image, bob: int, frame_idx: int, mode: StringName) -> void:
	var cx := 32
	var ink := Palette.SOFT_INDIGO.darkened(0.20)
	var body_col := Palette.WOOD_PINZA
	if mode == &"shadow":
		body_col = Palette.WOOD_PINZA.lerp(Palette.SOFT_INDIGO, 0.35)
	elif mode == &"stunned":
		body_col = Palette.HONEY
	elif mode == &"calmed":
		body_col = Palette.CALMED_MINT
	var jaw_gap := 5 if (mode == &"shadow" and frame_idx == 1) else 2
	if mode == &"calmed":
		jaw_gap = 1
	const SHIFTS: Array[int] = [-1, 1, 0]
	var top_shift: int = SHIFTS[frame_idx % 3] if mode == &"stunned" else 0
	# Two wooden clothespin legs (pincers)
	_draw_rounded_rect(img, cx - 12 + top_shift, 34 + bob, 9, 19, 3, body_col)
	_draw_rounded_rect(img, cx + 3 + top_shift, 34 + bob, 9, 19, 3, body_col)
	# Upper pinching body
	_draw_rounded_rect(img, cx - 13 + top_shift, 14 + bob, 26, 22, 5, body_col)
	# Metal spring coil in center
	_draw_circle(img, cx + top_shift, 33 + bob, 6, Palette.LAVENDER_GRAY)
	_draw_circle(img, cx + top_shift, 33 + bob, 3, Palette.CREAM_PAPER)
	# Gap notch between jaws
	for y in range(42 + bob, 53 + bob):
		_draw_hline(img, cx - jaw_gap + 1, cx + jaw_gap - 1, y, Color(0, 0, 0, 0))
	# Expression eyes
	if mode == &"shadow":
		_draw_line(img, cx - 8, 20 + bob, cx - 3, 23 + bob, ink, 2)
		_draw_line(img, cx + 8, 20 + bob, cx + 3, 23 + bob, ink, 2)
		_draw_circle(img, cx - 5, 25 + bob, 2, Palette.LAMP_YELLOW)
		_draw_circle(img, cx + 5, 25 + bob, 2, Palette.LAMP_YELLOW)
	elif mode == &"stunned":
		_draw_line(img, cx - 8 + top_shift, 20 + bob, cx - 3 + top_shift, 25 + bob, ink, 2)
		_draw_line(img, cx - 3 + top_shift, 20 + bob, cx - 8 + top_shift, 25 + bob, ink, 2)
		_draw_line(img, cx + 3 + top_shift, 20 + bob, cx + 8 + top_shift, 25 + bob, ink, 2)
		_draw_line(img, cx + 8 + top_shift, 20 + bob, cx + 3 + top_shift, 25 + bob, ink, 2)
		_draw_circle(img, cx + top_shift, 11 + bob, 2, Palette.SUN_GOLD)
	else:
		# Calmed sleepy smile
		_draw_hline(img, cx - 8, cx - 3, 23 + bob, ink)
		_draw_hline(img, cx + 3, cx + 8, 23 + bob, ink)
		_draw_hline(img, cx - 4, cx + 4, 27 + bob, ink)
		_draw_circle(img, cx + 12, 14 + bob - (frame_idx % 2), 2, Palette.LAMP_YELLOW)


static func _draw_sun_sticker(img: Image, frame_idx: int) -> void:
	var rot_offset := float(frame_idx) * 0.25
	var cx := 32.0
	var cy := 32.0
	for y in SIZE:
		for x in SIZE:
			var dx := float(x) - cx
			var dy := float(y) - cy
			var dist := sqrt(dx * dx + dy * dy)
			var angle := atan2(dy, dx) + rot_offset
			var ray_r := 18.0 + 7.5 * cos(angle * 8.0)
			if dist <= ray_r:
				var col := Palette.SUN_GOLD if dist > 11.0 else Palette.LAMP_YELLOW
				if dist > ray_r - 2.2:
					col = Palette.SOLAR_OCHRE
				_set_px(img, x, y, col)
	# Glitter sparkle dots
	_draw_circle(img, 24, 25, 2, Palette.CREAM_PAPER)
	_draw_circle(img, 40, 38, 2, Palette.CREAM_PAPER)


static func _draw_prompt_badge(img: Image, letter: String, bob: int, accent: Color) -> void:
	var ink := Palette.SOFT_INDIGO.darkened(0.20)
	_draw_rounded_rect(img, 14, 14 + bob, 36, 36, 8, accent)
	_draw_rounded_rect(img, 18, 18 + bob, 28, 28, 6, Palette.CREAM_PAPER)
	var ox := 25
	var oy := 23 + bob
	match letter:
		"F":
			_draw_rect(img, ox, oy, 4, 18, ink)
			_draw_rect(img, ox, oy, 13, 4, ink)
			_draw_rect(img, ox, oy + 7, 10, 4, ink)
		"G":
			_draw_rect(img, ox + 2, oy, 11, 4, ink)
			_draw_rect(img, ox, oy + 2, 4, 14, ink)
			_draw_rect(img, ox + 2, oy + 14, 11, 4, ink)
			_draw_rect(img, ox + 9, oy + 8, 4, 8, ink)
			_draw_rect(img, ox + 6, oy + 8, 7, 4, ink)
		"J":
			_draw_rect(img, ox + 2, oy, 12, 4, ink)
			_draw_rect(img, ox + 8, oy, 4, 15, ink)
			_draw_rect(img, ox + 1, oy + 14, 10, 4, ink)
			_draw_rect(img, ox, oy + 11, 4, 5, ink)
		"K":
			_draw_rect(img, ox, oy, 4, 18, ink)
			_draw_line(img, ox + 4, oy + 9, ox + 12, oy + 1, ink, 3)
			_draw_line(img, ox + 4, oy + 9, ox + 12, oy + 16, ink, 3)


static func _apply_sticker_border(src: Image, radius: int) -> Image:
	var out := src.duplicate() as Image
	var r_sq := radius * radius
	for y in SIZE:
		for x in SIZE:
			if src.get_pixel(x, y).a > 0.1:
				continue
			var near_solid := false
			for dy in range(-radius, radius + 1):
				var ny := y + dy
				if ny < 0 or ny >= SIZE:
					continue
				for dx in range(-radius, radius + 1):
					if dx * dx + dy * dy > r_sq:
						continue
					var nx := x + dx
					if nx < 0 or nx >= SIZE:
						continue
					if src.get_pixel(nx, ny).a > 0.5:
						near_solid = true
						break
				if near_solid:
					break
			if near_solid:
				out.set_pixel(x, y, Palette.STICKER_BORDER)
	return out


static func _apply_paper_grain(img: Image, seed_val: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val
	for y in SIZE:
		for x in SIZE:
			var c := img.get_pixel(x, y)
			if c.a < 0.1:
				continue
			var n := rng.randf_range(-0.04, 0.04)
			var r := clampf(c.r + n, 0.04, 1.0)
			var g := clampf(c.g + n, 0.04, 1.0)
			var b := clampf(c.b + n, 0.04, 1.0)
			img.set_pixel(x, y, Color(r, g, b, c.a))


static func _set_px(img: Image, x: int, y: int, col: Color) -> void:
	if x >= 0 and x < SIZE and y >= 0 and y < SIZE:
		img.set_pixel(x, y, col)


static func _draw_hline(img: Image, x0: int, x1: int, y: int, col: Color) -> void:
	for x in range(mini(x0, x1), maxi(x0, x1) + 1):
		_set_px(img, x, y, col)


static func _draw_rect(img: Image, x: int, y: int, w: int, h: int, col: Color) -> void:
	for py in range(y, y + h):
		for px in range(x, x + w):
			_set_px(img, px, py, col)


static func _draw_rounded_rect(img: Image, x: int, y: int, w: int, h: int, r: int, col: Color) -> void:
	for py in range(y, y + h):
		for px in range(x, x + w):
			var dx := 0
			if px < x + r:
				dx = (x + r) - px
			elif px >= x + w - r:
				dx = px - (x + w - r - 1)
			var dy := 0
			if py < y + r:
				dy = (y + r) - py
			elif py >= y + h - r:
				dy = py - (y + h - r - 1)
			if dx * dx + dy * dy <= r * r:
				_set_px(img, px, py, col)


static func _draw_circle(img: Image, cx: int, cy: int, r: int, col: Color) -> void:
	for y in range(cy - r, cy + r + 1):
		for x in range(cx - r, cx + r + 1):
			if (x - cx) * (x - cx) + (y - cy) * (y - cy) <= r * r:
				_set_px(img, x, y, col)


static func _draw_ellipse(img: Image, cx: int, cy: int, rx: int, ry: int, col: Color) -> void:
	for y in range(cy - ry, cy + ry + 1):
		for x in range(cx - rx, cx + rx + 1):
			var nx := float(x - cx) / maxf(float(rx), 1.0)
			var ny := float(y - cy) / maxf(float(ry), 1.0)
			if nx * nx + ny * ny <= 1.0:
				_set_px(img, x, y, col)


static func _draw_capsule_ring(img: Image, cx: int, cy: int, rx: int, ry: int, thickness: int, col: Color) -> void:
	for y in range(cy - ry - thickness, cy + ry + thickness + 1):
		for x in range(cx - rx - thickness, cx + rx + thickness + 1):
			var nx := float(x - cx) / maxf(float(rx), 1.0)
			var ny := float(y - cy) / maxf(float(ry), 1.0)
			var d := sqrt(nx * nx + ny * ny)
			var outer_r := 1.0 + float(thickness) / float(mini(rx, ry)) * 0.5
			var inner_r := 1.0 - float(thickness) / float(mini(rx, ry)) * 0.5
			if d >= inner_r and d <= outer_r:
				_set_px(img, x, y, col)


static func _draw_line(img: Image, x0: int, y0: int, x1: int, y1: int, col: Color, width: int = 1) -> void:
	var steps := maxi(absi(x1 - x0), absi(y1 - y0))
	if steps == 0:
		_draw_circle(img, x0, y0, maxi(width / 2, 0), col)
		return
	var r := maxi(width / 2, 0)
	for i in range(steps + 1):
		var t := float(i) / float(steps)
		var px := int(roundf(lerpf(float(x0), float(x1), t)))
		var py := int(roundf(lerpf(float(y0), float(y1), t)))
		if r <= 0:
			_set_px(img, px, py, col)
		else:
			_draw_circle(img, px, py, r, col)

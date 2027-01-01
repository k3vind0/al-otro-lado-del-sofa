extends RefCounted

var root: Window
var tree: SceneTree


func test_cutout_frames_have_white_sticker_border(t: TestAssert) -> void:
	var target_rgb := Vector3(Palette.STICKER_BORDER.r, Palette.STICKER_BORDER.g, Palette.STICKER_BORDER.b)
	for kind: StringName in [
		&"pinta_idle",
		&"clip_idle",
		&"paper_plane",
		&"pinza_shadow",
		&"pinza_stunned",
		&"pinza_calmed",
		&"sun_sticker",
		&"prompt_f",
		&"prompt_g",
		&"prompt_j",
		&"prompt_k",
	]:
		var frames: Array[Texture2D] = CutoutSpriteFactory.get_frames(kind)
		t.gt(frames.size(), 1, String(kind) + " needs >=2 stop-motion frames")
		var img: Image = frames[0].get_image()
		var found_border := false
		for y in img.get_height():
			for x in img.get_width():
				var c: Color = img.get_pixel(x, y)
				if c.a > 0.9 and Vector3(c.r, c.g, c.b).distance_to(target_rgb) < 0.08:
					found_border = true
					break
			if found_border:
				break
		t.is_true(found_border, String(kind) + " must include white sticker border")


func test_cutout_rig_steps_frames_and_flips(t: TestAssert) -> void:
	var rig := CutoutRig.new()
	rig.configure(CutoutSpriteFactory.get_frames(&"pinta_idle"), 0.018, 6.0)
	var first_tex: Texture2D = rig.sprite.texture
	rig._process(0.25)
	t.is_true(rig.sprite.texture != first_tex, "stop-motion step should advance frame")
	rig.set_facing_x(-1.0)
	t.is_true(rig.sprite.flip_h)
	rig.set_facing_x(1.0)
	t.is_false(rig.sprite.flip_h)
	rig.free()

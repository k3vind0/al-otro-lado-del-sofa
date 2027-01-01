class_name CutoutRig
extends Node3D

var sprite: Sprite3D
var shadow_disc: MeshInstance3D

var _frames: Array[Texture2D] = []
var _fps: float = 6.0
var _frame_timer: float = 0.0
var _frame_index: int = 0
var _squash_tween: Tween = null


func _init() -> void:
	sprite = Sprite3D.new()
	sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	sprite.shaded = true
	sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	sprite.alpha_scissor_threshold = 0.25
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(sprite)

	shadow_disc = MeshInstance3D.new()
	var disc := CylinderMesh.new()
	disc.top_radius = 0.34
	disc.bottom_radius = 0.34
	disc.height = 0.02
	disc.radial_segments = 16
	shadow_disc.mesh = disc
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.28)
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	shadow_disc.material_override = smat
	shadow_disc.position = Vector3(0.0, 0.02, 0.0)
	add_child(shadow_disc)


func configure(frames: Array[Texture2D], pixel_size: float = 0.018, fps: float = 6.0) -> void:
	_fps = maxf(fps, 0.1)
	sprite.pixel_size = pixel_size
	sprite.position = Vector3(0.0, float(CutoutSpriteFactory.SIZE) * pixel_size * 0.44, 0.0)
	set_frames(frames)


func set_frames(frames: Array[Texture2D]) -> void:
	if frames == _frames and not _frames.is_empty():
		return
	_frames = frames
	_frame_index = 0
	_frame_timer = 0.0
	if not _frames.is_empty():
		sprite.texture = _frames[0]


func set_facing_x(dir_x: float) -> void:
	if dir_x < -0.05:
		sprite.flip_h = true
	elif dir_x > 0.05:
		sprite.flip_h = false


func set_tint(color: Color) -> void:
	sprite.modulate = color


func trigger_squash(scale_vec: Vector3 = Vector3(1.22, 0.78, 1.0), duration: float = 0.16) -> void:
	sprite.scale = scale_vec
	if not is_inside_tree():
		return
	if _squash_tween != null and _squash_tween.is_valid():
		_squash_tween.kill()
	_squash_tween = create_tween()
	_squash_tween.tween_property(sprite, "scale", Vector3.ONE, duration).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _process(delta: float) -> void:
	if _frames.size() <= 1:
		return
	var step := 1.0 / maxf(_fps, 0.1)
	_frame_timer += delta
	if _frame_timer >= step:
		_frame_timer = fmod(_frame_timer, step)
		_frame_index = (_frame_index + 1) % _frames.size()
		sprite.texture = _frames[_frame_index]

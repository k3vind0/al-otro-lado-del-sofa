class_name CutoutRig
extends Node3D

var sprite: Sprite3D
var shadow_disc: MeshInstance3D

var _frames: Array[Texture2D] = []
var _fps: float = 4.5
var _frame_timer: float = 0.0
var _frame_index: int = 0
var _squash_tween: Tween = null
var _world_height: float = 1.15
var _base_sprite_y: float = 0.56
var _bob_phase: float = 0.0
var _is_moving: bool = false
var _use_bottom_pivot: bool = false


func _init() -> void:
	sprite = Sprite3D.new()
	sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	sprite.shaded = false
	sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	sprite.alpha_scissor_threshold = 0.25
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(sprite)

	shadow_disc = MeshInstance3D.new()
	var disc := CylinderMesh.new()
	disc.top_radius = 0.36
	disc.bottom_radius = 0.36
	disc.height = 0.02
	disc.radial_segments = 20
	shadow_disc.mesh = disc
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.30)
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	shadow_disc.material_override = smat
	shadow_disc.position = Vector3(0.0, 0.015, 0.0)
	add_child(shadow_disc)


func configure(frames: Array[Texture2D], pixel_size: float = 0.018, fps: float = 6.0) -> void:
	_use_bottom_pivot = false
	_fps = maxf(fps, 0.1)
	sprite.pixel_size = pixel_size
	_base_sprite_y = float(CutoutSpriteFactory.SIZE) * pixel_size * 0.44
	sprite.position = Vector3(0.0, _base_sprite_y, 0.0)
	set_frames(frames)


func configure_world_height(frames: Array[Texture2D], world_height: float, fps: float = 4.0) -> void:
	_use_bottom_pivot = true
	_world_height = maxf(world_height, 0.2)
	_fps = maxf(fps, 0.1)
	_frames = []
	set_frames(frames)
	_rescale_shadow()


func set_frames(frames: Array[Texture2D]) -> void:
	if frames == _frames and not _frames.is_empty():
		return
	_frames = frames
	_frame_index = 0
	_frame_timer = 0.0
	if not _frames.is_empty():
		_apply_texture(_frames[0])


func set_moving(active: bool) -> void:
	_is_moving = active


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


func _apply_texture(tex: Texture2D) -> void:
	sprite.texture = tex
	if _use_bottom_pivot and tex != null and tex.get_height() > 0:
		sprite.pixel_size = _world_height / float(tex.get_height())
		_base_sprite_y = _world_height * 0.465
		sprite.position.y = _base_sprite_y


func _rescale_shadow() -> void:
	if shadow_disc == null:
		return
	var r := clampf(_world_height * 0.34, 0.28, 1.15)
	shadow_disc.scale = Vector3(r / 0.36, 1.0, (r * 0.78) / 0.36)


func _process(delta: float) -> void:
	_bob_phase += delta * (10.0 if _is_moving else 2.8)
	if _use_bottom_pivot:
		var bob_amp := 0.045 if _is_moving else 0.018
		sprite.position.y = _base_sprite_y + absf(sin(_bob_phase)) * bob_amp
		sprite.rotation.z = sin(_bob_phase * 0.5) * (0.075 if _is_moving else 0.022)
	if _frames.size() <= 1:
		return
	var step := 1.0 / maxf(_fps, 0.1)
	_frame_timer += delta
	if _frame_timer >= step:
		_frame_timer = fmod(_frame_timer, step)
		_frame_index = (_frame_index + 1) % _frames.size()
		_apply_texture(_frames[_frame_index])

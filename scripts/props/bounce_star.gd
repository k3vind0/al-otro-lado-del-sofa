class_name BounceStar
extends Node3D

var _active: bool = false
var _elapsed: float = 0.0
var _sprite: Sprite3D
var _disc: MeshInstance3D
var _bounce_cd: Dictionary[int, float] = {}


func _init() -> void:
	_disc = MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = GameConstants.BOUNCE_RADIUS
	cyl.bottom_radius = GameConstants.BOUNCE_RADIUS
	cyl.height = 0.08
	cyl.radial_segments = 20
	_disc.mesh = cyl
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(Palette.PINTA_CORAL.r, Palette.PINTA_CORAL.g, Palette.PINTA_CORAL.b, 0.35)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_disc.material_override = mat
	_disc.position = Vector3(0.0, 0.04, 0.0)
	add_child(_disc)

	_sprite = Sprite3D.new()
	var tex := AssetManifest.get_ui_texture("sticker_estrella")
	if tex == null:
		var frames := CutoutSpriteFactory.get_frames(&"sun_sticker")
		if not frames.is_empty():
			tex = frames[0]
	_sprite.texture = tex
	if tex != null and tex.get_height() > 0:
		_sprite.pixel_size = 1.65 / float(tex.get_height())
	_sprite.rotation_degrees = Vector3(-90.0, 0.0, 0.0)
	_sprite.position = Vector3(0.0, 0.09, 0.0)
	_sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	_sprite.alpha_scissor_threshold = 0.25
	add_child(_sprite)


func setup(world_pos: Vector3) -> void:
	_active = true
	_elapsed = 0.0
	_bounce_cd.clear()
	if is_inside_tree():
		global_position = world_pos
	else:
		position = world_pos


func is_active() -> bool:
	return _active


func tick(delta: float, players: Array[PlayerController], enemies: Array[Node3D]) -> void:
	if not _active:
		return
	_elapsed += delta
	if _elapsed >= GameConstants.BOUNCE_DURATION:
		peel_and_remove()
		return
	for id: int in _bounce_cd.keys():
		_bounce_cd[id] = maxf(0.0, _bounce_cd[id] - delta)
	var origin := global_position if is_inside_tree() else position
	for p: PlayerController in players:
		if p == null or not is_instance_valid(p) or p.is_folded:
			continue
		var p_pos := p.global_position if p.is_inside_tree() else p.position
		var dist := Vector2(p_pos.x - origin.x, p_pos.z - origin.z).length()
		if dist <= GameConstants.BOUNCE_RADIUS and absf(p_pos.y - origin.y) <= 0.85:
			if _bounce_cd.get(p.get_instance_id(), 0.0) <= 0.0:
				p.velocity.y = GameConstants.BOUNCE_VELOCITY
				_bounce_cd[p.get_instance_id()] = 0.45
				_play_spring()
	for e: Node3D in enemies:
		if e == null or not is_instance_valid(e):
			continue
		var e_pos := e.global_position if e.is_inside_tree() else e.position
		var dist := Vector2(e_pos.x - origin.x, e_pos.z - origin.z).length()
		if dist <= GameConstants.BOUNCE_RADIUS and absf(e_pos.y - origin.y) <= 1.0:
			if _bounce_cd.get(e.get_instance_id(), 0.0) <= 0.0:
				_bounce_cd[e.get_instance_id()] = 0.85
				if e.has_method("apply_flap_stun"):
					e.call("apply_flap_stun", GameConstants.FLAP_STUN_DURATION)
				if e is CharacterBody3D:
					var dir := Vector3(e_pos.x - origin.x, 0.0, e_pos.z - origin.z).normalized()
					(e as CharacterBody3D).velocity = dir * 4.5 + Vector3(0.0, 5.2, 0.0)
				_play_spring()


func _play_spring() -> void:
	AudioManager.play_sfx(&"bounce", 0.08, -2.0)
	scale = Vector3(1.25, 0.65, 1.25)
	if is_inside_tree():
		var tw := create_tween()
		tw.tween_property(self, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func peel_and_remove() -> void:
	if not _active:
		return
	_active = false
	queue_free()

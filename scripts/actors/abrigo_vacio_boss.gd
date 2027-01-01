class_name AbrigoVacioBoss
extends Node3D

enum State { SHADOW, AWAKENING, REVEALED }

signal transformed()
signal line_requested(speaker: String, text: String, target: Node3D)

var state: State = State.SHADOW
var rig: CutoutRig = null

var _lamps: Array[LampSwitch] = []
var _extinguish_timer: float = GameConstants.ABRIGO_EXTINGUISH_INTERVAL
var _sweep_timer: float = GameConstants.ABRIGO_SWEEP_INTERVAL
var _sweep_radius: float = -1.0
var _sweep_mesh: MeshInstance3D = null
var _said_mid: bool = false
var _fireflies: CPUParticles3D = null
var _firefly_overlay: Sprite3D = null


func _init() -> void:
	rig = CutoutRig.new()
	rig.configure_world_height(AssetManifest.get_boss_frames("abrigo", "shadow", &"pinza_shadow"), GameConstants.ABRIGO_WORLD_HEIGHT, 3.0)
	add_child(rig)

	_sweep_mesh = MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.88
	torus.outer_radius = 1.0
	torus.rings = 28
	torus.ring_segments = 8
	_sweep_mesh.mesh = torus
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(Palette.SOFT_INDIGO.r, Palette.SOFT_INDIGO.g, Palette.SOFT_INDIGO.b, 0.80)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_sweep_mesh.material_override = mat
	_sweep_mesh.position = Vector3(0.0, 0.14, 0.0)
	_sweep_mesh.visible = false
	add_child(_sweep_mesh)


func setup(pos: Vector3, lamps: Array[LampSwitch]) -> void:
	_lamps = lamps
	state = State.SHADOW
	_extinguish_timer = GameConstants.ABRIGO_EXTINGUISH_INTERVAL
	_sweep_timer = GameConstants.ABRIGO_SWEEP_INTERVAL
	_sweep_radius = -1.0
	_said_mid = false
	if is_inside_tree():
		global_position = pos
	else:
		position = pos
	if _sweep_mesh != null:
		_sweep_mesh.visible = false
	_refresh_visuals()


func step_boss(delta: float, players: Array[PlayerController]) -> void:
	if state == State.REVEALED:
		if _sweep_mesh != null:
			_sweep_mesh.visible = false
		return

	var lit_count := 0
	for l: LampSwitch in _lamps:
		if l != null and is_instance_valid(l) and l.is_lit:
			lit_count += 1

	if lit_count >= _lamps.size() and not _lamps.is_empty():
		reveal_sweater()
		return
	elif lit_count >= 2 and state == State.SHADOW:
		state = State.AWAKENING
		_refresh_visuals()
		if not _said_mid:
			_said_mid = true
			line_requested.emit(UiStrings.BOSS_ABRIGO_NAME, UiStrings.BUBBLE_CAP4_MID, self)
	elif lit_count < 2 and state == State.AWAKENING:
		state = State.SHADOW
		_refresh_visuals()

	# Periodically dims one distant lit lamp gently (never all at once!)
	_extinguish_timer -= delta
	if _extinguish_timer <= 0.0:
		_extinguish_timer = GameConstants.ABRIGO_EXTINGUISH_INTERVAL
		if lit_count >= 1 and lit_count < _lamps.size():
			for l: LampSwitch in _lamps:
				if l != null and is_instance_valid(l) and l.is_lit:
					l.extinguish()
					AudioManager.play_sfx(&"lamp_off", 0.05, -3.0)
					break

	# Gentle dodgeable indigo sweep ring
	_sweep_timer -= delta
	if _sweep_timer <= 0.0:
		_sweep_timer = GameConstants.ABRIGO_SWEEP_INTERVAL
		_sweep_radius = 0.8
	if _sweep_radius >= 0.0:
		_sweep_radius += 3.2 * delta
		if _sweep_mesh != null:
			_sweep_mesh.visible = true
			_sweep_mesh.scale = Vector3(_sweep_radius, 1.0, _sweep_radius)
		var origin := global_position if is_inside_tree() else position
		for p: PlayerController in players:
			if p == null or not is_instance_valid(p) or p.is_folded:
				continue
			var pp := p.global_position if p.is_inside_tree() else p.position
			var dist := Vector2(pp.x - origin.x, pp.z - origin.z).length()
			if absf(dist - _sweep_radius) <= 0.42 and pp.y - origin.y < 0.4:
				var dir := Vector3(pp.x - origin.x, 0.0, pp.z - origin.z).normalized()
				p.apply_damage(1, dir * 3.0)
		if _sweep_radius > 6.5:
			_sweep_radius = -1.0
			if _sweep_mesh != null:
				_sweep_mesh.visible = false


func reveal_sweater() -> void:
	if state == State.REVEALED:
		return
	state = State.REVEALED
	if _sweep_mesh != null:
		_sweep_mesh.visible = false
	_refresh_visuals()
	if _fireflies == null and is_inside_tree():
		_fireflies = AmbientParticles.create_dust_motes(Vector3(0.0, 1.3, 0.2), Vector3(1.6, 1.3, 0.9), Palette.SUN_GOLD, 34)
		add_child(_fireflies)
	if _firefly_overlay == null:
		var ftex := AssetManifest.load_texture("res://assets/art/bosses/abrigo_fireflies.png")
		if ftex != null:
			_firefly_overlay = Sprite3D.new()
			_firefly_overlay.texture = ftex
			_firefly_overlay.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
			_firefly_overlay.pixel_size = (GameConstants.ABRIGO_WORLD_HEIGHT * 1.45) / float(maxi(1, ftex.get_height()))
			_firefly_overlay.position = Vector3(0.0, GameConstants.ABRIGO_WORLD_HEIGHT * 0.56, -0.18)
			_firefly_overlay.shaded = false
			add_child(_firefly_overlay)
	if rig != null:
		rig.trigger_squash(Vector3(1.12, 1.15, 1.0), 0.35)
	AudioManager.play_bgm(&"finale", 1.2, -5.0)
	AudioManager.play_sfx(&"victory_chime", 0.0, -1.0)
	line_requested.emit(UiStrings.BOSS_ABRIGO_NAME, UiStrings.BUBBLE_CAP4_LIGHT, self)
	transformed.emit()


func _refresh_visuals() -> void:
	if rig == null:
		return
	match state:
		State.SHADOW:
			rig.configure_world_height(AssetManifest.get_boss_frames("abrigo", "shadow", &"pinza_shadow"), GameConstants.ABRIGO_WORLD_HEIGHT, 3.0)
			rig.set_tint(Color.WHITE)
		State.AWAKENING:
			rig.configure_world_height(AssetManifest.get_boss_frames("abrigo", "awakening", &"pinza_stunned"), GameConstants.ABRIGO_WORLD_HEIGHT, 3.0)
			rig.set_tint(Color.WHITE)
		State.REVEALED:
			rig.configure_world_height(AssetManifest.get_boss_frames("abrigo", "sweater", &"pinza_calmed"), GameConstants.ABRIGO_WORLD_HEIGHT * 0.92, 3.0)
			rig.set_tint(Color.WHITE)

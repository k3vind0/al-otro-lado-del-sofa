extends Node

var _bgm_a: AudioStreamPlayer
var _bgm_b: AudioStreamPlayer
var _bgm_active_a: bool = true
var _current_bgm: StringName = &""
var _sfx_pool: Array[AudioStreamPlayer] = []
var _sfx_cursor: int = 0
var _stream_cache: Dictionary = {}
var _rng := RandomNumberGenerator.new()
var _is_headless: bool = false


func _ready() -> void:
	_rng.randomize()
	_is_headless = (DisplayServer.get_name() == "headless")
	_bgm_a = AudioStreamPlayer.new()
	_bgm_b = AudioStreamPlayer.new()
	_bgm_a.volume_db = -36.0
	_bgm_b.volume_db = -36.0
	add_child(_bgm_a)
	add_child(_bgm_b)
	for _i in 8:
		var p := AudioStreamPlayer.new()
		add_child(p)
		_sfx_pool.append(p)


func play_bgm(key: StringName, fade_sec: float = 0.85, target_db: float = -7.0) -> void:
	if _is_headless or _current_bgm == key:
		return
	var path: String = str(AssetManifest.BGM_STREAMS.get(key, ""))
	if path.is_empty():
		return
	var stream := _load_stream(path)
	if stream == null:
		return
	if stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = true
	_current_bgm = key
	var incoming := _bgm_b if _bgm_active_a else _bgm_a
	var outgoing := _bgm_a if _bgm_active_a else _bgm_b
	_bgm_active_a = not _bgm_active_a

	incoming.stream = stream
	incoming.volume_db = -36.0
	incoming.play()
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(incoming, "volume_db", target_db, fade_sec)
	if outgoing.playing:
		tw.tween_property(outgoing, "volume_db", -40.0, fade_sec)
		tw.chain().tween_callback(outgoing.stop)


func stop_bgm(fade_sec: float = 0.6) -> void:
	_current_bgm = &""
	for p: AudioStreamPlayer in [_bgm_a, _bgm_b]:
		if p != null and p.playing:
			var tw := create_tween()
			tw.tween_property(p, "volume_db", -40.0, fade_sec)
			tw.tween_callback(p.stop)


func play_sfx(key: StringName, pitch_jitter: float = 0.06, volume_db: float = -3.0) -> void:
	if _is_headless or _sfx_pool.is_empty():
		return
	var path: String = str(AssetManifest.SFX_STREAMS.get(key, ""))
	if path.is_empty():
		return
	var stream := _load_stream(path)
	if stream == null:
		return
	var player := _sfx_pool[_sfx_cursor]
	_sfx_cursor = (_sfx_cursor + 1) % _sfx_pool.size()
	player.stream = stream
	player.volume_db = volume_db
	player.pitch_scale = 1.0 + _rng.randf_range(-pitch_jitter, pitch_jitter) if pitch_jitter > 0.0 else 1.0
	player.play()


func _load_stream(res_path: String) -> AudioStream:
	if _stream_cache.has(res_path):
		return _stream_cache[res_path] as AudioStream
	if ResourceLoader.exists(res_path):
		var res := load(res_path)
		if res is AudioStream:
			_stream_cache[res_path] = res
			return res as AudioStream
	return null

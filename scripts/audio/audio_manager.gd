class_name AudioManagerNode
extends Node
## Manages crossfading stereo BGM loops and pooled SFX with subtle pitch variation.
## Safely operates as a silent no-op when running with Godot --headless.

const BGM_DIR: String = "res://assets/audio/bgm/"
const SFX_DIR: String = "res://assets/audio/sfx/"
const SFX_POOL_SIZE: int = 12
const BGM_TARGET_DB: float = -7.5
const BGM_SILENT_DB: float = -48.0

const BGM_ALIASES: Dictionary = {
	"menu": "bgm_menu_codex",
	"codex": "bgm_menu_codex",
	"lobby": "bgm_lobby_forge",
	"forge": "bgm_lobby_forge",
	"dungeon": "bgm_dungeon_combat",
	"combat": "bgm_dungeon_combat",
	"boss": "bgm_boss_hombre_vacio",
}

const SFX_ALIASES: Dictionary = {
	"pistola": "sfx_pistola",
	"escopeta": "sfx_escopeta",
	"rifle": "sfx_rifle",
	"baculo": "sfx_baculo",
	"ballesta": "sfx_ballesta",
	"canon": "sfx_canon",
	"revolver_vacio": "sfx_revolver_vacio",
	"dodge": "sfx_dodge",
	"shield_hit": "sfx_shield_hit",
	"shield_break": "sfx_shield_break",
	"shield_regen": "sfx_shield_regen",
	"hp_hit": "sfx_hp_hit",
	"player_death": "sfx_player_death",
	"coin": "sfx_coin",
	"chest_open": "sfx_chest_open",
	"upgrade": "sfx_upgrade",
	"ult_nilo": "sfx_ult_nilo",
	"ult_sera": "sfx_ult_sera",
	"ult_bram": "sfx_ult_bram",
	"enemy_hit": "sfx_enemy_hit",
	"enemy_death": "sfx_enemy_death",
	"boss_roar": "sfx_boss_roar",
	"boss_slam": "sfx_boss_slam",
	"book_page": "sfx_book_page",
	"door_seal": "sfx_door_seal",
	"door_open": "sfx_door_open",
	"jump": "sfx_jump",
	"land": "sfx_land",
	"seismic_land": "sfx_seismic_land",
	"barrel_explode": "sfx_barrel_explode",
	"crate_break": "sfx_crate_break",
	"crystal_chain": "sfx_crystal_chain",
	"lanza_rayo": "sfx_lanza_rayo",
	"grimorio_eco": "sfx_grimorio_eco",
	"relic_pick": "sfx_relic_pick",
	"statue_blessing": "sfx_statue_blessing",
}

var _is_headless: bool = false
var _bgm_players: Array[AudioStreamPlayer] = []
var _active_bgm_idx: int = 0
var _current_bgm_id: String = ""
var _bgm_tween: Tween
var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_cursor: int = 0
var _stream_cache: Dictionary = {}
var _master_muted: bool = false
var _bgm_volume_scale_db: float = 0.0
var _sfx_volume_scale_db: float = 0.0
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_rng.randomize()
	_is_headless = DisplayServer.get_name() == "headless" or AudioServer.get_driver_name() == "Dummy"
	_ensure_buses()

	for i in range(2):
		var bgm := AudioStreamPlayer.new()
		bgm.name = "BGMPlayer_%d" % i
		bgm.bus = _bus_or_master("Music")
		bgm.volume_db = BGM_SILENT_DB
		add_child(bgm)
		_bgm_players.append(bgm)

	for i in range(SFX_POOL_SIZE):
		var sfx := AudioStreamPlayer.new()
		sfx.name = "SFXPlayer_%d" % i
		sfx.bus = _bus_or_master("SFX")
		add_child(sfx)
		_sfx_players.append(sfx)


func _ensure_buses() -> void:
	for bus_name in ["Music", "SFX"]:
		if AudioServer.get_bus_index(bus_name) == -1:
			var idx: int = AudioServer.bus_count
			AudioServer.add_bus(idx)
			AudioServer.set_bus_name(idx, bus_name)
			AudioServer.set_bus_send(idx, "Master")


func _bus_or_master(bus_name: String) -> StringName:
	if AudioServer.get_bus_index(bus_name) != -1:
		return StringName(bus_name)
	return &"Master"


func is_headless_audio() -> bool:
	return _is_headless


func get_current_bgm_id() -> String:
	return _current_bgm_id


func set_muted(muted: bool) -> void:
	_master_muted = muted
	var master_idx: int = AudioServer.get_bus_index("Master")
	if master_idx >= 0:
		AudioServer.set_bus_mute(master_idx, muted)


func set_bgm_volume_db(offset_db: float) -> void:
	_bgm_volume_scale_db = clampf(offset_db, -36.0, 6.0)
	var bus_idx: int = AudioServer.get_bus_index("Music")
	if bus_idx >= 0:
		AudioServer.set_bus_volume_db(bus_idx, _bgm_volume_scale_db)


func set_sfx_volume_db(offset_db: float) -> void:
	_sfx_volume_scale_db = clampf(offset_db, -36.0, 6.0)
	var bus_idx: int = AudioServer.get_bus_index("SFX")
	if bus_idx >= 0:
		AudioServer.set_bus_volume_db(bus_idx, _sfx_volume_scale_db)


func play_bgm(track_id_or_path: String, fade_sec: float = 1.25) -> void:
	var key: String = _resolve_bgm_id(track_id_or_path)
	if key.is_empty():
		return
	if key == _current_bgm_id and _bgm_players[_active_bgm_idx].playing:
		return
	_current_bgm_id = key
	if _is_headless:
		return

	var path: String = track_id_or_path if track_id_or_path.begins_with("res://") else BGM_DIR + key + ".ogg"
	var stream: AudioStream = _load_stream_cached(path)
	if stream == null:
		return
	if stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = true
	elif stream is AudioStreamWAV:
		(stream as AudioStreamWAV).loop_mode = AudioStreamWAV.LOOP_FORWARD

	var old_player: AudioStreamPlayer = _bgm_players[_active_bgm_idx]
	_active_bgm_idx = 1 - _active_bgm_idx
	var new_player: AudioStreamPlayer = _bgm_players[_active_bgm_idx]

	new_player.stream = stream
	new_player.volume_db = BGM_SILENT_DB
	new_player.play()

	if _bgm_tween != null and _bgm_tween.is_valid():
		_bgm_tween.kill()
	if fade_sec <= 0.05:
		old_player.stop()
		old_player.volume_db = BGM_SILENT_DB
		new_player.volume_db = BGM_TARGET_DB
		return

	_bgm_tween = create_tween()
	_bgm_tween.set_parallel(true)
	_bgm_tween.set_trans(Tween.TRANS_SINE)
	_bgm_tween.set_ease(Tween.EASE_IN_OUT)
	_bgm_tween.tween_property(new_player, "volume_db", BGM_TARGET_DB, fade_sec)
	if old_player.playing:
		_bgm_tween.tween_property(old_player, "volume_db", BGM_SILENT_DB, fade_sec)
		_bgm_tween.chain().tween_callback(old_player.stop)


func stop_bgm(fade_sec: float = 0.8) -> void:
	_current_bgm_id = ""
	if _is_headless:
		return
	if _bgm_tween != null and _bgm_tween.is_valid():
		_bgm_tween.kill()
	var old_player: AudioStreamPlayer = _bgm_players[_active_bgm_idx]
	if not old_player.playing:
		return
	if fade_sec <= 0.05:
		old_player.stop()
		old_player.volume_db = BGM_SILENT_DB
		return
	_bgm_tween = create_tween()
	_bgm_tween.tween_property(old_player, "volume_db", BGM_SILENT_DB, fade_sec)
	_bgm_tween.tween_callback(old_player.stop)


func play_sfx(sfx_name_or_path: String, volume_db: float = -2.5, pitch_jitter: float = 0.06) -> void:
	if _is_headless or _master_muted:
		return
	var path: String = _resolve_sfx_path(sfx_name_or_path)
	if path.is_empty():
		return
	var stream: AudioStream = _load_stream_cached(path)
	if stream == null:
		return

	var player: AudioStreamPlayer = _sfx_players[_sfx_cursor]
	_sfx_cursor = (_sfx_cursor + 1) % _sfx_players.size()
	player.stream = stream
	player.volume_db = volume_db
	player.pitch_scale = _rng.randf_range(1.0 - pitch_jitter, 1.0 + pitch_jitter) if pitch_jitter > 0.0 else 1.0
	player.play()


func play_sfx_3d(sfx_name_or_path: String, _world_pos: Vector3, volume_db: float = -2.5, pitch_jitter: float = 0.06) -> void:
	play_sfx(sfx_name_or_path, volume_db, pitch_jitter)


func _resolve_bgm_id(raw: String) -> String:
	var s: String = raw.strip_edges()
	if s.begins_with("res://"):
		return s.get_file().get_basename()
	if BGM_ALIASES.has(s):
		return String(BGM_ALIASES[s])
	return s


func _resolve_sfx_path(raw: String) -> String:
	var s: String = raw.strip_edges()
	if s.is_empty():
		return ""
	if s.begins_with("res://"):
		return s
	var clean: String = s.get_file().get_basename()
	if SFX_ALIASES.has(clean):
		return SFX_DIR + String(SFX_ALIASES[clean]) + ".wav"
	if not clean.begins_with("sfx_"):
		clean = "sfx_" + clean
	return SFX_DIR + clean + ".wav"


func _load_stream_cached(path: String) -> AudioStream:
	if _stream_cache.has(path):
		return _stream_cache[path] as AudioStream
	if not ResourceLoader.exists(path):
		_stream_cache[path] = null
		return null
	var res: Resource = load(path)
	var stream: AudioStream = res as AudioStream
	_stream_cache[path] = stream
	return stream

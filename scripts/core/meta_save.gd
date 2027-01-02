class_name MetaSave
extends RefCounted
## Persistent roguelike meta-progression stored in JSON (overridable path for tests).

signal meta_changed

const DEFAULT_SAVE_PATH: String = "user://umbra_meta_v2.json"

const UPGRADE_KEYS: Array[String] = [
	"hp_level",
	"shield_level",
	"damage_level",
	"gold_level",
	"ult_level",
]

const UPGRADE_BASE_COSTS: Dictionary[String, Array] = {
	"hp_level": [15, 30, 55],
	"shield_level": [15, 30, 55],
	"damage_level": [20, 38, 65],
	"gold_level": [12, 26, 48],
	"ult_level": [18, 34, 60],
}

var save_path: String = DEFAULT_SAVE_PATH

var memory_shards: int = 0
var hp_level: int = 0
var shield_level: int = 0
var damage_level: int = 0
var gold_level: int = 0
var ult_level: int = 0
var selected_hero_id: String = "nilo"
var best_chapter: int = 1
var runs_completed: int = 0
var codex_seen: bool = false


func _init(custom_path: String = DEFAULT_SAVE_PATH) -> void:
	save_path = custom_path if not custom_path.is_empty() else DEFAULT_SAVE_PATH


func set_save_path(path: String) -> void:
	if not path.is_empty():
		save_path = path


func reset_save(delete_file: bool = false) -> void:
	memory_shards = 0
	hp_level = 0
	shield_level = 0
	damage_level = 0
	gold_level = 0
	ult_level = 0
	selected_hero_id = "nilo"
	best_chapter = 1
	runs_completed = 0
	codex_seen = false
	if delete_file and FileAccess.file_exists(save_path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(save_path))
	meta_changed.emit()


func load_save() -> bool:
	if not FileAccess.file_exists(save_path):
		return false
	var file: FileAccess = FileAccess.open(save_path, FileAccess.READ)
	if file == null:
		return false
	var raw: String = file.get_as_text()
	file.close()
	var parsed: Variant = JSON.parse_string(raw)
	if typeof(parsed) != TYPE_DICTIONARY:
		return false
	from_dict(parsed as Dictionary)
	meta_changed.emit()
	return true


func save_to_disk() -> bool:
	var file: FileAccess = FileAccess.open(save_path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(JSON.stringify(to_dict(), "\t"))
	file.close()
	return true


func to_dict() -> Dictionary:
	return {
		"version": 2,
		"memory_shards": memory_shards,
		"hp_level": hp_level,
		"shield_level": shield_level,
		"damage_level": damage_level,
		"gold_level": gold_level,
		"ult_level": ult_level,
		"selected_hero_id": selected_hero_id,
		"best_chapter": best_chapter,
		"runs_completed": runs_completed,
		"codex_seen": codex_seen,
	}


func from_dict(data: Dictionary) -> void:
	memory_shards = maxi(0, int(data.get("memory_shards", 0)))
	hp_level = clampi(int(data.get("hp_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	shield_level = clampi(int(data.get("shield_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	damage_level = clampi(int(data.get("damage_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	gold_level = clampi(int(data.get("gold_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	ult_level = clampi(int(data.get("ult_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	var hero_val: String = str(data.get("selected_hero_id", "nilo"))
	selected_hero_id = hero_val if HeroDB.has_hero(hero_val) else "nilo"
	best_chapter = maxi(1, int(data.get("best_chapter", 1)))
	runs_completed = maxi(0, int(data.get("runs_completed", 0)))
	codex_seen = bool(data.get("codex_seen", false))


func add_shards(amount: int) -> void:
	if amount <= 0:
		return
	memory_shards += amount
	meta_changed.emit()


func set_selected_hero(hero_id: String) -> void:
	if HeroDB.has_hero(hero_id) and selected_hero_id != hero_id:
		selected_hero_id = hero_id
		meta_changed.emit()


func mark_codex_seen() -> void:
	if not codex_seen:
		codex_seen = true
		meta_changed.emit()


func record_chapter_reached(chapter: int) -> void:
	if chapter > best_chapter:
		best_chapter = chapter
		meta_changed.emit()


func record_run_completed() -> void:
	runs_completed += 1
	meta_changed.emit()


func get_upgrade_level(stat_key: String) -> int:
	match stat_key:
		"hp_level":
			return hp_level
		"shield_level":
			return shield_level
		"damage_level":
			return damage_level
		"gold_level":
			return gold_level
		"ult_level":
			return ult_level
		_:
			return 0


func get_upgrade_cost(stat_key: String) -> int:
	if not UPGRADE_BASE_COSTS.has(stat_key):
		return -1
	var lvl: int = get_upgrade_level(stat_key)
	if lvl >= V2Constants.MAX_UPGRADE_LEVEL:
		return -1
	var table: Array = UPGRADE_BASE_COSTS[stat_key]
	if lvl < 0 or lvl >= table.size():
		return -1
	var cost: int = int(table[lvl])
	return cost


func can_upgrade(stat_key: String) -> bool:
	var cost: int = get_upgrade_cost(stat_key)
	return cost > 0 and memory_shards >= cost


func purchase_upgrade(stat_key: String) -> bool:
	var cost: int = get_upgrade_cost(stat_key)
	if cost <= 0 or memory_shards < cost:
		return false
	memory_shards -= cost
	match stat_key:
		"hp_level":
			hp_level += 1
		"shield_level":
			shield_level += 1
		"damage_level":
			damage_level += 1
		"gold_level":
			gold_level += 1
		"ult_level":
			ult_level += 1
		_:
			memory_shards += cost
			return false
	meta_changed.emit()
	return true


func get_damage_multiplier() -> float:
	return 1.0 + float(damage_level) * V2Constants.META_DMG_PER_LEVEL


func get_gold_multiplier() -> float:
	return 1.0 + float(gold_level) * V2Constants.META_GOLD_PER_LEVEL


func get_ult_charge_multiplier() -> float:
	return 1.0 + float(ult_level) * V2Constants.META_ULT_PER_LEVEL

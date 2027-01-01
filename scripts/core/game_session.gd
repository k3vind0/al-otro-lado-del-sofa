extends Node

const SAVE_PATH: String = "user://sofa_save.json"

var p1_character: int = 0
var p2_character: int = 1
var p2_enabled: bool = false
var unlocked_chapters: int = 1
var completed_chapters: Array[int] = []
var unlocked_postcards: Array[int] = []
var unlock_all_debug: bool = false
var has_seen_intro: bool = false
var current_chapter: int = 1


func _ready() -> void:
	load_from_disk()


func reset_new_adventure(persist: bool = true) -> void:
	unlocked_chapters = 1
	completed_chapters.clear()
	unlocked_postcards.clear()
	has_seen_intro = false
	current_chapter = 1
	unlock_all_debug = false
	if persist:
		save_to_disk()


func is_chapter_unlocked(chapter_num: int) -> bool:
	return unlock_all_debug or chapter_num <= unlocked_chapters


func is_postcard_unlocked(postcard_num: int) -> bool:
	return unlock_all_debug or unlocked_postcards.has(postcard_num)


func complete_chapter(chapter_num: int, persist: bool = true) -> void:
	if not completed_chapters.has(chapter_num):
		completed_chapters.append(chapter_num)
	if not unlocked_postcards.has(chapter_num):
		unlocked_postcards.append(chapter_num)
	unlocked_chapters = maxi(unlocked_chapters, mini(4, chapter_num + 1))
	if persist:
		save_to_disk()


func has_progress() -> bool:
	return has_seen_intro or not completed_chapters.is_empty() or unlocked_chapters > 1


func save_to_disk(path: String = SAVE_PATH) -> void:
	var data := {
		"p1_character": p1_character,
		"p2_character": p2_character,
		"p2_enabled": p2_enabled,
		"unlocked_chapters": unlocked_chapters,
		"completed_chapters": completed_chapters,
		"unlocked_postcards": unlocked_postcards,
		"has_seen_intro": has_seen_intro,
		"current_chapter": current_chapter,
	}
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(data))


func load_from_disk(path: String = SAVE_PATH) -> void:
	if not FileAccess.file_exists(path):
		return
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if not (parsed is Dictionary):
		return
	var d := parsed as Dictionary
	p1_character = clampi(int(d.get("p1_character", 0)), 0, 3)
	p2_character = clampi(int(d.get("p2_character", 1)), 0, 3)
	p2_enabled = bool(d.get("p2_enabled", false))
	unlocked_chapters = clampi(int(d.get("unlocked_chapters", 1)), 1, 4)
	has_seen_intro = bool(d.get("has_seen_intro", false))
	current_chapter = clampi(int(d.get("current_chapter", 1)), 1, 4)
	completed_chapters.clear()
	for v: Variant in d.get("completed_chapters", []):
		completed_chapters.append(int(v))
	unlocked_postcards.clear()
	for v: Variant in d.get("unlocked_postcards", []):
		unlocked_postcards.append(int(v))

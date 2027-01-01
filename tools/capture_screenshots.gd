extends SceneTree

const OUT_DIR: String = "C:/Users/LENOVO/.gemini/antigravity/brain/db93e273-c9a3-4d85-b871-2be1a73fb27a/scratch/shots"


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	await process_frame
	var session: Node = root.get_node("GameSession")
	session.set("unlock_all_debug", true)
	session.set("unlocked_chapters", 4)
	session.set("unlocked_postcards", [1, 2, 3, 4])
	session.set("p2_enabled", true)
	session.set("p1_character", 0)
	session.set("p2_character", 1)

	await _shot("shot_01_title.png", "res://scenes/title_screen.tscn", 10)
	await _shot("shot_02_intro.png", "res://scenes/story_intro.tscn", 10)
	await _shot("shot_03_hub.png", "res://scenes/hub_desk.tscn", 16)
	await _shot("shot_04_album.png", "res://scenes/postcard_album.tscn", 10)
	await _shot("shot_05_cap1.png", "res://scenes/chapters/chapter_1_mesita.tscn", 28)
	await _shot("shot_06_cap2_boss.png", "res://scenes/chapters/chapter_2_calcetines.tscn", 28)
	await _shot("shot_07_cap3.png", "res://scenes/chapters/chapter_3_cojines.tscn", 28)
	await _shot("shot_08_cap4_boss.png", "res://scenes/chapters/chapter_4_ventana.tscn", 28)
	await _shot_cap4_revealed("shot_09_cap4_revealed.png")
	await _shot("shot_10_finale.png", "res://scenes/finale_screen.tscn", 10)

	print("SCREENSHOTS DONE -> " + OUT_DIR)
	quit(0)


func _shot(filename: String, scene_path: String, wait_frames: int) -> void:
	change_scene_to_file(scene_path)
	for _i in wait_frames:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	if img != null:
		var dest := OUT_DIR + "/" + filename
		img.save_png(dest)
		print("SAVED: " + dest + " (" + str(img.get_width()) + "x" + str(img.get_height()) + ")")


func _shot_cap4_revealed(filename: String) -> void:
	change_scene_to_file("res://scenes/chapters/chapter_4_ventana.tscn")
	for _i in 20:
		await process_frame
	var cur := current_scene
	if cur != null:
		var lamps_v: Variant = cur.get("lamps")
		if lamps_v is Array:
			for l: Variant in (lamps_v as Array):
				if l != null and is_instance_valid(l) and (l as Object).has_method("interact"):
					(l as Object).call("interact")
		var abrigo_v: Variant = cur.get("abrigo_boss")
		if abrigo_v != null and is_instance_valid(abrigo_v) and (abrigo_v as Object).has_method("reveal_sweater"):
			(abrigo_v as Object).call("reveal_sweater")
	for _i in 18:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	if img != null:
		var dest := OUT_DIR + "/" + filename
		img.save_png(dest)
		print("SAVED: " + dest)

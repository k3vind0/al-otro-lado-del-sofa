extends SceneTree
## Headless compile-check for every .gd script in res:// (excluding addons/.godot).
## Exits non-zero if any script fails to load/parse.


func _initialize() -> void:
	var paths: Array[String] = []
	_collect_scripts("res://", paths)
	paths.sort()
	var errors: int = 0
	for p in paths:
		var res: Resource = load(p)
		if res == null or not (res is GDScript):
			errors += 1
			push_error("COMPILE FAIL: %s" % p)
		else:
			var sc := res as GDScript
			if not sc.can_instantiate() and sc.get_instance_base_type() != &"RefCounted":
				# Some pure static/abstract scripts still load cleanly; verify reload ok.
				var err: Error = sc.reload(false)
				if err != OK:
					errors += 1
					push_error("RELOAD FAIL (%d): %s" % [err, p])
	print("Checked %d scripts, %d errors" % [paths.size(), errors])
	quit(1 if errors > 0 else 0)


func _collect_scripts(dir_path: String, out: Array[String]) -> void:
	for f in DirAccess.get_files_at(dir_path):
		if f.ends_with(".gd"):
			out.append(dir_path.path_join(f))
	for sub in DirAccess.get_directories_at(dir_path):
		if sub.begins_with(".") or sub == "blender" or sub == "tools":
			continue
		_collect_scripts(dir_path.path_join(sub), out)

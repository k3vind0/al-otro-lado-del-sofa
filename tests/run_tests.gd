extends SceneTree

const SUITES: Array[String] = [
	"res://tests/test_input_and_config.gd",
	"res://tests/test_diorama_glb.gd",
	"res://tests/test_cutout_visuals.gd",
	"res://tests/test_light_zones.gd",
	"res://tests/test_player_controller.gd",
	"res://tests/test_props_and_stickers.gd",
	"res://tests/test_actions_and_kits.gd",
	"res://tests/test_pinza_enemy.gd",
	"res://tests/test_room_flow.gd",
	"res://tests/test_v1_campaign.gd",
]


func _initialize() -> void:
	call_deferred("_run_all")


func _get_suite_filter() -> String:
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--suite="):
			return arg.substr("--suite=".length()).strip_edges()
	var seen_sep := false
	for arg: String in OS.get_cmdline_args():
		if arg == "--":
			seen_sep = true
			continue
		if seen_sep and arg.begins_with("--suite="):
			return arg.substr("--suite=".length()).strip_edges()
	return ""


func _run_all() -> void:
	await process_frame
	var suite_filter := _get_suite_filter()
	var total_passed := 0
	var total_failed := 0
	var matched_suites := 0

	for suite_path: String in SUITES:
		var suite_name := suite_path.get_file().get_basename()
		if not suite_filter.is_empty() and suite_name != suite_filter:
			continue
		matched_suites += 1
		var script_res: Resource = load(suite_path)
		if script_res == null or not (script_res is GDScript):
			total_failed += 1
			printerr("FAIL [%s] could not load script %s" % [suite_name, suite_path])
			continue
		var suite_script := script_res as GDScript
		if not suite_script.can_instantiate():
			total_failed += 1
			printerr("FAIL [%s] script cannot instantiate (parse error?): %s" % [suite_name, suite_path])
			continue
		var suite_obj: Variant = suite_script.new()
		if suite_obj == null:
			total_failed += 1
			printerr("FAIL [%s] could not instantiate script %s" % [suite_name, suite_path])
			continue
		if "root" in suite_obj:
			suite_obj.set("root", root)
		if "tree" in suite_obj:
			suite_obj.set("tree", self)

		var test_methods: Array[String] = []
		for method_info: Dictionary in suite_script.get_script_method_list():
			var method_name: String = str(method_info.get("name", ""))
			if method_name.begins_with("test_"):
				test_methods.append(method_name)
		test_methods.sort()

		if test_methods.is_empty():
			total_failed += 1
			printerr("FAIL [%s] no test_* methods found" % suite_name)
			continue

		for method_name: String in test_methods:
			var t := TestAssert.new()
			await suite_obj.call(method_name, t)
			await process_frame
			if t.failures.is_empty() and t.checks > 0:
				total_passed += 1
				print("PASS %s::%s (%d checks)" % [suite_name, method_name, t.checks])
			else:
				total_failed += 1
				if t.checks == 0 and t.failures.is_empty():
					printerr("FAIL %s::%s (0 assertions executed)" % [suite_name, method_name])
				else:
					printerr("FAIL %s::%s -> %s" % [suite_name, method_name, " | ".join(t.failures)])

	if matched_suites == 0:
		total_failed += 1
		printerr("FAIL no suites matched filter '%s'" % suite_filter)

	print("SUMMARY: %d passed, %d failed (%d suite(s))" % [total_passed, total_failed, matched_suites])
	await process_frame
	quit(1 if total_failed > 0 else 0)

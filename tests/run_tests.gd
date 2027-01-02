extends SceneTree
## Master headless SceneTree test runner for UMBRA v2.
## Usage: Godot_v4.8-stable_win64_console.exe --headless --path . --script res://tests/run_tests.gd

var passed: int = 0
var failed: int = 0


func _initialize() -> void:
	await process_frame
	print("=== UMBRA v3 HEADLESS TEST SUITE ===")

	var suites: Array[String] = [
		"res://tests/test_core_and_camera.gd",
		"res://tests/test_ui_layout.gd",
		"res://tests/test_gameplay_systems.gd",
		"res://tests/test_v3_regressions.gd",
		"res://tests/test_world_integration.gd",
	]

	for suite_path in suites:
		if not ResourceLoader.exists(suite_path):
			print("[SKIP] %s (not created yet)" % suite_path)
			continue
		var script_res: Resource = load(suite_path)
		if script_res == null or not (script_res is GDScript):
			failed += 1
			push_error("FAIL suite load: %s" % suite_path)
			continue
		var suite_obj: Variant = (script_res as GDScript).new()
		if suite_obj == null or not suite_obj.has_method("run_suite"):
			failed += 1
			push_error("FAIL suite missing run_suite(): %s" % suite_path)
			continue
		print("--- Running %s ---" % suite_path.get_file())
		var ok: Variant = await suite_obj.call("run_suite", self)
		if ok != true:
			failed += 1
			push_error("FAIL %s: did not return true (runtime error?)" % suite_path)

	# Allow deferred queue_free() nodes to drain before shutdown.
	await process_frame
	await process_frame
	print("Results: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)


func assert_true(cond: bool, label: String) -> void:
	if cond:
		passed += 1
	else:
		failed += 1
		push_error("FAIL %s: expected true, got false" % label)


func assert_eq(actual: Variant, expected: Variant, label: String) -> void:
	if actual == expected:
		passed += 1
	else:
		failed += 1
		push_error("FAIL %s: expected %s, got %s" % [label, str(expected), str(actual)])


func assert_near(actual: float, expected: float, tol: float, label: String) -> void:
	if absf(actual - expected) <= tol:
		passed += 1
	else:
		failed += 1
		push_error("FAIL %s: expected %.3f ± %.3f, got %.3f" % [label, expected, tol, actual])

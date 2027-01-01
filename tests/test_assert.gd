class_name TestAssert
extends RefCounted

var checks: int = 0
var failures: Array[String] = []


func eq(actual: Variant, expected: Variant, msg: String = "") -> void:
	checks += 1
	if actual != expected:
		var detail := "expected %s, got %s" % [str(expected), str(actual)]
		failures.append(detail if msg.is_empty() else "%s (%s)" % [msg, detail])


func near(actual: float, expected: float, tol: float = 0.001, msg: String = "") -> void:
	checks += 1
	if absf(actual - expected) > tol:
		var detail := "expected %s +/- %s, got %s" % [str(expected), str(tol), str(actual)]
		failures.append(detail if msg.is_empty() else "%s (%s)" % [msg, detail])


func is_true(cond: bool, msg: String = "") -> void:
	checks += 1
	if not cond:
		failures.append("expected true" if msg.is_empty() else "%s (expected true)" % msg)


func is_false(cond: bool, msg: String = "") -> void:
	checks += 1
	if cond:
		failures.append("expected false" if msg.is_empty() else "%s (expected false)" % msg)


func gt(actual: float, threshold: float, msg: String = "") -> void:
	checks += 1
	if not (actual > threshold):
		var detail := "expected > %s, got %s" % [str(threshold), str(actual)]
		failures.append(detail if msg.is_empty() else "%s (%s)" % [msg, detail])

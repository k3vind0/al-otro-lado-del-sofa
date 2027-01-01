extends RefCounted

var root: Window
var tree: SceneTree


func test_glb_imports_with_anchors_and_colliders(t: TestAssert) -> void:
	var packed := load("res://assets/models/mesita_de_noche.glb") as PackedScene
	t.is_true(packed != null, "mesita_de_noche.glb must load as PackedScene")
	if packed == null:
		return
	var inst := packed.instantiate()
	for anchor_name: String in [
		"Spawn_P1",
		"Spawn_P2",
		"Lamp_Switch_Anchor",
		"Flap_Anchor",
		"Flap_Safe_Left",
		"Flap_Safe_Right",
		"Pinza_Spawn_1",
		"Pinza_Spawn_2",
		"Camera_Anchor",
	]:
		t.is_true(inst.find_child(anchor_name, true, false) != null, "missing anchor " + anchor_name)
	var lamp_anchor := inst.find_child("Lamp_Switch_Anchor", true, false) as Node3D
	var flap_anchor := inst.find_child("Flap_Anchor", true, false) as Node3D
	if lamp_anchor != null:
		t.near(lamp_anchor.position.y, 0.65, 0.05, "Lamp_Switch_Anchor Y mismatch")
	if flap_anchor != null:
		t.near(flap_anchor.position.x, 1.5, 0.05, "Flap_Anchor X mismatch")
	var static_bodies := inst.find_children("*", "StaticBody3D", true, false)
	t.gt(static_bodies.size(), 6, "expected 7 -convcolonly StaticBody3D colliders")
	inst.free()

extends RefCounted

var root: Window
var tree: SceneTree


func test_cylinder_and_box_zones_toggle_deterministically(t: TestAssert) -> void:
	var reg := LightZoneRegistry.new()
	var lamp := LightZone.new()
	lamp.setup_cylinder(3.8, 3.0, false, LightZone.ZoneSource.LAMP)
	root.add_child(reg)
	root.add_child(lamp)
	lamp.global_position = Vector3(-2.5, 1.0, -0.6)
	reg.register_zone(lamp)
	t.eq(reg.active_zone_count(), 0, "unlit lamp must not count as active zone")
	t.is_false(reg.is_point_lit(Vector3(0.4, 0.2, -1.3)), "Pinza_1 in shadow while lamp off")
	lamp.set_lit(true)
	t.eq(reg.active_zone_count(), 1)
	t.is_true(reg.is_point_lit(Vector3(0.4, 0.2, -1.3)), "Pinza_1 lit once lamp on")
	t.is_false(reg.is_point_lit(Vector3(4.8, 0.2, 1.6)), "Pinza_2 stays in shadow")
	var flap_zone := LightZone.new()
	flap_zone.setup_box(Vector3(3.1, 2.5, 2.8), true, LightZone.ZoneSource.FLAP_OPENING)
	root.add_child(flap_zone)
	flap_zone.global_position = Vector3(3.05, 1.0, 0.0)
	reg.register_zone(flap_zone)
	t.eq(reg.active_zone_count(), 2)
	t.is_true(reg.is_point_lit(Vector3(4.0, 0.1, 0.5)), "flap corridor lights island edge")
	reg.unregister_zone(flap_zone)
	t.eq(reg.active_zone_count(), 1)
	t.is_false(reg.is_point_lit(Vector3(4.0, 0.1, 0.5)))
	flap_zone.free()
	lamp.free()
	reg.free()

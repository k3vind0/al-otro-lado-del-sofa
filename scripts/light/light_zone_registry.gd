class_name LightZoneRegistry
extends Node

signal zone_lit_changed(zone: LightZone, active: bool)

var _zones: Array[LightZone] = []


func register_zone(zone: LightZone) -> void:
	if zone == null or _zones.has(zone):
		return
	_zones.append(zone)
	var cb := Callable(self, "_on_zone_lit_changed")
	if not zone.lit_state_changed.is_connected(cb):
		zone.lit_state_changed.connect(cb)


func unregister_zone(zone: LightZone) -> void:
	if zone == null:
		return
	var idx := _zones.find(zone)
	if idx == -1:
		return
	_zones.remove_at(idx)
	var cb := Callable(self, "_on_zone_lit_changed")
	if zone.lit_state_changed.is_connected(cb):
		zone.lit_state_changed.disconnect(cb)


func is_point_lit(world_pos: Vector3) -> bool:
	for zone: LightZone in _zones:
		if is_instance_valid(zone) and zone.contains_world_point(world_pos):
			return true
	return false


func is_body_lit(body: Node3D) -> bool:
	if body == null:
		return false
	var sample_pos: Vector3 = (body.global_position if body.is_inside_tree() else body.position) + Vector3(0.0, 0.35, 0.0)
	if is_point_lit(sample_pos):
		return true
	for zone: LightZone in _zones:
		if is_instance_valid(zone) and zone.is_lit and zone.is_inside_tree() and zone.monitoring:
			if zone.overlaps_body(body):
				return true
	return false


func active_zone_count() -> int:
	var count := 0
	for zone: LightZone in _zones:
		if is_instance_valid(zone) and zone.is_lit:
			count += 1
	return count


func _on_zone_lit_changed(zone: LightZone, active: bool) -> void:
	zone_lit_changed.emit(zone, active)

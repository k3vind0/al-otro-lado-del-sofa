extends Node
## Autoload wrapper around MetaSave (RefCounted) so persistent upgrades, selected hero,
## and codex state stay synchronized across RunState and all scenes.

signal meta_changed

var meta: MetaSave


func _ready() -> void:
	meta = MetaSave.new()
	meta.load_save()
	meta.meta_changed.connect(func() -> void: meta_changed.emit())

	# Share this single MetaSave instance with RunState autoload when present.
	if has_node("/root/RunState"):
		var rs: Node = get_node("/root/RunState")
		rs.set("meta", meta)
		var hero_id: String = meta.selected_hero_id
		if HeroDB.has_hero(hero_id):
			rs.set("hero_id", hero_id)
		rs.set("max_hp", V2Constants.BASE_MAX_HP + meta.hp_level)
		rs.set("hp", V2Constants.BASE_MAX_HP + meta.hp_level)
		rs.set("max_shield", V2Constants.BASE_MAX_SHIELD + meta.shield_level)
		rs.set("shield", V2Constants.BASE_MAX_SHIELD + meta.shield_level)


func get_save_meta() -> MetaSave:
	if meta == null:
		meta = MetaSave.new()
		meta.load_save()
	return meta


func mark_codex_seen() -> void:
	var m: MetaSave = get_save_meta()
	m.mark_codex_seen()
	m.save_to_disk()


func set_selected_hero(hero_id: String) -> void:
	var m: MetaSave = get_save_meta()
	m.set_selected_hero(hero_id)
	m.save_to_disk()


func purchase_upgrade(stat_key: String) -> bool:
	var m: MetaSave = get_save_meta()
	var ok: bool = m.purchase_upgrade(stat_key)
	if ok:
		m.save_to_disk()
	return ok


func add_shards(amount: int) -> void:
	var m: MetaSave = get_save_meta()
	m.add_shards(amount)
	m.save_to_disk()


func save_to_disk() -> bool:
	return get_save_meta().save_to_disk()

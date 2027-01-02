class_name RunStateNode
extends Node
## Active roguelike run state (Autoload "RunState" or standalone RunStateNode.new() in tests).
## Supports sub-chapters 1-1..1-5, Pactos del Eco (relics), statue blessing, permadeath reset, and Ch.2 carry-over.

signal hp_shield_changed(hp: int, max_hp: int, shield: int, max_shield: int)
signal currency_changed(gold: int, shards_earned: int)
signal ult_changed(charge: float, max_charge: float, ready: bool)
signal weapons_changed(weapons: Array, active_idx: int)
signal run_started(hero_id: String, chapter: int)
signal sub_chapter_advanced(chapter: int, sub_chapter: int)
signal chapter_advanced(new_chapter: int)
signal relic_added(relic_id: String)
signal statue_blessing_changed(blessing_id: String)
signal companion_status_changed(recruited: bool)
signal shield_broken
signal player_permadeath

var active: bool = false
var chapter: int = 1
var sub_chapter: int = 1
var hero_id: String = "nilo"

var hp: int = V2Constants.BASE_MAX_HP
var max_hp: int = V2Constants.BASE_MAX_HP
var shield: int = V2Constants.BASE_MAX_SHIELD
var max_shield: int = V2Constants.BASE_MAX_SHIELD

var gold: int = 0
var shards_earned: int = 0
var ult_charge: float = 0.0

var weapons: Array[Dictionary] = [{"id": "pistola_chispa", "tier": 1}]
var active_weapon_idx: int = 0
var active_relics: Array[String] = []
var statue_blessing: String = ""

var companion_recruited: bool = false
var rooms_cleared: int = 0
var enemies_killed: int = 0
var boss_defeated: bool = false
var _kill_counter_siphon: int = 0

# Snapshot of Lobby permanent upgrade levels active during this run
var hp_level: int = 0
var shield_level: int = 0
var damage_level: int = 0
var gold_level: int = 0
var ult_level: int = 0

var meta: MetaSave = null


func _ready() -> void:
	if meta == null:
		meta = MetaSave.new()
		meta.load_save()
		hero_id = meta.selected_hero_id
		max_hp = V2Constants.BASE_MAX_HP + meta.hp_level
		hp = max_hp
		max_shield = V2Constants.BASE_MAX_SHIELD + meta.shield_level
		shield = max_shield


func get_save_meta() -> MetaSave:
	if meta == null:
		meta = MetaSave.new()
		meta.load_save()
	return meta


func get_floor_label() -> String:
	return "%d-%d" % [chapter, sub_chapter]


func start_new_run(meta_override: MetaSave = null) -> void:
	if meta_override != null:
		meta = meta_override
	var m: MetaSave = get_save_meta()
	hero_id = m.selected_hero_id if HeroDB.has_hero(m.selected_hero_id) else "nilo"
	var hero_data: Dictionary = HeroDB.get_hero(hero_id)
	var hp_bonus: int = int(hero_data.get("base_hp_bonus", 0))
	var sh_bonus: int = int(hero_data.get("base_shield_bonus", 0))

	hp_level = m.hp_level
	shield_level = m.shield_level
	damage_level = m.damage_level
	gold_level = m.gold_level
	ult_level = m.ult_level

	active = true
	chapter = 1
	sub_chapter = 1
	max_hp = V2Constants.BASE_MAX_HP + hp_level + hp_bonus
	hp = max_hp
	max_shield = V2Constants.BASE_MAX_SHIELD + shield_level + sh_bonus
	shield = max_shield

	gold = 0
	shards_earned = 0
	ult_charge = 0.0

	var starter: String = str(hero_data.get("starter_weapon", "pistola_chispa"))
	weapons = [{"id": starter, "tier": 1}]
	active_weapon_idx = 0
	active_relics = []
	statue_blessing = ""
	_kill_counter_siphon = 0

	companion_recruited = false
	rooms_cleared = 0
	enemies_killed = 0
	boss_defeated = false

	hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	currency_changed.emit(gold, shards_earned)
	ult_changed.emit(ult_charge, V2Constants.ULT_MAX_CHARGE, is_ult_ready())
	weapons_changed.emit(weapons.duplicate(true), active_weapon_idx)
	statue_blessing_changed.emit(statue_blessing)
	companion_status_changed.emit(companion_recruited)
	run_started.emit(hero_id, chapter)


func advance_sub_chapter() -> void:
	if sub_chapter < V2Constants.MAX_SUB_CHAPTER:
		sub_chapter += 1
		boss_defeated = false
		shield = max_shield
		sub_chapter_advanced.emit(chapter, sub_chapter)
		hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	else:
		advance_to_next_chapter()


func advance_to_next_chapter() -> void:
	chapter += 1
	sub_chapter = 1
	boss_defeated = false
	shield = max_shield
	if hp < max_hp:
		hp = mini(max_hp, hp + 1)
	if meta != null:
		meta.record_chapter_reached(chapter)
	hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	chapter_advanced.emit(chapter)


func end_run_and_bank_shards(meta_override: MetaSave = null, victory: bool = false) -> int:
	var m: MetaSave = meta_override if meta_override != null else get_save_meta()
	var banked: int = shards_earned
	if banked > 0:
		m.add_shards(banked)
	m.record_chapter_reached(chapter)
	if victory:
		m.record_run_completed()
	m.save_to_disk()
	shards_earned = 0
	active = false
	currency_changed.emit(gold, shards_earned)
	return banked


func has_relic(relic_id: String) -> bool:
	return active_relics.has(relic_id)


func add_relic(relic_id: String) -> bool:
	if not RelicDB.has_relic(relic_id) or active_relics.has(relic_id):
		return false
	active_relics.append(relic_id)
	relic_added.emit(relic_id)
	return true


func set_statue_blessing(blessing_id: String) -> void:
	statue_blessing = blessing_id
	statue_blessing_changed.emit(statue_blessing)


func get_chest_cost_multiplier() -> float:
	return 0.75 if has_relic("bolsillos_oro") else 1.0


func record_enemy_kill() -> void:
	enemies_killed += 1
	if has_relic("sifon_egida"):
		_kill_counter_siphon += 1
		if _kill_counter_siphon >= 5:
			_kill_counter_siphon = 0
			regen_shield(1)


func get_active_weapon() -> Dictionary:
	if weapons.is_empty():
		return {"id": "pistola_chispa", "tier": 1}
	var idx: int = clampi(active_weapon_idx, 0, weapons.size() - 1)
	return (weapons[idx] as Dictionary).duplicate(true)


func get_active_weapon_id() -> String:
	var w: Dictionary = get_active_weapon()
	return str(w.get("id", "pistola_chispa"))


func get_active_weapon_tier() -> int:
	var w: Dictionary = get_active_weapon()
	return clampi(int(w.get("tier", 1)), 1, V2Constants.MAX_WEAPON_TIER)


func has_weapon_id(weapon_id: String) -> bool:
	for entry: Dictionary in weapons:
		if str(entry.get("id", "")) == weapon_id:
			return true
	return false


func get_held_weapon_ids() -> Array[String]:
	var ids: Array[String] = []
	for entry: Dictionary in weapons:
		ids.append(str(entry.get("id", "")))
	return ids


func add_or_replace_weapon(weapon_id: String, tier: int = 1) -> Dictionary:
	var safe_id: String = weapon_id if WeaponDB.has_weapon(weapon_id) else "pistola_chispa"
	var safe_tier: int = clampi(tier, 1, V2Constants.MAX_WEAPON_TIER)
	var new_entry: Dictionary = {"id": safe_id, "tier": safe_tier}
	var dropped: Dictionary = {}

	if weapons.size() < V2Constants.MAX_WEAPON_SLOTS:
		weapons.append(new_entry)
		active_weapon_idx = weapons.size() - 1
	else:
		var idx: int = clampi(active_weapon_idx, 0, weapons.size() - 1)
		dropped = (weapons[idx] as Dictionary).duplicate(true)
		weapons[idx] = new_entry

	weapons_changed.emit(weapons.duplicate(true), active_weapon_idx)
	return dropped


func swap_weapon(index: int = -1) -> bool:
	if weapons.size() <= 1:
		return false
	var target: int = index
	if target < 0:
		target = (active_weapon_idx + 1) % weapons.size()
	else:
		target = clampi(target, 0, weapons.size() - 1)
	if target == active_weapon_idx:
		return false
	active_weapon_idx = target
	weapons_changed.emit(weapons.duplicate(true), active_weapon_idx)
	return true


func get_upgrade_cost_for_active_weapon() -> int:
	var tier: int = get_active_weapon_tier()
	if tier == 1:
		return V2Constants.MAREK_UPGRADE_T1_COST
	if tier == 2:
		return V2Constants.MAREK_UPGRADE_T2_COST
	return -1


func upgrade_active_weapon() -> bool:
	if weapons.is_empty():
		return false
	var idx: int = clampi(active_weapon_idx, 0, weapons.size() - 1)
	var entry: Dictionary = weapons[idx]
	var cur_tier: int = clampi(int(entry.get("tier", 1)), 1, V2Constants.MAX_WEAPON_TIER)
	if cur_tier >= V2Constants.MAX_WEAPON_TIER:
		return false
	entry["tier"] = cur_tier + 1
	weapons[idx] = entry
	weapons_changed.emit(weapons.duplicate(true), active_weapon_idx)
	return true


func add_gold(amount: int) -> int:
	if amount <= 0:
		return 0
	var mult: float = 1.0 + float(gold_level) * V2Constants.META_GOLD_PER_LEVEL
	if has_relic("bolsillos_oro"):
		mult *= 1.40
	var gained: int = maxi(1, int(round(float(amount) * mult)))
	gold += gained
	currency_changed.emit(gold, shards_earned)
	return gained


func spend_gold(amount: int) -> bool:
	if amount < 0 or gold < amount:
		return false
	gold -= amount
	currency_changed.emit(gold, shards_earned)
	return true


func add_shards_earned(amount: int) -> void:
	if amount <= 0:
		return
	shards_earned += amount
	currency_changed.emit(gold, shards_earned)


func add_ult_charge(amount: float) -> void:
	if amount <= 0.0:
		return
	var hero_data: Dictionary = HeroDB.get_hero(hero_id)
	var hero_mult: float = float(hero_data.get("ult_charge_mult", 1.0))
	var meta_mult: float = 1.0 + float(ult_level) * V2Constants.META_ULT_PER_LEVEL
	if has_relic("sobrecarga_rapida"):
		meta_mult *= 1.35
	ult_charge = clampf(ult_charge + amount * hero_mult * meta_mult, 0.0, V2Constants.ULT_MAX_CHARGE)
	ult_changed.emit(ult_charge, V2Constants.ULT_MAX_CHARGE, is_ult_ready())


func is_ult_ready() -> bool:
	return ult_charge >= V2Constants.ULT_MAX_CHARGE - 0.001


func consume_ult() -> bool:
	if not is_ult_ready():
		return false
	ult_charge = 0.0
	ult_changed.emit(ult_charge, V2Constants.ULT_MAX_CHARGE, false)
	return true


func modify_max_hp(delta_hp: int) -> void:
	max_hp = maxi(1, max_hp + delta_hp)
	hp = clampi(hp, 1, max_hp)
	hp_shield_changed.emit(hp, max_hp, shield, max_shield)


func modify_max_shield(delta_sh: int, refill: bool = true) -> void:
	max_shield = maxi(1, max_shield + delta_sh)
	if refill:
		shield = max_shield
	else:
		shield = clampi(shield, 0, max_shield)
	hp_shield_changed.emit(hp, max_hp, shield, max_shield)


func apply_damage(amount: int) -> Dictionary:
	var dmg: int = maxi(0, amount)
	var prev_shield: int = shield
	var shield_absorbed: int = 0
	var hp_lost: int = 0

	if shield > 0 and dmg > 0:
		shield_absorbed = mini(shield, dmg)
		shield -= shield_absorbed
		dmg -= shield_absorbed

	if dmg > 0 and hp > 0:
		hp_lost = mini(hp, dmg)
		hp -= hp_lost

	var did_break_shield: bool = prev_shield > 0 and shield == 0
	var died: bool = hp <= 0

	hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	if did_break_shield:
		shield_broken.emit()
	if died:
		player_permadeath.emit()

	return {
		"shield_absorbed": shield_absorbed,
		"hp_lost": hp_lost,
		"shield_broken": did_break_shield,
		"died": died,
		"hp": hp,
		"shield": shield,
	}


func regen_shield(amount: int = 1) -> bool:
	if amount <= 0 or shield >= max_shield:
		return false
	shield = mini(max_shield, shield + amount)
	hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	return true


func restore_full_shield() -> void:
	if shield != max_shield:
		shield = max_shield
		hp_shield_changed.emit(hp, max_hp, shield, max_shield)


func heal_hp(amount: int = 1) -> bool:
	if amount <= 0 or hp >= max_hp:
		return false
	hp = mini(max_hp, hp + amount)
	hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	return true


func set_companion_recruited(value: bool) -> void:
	if companion_recruited != value:
		companion_recruited = value
		companion_status_changed.emit(companion_recruited)


func serialize_for_next_chapter() -> Dictionary:
	return {
		"active": active,
		"chapter": chapter,
		"sub_chapter": sub_chapter,
		"hero_id": hero_id,
		"hp": hp,
		"max_hp": max_hp,
		"shield": shield,
		"max_shield": max_shield,
		"gold": gold,
		"shards_earned": shards_earned,
		"ult_charge": ult_charge,
		"weapons": weapons.duplicate(true),
		"active_weapon_idx": active_weapon_idx,
		"active_relics": active_relics.duplicate(),
		"statue_blessing": statue_blessing,
		"companion_recruited": companion_recruited,
		"rooms_cleared": rooms_cleared,
		"enemies_killed": enemies_killed,
		"boss_defeated": boss_defeated,
		"hp_level": hp_level,
		"shield_level": shield_level,
		"damage_level": damage_level,
		"gold_level": gold_level,
		"ult_level": ult_level,
	}


func load_from_chapter_snapshot(data: Dictionary) -> void:
	active = bool(data.get("active", true))
	chapter = maxi(1, int(data.get("chapter", 1)))
	sub_chapter = clampi(int(data.get("sub_chapter", 1)), 1, V2Constants.MAX_SUB_CHAPTER)
	var h: String = str(data.get("hero_id", "nilo"))
	hero_id = h if HeroDB.has_hero(h) else "nilo"
	hp_level = clampi(int(data.get("hp_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	shield_level = clampi(int(data.get("shield_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	damage_level = clampi(int(data.get("damage_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	gold_level = clampi(int(data.get("gold_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	ult_level = clampi(int(data.get("ult_level", 0)), 0, V2Constants.MAX_UPGRADE_LEVEL)
	max_hp = maxi(1, int(data.get("max_hp", V2Constants.BASE_MAX_HP + hp_level)))
	hp = clampi(int(data.get("hp", max_hp)), 1, max_hp)
	max_shield = maxi(1, int(data.get("max_shield", V2Constants.BASE_MAX_SHIELD + shield_level)))
	shield = clampi(int(data.get("shield", max_shield)), 0, max_shield)
	gold = maxi(0, int(data.get("gold", 0)))
	shards_earned = maxi(0, int(data.get("shards_earned", 0)))
	ult_charge = clampf(float(data.get("ult_charge", 0.0)), 0.0, V2Constants.ULT_MAX_CHARGE)

	weapons = []
	var raw_weapons: Variant = data.get("weapons", [])
	if typeof(raw_weapons) == TYPE_ARRAY:
		for item: Variant in raw_weapons as Array:
			if typeof(item) == TYPE_DICTIONARY:
				var d: Dictionary = item as Dictionary
				var wid: String = str(d.get("id", "pistola_chispa"))
				if not WeaponDB.has_weapon(wid):
					wid = "pistola_chispa"
				var t: int = clampi(int(d.get("tier", 1)), 1, V2Constants.MAX_WEAPON_TIER)
				weapons.append({"id": wid, "tier": t})
	if weapons.is_empty():
		weapons = [{"id": "pistola_chispa", "tier": 1}]
	active_weapon_idx = clampi(int(data.get("active_weapon_idx", 0)), 0, weapons.size() - 1)

	active_relics = []
	var raw_relics: Variant = data.get("active_relics", [])
	if typeof(raw_relics) == TYPE_ARRAY:
		for rid: Variant in raw_relics as Array:
			var rstr: String = str(rid)
			if RelicDB.has_relic(rstr) and not active_relics.has(rstr):
				active_relics.append(rstr)

	statue_blessing = str(data.get("statue_blessing", ""))
	companion_recruited = bool(data.get("companion_recruited", false))
	rooms_cleared = maxi(0, int(data.get("rooms_cleared", 0)))
	enemies_killed = maxi(0, int(data.get("enemies_killed", 0)))
	boss_defeated = bool(data.get("boss_defeated", false))

	hp_shield_changed.emit(hp, max_hp, shield, max_shield)
	currency_changed.emit(gold, shards_earned)
	ult_changed.emit(ult_charge, V2Constants.ULT_MAX_CHARGE, is_ult_ready())
	weapons_changed.emit(weapons.duplicate(true), active_weapon_idx)
	statue_blessing_changed.emit(statue_blessing)
	companion_status_changed.emit(companion_recruited)

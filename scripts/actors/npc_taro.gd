class_name NpcTaro
extends Node3D
## Taro el Mercader Errante: rotating 3-slot gold shop with merchant table prop.

signal shop_requested(npc: NpcTaro)
signal item_purchased(slot_idx: int, label: String)

var rig: ArticulatedRig = null
var _table_node: Node3D = null
var _stock: Array[Dictionary] = []
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	add_to_group(V2Constants.GROUP_INTERACTABLE)

	rig = ArticulatedRig.new()
	rig.name = "Rig"
	add_child(rig)
	rig.load_character("res://assets/models/chars/npc_taro.glb", "npc", Color(0.86, 0.34, 0.24))

	_table_node = AssetManifest.load_glb_scene("res://assets/models/props/prop_mesa_mercader.glb", "box", Color(0.55, 0.24, 0.18))
	_table_node.position = Vector3(0.0, 0.0, 1.35)
	add_child(_table_node)

	var glow := OmniLight3D.new()
	glow.light_color = Color(1.0, 0.72, 0.36)
	glow.light_energy = 1.9
	glow.omni_range = 6.5
	glow.position = Vector3(0.0, 1.5, 1.1)
	glow.shadow_enabled = false
	add_child(glow)

	if _stock.is_empty():
		var rs: Node = V2Constants.find_run_state(self)
		generate_stock(int(rs.get("sub_chapter")) if rs != null else 1, rs as RunStateNode)


func _process(delta: float) -> void:
	if rig != null:
		rig.update_locomotion(0.0, delta)


func get_prompt_text() -> String:
	return StringsEs.TARO_PROMPT


func get_greeting() -> String:
	return StringsEs.TARO_GREETING


func interact(_player: Node) -> void:
	shop_requested.emit(self)


func generate_stock(sub_chapter: int = 1, rs: RunStateNode = null) -> void:
	_stock.clear()
	var held: Array = rs.get_held_weapon_ids() if rs != null else []
	var owned_relics: Array = rs.active_relics if rs != null else []

	var wid: String = WeaponDB.roll_random_chest_weapon(_rng, sub_chapter >= 2, held)
	var wdata: Dictionary = WeaponDB.get_weapon(wid)
	_stock.append({
		"type": "weapon",
		"id": wid,
		"name": str(wdata.get("name", wid)),
		"desc": str(wdata.get("description", "")),
		"icon_path": str(wdata.get("icon_path", "")),
		"cost": 22 + sub_chapter * 4,
		"sold": false,
	})

	_stock.append({
		"type": "potion",
		"id": "pocion_hp",
		"name": "Elixir Carmesí (+2 HP)",
		"desc": "Restaura 2 de Vida inmediatamente.",
		"icon_path": "res://assets/ui/icon_hp.png",
		"cost": 16,
		"sold": false,
	})

	var relic_rolls: Array[String] = RelicDB.roll_three_relics(_rng, owned_relics)
	var rid: String = relic_rolls[0] if not relic_rolls.is_empty() else "eco_dividido"
	var rdata: Dictionary = RelicDB.get_relic(rid)
	_stock.append({
		"type": "relic",
		"id": rid,
		"name": str(rdata.get("name", rid)),
		"desc": str(rdata.get("desc", "")),
		"icon_path": str(rdata.get("icon_path", "")),
		"cost": 28,
		"sold": false,
	})


func get_stock() -> Array[Dictionary]:
	var copy: Array[Dictionary] = []
	for item: Dictionary in _stock:
		copy.append(item.duplicate(true))
	return copy


func buy_item(slot_idx: int, rs: RunStateNode, _player: Node = null) -> Dictionary:
	if rs == null or slot_idx < 0 or slot_idx >= _stock.size():
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	var item: Dictionary = _stock[slot_idx]
	if bool(item.get("sold", false)):
		return {"ok": false, "message": "Agotado."}
	var cost: int = int(item.get("cost", 20))
	if not rs.spend_gold(cost):
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}

	var itype: String = str(item.get("type", ""))
	var iid: String = str(item.get("id", ""))
	match itype:
		"weapon":
			var dropped: Dictionary = rs.add_or_replace_weapon(iid, 1)
			if not dropped.is_empty():
				var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
				if parent_node != null:
					var old_p := WeaponPickup3D.new()
					old_p.weapon_id = str(dropped.get("id", "pistola_chispa"))
					old_p.tier = int(dropped.get("tier", 1))
					parent_node.add_child(old_p)
					old_p.global_position = global_position + Vector3(0.0, 0.1, 2.35)
		"potion":
			rs.heal_hp(2)
		"relic":
			rs.add_relic(iid)
			V2Constants.play_sfx(self, "sfx_relic_pick")

	item["sold"] = true
	_stock[slot_idx] = item
	V2Constants.play_sfx(self, "sfx_coin")
	HitFlashFX.spawn_impact_sparks(self, global_position + Vector3(0.0, 1.1, 1.2), V2Constants.COLOR_SOLAR_GOLD, 10, 0.9)
	item_purchased.emit(slot_idx, str(item.get("name", iid)))
	return {"ok": true, "message": "¡Trato hecho!"}

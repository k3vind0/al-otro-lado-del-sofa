class_name NpcMarek
extends Node3D
## Blacksmith Marek: permanent Memory Shard upgrades in Lobby mode; Gold weapon tier upgrades & refills in Dungeon mode.

signal shop_requested(mode: String, npc: NpcMarek)
signal upgrade_performed(description: String)

@export_enum("lobby", "dungeon") var mode: String = "lobby"

var rig: ArticulatedRig = null
var _glow: OmniLight3D = null


func _ready() -> void:
	add_to_group(V2Constants.GROUP_INTERACTABLE)

	rig = ArticulatedRig.new()
	rig.name = "Rig"
	add_child(rig)
	rig.load_character("res://assets/models/chars/npc_marek.glb", "npc", Color(0.84, 0.45, 0.20))

	_glow = OmniLight3D.new()
	_glow.light_color = Color(1.0, 0.62, 0.24)
	_glow.light_energy = 2.0
	_glow.omni_range = 6.5
	_glow.position = Vector3(0.0, 1.25, -0.35)
	_glow.shadow_enabled = false
	add_child(_glow)


func _process(delta: float) -> void:
	if rig != null:
		rig.update_locomotion(0.0, delta)
	if _glow != null:
		_glow.light_energy = 1.9 + sin(Time.get_ticks_msec() * 0.005) * 0.25


func get_prompt_text() -> String:
	return StringsEs.PROMPT_MAREK_LOBBY if mode == "lobby" else StringsEs.PROMPT_MAREK_DUNGEON


func interact(_player: Node) -> void:
	shop_requested.emit(mode, self)


func get_greeting() -> String:
	return StringsEs.MAREK_LOBBY_GREETING if mode == "lobby" else StringsEs.MAREK_DUNGEON_GREETING


func purchase_lobby_upgrade(meta: MetaSave, stat_key: String) -> Dictionary:
	if meta == null:
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	var cost: int = meta.get_upgrade_cost(stat_key)
	if cost < 0:
		return {"ok": false, "message": StringsEs.MAREK_MAX_LEVEL}
	if not meta.purchase_upgrade(stat_key):
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	meta.save_to_disk()
	_play_forge_fx()
	upgrade_performed.emit(stat_key)
	return {"ok": true, "message": StringsEs.MAREK_UPGRADE_OK}


func purchase_dungeon_weapon_upgrade(rs: RunStateNode) -> Dictionary:
	if rs == null:
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	var cost: int = rs.get_upgrade_cost_for_active_weapon()
	if cost < 0:
		return {"ok": false, "message": StringsEs.MAREK_MAX_LEVEL}
	if not rs.spend_gold(cost):
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	if not rs.upgrade_active_weapon():
		rs.add_gold(cost)
		return {"ok": false, "message": StringsEs.MAREK_MAX_LEVEL}
	_play_forge_fx()
	upgrade_performed.emit("weapon_tier")
	return {"ok": true, "message": StringsEs.MAREK_UPGRADE_OK}


func purchase_dungeon_heal(rs: RunStateNode) -> Dictionary:
	if rs == null:
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	if rs.hp >= rs.max_hp:
		return {"ok": false, "message": StringsEs.MAREK_MAX_LEVEL}
	if not rs.spend_gold(V2Constants.MAREK_HEAL_COST):
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	rs.heal_hp(1)
	_play_forge_fx()
	upgrade_performed.emit("heal_hp")
	return {"ok": true, "message": StringsEs.MAREK_HEAL_OK}


func purchase_dungeon_shield(rs: RunStateNode) -> Dictionary:
	if rs == null:
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	if rs.shield >= rs.max_shield:
		return {"ok": false, "message": StringsEs.MAREK_MAX_LEVEL}
	if not rs.spend_gold(V2Constants.MAREK_SHIELD_COST):
		return {"ok": false, "message": StringsEs.MAREK_NO_CURRENCY}
	rs.restore_full_shield()
	_play_forge_fx()
	upgrade_performed.emit("restore_shield")
	return {"ok": true, "message": StringsEs.MAREK_SHIELD_OK}


func _play_forge_fx() -> void:
	V2Constants.play_sfx(self, "sfx_upgrade")
	HitFlashFX.spawn_impact_sparks(self, global_position + Vector3(0.0, 1.15, -0.4), V2Constants.COLOR_SOLAR_GOLD, 12, 1.1)
	if rig != null:
		rig.trigger_attack_swing(0.32)

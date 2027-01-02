class_name NpcOraculo
extends Node3D
## El Oráculo de Ceniza: free high-risk / high-reward pact NPC.

signal pact_requested(npc: NpcOraculo)
signal pact_accepted(pact_id: String, message: String)

var rig: ArticulatedRig = null
var pact_used: bool = false
var _glow: OmniLight3D = null
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	add_to_group(V2Constants.GROUP_INTERACTABLE)

	rig = ArticulatedRig.new()
	rig.name = "Rig"
	add_child(rig)
	rig.load_character("res://assets/models/chars/npc_oraculo.glb", "npc", V2Constants.COLOR_VOID_VIOLET)

	_glow = OmniLight3D.new()
	_glow.light_color = Color(0.84, 0.72, 1.0)
	_glow.light_energy = 1.9
	_glow.omni_range = 6.2
	_glow.position = Vector3(0.0, 1.35, -0.3)
	_glow.shadow_enabled = false
	add_child(_glow)


func _process(delta: float) -> void:
	if rig != null:
		rig.update_locomotion(0.0, delta, true)
	if _glow != null:
		_glow.light_energy = 1.85 + sin(Time.get_ticks_msec() * 0.004) * 0.25


func get_prompt_text() -> String:
	return "" if pact_used else StringsEs.ORACULO_PROMPT


func get_greeting() -> String:
	return StringsEs.ORACULO_GREETING


func interact(_player: Node) -> void:
	if pact_used:
		return
	pact_requested.emit(self)


func get_offers() -> Array[Dictionary]:
	return [
		{
			"id": "sangre_por_arma",
			"title": "Tributo de Sangre",
			"cost_label": "-1 Vida máx",
			"reward_label": "Arma Épica/Legendaria gratis",
			"desc": "Entrega parte de tu aliento y recibe un arma de gran poder.",
		},
		{
			"id": "oro_por_egida",
			"title": "Ofrenda Vacía",
			"cost_label": "-50% Oro",
			"reward_label": "+2 Escudo máx y recarga",
			"desc": "Disuelve la mitad de tu oro para reforzar tu égida.",
		},
		{
			"id": "herida_por_fragmentos",
			"title": "Eco de Ceniza",
			"cost_label": "Recibe 1 de daño",
			"reward_label": "+15 Fragmentos de Memoria",
			"desc": "El dolor fija las memorias en la eternidad del Refugio.",
		},
	]


func accept_pact(pact_id: String, player: Node, rs: RunStateNode) -> Dictionary:
	if pact_used or rs == null:
		return {"ok": false, "message": "El Oráculo guarda silencio."}

	var msg: String = ""
	match pact_id:
		"sangre_por_arma":
			if rs.max_hp <= 1:
				return {"ok": false, "message": "No te queda vitalidad que entregar."}
			rs.modify_max_hp(-1)
			var wid: String = WeaponDB.roll_epic_or_legendary(_rng, rs.get_held_weapon_ids())
			var dropped: Dictionary = rs.add_or_replace_weapon(wid, 1)
			if not dropped.is_empty():
				var parent_node: Node = get_tree().current_scene if (get_tree() != null and get_tree().current_scene != null) else get_parent()
				if parent_node != null:
					var old_p := WeaponPickup3D.new()
					old_p.weapon_id = str(dropped.get("id", "pistola_chispa"))
					old_p.tier = int(dropped.get("tier", 1))
					parent_node.add_child(old_p)
					old_p.global_position = global_position + Vector3(0.0, 0.1, 1.8)
			msg = "Recibiste %s." % str(WeaponDB.get_weapon(wid).get("name", wid))
		"oro_por_egida":
			var loss: int = int(floor(float(rs.gold) * 0.5))
			rs.spend_gold(loss)
			rs.modify_max_shield(2, true)
			msg = "Tu égida crece en +2 Escudo máx."
		"herida_por_fragmentos":
			if player != null and player.has_method("take_damage"):
				player.call("take_damage", 1, global_position)
			else:
				rs.apply_damage(1)
			rs.add_shards_earned(15)
			msg = "+15 Fragmentos grabados en tu memoria."
		_:
			return {"ok": false, "message": "Pacto desconocido."}

	pact_used = true
	if is_in_group(V2Constants.GROUP_INTERACTABLE):
		remove_from_group(V2Constants.GROUP_INTERACTABLE)
	V2Constants.play_sfx(self, "sfx_statue_blessing")
	HitFlashFX.spawn_shockwave_ring(self, global_position, 0.4, 3.6, V2Constants.COLOR_VOID_VIOLET, 0.48, 0.2)
	pact_accepted.emit(pact_id, msg)
	return {"ok": true, "message": msg}

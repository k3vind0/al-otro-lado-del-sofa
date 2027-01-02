class_name HeroDB
extends RefCounted
## Playable miniature human hero definitions for Nilo, Sera, and Bram.

const HERO_ORDER: Array[String] = ["nilo", "sera", "bram"]

const HEROES: Dictionary[String, Dictionary] = {
	"nilo": {
		"id": "nilo",
		"name": "Nilo",
		"title": "El Farol Errante",
		"glb_path": "res://assets/models/chars/hero_nilo.glb",
		"portrait_path": "res://assets/ui/portrait_nilo.png",
		"ult_icon_path": "res://assets/ui/ult_nilo.png",
		"ult_name": "Sobrecarga Solar",
		"ult_desc": "Onda dorada que borra proyectiles enemigos, ralentiza 55% y potencia fuego y daño 6 s.",
		"ult_sfx": "sfx_ult_nilo",
		"ult_duration": 6.0,
		"accent_color": Color(0.95, 0.72, 0.25, 1.0),
		"secondary_color": Color(0.28, 0.26, 0.24, 1.0),
		"move_speed_mult": 1.02,
		"base_hp_bonus": 0,
		"base_shield_bonus": 0,
		"ult_charge_mult": 1.0,
		"starter_weapon": "pistola_chispa",
		"bio": "Viajero en impermeable ocre con linterna de latón. Equilibrado y certero.",
	},
	"sera": {
		"id": "sera",
		"name": "Sera",
		"title": "La Máscara Quebrada",
		"bio": "Centinela ágil en abrigo índigo y máscara agrietada. Especialista en emboscadas.",
		"glb_path": "res://assets/models/chars/hero_sera.glb",
		"portrait_path": "res://assets/ui/portrait_sera.png",
		"ult_icon_path": "res://assets/ui/ult_sera.png",
		"ult_name": "Sombra Cortante",
		"ult_desc": "Dash sombrío invulnerable que atraviesa y marca enemigos para detonarlos en carmesí.",
		"ult_sfx": "sfx_ult_sera",
		"ult_duration": 0.45,
		"accent_color": Color(0.90, 0.24, 0.30, 1.0),
		"secondary_color": Color(0.20, 0.24, 0.38, 1.0),
		"move_speed_mult": 1.10,
		"base_hp_bonus": 0,
		"base_shield_bonus": 0,
		"ult_charge_mult": 1.08,
		"starter_weapon": "pistola_chispa",
	},
	"bram": {
		"id": "bram",
		"name": "Bram",
		"title": "El Artífice Rúnico",
		"bio": "Tinker-smith acorazado con visor de latón y mochila de engranajes. Maestro defensivo.",
		"glb_path": "res://assets/models/chars/hero_bram.glb",
		"portrait_path": "res://assets/ui/portrait_bram.png",
		"ult_icon_path": "res://assets/ui/ult_bram.png",
		"ult_name": "Baluarte Rúnico",
		"ult_desc": "Restaura el escudo y despliega una cúpula rúnica con torreta automática durante 8 s.",
		"ult_sfx": "sfx_ult_bram",
		"ult_duration": 8.0,
		"accent_color": Color(0.28, 0.88, 0.84, 1.0),
		"secondary_color": Color(0.38, 0.25, 0.16, 1.0),
		"move_speed_mult": 0.96,
		"base_hp_bonus": 0,
		"base_shield_bonus": 0,
		"ult_charge_mult": 1.0,
		"starter_weapon": "pistola_chispa",
	},
}


static func has_hero(hero_id: String) -> bool:
	return HEROES.has(hero_id)


static func get_hero(hero_id: String) -> Dictionary:
	var key: String = hero_id if HEROES.has(hero_id) else "nilo"
	var entry: Dictionary = HEROES[key]
	return entry.duplicate(true)


static func get_all_ids() -> Array[String]:
	var ids: Array[String] = []
	for id: String in HERO_ORDER:
		ids.append(id)
	return ids


static func get_all_heroes() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for id: String in HERO_ORDER:
		result.append(get_hero(id))
	return result

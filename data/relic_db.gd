class_name RelicDB
extends RefCounted
## Definitions and randomizer for the 8 Pactos del Eco (Relics) chosen between sub-chapters 1-1..1-5.

const RELIC_ORDER: Array[String] = [
	"eco_dividido",
	"balas_brasa",
	"rebote_runico",
	"paso_fantasma",
	"sifon_egida",
	"sobrecarga_rapida",
	"salto_sismico",
	"bolsillos_oro",
]

const RELICS: Dictionary[String, Dictionary] = {
	"eco_dividido": {
		"id": "eco_dividido",
		"name": "Eco Dividido",
		"desc": "Disparas +1 proyectil adicional en abanico con cada ataque.",
		"icon_path": "res://assets/ui/relic_eco_dividido.png",
		"color": Color(0.56, 0.88, 1.0, 1.0),
	},
	"balas_brasa": {
		"id": "balas_brasa",
		"name": "Balas de Brasa",
		"desc": "Tus disparos infligen quemadura continua y detonan barriles al instante.",
		"icon_path": "res://assets/ui/relic_brasa.png",
		"color": Color(1.0, 0.44, 0.16, 1.0),
	},
	"rebote_runico": {
		"id": "rebote_runico",
		"name": "Rebote Rúnico",
		"desc": "Todos tus proyectiles obtienen +1 rebote contra muros de piedra.",
		"icon_path": "res://assets/ui/relic_rebote.png",
		"color": Color(0.32, 0.90, 0.84, 1.0),
	},
	"paso_fantasma": {
		"id": "paso_fantasma",
		"name": "Paso Fantasma",
		"desc": "Esquivar con [Shift] deja una mina de sombra explosiva tras de ti.",
		"icon_path": "res://assets/ui/relic_paso_fantasma.png",
		"color": Color(0.76, 0.56, 1.0, 1.0),
	},
	"sifon_egida": {
		"id": "sifon_egida",
		"name": "Sifón de Égida",
		"desc": "Recuperas +1 Escudo automáticamente cada 5 enemigos eliminados.",
		"icon_path": "res://assets/ui/relic_sifon.png",
		"color": Color(0.35, 0.72, 1.0, 1.0),
	},
	"sobrecarga_rapida": {
		"id": "sobrecarga_rapida",
		"name": "Sobrecarga Rápida",
		"desc": "+35% carga de Definitiva y libera una nova arcana al activarla.",
		"icon_path": "res://assets/ui/relic_sobrecarga.png",
		"color": Color(1.0, 0.82, 0.30, 1.0),
	},
	"salto_sismico": {
		"id": "salto_sismico",
		"name": "Salto Sísmico",
		"desc": "Aterrizar tras saltar ([Espacio]) desata una onda que daña y empuja enemigos.",
		"icon_path": "res://assets/ui/relic_salto_sismico.png",
		"color": Color(0.95, 0.64, 0.24, 1.0),
	},
	"bolsillos_oro": {
		"id": "bolsillos_oro",
		"name": "Bolsillos Dorados",
		"desc": "+40% oro obtenido en la mazmorra y -25% en el precio de cofres.",
		"icon_path": "res://assets/ui/relic_oro.png",
		"color": Color(1.0, 0.86, 0.34, 1.0),
	},
}


static func has_relic(relic_id: String) -> bool:
	return RELICS.has(relic_id)


static func get_relic(relic_id: String) -> Dictionary:
	var key: String = relic_id if RELICS.has(relic_id) else RELIC_ORDER[0]
	var entry: Dictionary = RELICS[key]
	return entry.duplicate(true)


static func get_all_ids() -> Array[String]:
	var ids: Array[String] = []
	for id: String in RELIC_ORDER:
		ids.append(id)
	return ids


static func get_all_relics() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for id: String in RELIC_ORDER:
		out.append(get_relic(id))
	return out


static func roll_three_relics(rng: RandomNumberGenerator = null, owned_ids: Array = []) -> Array[String]:
	var generator: RandomNumberGenerator = rng
	if generator == null:
		generator = RandomNumberGenerator.new()
		generator.randomize()

	var pool: Array[String] = []
	for id: String in RELIC_ORDER:
		if not owned_ids.has(id):
			pool.append(id)
	if pool.size() < 3:
		pool = get_all_ids()

	var chosen: Array[String] = []
	while chosen.size() < 3 and not pool.is_empty():
		var idx: int = generator.randi_range(0, pool.size() - 1)
		chosen.append(pool[idx])
		pool.remove_at(idx)
	return chosen

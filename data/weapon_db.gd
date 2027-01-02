class_name WeaponDB
extends RefCounted
## Data definitions and scaling helpers for all 9 weapons in Umbra v3.

const WEAPON_ORDER: Array[String] = [
	"pistola_chispa",
	"escopeta_cobre",
	"rifle_runico",
	"baculo_brasas",
	"ballesta_doble",
	"canon_eco",
	"lanza_rayo",
	"grimorio_eco",
	"revolver_vacio",
]

const WEAPONS: Dictionary[String, Dictionary] = {
	"pistola_chispa": {
		"id": "pistola_chispa",
		"name": "Pistola de Chispa",
		"rarity": "common",
		"rarity_es": "Común",
		"damage": 16.0,
		"fire_rate": 3.4,
		"projectile_speed": 26.0,
		"pellet_count": 1,
		"spread_deg": 2.5,
		"pierce": 0,
		"bounces": 0,
		"explosive_radius": 0.0,
		"homing": 0.0,
		"chain_count": 0,
		"knockback": 3.0,
		"proj_scale": 1.0,
		"proj_lifetime": 1.4,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_pistola_chispa.glb",
		"icon_path": "res://assets/ui/wpn_pistola_chispa.png",
		"sfx_name": "sfx_pistola",
		"color": Color(1.0, 0.78, 0.34, 1.0),
		"muzzle_color": Color(1.0, 0.86, 0.50, 1.0),
		"chest_weight": 0.0,
		"description": "Revólver de latón y nogal. Equilibrado, rápido y fiel en el descenso.",
	},
	"escopeta_cobre": {
		"id": "escopeta_cobre",
		"name": "Escopeta de Cobre",
		"rarity": "rare",
		"rarity_es": "Raro",
		"damage": 10.5,
		"fire_rate": 1.35,
		"projectile_speed": 23.0,
		"pellet_count": 6,
		"spread_deg": 24.0,
		"pierce": 0,
		"bounces": 0,
		"explosive_radius": 0.0,
		"homing": 0.0,
		"chain_count": 0,
		"knockback": 4.2,
		"proj_scale": 0.85,
		"proj_lifetime": 0.65,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_escopeta_cobre.glb",
		"icon_path": "res://assets/ui/wpn_escopeta_cobre.png",
		"sfx_name": "sfx_escopeta",
		"color": Color(0.95, 0.54, 0.26, 1.0),
		"muzzle_color": Color(1.0, 0.62, 0.24, 1.0),
		"chest_weight": 22.0,
		"description": "Trabuco martillado de doble cañón que dispara seis postas abrasadoras.",
	},
	"rifle_runico": {
		"id": "rifle_runico",
		"name": "Rifle Rúnico",
		"rarity": "rare",
		"rarity_es": "Raro",
		"damage": 32.0,
		"fire_rate": 2.1,
		"projectile_speed": 38.0,
		"pellet_count": 1,
		"spread_deg": 0.8,
		"pierce": 1,
		"bounces": 0,
		"explosive_radius": 0.0,
		"homing": 0.0,
		"chain_count": 0,
		"knockback": 4.6,
		"proj_scale": 1.05,
		"proj_lifetime": 1.6,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_rifle_runico.glb",
		"icon_path": "res://assets/ui/wpn_rifle_runico.png",
		"sfx_name": "sfx_rifle",
		"color": Color(0.28, 0.90, 0.96, 1.0),
		"muzzle_color": Color(0.45, 0.96, 1.0, 1.0),
		"chest_weight": 20.0,
		"description": "Cañón de hierro oscuro grabado con runas cian de altísima precisión.",
	},
	"baculo_brasas": {
		"id": "baculo_brasas",
		"name": "Báculo de Brasas",
		"rarity": "epic",
		"rarity_es": "Épico",
		"damage": 36.0,
		"fire_rate": 1.45,
		"projectile_speed": 18.5,
		"pellet_count": 1,
		"spread_deg": 1.5,
		"pierce": 0,
		"bounces": 0,
		"explosive_radius": 3.0,
		"homing": 0.0,
		"chain_count": 0,
		"knockback": 6.0,
		"proj_scale": 1.45,
		"proj_lifetime": 1.85,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_baculo_brasas.glb",
		"icon_path": "res://assets/ui/wpn_baculo_brasas.png",
		"sfx_name": "sfx_baculo",
		"color": Color(1.0, 0.36, 0.14, 1.0),
		"muzzle_color": Color(1.0, 0.56, 0.18, 1.0),
		"chest_weight": 12.0,
		"description": "Vara de obsidiana que lanza orbes volcánicos explosivos en área.",
	},
	"ballesta_doble": {
		"id": "ballesta_doble",
		"name": "Ballesta Doble",
		"rarity": "rare",
		"rarity_es": "Raro",
		"damage": 20.0,
		"fire_rate": 2.4,
		"projectile_speed": 31.0,
		"pellet_count": 2,
		"spread_deg": 7.5,
		"pierce": 2,
		"bounces": 0,
		"explosive_radius": 0.0,
		"homing": 0.0,
		"chain_count": 0,
		"knockback": 3.5,
		"proj_scale": 1.0,
		"proj_lifetime": 1.4,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_ballesta_doble.glb",
		"icon_path": "res://assets/ui/wpn_ballesta_doble.png",
		"sfx_name": "sfx_ballesta",
		"color": Color(0.84, 0.90, 0.98, 1.0),
		"muzzle_color": Color(0.92, 0.96, 1.0, 1.0),
		"chest_weight": 21.0,
		"description": "Doble arco de plata y caoba. Sus virotes atraviesan múltiples enemigos.",
	},
	"canon_eco": {
		"id": "canon_eco",
		"name": "Cañón de Eco",
		"rarity": "epic",
		"rarity_es": "Épico",
		"damage": 30.0,
		"fire_rate": 1.65,
		"projectile_speed": 22.0,
		"pellet_count": 1,
		"spread_deg": 1.5,
		"pierce": 0,
		"bounces": 3,
		"explosive_radius": 1.65,
		"homing": 0.0,
		"chain_count": 0,
		"knockback": 6.4,
		"proj_scale": 1.35,
		"proj_lifetime": 2.5,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_canon_eco.glb",
		"icon_path": "res://assets/ui/wpn_canon_eco.png",
		"sfx_name": "sfx_canon",
		"color": Color(0.96, 0.80, 0.34, 1.0),
		"muzzle_color": Color(1.0, 0.88, 0.56, 1.0),
		"chest_weight": 12.0,
		"description": "Artillería de latón resonante cuyos proyectiles rebotan en los muros.",
	},
	"lanza_rayo": {
		"id": "lanza_rayo",
		"name": "Lanza de Rayo",
		"rarity": "epic",
		"rarity_es": "Épico",
		"damage": 24.0,
		"fire_rate": 2.25,
		"projectile_speed": 34.0,
		"pellet_count": 1,
		"spread_deg": 1.2,
		"pierce": 0,
		"bounces": 0,
		"explosive_radius": 0.0,
		"homing": 0.0,
		"chain_count": 3,
		"knockback": 3.2,
		"proj_scale": 1.08,
		"proj_lifetime": 1.45,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_lanza_rayo.glb",
		"icon_path": "res://assets/ui/wpn_lanza_rayo.png",
		"sfx_name": "sfx_lanza_rayo",
		"color": Color(0.38, 0.96, 1.0, 1.0),
		"muzzle_color": Color(0.72, 1.0, 1.0, 1.0),
		"chest_weight": 13.0,
		"description": "Bobina Tesla de cobre y cristal turquesa cuyos rayos saltan entre 3 enemigos.",
	},
	"grimorio_eco": {
		"id": "grimorio_eco",
		"name": "Grimorio del Eco",
		"rarity": "epic",
		"rarity_es": "Épico",
		"damage": 19.0,
		"fire_rate": 2.05,
		"projectile_speed": 19.5,
		"pellet_count": 2,
		"spread_deg": 20.0,
		"pierce": 0,
		"bounces": 1,
		"explosive_radius": 0.0,
		"homing": 5.4,
		"chain_count": 0,
		"knockback": 2.6,
		"proj_scale": 1.05,
		"proj_lifetime": 2.15,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_grimorio_eco.glb",
		"icon_path": "res://assets/ui/wpn_grimorio_eco.png",
		"sfx_name": "sfx_grimorio_eco",
		"color": Color(0.76, 0.56, 1.0, 1.0),
		"muzzle_color": Color(0.90, 0.78, 1.0, 1.0),
		"chest_weight": 13.0,
		"description": "Códice encuadernado en hierro que conjura orbes arcanos teledirigidos.",
	},
	"revolver_vacio": {
		"id": "revolver_vacio",
		"name": "Revólver del Vacío",
		"rarity": "legendary",
		"rarity_es": "Legendario",
		"damage": 44.0,
		"fire_rate": 2.95,
		"projectile_speed": 29.0,
		"pellet_count": 1,
		"spread_deg": 0.5,
		"pierce": 2,
		"bounces": 2,
		"explosive_radius": 1.4,
		"homing": 4.2,
		"chain_count": 1,
		"knockback": 5.5,
		"proj_scale": 1.3,
		"proj_lifetime": 2.3,
		"tier_scaling": {"damage_pct": 0.25, "fire_rate_pct": 0.12},
		"glb_path": "res://assets/models/weapons/wpn_revolver_vacio.glb",
		"icon_path": "res://assets/ui/wpn_revolver_vacio.png",
		"sfx_name": "sfx_revolver_vacio",
		"color": Color(0.76, 0.56, 1.0, 1.0),
		"muzzle_color": Color(0.88, 0.78, 1.0, 1.0),
		"chest_weight": 0.0,
		"description": "Reliquia legendaria del Hombre Vacío. Sus ecos perforan, persiguen y rebotan.",
	},
}


static func has_weapon(weapon_id: String) -> bool:
	return WEAPONS.has(weapon_id)


static func get_weapon(weapon_id: String) -> Dictionary:
	var key: String = weapon_id if WEAPONS.has(weapon_id) else "pistola_chispa"
	var entry: Dictionary = WEAPONS[key]
	return entry.duplicate(true)


static func get_all_ids() -> Array[String]:
	var ids: Array[String] = []
	for id: String in WEAPON_ORDER:
		ids.append(id)
	return ids


static func get_chest_pool_ids() -> Array[String]:
	var ids: Array[String] = []
	for id: String in WEAPON_ORDER:
		var w: Dictionary = WEAPONS[id]
		var weight: float = float(w.get("chest_weight", 0.0))
		if weight > 0.0:
			ids.append(id)
	return ids


static func get_rarity_color(rarity: String) -> Color:
	match rarity:
		"rare":
			return Color(0.32, 0.72, 1.0, 1.0)
		"epic":
			return Color(0.96, 0.56, 0.20, 1.0)
		"legendary":
			return Color(0.80, 0.56, 1.0, 1.0)
		_:
			return Color(0.78, 0.78, 0.80, 1.0)


static func get_rarity_label(rarity: String) -> String:
	var label: String = StringsEs.RARITY_LABELS.get(rarity, "Común")
	return label


static func compute_scaled_stats(weapon_id: String, tier: int = 1, damage_level: int = 0) -> Dictionary:
	var data: Dictionary = get_weapon(weapon_id)
	var clamped_tier: int = clampi(tier, 1, V2Constants.MAX_WEAPON_TIER)
	var tier_steps: int = clamped_tier - 1
	var base_dmg: float = float(data.get("damage", 16.0))
	var base_rate: float = float(data.get("fire_rate", 2.0))
	var dmg_mult: float = (1.0 + V2Constants.WEAPON_TIER_DMG_BONUS * float(tier_steps)) * (1.0 + V2Constants.META_DMG_PER_LEVEL * float(maxi(0, damage_level)))
	var rate_mult: float = 1.0 + V2Constants.WEAPON_TIER_RATE_BONUS * float(tier_steps)
	data["tier"] = clamped_tier
	data["damage"] = base_dmg * dmg_mult
	data["fire_rate"] = base_rate * rate_mult
	return data


static func roll_random_chest_weapon(rng: RandomNumberGenerator, rare_bias: bool = false, exclude_ids: Array = []) -> String:
	var generator: RandomNumberGenerator = rng
	if generator == null:
		generator = RandomNumberGenerator.new()
		generator.randomize()
	var candidates: Array[String] = []
	var weights: Array[float] = []
	var total_weight: float = 0.0
	for id: String in get_chest_pool_ids():
		if exclude_ids.has(id):
			continue
		var w: Dictionary = WEAPONS[id]
		var weight: float = float(w.get("chest_weight", 0.0))
		var rarity: String = str(w.get("rarity", "rare"))
		if rare_bias and rarity == "epic":
			weight *= 2.4
		candidates.append(id)
		weights.append(weight)
		total_weight += weight
	if candidates.is_empty():
		var pool: Array[String] = get_chest_pool_ids()
		if pool.is_empty():
			return "escopeta_cobre"
		return pool[generator.randi_range(0, pool.size() - 1)]
	var roll: float = generator.randf_range(0.0, total_weight)
	var acc: float = 0.0
	for i: int in candidates.size():
		acc += weights[i]
		if roll <= acc:
			return candidates[i]
	return candidates[candidates.size() - 1]


static func roll_epic_or_legendary(rng: RandomNumberGenerator, exclude_ids: Array = []) -> String:
	var generator: RandomNumberGenerator = rng
	if generator == null:
		generator = RandomNumberGenerator.new()
		generator.randomize()
	var pool: Array[String] = []
	for id: String in WEAPON_ORDER:
		if exclude_ids.has(id):
			continue
		var w: Dictionary = WEAPONS[id]
		var rarity: String = str(w.get("rarity", ""))
		if rarity == "epic" or rarity == "legendary":
			pool.append(id)
	if pool.is_empty():
		return "baculo_brasas"
	return pool[generator.randi_range(0, pool.size() - 1)]

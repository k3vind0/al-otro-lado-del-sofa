class_name StringsEs
extends RefCounted
## All Spanish narrative, codex, hero, weapon, NPC, boss, and UI strings.

const GAME_TITLE: String = "UMBRA"
const GAME_SUBTITLE: String = "El Umbral del Vacío"

const MENU_START: String = "Iniciar Aventura"
const MENU_CONTINUE: String = "Continuar al Refugio"
const MENU_CODEX: String = "Códice del Umbral"
const MENU_QUIT: String = "Salir"

const CODEX_SKIP_HINT: String = "[Esc] Saltar al Refugio"
const CODEX_NEXT_HINT: String = "[Espacio / Click] Pasar página"
const CODEX_ENTER_LOBBY: String = "Entrar al Refugio"

const CODEX_PAGES: Array[Dictionary] = [
	{
		"title": "I · La Caída de los Recuerdos",
		"caption": "Antes de que el mundo olvidara sus nombres, las memorias cayeron como estrellas bajo la casa silenciosa, hundiéndose en cavernas de piedra y agua negra.",
		"image": "res://assets/codex/page_1_caida.png",
	},
	{
		"title": "II · El Hombre Vacío",
		"caption": "En lo más hondo despertó una sombra alta y sin rostro: un vacío coronado de bruma que devora ecos y sella las puertas del umbral.",
		"image": "res://assets/codex/page_2_hombre_vacio.png",
	},
	{
		"title": "III · Los Tres Errantes",
		"caption": "Tres pequeños portadores de chispas descendieron por la espiral de runas: Nilo el Farol, Sera la Máscara y Bram el Forjador.",
		"image": "res://assets/codex/page_3_errantes.png",
	},
	{
		"title": "IV · El Pacto de la Fragua",
		"caption": "Cada caída devuelve su espíritu al Refugio. El oro y las armas se pierden en la oscuridad, mas los Fragmentos de Memoria perduran en el yunque eterno.",
		"image": "res://assets/codex/page_4_pacto.png",
	},
]

const RARITY_LABELS: Dictionary[String, String] = {
	"common": "Común",
	"rare": "Raro",
	"epic": "Épico",
	"legendary": "Legendario",
}

const HERO_TEXT: Dictionary[String, Dictionary] = {
	"nilo": {
		"name": "Nilo",
		"title": "El Farol Errante",
		"bio": "Un pequeño viajero envuelto en un impermeable ocre gastado. Su linterna de latón corta la penumbra donde otros se pierden.",
		"ult_name": "Sobrecarga Solar",
		"ult_desc": "Onda dorada que destruye proyectiles enemigos, ralentiza a las bestias 55% y potencia tu cadencia y daño durante 6 s.",
	},
	"sera": {
		"name": "Sera",
		"title": "La Máscara Quebrada",
		"bio": "Centinela silenciosa tras porcelana agrietada. Cruza la oscuridad como un corte súbito y deja marcas que estallan en carmesí.",
		"ult_name": "Sombra Cortante",
		"ult_desc": "Destello invulnerable que atraviesa enemigos y los sella con glifos carmesí que detonan en daño masivo.",
	},
	"bram": {
		"name": "Bram",
		"title": "El Artífice Rúnico",
		"bio": "Ingeniero robusto de las profundidades. Carga un taller de engranajes sobre su espalda y levanta bastiones frente al caos.",
		"ult_name": "Baluarte Rúnico",
		"ult_desc": "Restaura tu escudo por completo y despliega una cúpula rúnica con torreta automática durante 8 s que bloquea disparos.",
	},
}

const WEAPON_TEXT: Dictionary[String, Dictionary] = {
	"pistola_chispa": {
		"name": "Pistola de Chispa",
		"desc": "Revólver de latón y nogal. Equilibrado, rápido y fiel en el descenso.",
	},
	"escopeta_cobre": {
		"name": "Escopeta de Cobre",
		"desc": "Trabuco martillado de doble cañón que dispara seis postas abrasadoras.",
	},
	"rifle_runico": {
		"name": "Rifle Rúnico",
		"desc": "Cañón de hierro oscuro grabado con runas cian de altísima precisión.",
	},
	"baculo_brasas": {
		"name": "Báculo de Brasas",
		"desc": "Vara de obsidiana que lanza orbes volcánicos explosivos en área.",
	},
	"ballesta_doble": {
		"name": "Ballesta Doble",
		"desc": "Doble arco de plata y caoba. Sus virotes atraviesan múltiples enemigos.",
	},
	"canon_eco": {
		"name": "Cañón de Eco",
		"desc": "Artillería de latón resonante cuyos proyectiles rebotan en los muros.",
	},
	"revolver_vacio": {
		"name": "Revólver del Vacío",
		"desc": "Reliquia legendaria del Hombre Vacío. Sus ecos perforan, persiguen y rebotan.",
	},
}

const UPGRADE_LABELS: Dictionary[String, Dictionary] = {
	"hp_level": {
		"name": "Vitalidad",
		"desc": "+1 Vida máxima al iniciar cada expedición.",
	},
	"shield_level": {
		"name": "Égida Rúnica",
		"desc": "+1 Escudo máximo regenerable en combate.",
	},
	"damage_level": {
		"name": "Temple de Acero",
		"desc": "+12% de daño con todas las armas.",
	},
	"gold_level": {
		"name": "Codicia Dorada",
		"desc": "+20% de oro obtenido en la mazmorra.",
	},
	"ult_level": {
		"name": "Resonancia",
		"desc": "+15% de recarga de Habilidad Definitiva.",
	},
}

const MAREK_NAME: String = "Marek, el Herrero"
const MAREK_LOBBY_GREETING: String = "Los recuerdos se astillan, pequeño viajero. Trae Fragmentos y forjaré tu temple antes del abismo."
const MAREK_DUNGEON_GREETING: String = "Aún respira mi brasero aquí abajo. ¿Oro por acero mejor templado o aliento para seguir?"
const MAREK_UPGRADE_OK: String = "¡Buen acero! Siente el peso del nuevo filo."
const MAREK_HEAL_OK: String = "Descansa junto a la brasa. Tu herida cierra."
const MAREK_SHIELD_OK: String = "Las runas vuelven a vibrar sobre tu manto."
const MAREK_NO_CURRENCY: String = "Aún te faltan piezas para esta forja."
const MAREK_MAX_LEVEL: String = "Esta obra ya alcanzó su límite."

const VELA_NAME: String = "Vela, la Escudera"
const VELA_RESCUE_PROMPT: String = "[F] Rescatar a Vela"
const VELA_RECRUITED_BARK: String = "¡Mi linterna aún arde! Iré contigo hasta el santuario."
const VELA_HEAL_BARK: String = "Respira. Comparto un destello de mi égida contigo."
const VELA_COMBAT_BARK: String = "¡Atrás, sombras!"

const BOSS_NAME: String = "EL HOMBRE VACÍO"
const BOSS_SUBTITLE: String = "Soberano del Umbral Olvidado"
const BOSS_WHISPER_P1: String = "…Trajiste luz a mi silencio. No saldrá de aquí."
const BOSS_WHISPER_P2: String = "…Tus recuerdos pesan. Déjamelos en el vacío."
const BOSS_WHISPER_P3: String = "…¡Mira dentro de mi pecho y olvídalo todo!"
const BOSS_WHISPER_DEFEAT: String = "…Por primera vez… siento un eco…"

const ROOM_TITLES: Dictionary[String, String] = {
	"R1": "I · Entrada del Descenso",
	"R2": "II · Sala de las Antorchas",
	"R3": "III · Galería de Cristales",
	"R4": "IV · Fragua del Errante",
	"R5": "V · Puente del Abismo",
	"R6": "VI · Santuario del Vacío",
}

const PROMPT_GATE_DUNGEON: String = "[F] Descender a la Mazmorra"
const PROMPT_GATE_CH2: String = "[F] Cruzar Portal al Capítulo II"
const PROMPT_MAREK_LOBBY: String = "[F] Forja Eterna de Marek"
const PROMPT_MAREK_DUNGEON: String = "[F] Campamento de Marek"
const PROMPT_CHEST_FREE: String = "[F] Abrir Cofre · Gratis"
const PROMPT_CHEST_GOLD_FMT: String = "[F] Abrir Cofre · %d Oro"
const PROMPT_CHEST_LOCKED_FMT: String = "Cofre · %d Oro (insuficiente)"
const PROMPT_EQUIP_FMT: String = "[F] Equipar %s · %s"
const PROMPT_HERO_FMT: String = "[F] Elegir a %s"

const HUD_ULT_READY: String = "[E / RMB] DEFINITIVA"
const HUD_GOLD: String = "Oro"
const HUD_SHARDS: String = "Fragmentos"
const HUD_PAUSED: String = "PAUSA"
const HUD_RESUME: String = "Continuar"
const HUD_TO_LOBBY: String = "Volver al Refugio"

const GAME_OVER_TITLE: String = "HAS CAÍDO EN EL UMBRAL"
const GAME_OVER_SUB: String = "Tu oro y armas se perdieron en las sombras, pero tus Fragmentos de Memoria regresan al Refugio."
const GAME_OVER_BTN_LOBBY: String = "Regresar al Refugio"
const GAME_OVER_BTN_RETRY: String = "Nueva Expedición"

const CHAPTER_CLEAR_TITLE: String = "CAPÍTULO I COMPLETADO"
const CHAPTER_CLEAR_SUB: String = "El Hombre Vacío ha cedido el paso. Conservas tus armas, mejoras, oro y compañera para el Capítulo II."
const CHAPTER_CLEAR_BTN_LOBBY: String = "Volver al Refugio con Fragmentos"
const CHAPTER_CLEAR_BTN_NEW_RUN: String = "Nueva Expedición"

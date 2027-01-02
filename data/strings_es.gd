class_name StringsEs
extends RefCounted
## All Spanish narrative, 5-page multi-chapter codex, hero, weapon, relic, NPC, boss, and UI strings (v3).

const GAME_TITLE: String = "UMBRA"
const GAME_SUBTITLE: String = "Crónica de los Cuatro Sellos"

const MENU_START: String = "Iniciar Aventura"
const MENU_CONTINUE: String = "Continuar al Refugio"
const MENU_CODEX: String = "Códice del Umbral"
const MENU_QUIT: String = "Salir"

const CODEX_SKIP_HINT: String = "[Esc] Saltar al Refugio"
const CODEX_NEXT_HINT: String = "[Espacio / Click] Pasar página"
const CODEX_ENTER_LOBBY: String = "Entrar al Refugio"

const CODEX_PAGES: Array[Dictionary] = [
	{
		"title": "I · La Fractura de los Sellos",
		"caption": "Cuando el mundo superior se quebró en silencio, los Cuatro Sellos de la Memoria cayeron hacia la tierra negra, arrastrando consigo nombres, estaciones y voces.",
		"image": "res://assets/codex/page_1_fractura.png",
	},
	{
		"title": "II · Los Cuatro Reinos Subterráneos",
		"caption": "Bajo la piedra duermen cuatro abismos enlazados: las Cavernas del Eco, el Invernadero Sumergido, la Torre del Reloj Roto y el Corazón del Despertar.",
		"image": "res://assets/codex/page_2_reinos.png",
	},
	{
		"title": "III · El Primer Guardián",
		"caption": "En el umbral más hondo del primer reino vela el Hombre Vacío: una sombra alta y sin rostro. Derrotarlo apenas abrirá la senda hacia los tres sellos restantes.",
		"image": "res://assets/codex/page_3_hombre_vacio.png",
	},
	{
		"title": "IV · Los Errantes del Laberinto",
		"caption": "Cada descenso transforma las cámaras y corredores de piedra. Nilo, Sera y Bram avanzan entre cristales, forjas y trampas forjando Pactos del Eco.",
		"image": "res://assets/codex/page_4_errantes.png",
	},
	{
		"title": "V · El Pacto de la Fragua Eterna",
		"caption": "El oro y las armas se consumen en la caída, mas los Fragmentos de Memoria perduran en el yunque de Marek. Quien desciende de nuevo, desciende más fuerte.",
		"image": "res://assets/codex/page_5_pacto.png",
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
		"bio": "Pequeño viajero envuelto en un impermeable ocre gastado. Su linterna de latón corta la penumbra y dobla el tiempo de sus enemigos.",
		"ult_name": "Sobrecarga Solar",
		"ult_desc": "Onda dorada que destruye proyectiles, ralentiza 70% solo a enemigos y balas rivales, y potencia tu cadencia y daño 5.5 s.",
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
	"lanza_rayo": {
		"name": "Lanza de Rayo",
		"desc": "Bobina Tesla de cobre y cristal turquesa cuyos rayos saltan entre 3 enemigos.",
	},
	"grimorio_eco": {
		"name": "Grimorio del Eco",
		"desc": "Códice encuadernado en hierro que conjura orbes arcanos teledirigidos.",
	},
	"revolver_vacio": {
		"name": "Revólver del Vacío",
		"desc": "Reliquia legendaria del Primer Guardián. Perfora, persigue, encadena y rebota.",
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

const STATUE_BLESSINGS: Dictionary[String, Dictionary] = {
	"llamarada_solar": {
		"id": "llamarada_solar",
		"name": "Fervor de la Brasa",
		"desc": "Tu Definitiva lanza 8 proyectiles de fuego en anillo.",
	},
	"egida_eterna": {
		"id": "egida_eterna",
		"name": "Manto del Eco",
		"desc": "Tu Definitiva restaura +2 Escudo al instante.",
	},
	"vortice_vacio": {
		"id": "vortice_vacio",
		"name": "Juicio Astral",
		"desc": "Tu Definitiva descarga rayos en cadena sobre 4 enemigos.",
	},
}

const MAREK_NAME: String = "Marek, el Herrero"
const MAREK_LOBBY_GREETING: String = "Los cuatro sellos aún laten allá abajo. Trae Fragmentos y forjaré tu temple antes del abismo."
const MAREK_DUNGEON_GREETING: String = "Mi brasero resiste esta cámara. ¿Oro por acero mejor templado o aliento para seguir?"
const MAREK_UPGRADE_OK: String = "¡Buen acero! Siente el peso del nuevo filo."
const MAREK_HEAL_OK: String = "Descansa junto a la brasa. Tu herida cierra."
const MAREK_SHIELD_OK: String = "Las runas vuelven a vibrar sobre tu manto."
const MAREK_NO_CURRENCY: String = "Aún te faltan piezas para esta forja."
const MAREK_MAX_LEVEL: String = "Esta obra ya alcanzó su límite."

const VELA_NAME: String = "Vela, la Escudera"
const VELA_RESCUE_PROMPT: String = "[F] Rescatar a Vela"
const VELA_RECRUITED_BARK: String = "¡Mi linterna aún arde! Iré contigo hasta el primer sello."
const VELA_HEAL_BARK: String = "Respira. Comparto un destello de mi égida contigo."
const VELA_COMBAT_BARK: String = "¡Atrás, sombras!"

const ORACULO_NAME: String = "El Oráculo de Ceniza"
const ORACULO_PROMPT: String = "[F] Escuchar al Oráculo"
const ORACULO_GREETING: String = "Todo eco exige un tributo. ¿Qué parte de ti entregarás para doblar el destino?"

const TARO_NAME: String = "Taro, el Mercader"
const TARO_PROMPT: String = "[F] Comerciar con Taro"
const TARO_GREETING: String = "Rescaté estas reliquias de otros errantes… El oro aún pesa aquí abajo."

const STATUE_NAME: String = "Estatua del Eco"
const STATUE_PROMPT_FMT: String = "[F] Ofrendar %d Oro · Bendición"
const STATUE_BLESSED: String = "Estatua consagrada"

const BOSS_NAME: String = "EL HOMBRE VACÍO"
const BOSS_SUBTITLE: String = "Primer Guardián · Cavernas del Eco"
const BOSS_WHISPER_P1: String = "…Trajiste luz a mi silencio. Solo soy el primero."
const BOSS_WHISPER_P2: String = "…Tres sellos aguardan aún más hondo. No pasarás."
const BOSS_WHISPER_P3: String = "…¡Mira dentro de mi pecho y olvídalo todo!"
const BOSS_WHISPER_DEFEAT: String = "…El primer sello… cede… despierta el Invernadero…"

const REALM_NAMES: Array[String] = [
	"Cavernas del Eco",
	"Invernadero Sumergido",
	"Torre del Reloj Roto",
	"Corazón del Despertar",
]

const ROOM_TITLES: Dictionary[String, String] = {
	"R1": "I · Entrada del Descenso",
	"R2": "II · Sala de las Antorchas",
	"R3": "III · Galería de Cristales",
	"R4": "IV · Fragua del Errante",
	"R5": "V · Puente del Abismo",
	"R6": "VI · Santuario del Vacío",
	"START": "Cámara del Descenso",
	"COMBAT": "Cámara de Combate",
	"TREASURE": "Bóveda de Tesoro",
	"NPC": "Santuario Errante",
	"PORTAL": "Umbral del Siguiente Piso",
	"BOSS": "Santuario del Primer Guardián",
}

const PROMPT_GATE_DUNGEON: String = "[F] Descender a las Cavernas (1-1)"
const PROMPT_GATE_NEXT_SUB_FMT: String = "[F] Avanzar a %d-%d"
const PROMPT_GATE_CH2: String = "[F] Portal al Invernadero (Cap. II)"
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
const HUD_CONTROLS_MINI: String = "[WASD] Mover · [Espacio] Saltar · [Shift] Esquivar · [E] Ulti"
const HUD_PAUSED: String = "PAUSA"
const HUD_RESUME: String = "Continuar"
const HUD_TO_LOBBY: String = "Volver al Refugio"

const RELIC_PICKER_TITLE: String = "ELIGE UN PACTO DEL ECO"
const RELIC_PICKER_SUB: String = "Conservas tus armas, oro y bendiciones al descender al siguiente piso."

const GAME_OVER_TITLE: String = "HAS CAÍDO EN EL UMBRAL"
const GAME_OVER_SUB: String = "Tu oro, reliquias y armas se perdieron en las sombras, pero tus Fragmentos regresan al Refugio."
const GAME_OVER_BTN_LOBBY: String = "Regresar al Refugio"
const GAME_OVER_BTN_RETRY: String = "Nueva Expedición"

const CHAPTER_CLEAR_TITLE: String = "PRIMER SELLO QUEBRADO (1-5)"
const CHAPTER_CLEAR_SUB: String = "El Hombre Vacío ha caído. Conservas tus armas, niveles, reliquias, oro y compañera rumbo al Invernadero Sumergido (Cap. II)."
const CHAPTER_CLEAR_BTN_LOBBY: String = "Volver al Refugio con Fragmentos"
const CHAPTER_CLEAR_BTN_NEW_RUN: String = "Nueva Expedición"

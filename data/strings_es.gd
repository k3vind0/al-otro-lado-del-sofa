class_name UiStrings
extends RefCounted

const GAME_TITLE: String = "Al otro lado del Sofá"
const GAME_SUBTITLE: String = "Un cuento de papel, luz tibia y tardes sin prisa"
const ROOM_TITLE: String = "Mesita de Noche — prueba"

# Heroes
const CHAR_PINTA: String = "Pinta"
const CHAR_CLIP: String = "Clip"
const CHAR_BORRADOR: String = "Borrador"
const CHAR_LUPA: String = "Lupa"

const HERO_DESC_PINTA: String = "Trazado Vivo · Estela que frena travesuras y anima aliados."
const HERO_DESC_CLIP: String = "Enganche · Jala solapas lejanas o rescata a un amigo."
const HERO_DESC_BORRADOR: String = "Borrado Rápido · Rueda invulnerable que limpia tinta."
const HERO_DESC_LUPA: String = "Haz de Lámpara · Proyecta luz tibia y recarga pegatinas."

# Title & Global Navigation
const BTN_NEW_ADVENTURE: String = "Nueva Aventura"
const BTN_CONTINUE: String = "Continuar"
const BTN_ALBUM: String = "Álbum de Postales"
const BTN_BACK: String = "Volver"
const BTN_HUB: String = "Escritorio"
const BTN_SKIP: String = "Saltar"
const BTN_NEXT: String = "Siguiente"
const BTN_PLAY_CHAPTER: String = "Entrar"
const BTN_NEXT_CHAPTER: String = "Siguiente capítulo"
const BTN_CONTROLS_TOGGLE: String = "[H] Controles"
const BTN_UNLOCK_ALL_TEST: String = "Explorar todos"
const BTN_UNLOCK_ALL_ON: String = "Todos abiertos"
const BTN_FINISH_CREDITS: String = "Volver al Escritorio"
const BTN_ALBUM_FROM_FINALE: String = "Ver Álbum"

# Mode & Selector
const MODE_1P: String = "1P"
const MODE_2P: String = "2P"
const MODE_TOGGLE_FMT: String = "Modo: %s (F2)"
const LABEL_PLAYER_1: String = "J1"
const LABEL_PLAYER_2: String = "J2"
const LABEL_SEAL_DONE: String = "Sello obtenido"
const LABEL_SEAL_LOCKED: String = "Bloqueado"
const LABEL_SEAL_READY: String = "Disponible"

# Intro panels (3 storybook slides, max 2 tender lines each)
const INTRO_SLIDES: Array[Array] = [
	[
		"Afuera llovía despacio y la lámpara de la mesita comenzaba a bostezar.",
		"Bajo la cama, una gota de tinta despertó el cuaderno de dibujos olvidado.",
	],
	[
		"Pinta, Clip, Borrador y Lupa saltaron de las hojas dobladas a un mundo gigante.",
		"Los libros parecían montañas y las cobijas se volvieron un cielo tibio.",
	],
	[
		"Al fondo, junto a la ventana, aguardaba la silueta callada de El Abrigo Vacío.",
		"No era un monstruo cruel… solo tenía miedo de ser olvidado cuando crecieras.",
	],
]

# Chapters
const CHAPTER_TITLES: Array[String] = [
	"Cap. 1 · Mesita de Noche",
	"Cap. 2 · Pasillo de Calcetines",
	"Cap. 3 · Fuerte de Cojines",
	"Cap. 4 · La Silla junto a la Ventana",
]

const CHAPTER_SHORT: Array[String] = [
	"Enciende la lámpara y calma las travesuras",
	"Desabrocha la corona de El Rey Pinza",
	"Salta entre cojines con Estrella de Rebote",
	"Enciende los 4 farolitos para arropar al Abrigo",
]

const POSTCARD_TITLES: Array[String] = [
	"La Lámpara Tibia",
	"Desfile de Calcetines",
	"Noche en el Fuerte",
	"Volver a ser niño por última vez",
]

const POSTCARD_LINES: Array[Array] = [
	[
		"Cuando la mesita volvió a brillar, las pinzas dejaron de temblar.",
		"El despertador sonreía bajito como en los domingos sin escuela.",
	],
	[
		"El Rey Pinza solo quería que ningún calcetín perdiera a su pareja.",
		"Ahora cuida el tendedero con su dedal dorado muy derechito.",
	],
	[
		"Entre almohadas cosidas y estrellas de resorte nadie tuvo prisa.",
		"Las gotas de tinta se volvieron mariposas de colores.",
	],
	[
		"El Abrigo Vacío nunca dio miedo: era solo el suéter tibio en la silla.",
		"A veces, basta encender una luz y jugar juntos para recordarlo.",
	],
]

const HUB_TITLE: String = "Escritorio-Mapa"
const HUB_SUBTITLE: String = "Elige tus compañeros y toca un sello de cera para comenzar"
const ALBUM_TITLE: String = "Álbum de Postales"
const ALBUM_LOCKED_TEXT: String = "Completa este capítulo para descubrir el recuerdo."

const FINALE_TITLE: String = "Volver a ser niño por última vez"
const FINALE_SUBTITLE: String = "Gracias por encender todas las luces al otro lado del sofá."

# Diegetic 3D Prompts (concise, warm)
const PROMPT_FOLD_FLAP: String = "Doblar"
const PROMPT_TURN_ON_LAMP: String = "Encender"
const PROMPT_REVIVE: String = "Desdoblar"
const PROMPT_EXIT: String = "Salir"
const PROMPT_STAMP: String = "Pegar"
const PROMPT_P2_HINT: String = "P2: Flechas / J K L"

# HUD Status
const FOLDS_LABEL: String = "Doblez"
const LAMP_STATUS_ON: String = "Lámpara encendida"
const LAMP_STATUS_OFF: String = "Lámpara apagada"
const LAMPS_COUNT_FMT: String = "Luces: %d/%d"
const PINZAS_STATUS_FMT: String = "Pinzas calmadas: %d/%d"
const TRICKS_STATUS_FMT: String = "Travesuras calmadas: %d/%d"
const BOSS_PINZA_NAME: String = "El Rey Pinza"
const BOSS_ABRIGO_NAME: String = "El Abrigo Vacío"
const BOSS_BROCHES_FMT: String = "Broches: %d/%d"
const OBJ_EXIT_READY: String = "¡Corre al marcapáginas luminoso!"
const OBJ_BOSS_PINZA: String = "Ilumina a El Rey Pinza y desabróchalo"
const OBJ_BOSS_ABRIGO: String = "Enciende los 4 farolitos a la vez"

const STICKER_LABEL: String = "Sol"
const STICKER_STAR_LABEL: String = "Estrella"
const TRAIL_LABEL: String = "Trazado"
const TETHER_LABEL: String = "Enganche"
const ROLL_LABEL: String = "Borrado"
const BEAM_LABEL: String = "Haz"
const READY_LABEL: String = "Listo"
const COOLDOWN_FMT: String = "%.1fs"

# Compact Controls Card (shown on [H] toggle only)
const CONTROLS_CARD_TITLE: String = "Controles"
const CONTROLS_P1: String = "J1: WASD mover · Espacio saltar · F golpe/usar · G solapa/pegatina · E habilidad · Tab/Q cambiar pegatina y saludo"
const CONTROLS_P2: String = "J2: Flechas mover · Shift Der. saltar · J golpe/usar · K solapa/pegatina · L habilidad · U/I cambiar pegatina y saludo"
const CONTROLS_RETRY_HINT: String = "R: Reintentar"

# Comic Speech Bubbles
const BUBBLE_CAP1_START: String = "¡Mira! La lámpara se apagó… ¡subamos por los libros!"
const BUBBLE_CAP1_DONE: String = "¡Qué calentito! Ahora las pinzas duermen felices."
const BUBBLE_CAP2_START: String = "¡Un momento! ¡Nadie desabrocha mis calcetines!"
const BUBBLE_CAP2_STUN: String = "¡Uy, qué luz! ¡Se me ladea el dedal!"
const BUBBLE_CAP2_CALM: String = "Bueno… quizá un ratito de paz no esté mal."
const BUBBLE_CAP3_START: String = "¡Prueba la Estrella de Rebote [Tab] para subir!"
const BUBBLE_CAP3_DONE: String = "¡Todo el fuerte brilla como estrellas de papel!"
const BUBBLE_CAP4_START: String = "¿Aún recuerdas este cuarto cuando llovía?"
const BUBBLE_CAP4_MID: String = "No me gusta la oscuridad… solo quería no quedar solo."
const BUBBLE_CAP4_LIGHT: String = "Qué tibio… ya recuerdo quién era."
const BUBBLE_PELUSIN_BLOW: String = "¡Fuuu! ¡A dormir la luz!"
const BUBBLE_EXIT_HINT: String = "¡Listo! Por el marcapáginas."

# Toasts & Victory
const WIPE_TOAST: String = "¡A recomponer los dobleces!"
const VICTORY_TITLE: String = "¡Habitación iluminada!"
const VICTORY_SUBTITLE: String = "Las pinzas se echaron a dormir."
const RETRY_BUTTON: String = "Reintentar"
const HIGH_FIVE_TOAST: String = "¡Choca esos dobleces!"
const STICKER_SWAP_FMT: String = "Pegatina: %s"

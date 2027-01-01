class_name GameConstants
extends RefCounted

# Physics layer bitmasks (1-based layers 1..6)
const LAYER_WORLD: int = 1
const LAYER_PLAYERS: int = 2
const LAYER_ENEMIES: int = 4
const LAYER_LIGHT_ZONES: int = 8
const LAYER_INTERACTABLES: int = 16
const LAYER_EFFECTS: int = 32

# Player movement & survival tuning
const MAX_FOLDS: int = 3
const REVIVE_FOLDS: int = 2
const MOVE_SPEED: float = 4.8
const ACCEL: float = 32.0
const FRICTION: float = 28.0
const JUMP_VELOCITY: float = 7.0
const GRAVITY: float = 20.0
const COYOTE_TIME: float = 0.14
const JUMP_BUFFER: float = 0.14
const FALL_LIMIT_Y: float = -2.4
const INVULN_DURATION: float = 0.95

# World sprite heights (meters)
const HERO_WORLD_HEIGHT: float = 1.32
const ENEMY_WORLD_HEIGHT: float = 1.08
const BOSS_WORLD_HEIGHT: float = 2.55
const ABRIGO_WORLD_HEIGHT: float = 2.75

# Interaction & combat tuning
const INTERACT_RADIUS: float = 1.55
const REVIVE_HOLD_DURATION: float = 1.0
const ACTION1_COOLDOWN: float = 0.32
const ATTACK_RANGE: float = 1.6
const ATTACK_CONE_DOT: float = 0.22

# Sticker types & tuning
const STICKER_SOL: int = 0
const STICKER_ESTRELLA: int = 1
const STICKER_COOLDOWN: float = 4.0
const MAX_ACTIVE_STICKERS: int = 3
const STICKER_RADIUS: float = 1.85
const STICKER_OFFSET: float = 1.15
const BOUNCE_VELOCITY: float = 10.6
const BOUNCE_RADIUS: float = 1.15
const BOUNCE_DURATION: float = 12.0

# Character kit tuning
const PINTA_TRAIL_COOLDOWN: float = 3.5
const TRAIL_LENGTH: float = 2.7
const TRAIL_WIDTH: float = 0.95
const TRAIL_DURATION: float = 4.5
const TRAIL_ENEMY_SLOW: float = 0.55
const TRAIL_ALLY_BOOST: float = 1.30

const CLIP_TETHER_COOLDOWN: float = 2.5
const TETHER_RANGE: float = 4.6
const TETHER_CONE_DOT: float = 0.32

const BORRADOR_ROLL_COOLDOWN: float = 2.2
const BORRADOR_ROLL_SPEED: float = 10.2
const BORRADOR_ROLL_DURATION: float = 0.34
const BORRADOR_ERASE_RADIUS: float = 1.45

const LUPA_BEAM_COOLDOWN: float = 3.0
const LUPA_BEAM_DURATION: float = 3.2
const LUPA_BEAM_RANGE: float = 2.2
const LUPA_BEAM_RADIUS: float = 1.85

# Emote / high-five
const EMOTE_COOLDOWN: float = 0.6
const HIGH_FIVE_RADIUS: float = 1.8
const HIGH_FIVE_WINDOW: float = 1.0

# Flap & enemy tuning
const FLAP_STUN_DURATION: float = 2.2
const PINZA_SHADOW_SPEED: float = 2.8
const PINZA_LIT_SPEED: float = 0.7
const PINZA_MAX_CLIPS: int = 2
const PINZA_STUN_ON_LIT: float = 1.25
const PINZA_ATTACK_RANGE: float = 0.95
const PINZA_ATTACK_COOLDOWN: float = 1.1

const PELUSIN_SPEED: float = 2.45
const PELUSIN_FLEE_SPEED: float = 3.1
const PELUSIN_BLOW_RANGE: float = 1.25
const PELUSIN_BLOW_COOLDOWN: float = 3.6

const NOTA_HOP_INTERVAL: float = 2.0
const NOTA_HOP_VELOCITY: float = 5.4
const NOTA_SPEED: float = 2.3
const PUDDLE_DURATION: float = 8.0
const PUDDLE_RADIUS: float = 0.95
const PUDDLE_SLOW: float = 0.55

const TINTA_SPEED: float = 2.65
const BOTON_SPEED: float = 2.1

# Boss tuning
const REY_PINZA_MAX_BROCHES: int = 3
const REY_PINZA_WAVE_INTERVAL: float = 3.4
const REY_PINZA_WAVE_SPEED: float = 4.2
const ABRIGO_EXTINGUISH_INTERVAL: float = 11.5
const ABRIGO_SWEEP_INTERVAL: float = 4.6

const EXIT_TRIGGER_RADIUS: float = 1.35
const WIPE_RESET_DELAY: float = 0.9

# Canonical v0 Mesita de Noche room coordinates (Godot Y-up, fallback defaults)
const SPAWN_P1: Vector3 = Vector3(-1.2, 0.05, 1.2)
const SPAWN_P2: Vector3 = Vector3(-0.1, 0.05, 1.2)
const LAMP_SWITCH_POS: Vector3 = Vector3(-3.2, 0.65, -1.0)
const FLAP_ANCHOR_POS: Vector3 = Vector3(1.5, 0.0, 0.0)
const FLAP_SAFE_LEFT: Vector3 = Vector3(0.9, 0.05, 0.0)
const FLAP_SAFE_RIGHT: Vector3 = Vector3(3.7, 0.05, 0.0)
const PINZA_SPAWN_1: Vector3 = Vector3(0.4, 0.05, -1.3)
const PINZA_SPAWN_2: Vector3 = Vector3(4.8, 0.05, 1.6)
const CAMERA_ANCHOR: Vector3 = Vector3(0.2, 6.8, 9.8)
const LAMP_LIGHT_CENTER: Vector3 = Vector3(-2.5, 1.0, -0.6)
const LAMP_LIGHT_RADIUS: float = 3.8

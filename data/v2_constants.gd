class_name V2Constants
extends RefCounted
## Shared physics layers, node groups, combat tuning constants, and safe autoload bridges (v3).

# Physics layer bitmasks (match project.godot [layer_names] 3d_physics/layer_1..7)
const LAYER_WORLD: int = 1        # Bit 1
const LAYER_PLAYER: int = 2       # Bit 2
const LAYER_ENEMY: int = 4        # Bit 3
const LAYER_PLAYER_PROJ: int = 8  # Bit 4
const LAYER_ENEMY_PROJ: int = 16  # Bit 5
const LAYER_INTERACT: int = 32    # Bit 6
const LAYER_PICKUP: int = 64      # Bit 7

# Node groups
const GROUP_PLAYER: StringName = &"player"
const GROUP_ENEMIES: StringName = &"enemies"
const GROUP_BOSS: StringName = &"boss"
const GROUP_PLAYER_PROJ: StringName = &"player_projectiles"
const GROUP_ENEMY_PROJ: StringName = &"enemy_projectiles"
const GROUP_INTERACTABLE: StringName = &"interactable"
const GROUP_COMPANION: StringName = &"companion"
const GROUP_DAMAGEABLE: StringName = &"damageable"

# Player survivability & movement tuning
const BASE_MAX_HP: int = 3
const BASE_MAX_SHIELD: int = 3
const SHIELD_REGEN_DELAY: float = 4.0
const SHIELD_REGEN_INTERVAL: float = 1.2
const PLAYER_MOVE_SPEED: float = 7.4
const PLAYER_ACCEL: float = 48.0
const PLAYER_FRICTION: float = 44.0
const PLAYER_HURT_IFRAMES: float = 0.65
const PLAYER_GROUND_MIN_Y: float = 0.0

# Real parabolic 3D Jump tuning (Espacio)
const JUMP_VELOCITY: float = 8.4
const GRAVITY: float = 24.0
const COYOTE_TIME: float = 0.10
const JUMP_BUFFER_TIME: float = 0.10

# Tactical horizontal Dash / Dodge tuning (Shift)
const DODGE_SPEED: float = 18.0
const DODGE_DURATION: float = 0.24
const DODGE_IFRAMES: float = 0.28
const DODGE_COOLDOWN: float = 0.80

# Ultimate meter tuning
const ULT_MAX_CHARGE: float = 100.0
const ULT_CHARGE_PER_HIT: float = 4.8
const ULT_CHARGE_PER_BOSS_HIT: float = 3.4
const ULT_CHARGE_PER_KILL: float = 11.0
const ULT_CHARGE_DUMMY_HIT: float = 6.5

# Weapons, sub-chapters & progression
const MAX_WEAPON_SLOTS: int = 2
const MAX_WEAPON_TIER: int = 3
const MAX_UPGRADE_LEVEL: int = 3
const MAX_SUB_CHAPTER: int = 5
const WEAPON_TIER_DMG_BONUS: float = 0.25
const WEAPON_TIER_RATE_BONUS: float = 0.12
const META_DMG_PER_LEVEL: float = 0.12
const META_GOLD_PER_LEVEL: float = 0.20
const META_ULT_PER_LEVEL: float = 0.15

# Economy & interactions
const INTERACT_RADIUS: float = 2.85
const BOSS_SHARD_REWARD: int = 30
const MAREK_HEAL_COST: int = 12
const MAREK_SHIELD_COST: int = 8
const MAREK_UPGRADE_T1_COST: int = 20
const MAREK_UPGRADE_T2_COST: int = 35
const STATUE_BLESSING_COST: int = 18
const PICKUP_MAGNET_RADIUS: float = 5.0
const PICKUP_COLLECT_RADIUS: float = 1.0

# Palette accents (avoid pure black #000000)
const COLOR_OBSIDIAN: Color = Color(0.055, 0.06, 0.095, 1.0)
const COLOR_VOID_VIOLET: Color = Color(0.72, 0.56, 1.0, 1.0)
const COLOR_SOLAR_GOLD: Color = Color(1.0, 0.80, 0.28, 1.0)
const COLOR_RUNE_TEAL: Color = Color(0.28, 0.88, 0.84, 1.0)
const COLOR_EMBER_ORANGE: Color = Color(1.0, 0.45, 0.16, 1.0)
const COLOR_BLOOD_CRIMSON: Color = Color(0.92, 0.22, 0.28, 1.0)
const COLOR_SHIELD_AZURE: Color = Color(0.35, 0.72, 1.0, 1.0)
const COLOR_LIGHTNING_CYAN: Color = Color(0.42, 0.96, 1.0, 1.0)


static func play_sfx(node: Node, sfx_name: String) -> void:
	if node == null or sfx_name.is_empty():
		return
	var tree: SceneTree = node.get_tree()
	if tree == null or tree.root == null:
		return
	var audio_mgr: Node = tree.root.get_node_or_null("AudioManager")
	if audio_mgr != null and audio_mgr.has_method("play_sfx"):
		audio_mgr.call("play_sfx", sfx_name)


static func add_camera_trauma(node: Node, amount: float) -> void:
	if node == null or amount <= 0.0:
		return
	var tree: SceneTree = node.get_tree()
	if tree == null:
		return
	var cam: Camera3D = tree.root.get_camera_3d()
	if cam != null and cam.has_method("add_trauma"):
		cam.call("add_trauma", amount)
	elif cam != null and cam.get_parent() != null and cam.get_parent().has_method("add_trauma"):
		cam.get_parent().call("add_trauma", amount)


static func find_player(node: Node) -> Node3D:
	if node == null:
		return null
	var tree: SceneTree = node.get_tree()
	if tree == null:
		return null
	return tree.get_first_node_in_group(GROUP_PLAYER) as Node3D


static func find_run_state(node: Node) -> Node:
	if node == null:
		return null
	var tree: SceneTree = node.get_tree()
	if tree == null or tree.root == null:
		return null
	return tree.root.get_node_or_null("RunState")

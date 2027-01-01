# Al otro lado del Sofá (v0) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the playable v0 vertical slice of *Al otro lado del Sofá* — one Blender 5.3 shoebox diorama (*Mesita de Noche — prueba*) running in Godot 4.8 with *Pinta* and *Clip* (1P solo-safe and 2P shared keyboard), short jump, analytical light zones, foldable cardboard flap, *Sol de Purpurina* sticker, *Pinza* enemies, paper-airplane revive, framing camera, and cozy room-clear flow.

**Architecture:** Headless Blender 5.3 Python (`blender/build_mesita_de_noche.py`) generates the beveled open-front shoebox `.glb` with a flat swatch palette atlas, named gameplay anchors, and convex `-convcolonly` box colliders, verified by a stdlib Python checker (`tools/check_glb.py`). Godot 4.8 drives gameplay purely with `CharacterBody3D` + `Area3D` (zero `RigidBody3D`), decoupling devices via `PlayerInputSource -> InputCommand`, separating analytical `LightZone` volumes from visual lighting, and exposing every mechanic through a zero-dependency headless `SceneTree` test runner (`tests/run_tests.gd`).

**Tech Stack:** Godot 4.8 (`C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe`; GUI: `C:\Tools\Godot\Godot_v4.8-stable_win64.exe`), GDScript, Blender 5.3.1 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`), Python 3.14.2 stdlib (`.glb` check), Windows PowerShell 5.1.

**Spec:** [docs/superpowers/specs/2026-12-30-al-otro-lado-del-sofa-design.md](../specs/2026-12-30-al-otro-lado-del-sofa-design.md)

## Global Constraints

- **Engine & tool paths (not on `PATH`, quote verbatim):** Godot console `C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe`, Godot GUI `C:\Tools\Godot\Godot_v4.8-stable_win64.exe`, Blender `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`.
- **Shell:** Windows PowerShell 5.1 only — never use `&&`, `||`, or bash-only commands (`grep`, `head`, `tail`, `rm -rf`). Chain checks with `; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }`.
- **No external runtime dependencies & no `RigidBody3D` gameplay:** Use `CharacterBody3D` + `Area3D` + `StaticBody3D` only; tests run via custom headless `SceneTree` script (`tests/run_tests.gd`).
- **Input decoupling & exact bindings (§5.3):** `PlayerInputSource -> InputCommand` (`p0_*` = P1, `p1_*` = P2, `p2_*` = P3, `p3_*` = P4). P1 keyboard: `WASD` move, `Space` short jump, `F` Action 1 (interact/attack), `G` Action 2 (flap/sticker), `E` Action 3 (*Trazado Vivo*), `Q` emote. P2 keyboard: `Arrows` move, `Right Shift` (`KEY_SHIFT` + `KEY_LOCATION_RIGHT`) short jump, `J` Action 1, `K` Action 2, `L` Action 3 (*Enganche*), `I` emote. Gamepads P1–P4: Left stick / D-pad, South (A/✕) jump, West (X/□) Action 1, North (Y/△) Action 2, East (B/○) Action 3, L1/R1 emote.
- **Visual & palette contract (§5.1):** Open-front 3-wall shoebox diorama; warm light palette (miel, terracota, crema papel, ocre solar, amarillo lámpara) vs. soft indigo shadow palette (azul-índigo suave, lavanda grisáceo — **never pure `#000000` black**); provisional `Sprite3D` cutouts with white sticker border, paper grain tint, and stop-motion frame step.
- **Physics layer bitmasks (`GameConstants`):** Layer 1 (`1`) `world`, Layer 2 (`2`) `players`, Layer 3 (`4`) `enemies`, Layer 4 (`8`) `light_zones`, Layer 5 (`16`) `interactables`, Layer 6 (`32`) `effects`.
- **1P solo-safe & zero softlocks (§5.2–§5.3):** Every v0 puzzle and victory check completes with 1 active player; no simultaneous two-button triggers; falling off costs 1 fold and returns to last permanent safe ledge; folded players are invulnerable paper airplanes; all-folded resets to last lit lamp checkpoint (or room start if unlit).
- **Language & copy (§3):** All UI strings in Spanish, externalized in `data/strings_es.gd` (no hard-coded player-facing Spanish text in gameplay scripts).
- **Out of scope for v0 (§6):** *Estrella de Rebote*, *Borrador*, *Lupa*, the 4 bosses, hub world, complex menu, persistent save, and online networking.
- **Plan/execution hygiene:** During planning do not create game files or run git commands. In execution, never touch `.agents/skills/` or `docs/superpowers/specs/`.

## Review Focus

1. **Open-flap safe ledge trap:** Saving the `OPEN` cardboard bridge as `last_safe_position` causes repeated mid-air pit respawns after the flap closes — *expected:* only non-`foldable_surface` floors update `last_safe_position`. Pinned by `test_fall_recovery_never_respawns_on_foldable_bridge` (Task 5).
2. **Sticker stamped over the chasm or mid-air void:** Stamping *Sol de Purpurina* at a gap edge could spawn an unreachable floating light disc and burn cooldown — *expected:* downward floor raycast clamps onto valid ground behind the offset or cancels with zero cooldown spent. Pinned by `test_sticker_clamps_to_ground_and_rejects_void_without_cooldown` (Task 6).
3. **Already-lit lamp stealing Action 1 attacks:** Pressing Action 1 to fight a *Pinza* near the lamp must never turn the lamp off or swallow the attack — *expected:* `LampSwitch` is idempotent ON and drops out of Action 1 priority once lit. Pinned by `test_action1_attacks_instead_of_reinteracting_lit_lamp` (Task 7).
4. **Right Shift bleeding into Left Shift:** Binding `KEY_SHIFT` without `KEY_LOCATION_RIGHT` mixes P1/P2 keys and can falsely drop in P2 — *expected:* only Right Shift triggers `p2_jump`. Pinned by `test_p2_jump_requires_right_shift_location` (Task 1).
5. **Flap-trapped actors or vanishing *Pinza* softlock:** Closing the flap must never trap an overlapping actor inside geometry, and knocking a *Pinza* into the chasm must never remove it permanently and break victory — *expected:* flap close pushes actors to the nearest safe exit anchor (and stuns enemies), and any *Pinza* below `FALL_LIMIT_Y` teleports back to its spawn point. Pinned by `test_flap_close_pushes_actors_out_safely` (Task 6) and `test_pinza_fall_returns_to_spawn_not_lost` (Task 8).

---

## File Structure

| Path | Responsibility |
| :--- | :--- |
| `project.godot` | Godot 4.8 project config, renderer (`forward_plus`), physics layer names, `InputMap` actions (P1/P2 keyboard + P1–P4 gamepads), main scene pointer (Task 9). |
| `data/game_constants.gd` | Single source of truth for layer bitmasks, physics/combat/cooldown tuning constants, and *Mesita de Noche* canonical room coordinates. |
| `data/palette.gd` | Warm light, soft indigo shadow, craft material, hero, and sticker colors (no `#000000`). |
| `data/strings_es.gd` | Externalized Spanish UI copy (`UiStrings`). |
| `scripts/input/input_command.gd` | Plain `RefCounted` value object carrying normalized movement + edge-triggered actions. |
| `scripts/input/player_input_source.gd` | Abstract base class returning `InputCommand`. |
| `scripts/input/local_input_source.gd` | Reads Godot `Input` actions for a given player slot (`0..3`) and returns `InputCommand`. |
| `scripts/input/scripted_input_source.gd` | Test/scripted input source feeding deterministic `InputCommand` frames. |
| `scripts/input/input_map_setup.gd` | Idempotent helper creating/verifying P1–P4 `InputMap` bindings (shared by runtime fallback & tests). |
| `blender/build_mesita_de_noche.py` | Headless Blender 5.3 script producing palette atlas, beveled open-front shoebox diorama, `-convcolonly` box colliders, named anchors, and `.glb` export. |
| `tools/check_glb.py` | Zero-dependency Python 3 stdlib `.glb` sanity checker (header, JSON nodes, anchors, colliders, tri count, non-black base colors). |
| `assets/textures/palette.png` | Generated 64×64 flat swatch atlas embedded in the `.glb`. |
| `assets/models/mesita_de_noche.glb` | Exported diorama imported by Godot 4.8. |
| `scripts/visuals/cutout_sprite_factory.gd` | Procedural cutout `ImageTexture` generator with white sticker border, subtle paper grain, and stop-motion frames. |
| `scripts/visuals/cutout_rig.gd` | `Node3D` wrapper around `Sprite3D` (billboard, stop-motion frame stepping, squash & stretch, blob shadow, tint feedback). |
| `scripts/light/light_zone.gd` | Analytical `Area3D` light volume (`LAMP`, `FLAP_OPENING`, `STICKER_SUN`) decoupled from visual lights. |
| `scripts/light/light_zone_registry.gd` | Room registry answering deterministic `is_point_lit` / `is_body_lit` queries across static and dynamic zones. |
| `scripts/actors/player_controller.gd` | `CharacterBody3D` player movement, short jump, coyote/buffer, safe fall recovery, paper-airplane downed state, revive, emote. |
| `scripts/props/lamp_switch.gd` | Idempotent ON lamp switch `Area3D` toggling visual light + lamp `LightZone` + checkpoint state. |
| `scripts/props/foldable_flap.gd` | Discrete `OPEN <-> CLOSED` cardboard flap bridge/light-window with safe push-out and enemy stun. |
| `scripts/props/sun_sticker.gd` | *Sol de Purpurina* floor disc owning a `STICKER_SUN` `LightZone`. |
| `scripts/props/sticker_manager.gd` | Per-player cooldowns, downward ground-clamp placement, room cap eviction of oldest sticker. |
| `scripts/actions/action_resolver.gd` | Pure priority resolver for Action 1 (`revive > unlit lamp > attack`) and Action 2 (`flap > sticker`). |
| `scripts/actions/watercolor_trail.gd` | *Pinta*'s *Trazado Vivo* `Area3D` trail slowing enemies / boosting allies (cap 1 per Pinta). |
| `scripts/actions/tether_effect.gd` | *Clip*'s *Enganche* range resolver & visual ribbon pulling flap toggle or ally to safe spot. |
| `scripts/actors/pinza_enemy.gd` | *Pinza* `CharacterBody3D`: fast/hard in shadow, stunned/soft in light or flap stun, calmable, pit-safe return. |
| `scripts/camera/diorama_camera.gd` | Fixed elevated tilt-shift camera with elastic midpoint/zoom framing all active players. |
| `scripts/ui/room_hud.gd` | Minimal Spanish paper-badge HUD, checklist, `1P/2P` toggle, wipe toast, victory banner + retry. |
| `scripts/room/room_controller.gd` | Wires diorama anchors, drop-in P2, proximity revive, wipe checkpoint reset, win check, full retry. |
| `scenes/room_mesita.tscn` | Playable *Mesita de Noche — prueba* room instantiating the `.glb` diorama and gameplay nodes. |
| `scenes/main.tscn` | Root entry scene hosting `room_mesita.tscn`. |
| `tests/test_assert.gd` | Lightweight assertion helper (`eq`, `near`, `is_true`, `is_false`, `gt`, failure tracking). |
| `tests/run_tests.gd` | Zero-dependency headless `SceneTree` runner supporting optional `-- --suite=<name>` filter. |
| `tests/test_*.gd` | Per-subsystem unit/integration suites (Tasks 1–9). |

### Canonical Room Coordinates (Godot Y-up; Blender Z-up conversion: `(x, -z, y)`)

- `Floor_Main` top surface `Y = 0.0`, `X ∈ [-5.5, 1.5]`, `Z ∈ [-3.2, 3.2]`, thickness `0.4`.
- `Floor_Island` top surface `Y = 0.0`, `X ∈ [3.1, 5.9]`, `Z ∈ [-3.2, 3.2]`, thickness `0.4` (gap `X ∈ [1.5, 3.1]`, width `1.6 m`).
- `Wall_Back` (`Z ∈ [-3.5, -3.2]`), `Wall_Left` (`X ∈ [-5.8, -5.5]`), `Wall_Right` (`X ∈ [5.9, 6.2]`), height `Y ∈ [-0.4, 4.4]`. Front `Z > 3.2` open.
- `Platform_Books_Low`: `X ∈ [-4.6, -2.0]`, `Z ∈ [-2.8, -0.6]`, `Y ∈ [0.0, 0.65]` (step `0.65 m` < jump apex `1.09 m`).
- `Platform_Books_High`: `X ∈ [-4.6, -2.4]`, `Z ∈ [-2.8, -1.6]`, `Y ∈ [0.65, 1.30]`.
- Anchors: `Spawn_P1 = (-1.2, 0.05, 1.2)`, `Spawn_P2 = (-0.1, 0.05, 1.2)`, `Lamp_Switch_Anchor = (-3.2, 0.65, -1.0)`, `Flap_Anchor = (1.5, 0.0, 0.0)` (hinge spans `Z ∈ [-1.1, 1.1]`, length `1.6 m`), `Flap_Safe_Left = (0.9, 0.05, 0.0)`, `Flap_Safe_Right = (3.7, 0.05, 0.0)`, `Pinza_Spawn_1 = (0.4, 0.05, -1.3)`, `Pinza_Spawn_2 = (4.8, 0.05, 1.6)`, `Camera_Anchor = (0.2, 6.8, 9.8)`.
- Jump kinematics check: `JUMP_VELOCITY = 6.6`, `GRAVITY = 20.0` → apex `1.089 m` (> `0.65 m` book step); air time `0.66 s` × `MOVE_SPEED = 4.8` → horizontal span `3.17 m` (> `1.6 m` gap).
- Lamp `LightZone` center `(-2.5, 1.0, -0.6)`, radius `3.8 m` (hits `Pinza_Spawn_1` distance `2.98 m`, misses `Pinza_Spawn_2` distance `7.62 m`). Flap-open `LightZone` covers `X ∈ [1.5, 4.6]`, `Z ∈ [-1.4, 1.4]` (illuminates island bridge edge; `Pinza_Spawn_2` starts slightly outside at `(4.8, 0.05, 1.6)` so *Sol de Purpurina* stays purposeful).

---

### Task 1: Project Scaffold, Constants, Spanish Strings, InputMap & Test Runner

**Files:**
- Create: `project.godot`
- Create: `data/game_constants.gd`
- Create: `data/palette.gd`
- Create: `data/strings_es.gd`
- Create: `scripts/input/input_command.gd`
- Create: `scripts/input/player_input_source.gd`
- Create: `scripts/input/local_input_source.gd`
- Create: `scripts/input/scripted_input_source.gd`
- Create: `scripts/input/input_map_setup.gd`
- Create: `tests/test_assert.gd`
- Create: `tests/run_tests.gd`
- Test: `tests/test_input_and_config.gd`

**Interfaces:**
- Produces:
  - `class_name GameConstants`: layer bitmasks (`LAYER_WORLD = 1`, `LAYER_PLAYERS = 2`, `LAYER_ENEMIES = 4`, `LAYER_LIGHT_ZONES = 8`, `LAYER_INTERACTABLES = 16`, `LAYER_EFFECTS = 32`), tuning constants (`MAX_FOLDS = 3`, `REVIVE_FOLDS = 2`, `MOVE_SPEED = 4.8`, `ACCEL = 32.0`, `FRICTION = 28.0`, `JUMP_VELOCITY = 6.6`, `GRAVITY = 20.0`, `COYOTE_TIME = 0.12`, `JUMP_BUFFER = 0.12`, `FALL_LIMIT_Y = -2.2`, `INVULN_DURATION = 0.9`, `INTERACT_RADIUS = 1.45`, `REVIVE_HOLD_DURATION = 1.0`, `ACTION1_COOLDOWN = 0.35`, `ATTACK_RANGE = 1.5`, `ATTACK_CONE_DOT = 0.25`, `STICKER_COOLDOWN = 4.0`, `MAX_ACTIVE_STICKERS = 3`, `STICKER_RADIUS = 1.75`, `STICKER_OFFSET = 1.15`, `PINTA_TRAIL_COOLDOWN = 3.5`, `TRAIL_LENGTH = 2.6`, `TRAIL_WIDTH = 0.9`, `TRAIL_DURATION = 4.5`, `TRAIL_ENEMY_SLOW = 0.55`, `TRAIL_ALLY_BOOST = 1.30`, `CLIP_TETHER_COOLDOWN = 2.5`, `TETHER_RANGE = 4.2`, `TETHER_CONE_DOT = 0.35`, `EMOTE_COOLDOWN = 0.6`, `HIGH_FIVE_RADIUS = 1.8`, `HIGH_FIVE_WINDOW = 1.0`, `FLAP_STUN_DURATION = 2.0`, `PINZA_SHADOW_SPEED = 2.8`, `PINZA_LIT_SPEED = 0.7`, `PINZA_MAX_CLIPS = 2`, `PINZA_STUN_ON_LIT = 1.2`, `PINZA_ATTACK_RANGE = 0.95`, `PINZA_ATTACK_COOLDOWN = 1.1`, `WIPE_RESET_DELAY = 0.9`), and canonical room `Vector3` constants (`SPAWN_P1`, `SPAWN_P2`, `LAMP_SWITCH_POS`, `FLAP_ANCHOR_POS`, `FLAP_SAFE_LEFT`, `FLAP_SAFE_RIGHT`, `PINZA_SPAWN_1`, `PINZA_SPAWN_2`, `CAMERA_ANCHOR`, `LAMP_LIGHT_CENTER`, `LAMP_LIGHT_RADIUS = 3.8`).
  - `class_name Palette`: color constants (`HONEY`, `TERRACOTTA`, `CREAM_PAPER`, `SOLAR_OCHRE`, `LAMP_YELLOW`, `SOFT_INDIGO`, `LAVENDER_GRAY`, `NIGHT_WALL`, `KRAFT`, `KRAFT_DARK`, `WOOD_PINZA`, `BOOK_TEAL`, `BOOK_PLUM`, `BOOK_OCHRE`, `PINTA_CORAL`, `CLIP_SKY`, `STICKER_BORDER`, `WATERCOLOR_TRAIL`, `SUN_GOLD`, `CALMED_MINT`) — none equal to `Color.BLACK`.
  - `class_name UiStrings`: Spanish constants for title, character names (*Pinta*, *Clip*), controls legend, prompts (*Doblar*, *Encender*, *Desdoblar*, *P2: Flechas / J K L*), mode toggle (`1P / 2P`), checklist labels, wipe toast (*«¡A recomponer los dobleces!»*), victory banner (*«¡Habitación iluminada!»*, *«Las pinzas se echaron a dormir.»*, *Reintentar*).
  - `class_name InputCommand extends RefCounted`: `var move: Vector2`, `var jump_pressed: bool`, `var action1_pressed: bool`, `var action2_pressed: bool`, `var action3_pressed: bool`, `var emote_pressed: bool`, `func reset() -> void`.
  - `class_name PlayerInputSource extends RefCounted`: `func sample() -> InputCommand`.
  - `class_name LocalInputSource extends PlayerInputSource`: `func _init(slot: int)`, `func sample() -> InputCommand`.
  - `class_name ScriptedInputSource extends PlayerInputSource`: `func push_command(cmd: InputCommand) -> void`, `func sample() -> InputCommand`.
  - `class_name InputMapSetup`: `static func ensure_default_bindings() -> void`, `static func action_name(slot: int, suffix: String) -> String`, `static func has_key_binding(action: String, keycode: Key) -> bool`.
  - `TestAssert` (`tests/test_assert.gd`): `eq`, `near`, `is_true`, `is_false`, `gt`, `failures: Array[String]`.
  - `tests/run_tests.gd`: `extends SceneTree`; loads registered suite paths (supports `-- --suite=<name>`), runs every `test_*` method (awaiting coroutines), prints `PASS`/`FAIL`, exits `0` on full pass and `1` on any failure.

- [ ] **Step 1: Create `project.godot`, `tests/test_assert.gd`, `tests/run_tests.gd`, and write failing `tests/test_input_and_config.gd`**

Configure `project.godot` with `config_version=5`, `config/name="Al otro lado del Sofá"`, `config/features=PackedStringArray("4.8", "Forward Plus")`, `rendering/renderer/rendering_method="forward_plus"`, `run/main_scene=""`, and layer names `world`..`effects` matching `GameConstants`. Register `"res://tests/test_input_and_config.gd"` in `run_tests.gd`.

```gdscript
# tests/test_input_and_config.gd
func test_palette_has_no_pure_black(t: TestAssert) -> void:
    for color: Color in Palette.all_colors():
        t.is_false(color.r == 0.0 and color.g == 0.0 and color.b == 0.0, "pure black forbidden")

func test_input_map_binds_p1_and_p2_keyboard_and_gamepads(t: TestAssert) -> void:
    InputMapSetup.ensure_default_bindings()
    t.is_true(InputMap.has_action("p0_jump"))
    t.is_true(InputMap.has_action("p1_jump"))
    t.is_true(InputMap.has_action("p2_action1"))
    t.is_true(InputMap.has_action("p3_emote"))
    t.is_true(InputMapSetup.has_key_binding("p0_action1", KEY_F))
    t.is_true(InputMapSetup.has_key_binding("p0_action2", KEY_G))
    t.is_true(InputMapSetup.has_key_binding("p0_action3", KEY_E))
    t.is_true(InputMapSetup.has_key_binding("p0_emote", KEY_Q))
    t.is_true(InputMapSetup.has_key_binding("p1_action1", KEY_J))
    t.is_true(InputMapSetup.has_key_binding("p1_action2", KEY_K))
    t.is_true(InputMapSetup.has_key_binding("p1_action3", KEY_L))
    t.is_true(InputMapSetup.has_key_binding("p1_emote", KEY_I))

func test_p2_jump_requires_right_shift_location(t: TestAssert) -> void:
    InputMapSetup.ensure_default_bindings()
    var right_ev := InputEventKey.new()
    right_ev.physical_keycode = KEY_SHIFT
    right_ev.location = KEY_LOCATION_RIGHT
    var left_ev := InputEventKey.new()
    left_ev.physical_keycode = KEY_SHIFT
    left_ev.location = KEY_LOCATION_LEFT
    t.is_true(InputMap.action_has_event("p1_jump", right_ev), "Right Shift must trigger p1_jump")
    t.is_false(InputMap.action_has_event("p1_jump", left_ev), "Left Shift must NOT trigger p1_jump")

func test_scripted_input_source_normalizes_diagonal(t: TestAssert) -> void:
    var src := ScriptedInputSource.new()
    var cmd := InputCommand.new()
    cmd.move = Vector2(1.0, 1.0)
    cmd.jump_pressed = true
    src.push_command(cmd)
    var out := src.sample()
    t.near(out.move.length(), 1.0, 0.001)
    t.is_true(out.jump_pressed)
    t.is_false(src.sample().jump_pressed, "command queue drains after sample")
```

Note on slot indexing: slot `0` = P1 (*Pinta*, `WASD`/`Space`/`F`/`G`/`E`/`Q` + joypad device `0`), slot `1` = P2 (*Clip*, `Arrows`/`Right Shift`/`J`/`K`/`L`/`I` + joypad device `1`), slots `2..3` = P3–P4 gamepads (devices `2..3`).

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_input_and_config`
Expected: FAIL (missing `Palette`, `InputMapSetup`, `InputCommand`, `ScriptedInputSource`).

- [ ] **Step 3: Implement `data/game_constants.gd`, `data/palette.gd`, `data/strings_es.gd`, and `scripts/input/*.gd`**

- `data/game_constants.gd`: `const` values listed in Interfaces; verify exact jump/lamp/gap constants match Canonical Room Coordinates.
- `data/palette.gd`: hex constants from §5.1 (`HONEY = Color("#F2B866")`, `TERRACOTTA = Color("#C9714E")`, `CREAM_PAPER = Color("#F7EFE0")`, `SOLAR_OCHRE = Color("#E8A838")`, `LAMP_YELLOW = Color("#FFE18C")`, `SOFT_INDIGO = Color("#3E4670")`, `LAVENDER_GRAY = Color("#7E829E")`, `NIGHT_WALL = Color("#4D557D")`, `KRAFT = Color("#B98E62")`, `KRAFT_DARK = Color("#8C6542")`, `WOOD_PINZA = Color("#C79A6B")`, `BOOK_TEAL = Color("#4F7A82")`, `BOOK_PLUM = Color("#7F5A78")`, `BOOK_OCHRE = Color("#C99646")`, `PINTA_CORAL = Color("#E2695A")`, `CLIP_SKY = Color("#6FAED1")`, `STICKER_BORDER = Color("#FFFDF7")`, `WATERCOLOR_TRAIL = Color("#5CC4B8")`, `SUN_GOLD = Color("#FFD95A")`, `CALMED_MINT = Color("#96D6A8")`) + `static func all_colors() -> Array[Color]`.
- `data/strings_es.gd`: static string constants for all v0 UI copy in Spanish.
- `scripts/input/input_map_setup.gd`: bind `p{slot}_{move_left,move_right,move_up,move_down,jump,action1,action2,action3,emote}` idempotently; set `ev.physical_keycode = KEY_SHIFT` + `ev.location = KEY_LOCATION_RIGHT` for `p1_jump`; bind joypad `device = slot` (`JOY_AXIS_LEFT_X/Y` + D-pad buttons, `JOY_BUTTON_A/X/Y/B`, `JOY_BUTTON_LEFT_SHOULDER/RIGHT_SHOULDER`); implement `static func has_key_binding(action: String, keycode: Key) -> bool`. Note: `InputMap.action_has_event()` matches `location` only when set accurately; also call `ev.match()` if needed in helper checks.
- `scripts/input/local_input_source.gd`: reads `Input.get_vector(...)` (clamped `limit_length(1.0)`) and `is_action_just_pressed(...)` for slot `0..3`.
- `scripts/input/scripted_input_source.gd`: FIFO queue returning neutral `InputCommand` when empty; clamps `move` to `limit_length(1.0)`.
- `tests/run_tests.gd`: invoke `call_deferred("_run_all")` inside `_initialize()` so Godot's `root` tree is mounted before tests run.

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_input_and_config`
Expected: `PASS` (4 tests, 0 failures, exit code `0`).

- [ ] **Step 5: Commit (during execution)**

```powershell
git add project.godot data scripts/input tests
if ($LASTEXITCODE -eq 0) { git commit -m "feat: scaffold Godot 4.8 project, input decoupling, and test runner" }
```

---

### Task 2: Reproducible Blender 5.3 Diorama Pipeline & `.glb` Sanity Check

**Files:**
- Create: `tools/check_glb.py`
- Create: `blender/build_mesita_de_noche.py`
- Output (generated): `assets/textures/palette.png`
- Output (generated): `assets/models/mesita_de_noche.glb`
- Test: `tests/test_diorama_glb.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_diorama_glb.gd`)

**Interfaces:**
- Consumes: Canonical Room Coordinates & `Palette` hex values (mirrored cleanly in Blender script header comment referencing `data/palette.gd`).
- Produces:
  - `assets/models/mesita_de_noche.glb` containing:
    - Visible beveled meshes: `Floor_Main`, `Floor_Island`, `Wall_Back`, `Wall_Left`, `Wall_Right`, `Platform_Books_Low`, `Platform_Books_High`, `Prop_LampBase`, `Prop_LampStem`, `Prop_LampShade`, `Prop_NightstandTrim`, `Prop_ShadowCurtain`, `Prop_CardboardRim`.
    - Convex hidden box collider proxies (exact un-beveled boxes, Godot auto-imports as `StaticBody3D` + `ConvexPolygonShape3D` and hides mesh): `Floor_Main_Col-convcolonly`, `Floor_Island_Col-convcolonly`, `Wall_Back_Col-convcolonly`, `Wall_Left_Col-convcolonly`, `Wall_Right_Col-convcolonly`, `Platform_Books_Low_Col-convcolonly`, `Platform_Books_High_Col-convcolonly`.
    - Empty anchor nodes (Godot Y-up coordinates matching `GameConstants`): `Spawn_P1`, `Spawn_P2`, `Lamp_Switch_Anchor`, `Flap_Anchor`, `Flap_Safe_Left`, `Flap_Safe_Right`, `Pinza_Spawn_1`, `Pinza_Spawn_2`, `Camera_Anchor`.
  - `tools/check_glb.py <glb_path>`: exits `0` on pass, `1` on failure; validates glTF v2 magic/header, required node names, embedded PNG/material, triangle count `<= 8000`, room X/Y/Z bounds, and zero pure `#000000` `baseColorFactor`.

- [ ] **Step 1: Write `tools/check_glb.py` and failing `tests/test_diorama_glb.gd`**

`tools/check_glb.py` parses the 12-byte GLB header (`magic == b"glTF"`, `version == 2`), reads chunk 0 (`JSON`), computes total triangle count across mesh primitives from `accessors[indices].count // 3`, verifies all 9 anchor names, 7 `-convcolonly` collider names, and at least 1 material with non-black `baseColorFactor` (or embedded texture image).

```gdscript
# tests/test_diorama_glb.gd
func test_glb_imports_with_anchors_and_colliders(t: TestAssert) -> void:
    var packed := load("res://assets/models/mesita_de_noche.glb") as PackedScene
    t.is_true(packed != null, "mesita_de_noche.glb must load as PackedScene")
    var inst := packed.instantiate()
    for anchor_name in ["Spawn_P1", "Spawn_P2", "Lamp_Switch_Anchor", "Flap_Anchor", "Flap_Safe_Left", "Flap_Safe_Right", "Pinza_Spawn_1", "Pinza_Spawn_2", "Camera_Anchor"]:
        t.is_true(inst.find_child(anchor_name, true, false) != null, "missing anchor " + anchor_name)
    t.near((inst.find_child("Lamp_Switch_Anchor", true, false) as Node3D).position.y, 0.65, 0.05)
    t.near((inst.find_child("Flap_Anchor", true, false) as Node3D).position.x, 1.5, 0.05)
    var static_bodies := inst.find_children("*", "StaticBody3D", true, false)
    t.gt(static_bodies.size(), 6, "expected 7 -convcolonly StaticBody3D colliders")
    inst.free()
```

- [ ] **Step 2: Run checker and test to confirm failure**

Run: `python tools/check_glb.py assets/models/mesita_de_noche.glb`
Expected: FAIL (file does not exist).

- [ ] **Step 3: Implement `blender/build_mesita_de_noche.py`**

- Clear default scene; helper `g_to_b(gx, gy, gz) -> (gx, -gz, gy)` converts Canonical Room Coordinates to Blender Z-up so glTF `export_yup=True` lands at exact Godot coordinates.
- Generate `assets/textures/palette.png` (64×64, 4×4 swatches matching `Palette` — honey, terracotta, cream paper, solar ochre, lamp yellow, kraft, kraft dark, wood pinza, book teal/plum/ochre, soft indigo, lavender gray, night wall; zero `#000000`).
- Build one matte cardboard/paper `Principled BSDF` material (do **not** assign `mat.use_nodes = True` blindly — Blender 5.3 warns it will be removed in 6.0; access `mat.node_tree` directly, checking `if mat.node_tree is None: mat.use_nodes = True`). Wire `ShaderNodeTexImage` (`interpolation='Closest'`, `extension='CLIP'`) → `Base Color`; set `Roughness = 0.88`, `Specular IOR Level = 0.12`.
- Create beveled box meshes (`bmesh.ops.bevel`, `segments=2`, small width `0.04`) with planar/face UVs mapped to the swatch cell center; add cozy tilted books stack detail, desk lamp (cylinder base, bent stem, truncated cone shade facing `(-2.5, 0.0, -0.6)`), and nightstand indigo trim.
- Create un-beveled `-convcolonly` box proxies matching the solid boxes exactly (no material needed, clean collision without bevel snags).
- Create empty anchors at `g_to_b(...)`.
- Export via `bpy.ops.export_scene.gltf(filepath=out_glb, export_format='GLB', export_yup=True, export_apply=True, export_materials='EXPORT', export_texcoords=True, export_normals=True, export_extras=True, export_cameras=False, export_lights=False)`.

- [ ] **Step 4: Run Blender generation, `.glb` check, Godot import, and test**

Run:
```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --python blender/build_mesita_de_noche.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python tools/check_glb.py assets/models/mesita_de_noche.glb
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . --import
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_diorama_glb
```
Expected: Blender exits `0` with no errors; `check_glb.py` prints `OK` with triangle count `<= 8000`; Godot `--import` exits `0`; `test_diorama_glb` prints `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add blender/build_mesita_de_noche.py tools/check_glb.py assets/textures/palette.png assets/models/mesita_de_noche.glb tests/test_diorama_glb.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add reproducible Blender 5.3 Mesita de Noche diorama pipeline" }
```

---

### Task 3: Procedural Cutout `Sprite3D` Visuals & Stop-Motion Rig

**Files:**
- Create: `scripts/visuals/cutout_sprite_factory.gd`
- Create: `scripts/visuals/cutout_rig.gd`
- Test: `tests/test_cutout_visuals.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_cutout_visuals.gd`)

**Interfaces:**
- Consumes: `Palette` (`STICKER_BORDER`, `PINTA_CORAL`, `CLIP_SKY`, `WOOD_PINZA`, `SOFT_INDIGO`, `SUN_GOLD`, `CALMED_MINT`, `CREAM_PAPER`).
- Produces:
  - `class_name CutoutSpriteFactory`:
    - `static func get_frames(kind: StringName) -> Array[Texture2D]` where `kind` ∈ `{&"pinta_idle", &"clip_idle", &"paper_plane", &"pinza_shadow", &"pinza_stunned", &"pinza_calmed", &"sun_sticker", &"prompt_f", &"prompt_g", &"prompt_j", &"prompt_k"}` (cached in static dict; 64×64 crisp cutout silhouettes with 3px `STICKER_BORDER` outline + deterministic paper-grain noise ±4%).
  - `class_name CutoutRig extends Node3D`:
    - `var sprite: Sprite3D`
    - `var shadow_disc: MeshInstance3D`
    - `func configure(frames: Array[Texture2D], pixel_size: float = 0.018, fps: float = 6.0) -> void`
    - `func set_frames(frames: Array[Texture2D]) -> void`
    - `func set_facing_x(dir_x: float) -> void` (flips `sprite.flip_h` when `dir_x < -0.05`)
    - `func trigger_squash(scale_vec: Vector3 = Vector3(1.22, 0.78, 1.0), duration: float = 0.16) -> void`
    - `func set_tint(color: Color) -> void`

- [ ] **Step 1: Write failing `tests/test_cutout_visuals.gd`**

```gdscript
func test_cutout_frames_have_white_sticker_border(t: TestAssert) -> void:
    for kind in [&"pinta_idle", &"clip_idle", &"paper_plane", &"pinza_shadow", &"pinza_stunned", &"pinza_calmed", &"sun_sticker"]:
        var frames := CutoutSpriteFactory.get_frames(kind)
        t.gt(frames.size(), 1, String(kind) + " needs >=2 stop-motion frames")
        var img := frames[0].get_image()
        var found_border := false
        for y in img.get_height():
            for x in img.get_width():
                var c := img.get_pixel(x, y)
                if c.a > 0.9 and Vector3(c.r, c.g, c.b).distance_to(Vector3(Palette.STICKER_BORDER.r, Palette.STICKER_BORDER.g, Palette.STICKER_BORDER.b)) < 0.08:
                    found_border = true
                    break
            if found_border:
                break
        t.is_true(found_border, String(kind) + " must include white sticker border")

func test_cutout_rig_steps_frames_and_flips(t: TestAssert) -> void:
    var rig := CutoutRig.new()
    rig.configure(CutoutSpriteFactory.get_frames(&"pinta_idle"), 0.018, 6.0)
    var first_tex := rig.sprite.texture
    rig._process(0.25)
    t.is_true(rig.sprite.texture != first_tex, "stop-motion step should advance frame")
    rig.set_facing_x(-1.0)
    t.is_true(rig.sprite.flip_h)
    rig.free()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_cutout_visuals`
Expected: FAIL (missing `CutoutSpriteFactory` / `CutoutRig`).

- [ ] **Step 3: Implement `scripts/visuals/cutout_sprite_factory.gd` and `scripts/visuals/cutout_rig.gd`**

- `CutoutSpriteFactory`: draws simple iconic shapes onto `Image.create(64, 64, false, Image.FORMAT_RGBA8)` (brush tip + handle for *Pinta*, looped silver paperclip silhouette for *Clip*, crisp folded dart for `paper_plane`, wooden clothespin pincers for *Pinza* with angry/dizzy/happy eyes, starburst circle for `sun_sticker`, rounded paper tags for prompt glyphs), dilates alpha by `3 px` for the `Palette.STICKER_BORDER` outline, blends seeded grain using `RandomNumberGenerator.new()`, converts via `ImageTexture.create_from_image()`. Generate 2–4 distinct bob/tilt variants per kind so stop-motion reads immediately.
- `CutoutRig`: creates `Sprite3D` with `billboard = BaseMaterial3D.BILLBOARD_FIXED_Y`, `shaded = true` (reacts softly to warm lamp light!), `texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS`, offset upward so feet rest on `Y = 0`, plus subtle semi-transparent indigo ground contact shadow disc (`alpha = 0.28`, `Palette.SOFT_INDIGO`). Guard tween creation behind `if is_inside_tree()` so headless unit tests never error.

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_cutout_visuals`
Expected: `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add scripts/visuals tests/test_cutout_visuals.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add procedural cutout Sprite3D visuals and stop-motion rig" }
```

---

### Task 4: Analytical `Area3D` Light-Zone System & Registry

**Files:**
- Create: `scripts/light/light_zone.gd`
- Create: `scripts/light/light_zone_registry.gd`
- Test: `tests/test_light_zones.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_light_zones.gd`)

**Interfaces:**
- Consumes: `GameConstants.LAYER_LIGHT_ZONES`, `LAYER_PLAYERS`, `LAYER_ENEMIES`.
- Produces:
  - `class_name LightZone extends Area3D`:
    - `enum ZoneSource { LAMP, FLAP_OPENING, STICKER_SUN }`
    - `@export var source_type: ZoneSource = ZoneSource.LAMP`
    - `@export var is_lit: bool = false`
    - `signal lit_state_changed(zone: LightZone, active: bool)`
    - `func setup_cylinder(radius: float, height: float, active: bool, source: ZoneSource) -> void`
    - `func setup_box(size: Vector3, active: bool, source: ZoneSource) -> void`
    - `func set_lit(active: bool) -> void`
    - `func contains_world_point(world_pos: Vector3) -> bool` (analytical local-space check against cylinder/box child `CollisionShape3D`, returning `false` when `not is_lit`).
  - `class_name LightZoneRegistry extends Node`:
    - `signal zone_lit_changed(zone: LightZone, active: bool)`
    - `func register_zone(zone: LightZone) -> void`
    - `func unregister_zone(zone: LightZone) -> void`
    - `func is_point_lit(world_pos: Vector3) -> bool`
    - `func is_body_lit(body: Node3D) -> bool`
    - `func active_zone_count() -> int`

- [ ] **Step 1: Write failing `tests/test_light_zones.gd`**

```gdscript
func test_cylinder_and_box_zones_toggle_deterministically(t: TestAssert) -> void:
    var reg := LightZoneRegistry.new()
    var lamp := LightZone.new()
    lamp.setup_cylinder(3.8, 3.0, false, LightZone.ZoneSource.LAMP)
    root.add_child(reg)
    root.add_child(lamp)
    lamp.global_position = Vector3(-2.5, 1.0, -0.6)
    reg.register_zone(lamp)
    t.is_false(reg.is_point_lit(Vector3(0.4, 0.2, -1.3)), "Pinza_1 in shadow while lamp off")
    lamp.set_lit(true)
    t.is_true(reg.is_point_lit(Vector3(0.4, 0.2, -1.3)), "Pinza_1 lit once lamp on")
    t.is_false(reg.is_point_lit(Vector3(4.8, 0.2, 1.6)), "Pinza_2 stays in shadow")
    var flap_zone := LightZone.new()
    flap_zone.setup_box(Vector3(3.1, 2.5, 2.8), true, LightZone.ZoneSource.FLAP_OPENING)
    root.add_child(flap_zone)
    flap_zone.global_position = Vector3(3.05, 1.0, 0.0)
    reg.register_zone(flap_zone)
    t.is_true(reg.is_point_lit(Vector3(4.0, 0.1, 0.5)), "flap corridor lights island edge")
    reg.unregister_zone(flap_zone)
    t.is_false(reg.is_point_lit(Vector3(4.0, 0.1, 0.5)))
    flap_zone.free(); lamp.free(); reg.free()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_light_zones`
Expected: FAIL.

- [ ] **Step 3: Implement `scripts/light/light_zone.gd` and `scripts/light/light_zone_registry.gd`**

- Configure `collision_layer = GameConstants.LAYER_LIGHT_ZONES`, `collision_mask = GameConstants.LAYER_PLAYERS | GameConstants.LAYER_ENEMIES`, `monitoring = is_lit`, `monitorable = true`.
- `contains_world_point(world_pos)` transforms `world_pos` via `to_local()`, checks `CylinderShape3D` (`Vector2(local.x, local.z).length() <= radius` and `abs(local.y) <= height * 0.5`) or `BoxShape3D` (`abs(local.x) <= size.x * 0.5`, etc.). This guarantees immediate same-tick light detection with zero physics-frame lag, while still using genuine `Area3D` nodes in the scene tree.
- `is_body_lit(body)` checks `is_point_lit(body.global_position + Vector3(0.0, 0.35, 0.0))` OR whether any lit registered `LightZone.overlaps_body(body)` is true.

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_light_zones`
Expected: `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add scripts/light tests/test_light_zones.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add analytical Area3D light-zone system and registry" }
```

---

### Task 5: Player Controller, Short Jump, Safe Fall Recovery & Paper-Airplane Downed State

**Files:**
- Create: `scripts/actors/player_controller.gd`
- Test: `tests/test_player_controller.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_player_controller.gd`)

**Interfaces:**
- Consumes: `GameConstants`, `InputCommand`, `PlayerInputSource`, `CutoutSpriteFactory`, `CutoutRig`.
- Produces:
  - `class_name PlayerController extends CharacterBody3D`:
    - `enum CharacterId { PINTA, CLIP }`
    - `signal folds_changed(player: PlayerController, folds: int)`
    - `signal folded_changed(player: PlayerController, is_folded: bool)`
    - `signal emoted(player: PlayerController)`
    - `signal fell_and_recovered(player: PlayerController)`
    - `@export var player_slot: int = 0`
    - `@export var character_id: CharacterId = CharacterId.PINTA`
    - `var folds: int = GameConstants.MAX_FOLDS`
    - `var is_folded: bool = false`
    - `var facing: Vector3 = Vector3.RIGHT`
    - `var last_safe_position: Vector3 = Vector3.ZERO`
    - `var speed_multiplier: float = 1.0`
    - `var action_handler: Callable` (signature `(player: PlayerController, cmd: InputCommand) -> void`, plugged in by Task 7 / Task 9 so `PlayerController` stays decoupled!)
    - `func setup(slot: int, char_id: CharacterId, input_source: PlayerInputSource, spawn_pos: Vector3) -> void` (initializes `global_position = spawn_pos` and `last_safe_position = spawn_pos`)
    - `func apply_damage(amount: int = 1, knockback: Vector3 = Vector3.ZERO) -> bool`
    - `func revive() -> void`
    - `func reset_for_spawn(pos: Vector3) -> void`
    - `func set_speed_multiplier(mult: float) -> void`
    - `func is_invulnerable() -> bool`
    - `func trigger_emote() -> void`
    - `func step_physics(delta: float, cmd: InputCommand) -> void` (called by `_physics_process` AND directly callable from deterministic headless tests!)

- [ ] **Step 1: Write failing `tests/test_player_controller.gd`** (includes Review Focus #1!)

```gdscript
func test_short_jump_clears_book_step_height(t: TestAssert) -> void:
    var p := _make_player(Vector3.ZERO)
    var peak := 0.0
    var first := InputCommand.new(); first.jump_pressed = true
    for i in 45:
        p.step_physics(1.0 / 60.0, first if i == 0 else InputCommand.new())
        peak = maxf(peak, p.position.y)
    t.gt(peak, 0.9, "short jump apex must clear 0.65m book platform")
    _free_stage(p)

func test_fall_recovery_never_respawns_on_foldable_bridge(t: TestAssert) -> void:
    # Solid ledge at X=0, foldable_surface bridge at X=2.2, gap below
    var stage := _make_stage_with_solid_and_foldable_bridge()
    var p: PlayerController = stage.player
    p.last_safe_position = Vector3(0.0, 0.05, 0.0)
    # Place player standing ON the foldable bridge and step physics
    p.global_position = Vector3(2.2, 0.05, 0.0)
    for _i in 6:
        p.step_physics(1.0 / 60.0, InputCommand.new())
    t.near(p.last_safe_position.x, 0.0, 0.1, "foldable_surface must NOT overwrite last_safe_position")
    # Drop player below FALL_LIMIT_Y
    p.global_position = Vector3(2.2, GameConstants.FALL_LIMIT_Y - 0.5, 0.0)
    p.step_physics(1.0 / 60.0, InputCommand.new())
    t.eq(p.folds, GameConstants.MAX_FOLDS - 1, "fall costs 1 fold")
    t.near(p.global_position.x, 0.0, 0.1, "respawn returns to permanent ledge")
    stage.root.free()

func test_zero_folds_enters_invulnerable_paper_airplane_and_revives(t: TestAssert) -> void:
    var p := _make_player(Vector3(0.0, 0.05, 0.0))
    t.is_true(p.apply_damage(3))
    t.is_true(p.is_folded)
    t.is_false(p.apply_damage(1), "folded airplane is invulnerable")
    p.global_position = Vector3(0.0, GameConstants.FALL_LIMIT_Y - 1.0, 0.0)
    p.step_physics(1.0 / 60.0, InputCommand.new())
    t.near(p.global_position.y, 0.05, 0.1, "folded airplane snaps back cleanly")
    t.eq(p.folds, 0)
    p.revive()
    t.is_false(p.is_folded)
    t.eq(p.folds, GameConstants.REVIVE_FOLDS)
    _free_stage(p)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_player_controller`
Expected: FAIL.

- [ ] **Step 3: Implement `scripts/actors/player_controller.gd`**

- Pure `CharacterBody3D` (`collision_layer = LAYER_PLAYERS`, `collision_mask = LAYER_WORLD`), `CapsuleShape3D` (`radius = 0.32`, `height = 1.0`), child `CutoutRig`.
- Coyote time (`0.12 s`) and jump buffer (`0.12 s`) for snappy platforming feel.
- Safe ledge tracking: after `move_and_slide()`, if `is_on_floor()` and `!is_folded` and `get_last_slide_collision()` collider is NOT in group `"foldable_surface"` (and check all slide collisions via `get_slide_collision_count()`, verifying `collision.get_normal().y > 0.7`), set `last_safe_position = global_position`.
- Fall check: if `global_position.y < GameConstants.FALL_LIMIT_Y`, snap to `last_safe_position`, zero `velocity`; if `not is_folded`, deduct `1` fold (entering `is_folded` if `<= 0`), set invulnerability (`INVULN_DURATION`), emit `fell_and_recovered`.
- When `is_folded`: ignore movement/jump/actions, switch `CutoutRig` frames to `paper_plane`, emit `folded_changed`.
- Note: if `apply_damage()` runs in a headless test before `_physics_process`, ensure `_invuln_timer` decrements inside `step_physics(delta, cmd)`.

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_player_controller`
Expected: `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add scripts/actors/player_controller.gd tests/test_player_controller.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add CharacterBody3D player controller, jump, fall recovery, and paper airplane state" }
```

---

### Task 6: Lamp Switch, Foldable Cardboard Flap & *Sol de Purpurina* Sticker Manager

**Files:**
- Create: `scripts/props/lamp_switch.gd`
- Create: `scripts/props/foldable_flap.gd`
- Create: `scripts/props/sun_sticker.gd`
- Create: `scripts/props/sticker_manager.gd`
- Test: `tests/test_props_and_stickers.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_props_and_stickers.gd`)

**Interfaces:**
- Consumes: `GameConstants`, `Palette`, `LightZone`, `LightZoneRegistry`, `CutoutSpriteFactory`.
- Produces:
  - `class_name LampSwitch extends Area3D`:
    - `signal lit_changed(is_lit: bool)`
    - `var is_lit: bool = false`
    - `var light_zone: LightZone`
    - `func setup(pos: Vector3, zone: LightZone) -> void`
    - `func interact() -> bool` (if `is_lit`, returns `false` — idempotent ON; else sets `is_lit = true`, calls `light_zone.set_lit(true)`, emits `lit_changed(true)`, returns `true`).
    - `func reset_off() -> void`
  - `class_name FoldableFlap extends Node3D`:
    - `enum FlapState { OPEN, CLOSED }`
    - `signal state_changed(state: FlapState)`
    - `var state: FlapState = FlapState.OPEN`
    - `var interact_zone: Area3D`
    - `var bridge_body: StaticBody3D` (in group `"foldable_surface"`)
    - `var light_zone: LightZone` (`FLAP_OPENING`)
    - `func setup(anchor_pos: Vector3, safe_left: Vector3, safe_right: Vector3, registry: LightZoneRegistry, initial_state: FlapState = FlapState.OPEN) -> void`
    - `func toggle(actors_to_push: Array[Node3D] = []) -> FlapState` (switches `OPEN <-> CLOSED`, updates `bridge_body` collision and `light_zone.set_lit(state == OPEN)`, pushes overlapping actors cleanly onto nearest safe anchor, calls `apply_flap_stun(FLAP_STUN_DURATION)` on enemies via duck-typed `has_method("apply_flap_stun")`).
    - `func is_actor_in_interact_range(actor: Node3D) -> bool`
  - `class_name SunSticker extends Node3D`:
    - `var light_zone: LightZone` (`STICKER_SUN`)
    - `func setup(world_pos: Vector3, registry: LightZoneRegistry) -> void`
    - `func is_active() -> bool`
    - `func peel_and_remove() -> void` (synchronously sets inactive, unregisters `LightZone`, marks queued for removal).
  - `class_name StickerManager extends Node3D`:
    - `signal sticker_stamped(sticker: SunSticker, slot: int)`
    - `func setup(registry: LightZoneRegistry) -> void`
    - `func tick(delta: float) -> void`
    - `func get_cooldown_remaining(slot: int) -> float`
    - `func can_stamp(slot: int) -> bool`
    - `func try_stamp_for_player(slot: int, origin: Vector3, facing: Vector3, space_state: PhysicsDirectSpaceState3D) -> SunSticker` (raycasts down on `LAYER_WORLD` at target offset `origin + facing * STICKER_OFFSET`; if miss, retries raycast down at `origin`; if still miss, returns `null` without consuming cooldown; evicts oldest active sticker when count hits `MAX_ACTIVE_STICKERS`).
    - `func active_sticker_count() -> int`
    - `func clear_all() -> void`

- [ ] **Step 1: Write failing `tests/test_props_and_stickers.gd`** (includes Review Focus #2 & #5a!)

```gdscript
func test_flap_close_pushes_actors_out_safely(t: TestAssert) -> void:
    var reg := LightZoneRegistry.new()
    var flap := FoldableFlap.new()
    root.add_child(reg); root.add_child(flap)
    flap.setup(GameConstants.FLAP_ANCHOR_POS, GameConstants.FLAP_SAFE_LEFT, GameConstants.FLAP_SAFE_RIGHT, reg, FoldableFlap.FlapState.OPEN)
    var p := PlayerController.new(); root.add_child(p)
    p.setup(0, PlayerController.CharacterId.PINTA, ScriptedInputSource.new(), Vector3(2.2, 0.05, 0.0))
    var enemy := _make_stun_spy_actor(Vector3(2.6, 0.05, 0.0))
    root.add_child(enemy)
    var next_state := flap.toggle([p, enemy])
    t.eq(next_state, FoldableFlap.FlapState.CLOSED)
    t.is_false(flap.light_zone.is_lit, "closed flap turns off opening light")
    t.near(p.global_position.x, GameConstants.FLAP_SAFE_LEFT.x, 0.15, "player pushed to nearest safe anchor")
    t.near(enemy.global_position.x, GameConstants.FLAP_SAFE_RIGHT.x, 0.15, "enemy pushed to nearest safe anchor")
    t.is_true(enemy.was_stunned, "enemy caught in closing flap must be stunned")
    enemy.free(); p.free(); flap.free(); reg.free()

func test_sticker_clamps_to_ground_and_rejects_void_without_cooldown(t: TestAssert) -> void:
    # Build floor at X in [-2, 2], void beyond X=2
    var stage := _make_floor_edge_stage()
    var mgr: StickerManager = stage.mgr
    await physics_frame; await physics_frame
    var space := stage.root.get_world_3d().direct_space_state
    # Facing over void from floor edge: clamps back to player origin
    var s1 := mgr.try_stamp_for_player(0, Vector3(1.6, 0.2, 0.0), Vector3.RIGHT, space)
    t.is_true(s1 != null, "edge stamp falls back to grounded player position")
    t.is_true(s1.global_position.x <= 2.0, "sticker must stay on floor, never over void")
    # Mid-air over void: rejected, cooldown untouched for slot 1
    var s2 := mgr.try_stamp_for_player(1, Vector3(4.0, 1.0, 0.0), Vector3.RIGHT, space)
    t.is_true(s2 == null, "void stamp must be rejected")
    t.near(mgr.get_cooldown_remaining(1), 0.0, 0.001, "rejected stamp must not spend cooldown")
    stage.root.free()

func test_sticker_room_cap_evicts_oldest(t: TestAssert) -> void:
    # Wide floor X in [-10, 10] so centers are spaced 4.5 m apart (> 2 * STICKER_RADIUS = 3.5 m).
    var stage := _make_wide_floor_stage(-10.0, 10.0)
    var mgr: StickerManager = stage.mgr
    await physics_frame; await physics_frame
    var space := stage.root.get_world_3d().direct_space_state
    var first := mgr.try_stamp_for_player(0, Vector3(-8.0, 0.2, 0.0), Vector3.RIGHT, space)
    var first_pos := first.global_position
    mgr.try_stamp_for_player(1, Vector3(-3.5, 0.2, 0.0), Vector3.RIGHT, space)
    mgr.try_stamp_for_player(2, Vector3(1.0, 0.2, 0.0), Vector3.RIGHT, space)
    t.eq(mgr.active_sticker_count(), 3)
    t.eq(stage.reg.active_zone_count(), 3)
    mgr.try_stamp_for_player(3, Vector3(5.5, 0.2, 0.0), Vector3.RIGHT, space)
    t.eq(mgr.active_sticker_count(), 3, "room cap must stay at MAX_ACTIVE_STICKERS")
    t.eq(stage.reg.active_zone_count(), 3, "evicted sticker zone must be unregistered")
    t.is_false(is_instance_valid(first) and first.is_active(), "oldest evicted")
    t.is_false(stage.reg.is_point_lit(first_pos), "evicted sticker light zone unregistered")
    stage.root.free()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_props_and_stickers`
Expected: FAIL.

- [ ] **Step 3: Implement `scripts/props/lamp_switch.gd`, `foldable_flap.gd`, `sun_sticker.gd`, and `sticker_manager.gd`**

- `FoldableFlap`: bridge `BoxShape3D` (`size = Vector3(1.6, 0.16, 2.2)`, center offset `(0.8, -0.08, 0.0)`), `interact_zone` covering both edges (`size = Vector3(4.0, 2.5, 4.0)` centered at `(0.8, 0.8, 0.0)`), `FlapLightZone` (`setup_box(Vector3(3.1, 2.5, 2.8), state == OPEN, FLAP_OPENING)` centered at `(1.55, 1.0, 0.0)`). Add a crisp corrugated cardboard `MeshInstance3D` mesh (`Palette.KRAFT` / `KRAFT_DARK`) hinged at X=0 rotating `0°` (`OPEN`) ↔ `+85°` (`CLOSED`) with a short tween when inside tree. On closing, test horizontal overlap inside `X ∈ [anchor.x - 0.1, anchor.x + 1.75]` and `|Z - anchor.z| <= 1.25`, displace to closer of `safe_left` / `safe_right`, zero vertical velocity, and call `apply_flap_stun(FLAP_STUN_DURATION)` if present.
- `StickerManager`: raycasts with `PhysicsRayQueryParameters3D.create(p + Vector3(0, 1.5, 0), p + Vector3(0, -2.5, 0), GameConstants.LAYER_WORLD)`; rejects if hit normal `y < 0.7`. Wait: exclude `foldable_surface`? Actually stamping on a flat `OPEN` flap bridge is fun — let it work if grounded (`y >= 0.7`)! When evicting oldest, call `oldest.peel_and_remove()` synchronously unregistering its `LightZone` so `active_sticker_count()` drops immediately.
- `SunSticker`: exposes `func is_active() -> bool`, renders a warm gold floor disc (`Palette.SUN_GOLD`) + `CutoutSpriteFactory.get_frames(&"sun_sticker")[0]` decal sprite (`axis = Vector3.AXIS_Y` / flat X-rotation `-90°`).

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_props_and_stickers`
Expected: `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add scripts/props tests/test_props_and_stickers.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add lamp switch, foldable cardboard flap, and Sol de Purpurina sticker system" }
```

---

### Task 7: Context Action Priorities & Character Kits (*Pinta* & *Clip*)

**Files:**
- Create: `scripts/actions/action_resolver.gd`
- Create: `scripts/actions/watercolor_trail.gd`
- Create: `scripts/actions/tether_effect.gd`
- Test: `tests/test_actions_and_kits.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_actions_and_kits.gd`)

**Interfaces:**
- Consumes: `GameConstants`, `Palette`, `PlayerController`, `LampSwitch`, `FoldableFlap`, `StickerManager`, `InputCommand`.
- Produces:
  - `class_name ActionResolver extends RefCounted`:
    - `enum Action1Kind { NONE, REVIVE_ALLY, INTERACT_LAMP, ATTACK }`
    - `enum Action2Kind { NONE, TOGGLE_FLAP, STAMP_STICKER }`
    - `static func resolve_action1(actor: PlayerController, allies: Array[PlayerController], lamp: LampSwitch) -> Action1Kind` (priority: nearest folded ally within `INTERACT_RADIUS` → unlit `lamp` within `INTERACT_RADIUS` → `ATTACK`).
    - `static func resolve_action2(actor: PlayerController, flap: FoldableFlap) -> Action2Kind` (priority: `flap.is_actor_in_interact_range(actor)` → `STAMP_STICKER`).
    - `static func perform_attack(actor: PlayerController, enemies: Array[Node3D]) -> int` (hits enemies within `ATTACK_RANGE` and facing dot `>= ATTACK_CONE_DOT`, calling `receive_artisanal_hit(actor.facing)`; returns hit count).
  - `class_name WatercolorTrail extends Area3D`:
    - `func setup(origin: Vector3, facing: Vector3, owner_slot: int) -> void` (`TRAIL_LENGTH × TRAIL_WIDTH` oriented box on `LAYER_EFFECTS`, lasts `TRAIL_DURATION = 4.5 s`).
    - `func tick(delta: float, players: Array[PlayerController], enemies: Array[Node3D]) -> void` (applies `TRAIL_ALLY_BOOST = 1.30` to players inside and `TRAIL_ENEMY_SLOW = 0.55` to enemies inside; resets expired targets back to `1.0` on cleanup!).
    - `func is_expired() -> bool`
  - `class_name TetherEffect extends Node3D`:
    - `enum TetherResult { NONE, PULLED_FLAP, PULLED_ALLY }`
    - `static func execute_clip_tether(actor: PlayerController, flap: FoldableFlap, allies: Array[PlayerController], actors_for_flap: Array[Node3D]) -> TetherResult` (within `TETHER_RANGE = 4.2` and `TETHER_CONE_DOT = 0.35`, checks flap anchor first to toggle remotely, else pulls closest ally to `actor.global_position + actor.facing * 0.9` clamped onto actor's safe Y so ally never enters a pit; spawns short 0.25 s ribbon line when in tree).

- [ ] **Step 1: Write failing `tests/test_actions_and_kits.gd`** (includes Review Focus #3!)

```gdscript
# Helper _make_player(pos) adds PlayerController to root so global_position is valid.
func test_action1_attacks_instead_of_reinteracting_lit_lamp(t: TestAssert) -> void:
    var p := _make_player(GameConstants.LAMP_SWITCH_POS)
    var lamp := LampSwitch.new(); var lz := LightZone.new()
    root.add_child(lz); root.add_child(lamp)
    lz.setup_cylinder(3.8, 3.0, false, LightZone.ZoneSource.LAMP)
    lamp.setup(GameConstants.LAMP_SWITCH_POS, lz)
    t.eq(ActionResolver.resolve_action1(p, [], lamp), ActionResolver.Action1Kind.INTERACT_LAMP)
    t.is_true(lamp.interact())
    t.is_true(lamp.is_lit)
    t.eq(ActionResolver.resolve_action1(p, [], lamp), ActionResolver.Action1Kind.ATTACK, "lit lamp must not steal Action 1")
    t.is_false(lamp.interact(), "lit lamp stays ON idempotently")
    lz.free(); lamp.free(); p.free()

func test_action1_prioritizes_revive_over_lamp_and_action2_flap_over_sticker(t: TestAssert) -> void:
    var p1 := _make_player(GameConstants.LAMP_SWITCH_POS)
    var p2 := _make_player(GameConstants.LAMP_SWITCH_POS + Vector3(0.6, 0.0, 0.0))
    p2.apply_damage(GameConstants.MAX_FOLDS)
    var lamp := LampSwitch.new(); var lz := LightZone.new()
    root.add_child(lz); root.add_child(lamp)
    lz.setup_cylinder(3.8, 3.0, false, LightZone.ZoneSource.LAMP)
    lamp.setup(GameConstants.LAMP_SWITCH_POS, lz)
    t.eq(ActionResolver.resolve_action1(p1, [p2], lamp), ActionResolver.Action1Kind.REVIVE_ALLY)
    var flap := FoldableFlap.new(); var reg := LightZoneRegistry.new()
    root.add_child(reg); root.add_child(flap)
    flap.setup(GameConstants.FLAP_ANCHOR_POS, GameConstants.FLAP_SAFE_LEFT, GameConstants.FLAP_SAFE_RIGHT, reg)
    p1.global_position = GameConstants.FLAP_SAFE_LEFT
    t.eq(ActionResolver.resolve_action2(p1, flap), ActionResolver.Action2Kind.TOGGLE_FLAP)
    p1.global_position = Vector3(-3.0, 0.05, 1.5)
    t.eq(ActionResolver.resolve_action2(p1, flap), ActionResolver.Action2Kind.STAMP_STICKER)
    flap.free(); reg.free(); lz.free(); lamp.free(); p1.free(); p2.free()

func test_pinta_trail_slows_enemy_and_boosts_ally(t: TestAssert) -> void:
    var ally := _make_player(Vector3(1.0, 0.05, 0.0))
    var enemy := _make_speed_spy_enemy(Vector3(1.2, 0.05, 0.0))
    root.add_child(enemy)
    var trail := WatercolorTrail.new()
    root.add_child(trail)
    trail.setup(Vector3(0.0, 0.05, 0.0), Vector3.RIGHT, 0)
    trail.tick(0.1, [ally], [enemy])
    t.near(ally.speed_multiplier, GameConstants.TRAIL_ALLY_BOOST, 0.01)
    t.near(enemy.speed_multiplier, GameConstants.TRAIL_ENEMY_SLOW, 0.01)
    trail.tick(GameConstants.TRAIL_DURATION, [ally], [enemy])
    t.is_true(trail.is_expired())
    t.near(ally.speed_multiplier, 1.0, 0.01, "multiplier resets on expire")
    t.near(enemy.speed_multiplier, 1.0, 0.01)
    trail.free(); enemy.free(); ally.free()

func test_clip_tether_toggles_flap_or_pulls_ally(t: TestAssert) -> void:
    var clip := _make_player(Vector3(-1.0, 0.05, 0.0))
    clip.character_id = PlayerController.CharacterId.CLIP
    clip.facing = Vector3.RIGHT
    var reg := LightZoneRegistry.new(); var flap := FoldableFlap.new()
    root.add_child(reg); root.add_child(flap)
    flap.setup(GameConstants.FLAP_ANCHOR_POS, GameConstants.FLAP_SAFE_LEFT, GameConstants.FLAP_SAFE_RIGHT, reg, FoldableFlap.FlapState.OPEN)
    t.eq(TetherEffect.execute_clip_tether(clip, flap, [], [clip]), TetherEffect.TetherResult.PULLED_FLAP)
    t.eq(flap.state, FoldableFlap.FlapState.CLOSED)
    # Ally case when facing away from flap
    clip.facing = Vector3.LEFT
    var ally := _make_player(Vector3(-3.5, 0.05, 0.0))
    t.eq(TetherEffect.execute_clip_tether(clip, flap, [ally], []), TetherEffect.TetherResult.PULLED_ALLY)
    t.gt(ally.global_position.x, -2.5, "ally pulled closer to Clip")
    ally.free(); flap.free(); reg.free(); clip.free()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_actions_and_kits`
Expected: FAIL.

- [ ] **Step 3: Implement `scripts/actions/action_resolver.gd`, `watercolor_trail.gd`, and `tether_effect.gd`**

- `ActionResolver`: ignore `is_folded` actors when resolving incoming commands; ignore already-lit lamps when picking `INTERACT_LAMP`.
- `WatercolorTrail`: store `origin`, horizontal `dir`, `length`, `width`; check containment analytically in XZ plane (`0 <= proj_along <= length` and `abs(proj_perp) <= width * 0.5`), render flat rounded translucent `Palette.WATERCOLOR_TRAIL` ribbon mesh.
- `TetherEffect`: check distance + facing dot against `flap.global_position + Vector3(0.8, 0.0, 0.0)` first; fallback to closest active ally (`!= actor`) inside cone; place pulled ally at `actor.global_position + Vector3(0.0, 0.0, 0.0) + actor.facing * 0.9` snapped safely to `actor.last_safe_position.y` (or `actor.last_safe_position` if actor is airborne).

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_actions_and_kits`
Expected: `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add scripts/actions tests/test_actions_and_kits.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add context action priority resolver and Pinta/Clip Action 3 kits" }
```

---

### Task 8: *Pinza* Enemy (Shadow vs. Light Calm Loop)

**Files:**
- Create: `scripts/actors/pinza_enemy.gd`
- Test: `tests/test_pinza_enemy.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_pinza_enemy.gd`)

**Interfaces:**
- Consumes: `GameConstants`, `LightZoneRegistry`, `CutoutSpriteFactory`, `CutoutRig`, `PlayerController`.
- Produces:
  - `class_name PinzaEnemy extends CharacterBody3D`:
    - `enum State { SHADOW_AGGRO, LIT_STUNNED, CALMED }`
    - `signal calmed(enemy: PinzaEnemy)`
    - `var state: State = State.SHADOW_AGGRO`
    - `var remaining_clips: int = GameConstants.PINZA_MAX_CLIPS`
    - `var spawn_position: Vector3 = Vector3.ZERO`
    - `var speed_multiplier: float = 1.0`
    - `func setup(pos: Vector3, registry: LightZoneRegistry) -> void`
    - `func step_ai(delta: float, players: Array[PlayerController]) -> void`
    - `func receive_artisanal_hit(knockback_dir: Vector3) -> bool` (returns `false` in `SHADOW_AGGRO` or `CALMED`; returns `true` in `LIT_STUNNED`, decrements `remaining_clips`, enters `CALMED` at `0`).
    - `func apply_flap_stun(duration: float = GameConstants.FLAP_STUN_DURATION) -> void`
    - `func set_speed_multiplier(mult: float) -> void`
    - `func reset_to_spawn() -> void`

- [ ] **Step 1: Write failing `tests/test_pinza_enemy.gd`** (includes Review Focus #5b!)

```gdscript
func test_pinza_hard_in_shadow_and_calmable_in_light(t: TestAssert) -> void:
    var reg := LightZoneRegistry.new(); var lz := LightZone.new()
    lz.setup_cylinder(2.0, 2.5, false, LightZone.ZoneSource.STICKER_SUN)
    root.add_child(reg); root.add_child(lz); reg.register_zone(lz)
    var pinza := PinzaEnemy.new(); root.add_child(pinza)
    pinza.setup(Vector3(0.0, 0.05, 0.0), reg)
    var p := _make_player(Vector3(2.0, 0.05, 0.0)) # helper adds p to root
    pinza.step_ai(0.1, [p])
    t.eq(pinza.state, PinzaEnemy.State.SHADOW_AGGRO)
    t.is_false(pinza.receive_artisanal_hit(Vector3.LEFT), "armored in shadow")
    t.eq(pinza.remaining_clips, GameConstants.PINZA_MAX_CLIPS)
    lz.set_lit(true)
    pinza.step_ai(0.1, [p])
    t.eq(pinza.state, PinzaEnemy.State.LIT_STUNNED)
    t.is_true(pinza.receive_artisanal_hit(Vector3.LEFT))
    t.eq(pinza.remaining_clips, 1)
    # Leave light briefly: progress preserved
    lz.set_lit(false)
    pinza.step_ai(1.5, [p])
    t.eq(pinza.remaining_clips, 1, "partial unpin progress preserved")
    lz.set_lit(true); pinza.step_ai(0.1, [p])
    t.is_true(pinza.receive_artisanal_hit(Vector3.LEFT))
    t.eq(pinza.state, PinzaEnemy.State.CALMED)
    p.free(); pinza.free(); lz.free(); reg.free()

func test_pinza_fall_returns_to_spawn_not_lost(t: TestAssert) -> void:
    var reg := LightZoneRegistry.new(); root.add_child(reg)
    var pinza := PinzaEnemy.new(); root.add_child(pinza)
    pinza.setup(GameConstants.PINZA_SPAWN_2, reg)
    pinza.global_position = Vector3(4.8, GameConstants.FALL_LIMIT_Y - 1.0, 1.6)
    pinza.step_ai(1.0 / 60.0, [])
    t.near(pinza.global_position.x, GameConstants.PINZA_SPAWN_2.x, 0.05)
    t.near(pinza.global_position.y, GameConstants.PINZA_SPAWN_2.y, 0.05)
    t.is_true(pinza.state != PinzaEnemy.State.CALMED, "falling must not falsely calm or delete enemy")
    pinza.free(); reg.free()

func test_pinza_flap_stun_makes_it_calmable_in_shadow(t: TestAssert) -> void:
    var reg := LightZoneRegistry.new(); root.add_child(reg)
    var pinza := PinzaEnemy.new(); root.add_child(pinza)
    pinza.setup(Vector3(0.0, 0.05, 0.0), reg)
    pinza.apply_flap_stun(2.0)
    pinza.step_ai(0.1, [])
    t.eq(pinza.state, PinzaEnemy.State.LIT_STUNNED)
    t.is_true(pinza.receive_artisanal_hit(Vector3.RIGHT))
    pinza.free(); reg.free()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_pinza_enemy`
Expected: FAIL.

- [ ] **Step 3: Implement `scripts/actors/pinza_enemy.gd`**

- `CharacterBody3D` (`collision_layer = LAYER_ENEMIES`, `collision_mask = LAYER_WORLD`), `CutoutRig` switching cleanly between `pinza_shadow`, `pinza_stunned`, and `pinza_calmed`.
- `LIT_STUNNED` entered whenever `_registry.is_body_lit(self)` OR `_flap_stun_timer > 0.0`; brief wobble slowdown (`PINZA_LIT_SPEED * speed_multiplier`), attack disabled.
- `SHADOW_AGGRO` chases nearest non-folded `PlayerController` at `PINZA_SHADOW_SPEED * speed_multiplier`; when within `PINZA_ATTACK_RANGE` and `_attack_cooldown <= 0`, calls `player.apply_damage(1, dir * 3.5)`.
- `CALMED`: clears `collision_layer = 0`, plays gentle celebratory bounce, emits `calmed(self)`.
- If `global_position.y < GameConstants.FALL_LIMIT_Y`, snaps to `spawn_position` with zero velocity (never frees itself!).

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_pinza_enemy`
Expected: `PASS`.

- [ ] **Step 5: Commit (during execution)**

```powershell
git add scripts/actors/pinza_enemy.gd tests/test_pinza_enemy.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: add Pinza enemy with shadow armor, light stun, and calm loop" }
```

---

### Task 9: Framing Camera, *Mesita de Noche* Room Scene, Cozy HUD & 1P/2P Room Flow

**Files:**
- Create: `scripts/camera/diorama_camera.gd`
- Create: `scripts/ui/room_hud.gd`
- Create: `scripts/room/room_controller.gd`
- Create: `scenes/room_mesita.tscn`
- Create: `scenes/main.tscn`
- Modify: `project.godot` (set `run/main_scene="res://scenes/main.tscn"`)
- Test: `tests/test_room_flow.gd`
- Modify: `tests/run_tests.gd` (add `res://tests/test_room_flow.gd`)

**Interfaces:**
- Consumes: `GameConstants`, `Palette`, `UiStrings`, `mesita_de_noche.glb`, `InputMapSetup`, `LocalInputSource`, `PlayerController`, `LightZone`, `LightZoneRegistry`, `LampSwitch`, `FoldableFlap`, `StickerManager`, `ActionResolver`, `WatercolorTrail`, `TetherEffect`, `PinzaEnemy`, `CutoutSpriteFactory`.
- Produces:
  - `class_name DioramaCamera extends Camera3D`:
    - `func compute_target_transform(targets: Array[Vector3]) -> Transform3D` (clamped midpoint inside diorama bounds, distance scaled by max XZ spread within `[8.2, 13.5]`, fixed elevated pitch `~-38°`).
    - `func frame_targets(targets: Array[Vector3], delta: float) -> void` (elastic `lerp`).
  - `class_name RoomHud extends CanvasLayer`:
    - `signal retry_requested`
    - `signal toggle_p2_requested`
    - `func update_state(state: Dictionary) -> void` (keys: `p1_folds`, `p1_sticker_cd`, `p1_trail_cd`, `p2_active`, `p2_folds`, `p2_sticker_cd`, `p2_tether_cd`, `lamp_lit`, `calmed`, `total_pinzas`, `cleared`, `wiped`, `prompt_p1`, `prompt_p2`). All strings sourced from `UiStrings`.
  - `class_name RoomController extends Node3D`:
    - `var is_cleared: bool = false`
    - `var p2_active: bool = false`
    - `var players: Array[PlayerController]`
    - `var pinzas: Array[PinzaEnemy]`
    - `var lamp_switch: LampSwitch`
    - `var flap: FoldableFlap`
    - `var sticker_manager: StickerManager`
    - `var light_registry: LightZoneRegistry`
    - `func activate_p2() -> bool` (idempotent drop-in spawning *Clip* safely next to *Pinta*; returns `true` only on transition `false -> true`).
    - `func toggle_p2() -> void`
    - `func check_room_state() -> void` (checks win: `lamp_switch.is_lit and calmed_count == pinzas.size()`; checks wipe: all active players `is_folded == true`).
    - `func reset_from_checkpoint() -> void` (if `lamp_switch.is_lit`, keeps lamp lit, restores players at lamp ledge + uncalmed pinzas to spawns, clears stickers/trails; else calls `restart_room()`).
    - `func restart_room() -> void` (full reset: lamp off, all pinzas shadow aggro at spawn, players full folds at spawn, stickers/trails cleared, `is_cleared = false`).

- [ ] **Step 1: Write failing `tests/test_room_flow.gd`**

```gdscript
func test_p2_drop_in_idempotent_and_safe_spawn(t: TestAssert) -> void:
    var room := (load("res://scenes/room_mesita.tscn") as PackedScene).instantiate() as RoomController
    root.add_child(room)
    t.is_false(room.p2_active, "starts solo-safe in 1P")
    t.is_true(room.activate_p2())
    t.is_true(room.p2_active)
    t.eq(room.players.size(), 2)
    t.is_false(room.activate_p2(), "repeated P2 key must not duplicate Clip")
    t.eq(room.players.size(), 2)
    room.free()

func test_solo_win_condition_and_retry_reset(t: TestAssert) -> void:
    var room := (load("res://scenes/room_mesita.tscn") as PackedScene).instantiate() as RoomController
    root.add_child(room)
    room.lamp_switch.interact()
    for pinza in room.pinzas:
        pinza.apply_flap_stun(2.0); pinza.step_ai(0.05, [])
        for _hit in GameConstants.PINZA_MAX_CLIPS:
            pinza.receive_artisanal_hit(Vector3.RIGHT)
    room.check_room_state()
    t.is_true(room.is_cleared, "1P solo must reach victory with lamp lit + all pinzas calmed")
    room.restart_room()
    t.is_false(room.is_cleared)
    t.is_false(room.lamp_switch.is_lit)
    room.free()

func test_wipe_resets_to_lit_lamp_checkpoint(t: TestAssert) -> void:
    var room := (load("res://scenes/room_mesita.tscn") as PackedScene).instantiate() as RoomController
    root.add_child(room)
    room.lamp_switch.interact()
    room.players[0].apply_damage(GameConstants.MAX_FOLDS)
    t.is_true(room.players[0].is_folded)
    room.reset_from_checkpoint()
    t.is_true(room.lamp_switch.is_lit, "lit lamp checkpoint stays ON after wipe")
    t.is_false(room.players[0].is_folded)
    t.eq(room.players[0].folds, GameConstants.MAX_FOLDS)
    room.free()

func test_camera_frames_split_active_players(t: TestAssert) -> void:
    var cam := DioramaCamera.new()
    var close_tf := cam.compute_target_transform([Vector3(-1.0, 0.0, 0.5), Vector3(-0.2, 0.0, 0.5)])
    var wide_tf := cam.compute_target_transform([Vector3(-4.5, 0.0, 1.0), Vector3(4.8, 0.0, 1.0)])
    t.gt(wide_tf.origin.z, close_tf.origin.z, "camera pulls back when players split across room")
    t.near(wide_tf.origin.x, 0.15, 0.5, "midpoint tracks both sides")
    cam.free()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_room_flow`
Expected: FAIL.

- [ ] **Step 3: Implement `diorama_camera.gd`, `room_hud.gd`, `room_controller.gd`, `scenes/room_mesita.tscn`, `scenes/main.tscn`, and update `project.godot`**

- `RoomController._ready()`: calls `InputMapSetup.ensure_default_bindings()`, reads `.glb` anchors (`Spawn_P1`, `Lamp_Switch_Anchor`, `Flap_Anchor`, `Flap_Safe_Left`, `Flap_Safe_Right`, `Pinza_Spawn_1`, `Pinza_Spawn_2`), wires `LampSwitch` + visual warm `OmniLight3D` (`Palette.LAMP_YELLOW`, soft shadow, energy `0.3` off / `5.5` on), `WorldEnvironment` (`SOFT_INDIGO` ambient light, gentle warm glow, never pure black!), `FoldableFlap`, `StickerManager`, `Pinta` (`slot 0`), both `PinzaEnemy` instances, `DioramaCamera`, and `RoomHud`.
- P2 drop-in listener in `_unhandled_input`: if `!p2_active` and event matches `p1_*` actions (`Arrows`, `Right Shift` with `KEY_LOCATION_RIGHT`, `J`, `K`, `L`, `I`, or joypad device `1`), call `activate_p2()`. `F2` (or HUD `1P/2P` button) toggles P2.
- Proximity revive: track per-folded-player dwell timer when a non-folded ally stands within `INTERACT_RADIUS`; at `REVIVE_HOLD_DURATION = 1.0 s`, revive automatically (in addition to instant Action 1 revive).
- High-five emote bonus: when `emoted` fires and another active player emoted within `HIGH_FIVE_WINDOW = 1.0 s` and `HIGH_FIVE_RADIUS = 1.8 m`, trigger squash bounce + gold sparkle pop (`Palette.SUN_GOLD`).
- Action handler wired to each `PlayerController`: delegates Action 1 to `ActionResolver.resolve_action1` / `perform_attack`, Action 2 to `ActionResolver.resolve_action2` (`flap.toggle(...)` or `sticker_manager.try_stamp_for_player(...)`), Action 3 to *Pinta*'s `WatercolorTrail` (max 1 active per Pinta, replacing oldest) or *Clip*'s `TetherEffect`.
- Floating context badge: show compact `F`/`G` (P1) or `J`/`K` (P2) icon above interactables when inside reach.
- `RoomHud`: paper-cream translucent cards (`Palette.CREAM_PAPER` with warm border), fold indicators, cooldown pills, lamp + `0/2` calmed pinza checklist, bottom control strip, wipe toast, and victory banner with *Reintentar* button (`R` shortcut when cleared).
- Set `run/main_scene="res://scenes/main.tscn"` in `project.godot`.

- [ ] **Step 4: Run test to verify it passes**

Run: `& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd -- --suite=test_room_flow`
Expected: `PASS` (4 tests, 0 failures).

- [ ] **Step 5: Commit (during execution)**

```powershell
git add project.godot scripts/camera scripts/ui scripts/room scenes tests/test_room_flow.gd tests/run_tests.gd
if ($LASTEXITCODE -eq 0) { git commit -m "feat: wire Mesita de Noche diorama room, framing camera, cozy HUD, and 1P/2P flow" }
```

---

### Task 10: End-to-End Smoke Verification & Human Playtest Checklist

**Files:**
- Modify: none (verification only; fix any surfaced defect in its owning task before proceeding).

- [ ] **Step 1: Regenerate `.glb`, run `.glb` check, import, run ALL test suites, and smoke-boot main scene**

Run:
```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --python blender/build_mesita_de_noche.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python tools/check_glb.py assets/models/mesita_de_noche.glb
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . --import
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . -s res://tests/run_tests.gd
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& 'C:\Tools\Godot\Godot_v4.8-stable_win64_console.exe' --headless --path . --quit-after 5
```
Expected: All commands exit `0`; `run_tests.gd` reports `PASS` across all 9 suites (`test_input_and_config`, `test_diorama_glb`, `test_cutout_visuals`, `test_light_zones`, `test_player_controller`, `test_props_and_stickers`, `test_actions_and_kits`, `test_pinza_enemy`, `test_room_flow`); zero `SCRIPT ERROR`, `Parse Error`, or `ERROR:` lines.

- [ ] **Step 2: Run hygiene grep checks (PowerShell 5.1)**

Run:
```powershell
Get-ChildItem -Path scripts,scenes,data -Recurse -Include *.gd,*.tscn | Select-String -Pattern 'RigidBody3D'
Get-ChildItem -Path scripts -Recurse -Include *.gd | Select-String -Pattern 'Input\.is_|Input\.get_' | Where-Object { $_.Path -notlike '*local_input_source.gd*' }
```
Expected: Zero `RigidBody3D` hits; `Input.*` calls exist **only** inside `scripts/input/local_input_source.gd`.

- [ ] **Step 3: Hand the user the GUI launch command & visual/feel inspection checklist**

Launch command (user runs interactively):
```powershell
& 'C:\Tools\Godot\Godot_v4.8-stable_win64.exe' --path .
```

Manual checklist to confirm v0 validates the design spec:
1. Warm lamp corner (honey/terracotta/cream) vs. indigo shadow corner (soft blue-indigo, no harsh `#000000` black) looks cozy and readable at a glance.
2. White sticker borders and gentle stop-motion bounce read cleanly on *Pinta*, *Clip*, paper airplane, and *Pinzas*.
3. Short jump onto `Platform_Books_Low` feels snappy and reaches the lamp switch effortlessly in 1P.
4. Turning on the lamp visibly warms the room and stuns `Pinza_Spawn_1`; calming both pinzas (using flap opening, flap slam, or *Sol de Purpurina*) displays *«¡Habitación iluminada!»* and *Reintentar* cleanly resets the room.
5. Pressing `Arrows` / `Right Shift` / `J` / `K` / `L` drops in *Clip* (2P); verify no annoying membrane-keyboard ghosting when both players move + jump + act simultaneously (note any blocked chord for tuning).
6. Falling off costs 1 fold and returns cleanly to the last solid ledge (never mid-air inside the gap); folding all active players triggers the lit-lamp checkpoint reset.

---

## Self-Review

1. **Spec coverage:** Every v0 bullet in §6 and supporting contract in §5.1–§5.3 is mapped:
   - Shoebox diorama *Mesita de Noche — prueba* via Blender 5.3 → `.glb` + books elevation + warm lamp + indigo shadow: **Task 2, Task 9**.
   - 2 characters (*Pinta* with *Trazado Vivo*, *Clip* with *Enganche*), white sticker cutout `Sprite3D`, 2P shared keyboard + P1–P4 gamepads, `PlayerInputSource -> InputCommand`: **Task 1, Task 3, Task 7, Task 9**.
   - Analytical `Area3D` light zones decoupled from visual lighting: **Task 4**.
   - `CharacterBody3D`-only movement, short jump, safe fall recovery (cost 1 fold), paper-airplane downed state (invulnerable), revive (button + proximity), all-folded checkpoint reset: **Task 5, Task 9**.
   - Foldable cardboard flap (`OPEN <-> CLOSED`, safe push-out, enemy stun) + *Sol de Purpurina* sticker (cooldown, floor clamp, room cap evicting oldest): **Task 6**.
   - Action 1 & Action 2 context priorities: **Task 7**.
   - *Pinza* enemy (shadow fast/hard, lit/stunned calmable) + 1P solo-safe + win banner/retry + framing camera + Spanish strings externalized: **Task 1, Task 8, Task 9**.
   - End-to-end smoke check & GUI checklist: **Task 10**.
2. **Step scan:** Every task gives exact files, exact signatures, real test assertions, and exact PowerShell 5.1 commands with zero `"TBD"` / `"handle edge cases"` placeholders and zero full-file code transcripts. *(Suite count fixed to 9 suites in Task 10 Step 1; `root.add_child` added for tree-backed test nodes.)*
3. **Type consistency:** Checked across tasks (`GameConstants`, `Palette`, `UiStrings`, `InputCommand`, `PlayerInputSource`, `LocalInputSource`, `ScriptedInputSource`, `InputMapSetup`, `CutoutSpriteFactory`, `CutoutRig`, `LightZone`, `LightZoneRegistry`, `PlayerController`, `LampSwitch`, `FoldableFlap`, `SunSticker`, `StickerManager`, `ActionResolver`, `WatercolorTrail`, `TetherEffect`, `PinzaEnemy`, `DioramaCamera`, `RoomHud`, `RoomController`). Task 3 uses RGB `Vector3.distance_to(...)` instead of nonexistent `Color.distance_to_approx`.
4. **Review Focus:** 5 real uncovered failure modes identified in `## Review Focus`, each pinned by a concrete test in its owning task (Task 1, Task 5, Task 6 ×2, Task 7, Task 8).
5. **Proportion:** Crisp specification-level plan (~1,050 lines across 10 tasks covering 10 runtime subsystems + Blender 5.3 pipeline + 9 test suites), focused on decisions, exact signatures, test assertions, and PowerShell verification commands rather than implementation-body transcripts.

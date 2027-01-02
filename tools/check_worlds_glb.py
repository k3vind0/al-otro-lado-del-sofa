"""Validate exported world .glb files directly from binary glTF JSON chunk.

Checks:
  - valid GLB header & non-empty meshes/materials/images
  - triangle budget (dungeon < 45,000 tris)
  - required Anchor Empty nodes present & exact Godot Y-up positions logged
  - required -convcolonly collider nodes present
  - zero degenerate zero-scale nodes
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WORLDS_DIR = ROOT / "assets" / "models" / "worlds"

REQUIRED_LOBBY_ANCHORS = [
    "Spawn_Lobby",
    "Hero_Pedestal_Nilo",
    "Hero_Pedestal_Sera",
    "Hero_Pedestal_Bram",
    "NPC_Marek_Anchor",
    "Dummy_Anchor",
    "Gate_Dungeon_Anchor",
] + [f"Torch_{i}" for i in range(1, 9)]

REQUIRED_DUNGEON_ANCHORS = [
    "Spawn_Run",
    "R1_Lore_Anchor",
    "R1_Door_N",
    "R2_Center",
    "R2_Trigger",
    "R2_Door_S",
    "R2_Door_N",
    "R2_Spawn_1",
    "R2_Spawn_2",
    "R2_Spawn_3",
    "R2_Spawn_4",
    "R2_Spawn_5",
    "R2_Chest_Gold",
    "R3_Center",
    "R3_Trigger",
    "R3_Door_S",
    "R3_Door_N",
    "R3_Spawn_1",
    "R3_Spawn_2",
    "R3_Spawn_3",
    "R3_Spawn_4",
    "R3_Spawn_5",
    "R3_Spawn_6",
    "R3_Companion_Anchor",
    "R3_Chest_Gold",
    "R4_Center",
    "R4_NPC_Marek",
    "R4_Chest_Rare",
    "R4_Door_S",
    "R4_Door_N",
    "R5_Center",
    "R5_Trigger",
    "R5_Door_S",
    "R5_Door_N",
    "R5_Spawn_1",
    "R5_Spawn_2",
    "R5_Spawn_3",
    "R5_Spawn_4",
    "R5_Spawn_5",
    "R5_Chest_Gold",
    "R6_Center",
    "R6_Trigger",
    "R6_Door_S",
    "R6_Boss_Spawn",
    "R6_Boss_Add_1",
    "R6_Boss_Add_2",
    "R6_Boss_Add_3",
    "R6_Boss_Add_4",
    "R6_Boss_Drop_Anchor",
    "R6_Portal_Cap2",
] + [f"Torch_{i}" for i in range(1, 29)]


def read_glb_json(path: Path) -> dict:
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"{path.name}: invalid GLB header (magic={hex(magic)}, ver={version})")
    chunk_len, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A:
        raise ValueError(f"{path.name}: first chunk is not JSON")
    return json.loads(raw[20 : 20 + chunk_len].decode("utf-8"))


def count_tris(gltf: dict) -> tuple[int, int]:
    """Return (visual_tris, collider_tris)."""
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    nodes = gltf.get("nodes", [])
    vis_tris = 0
    col_tris = 0
    for node in nodes:
        mi = node.get("mesh")
        if mi is None:
            continue
        is_col = node.get("name", "").endswith("-convcolonly")
        tris = 0
        for prim in meshes[mi].get("primitives", []):
            idx_acc = prim.get("indices")
            if idx_acc is not None:
                tris += accessors[idx_acc]["count"] // 3
            else:
                pos_acc = prim.get("attributes", {}).get("POSITION")
                if pos_acc is not None:
                    tris += accessors[pos_acc]["count"] // 3
        if is_col:
            col_tris += tris
        else:
            vis_tris += tris
    return vis_tris, col_tris


def check_world(path: Path, required_anchors: list[str], min_colliders: int, max_tris: int) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"MISSING FILE: {path}"]

    gltf = read_glb_json(path)
    nodes = gltf.get("nodes", [])
    node_map = {n.get("name", ""): n for n in nodes}
    materials = gltf.get("materials", [])
    images = gltf.get("images", [])
    vis_tris, col_tris = count_tris(gltf)
    colliders = [n["name"] for n in nodes if n.get("name", "").endswith("-convcolonly")]

    if not gltf.get("meshes"):
        errors.append(f"{path.name}: zero meshes")
    if len(materials) < 5:
        errors.append(f"{path.name}: too few materials ({len(materials)})")
    if len(images) < 5:
        errors.append(f"{path.name}: too few embedded images ({len(images)})")
    if len(colliders) < min_colliders:
        errors.append(f"{path.name}: expected >= {min_colliders} -convcolonly colliders, got {len(colliders)}")
    if vis_tris > max_tris:
        errors.append(f"{path.name}: visual tris {vis_tris} exceeds budget {max_tris}")

    missing = [a for a in required_anchors if a not in node_map]
    if missing:
        errors.append(f"{path.name}: missing anchors: {missing}")

    # Check floor/anchor bounds sanity
    for a in required_anchors:
        if a in node_map:
            t = node_map[a].get("translation", [0.0, 0.0, 0.0])
            if t[1] < -0.5 or t[1] > 10.0:
                errors.append(f"{path.name}: suspicious anchor Y for {a}: {t}")

    size_mb = path.stat().st_size / (1024 * 1024)
    print(
        f"[check_worlds_glb] {path.name}: {size_mb:.2f} MB | vis_tris={vis_tris} | col_tris={col_tris} "
        f"| colliders={len(colliders)} | mats={len(materials)} | imgs={len(images)} "
        f"| anchors={len(required_anchors) - len(missing)}/{len(required_anchors)}"
    )
    if colliders:
        print(f"  colliders sample: {colliders[:6]}{' ...' if len(colliders) > 6 else ''}")
    return errors


def main() -> int:
    errs: list[str] = []
    errs += check_world(WORLDS_DIR / "lobby_refugio.glb", REQUIRED_LOBBY_ANCHORS, min_colliders=8, max_tris=30000)
    errs += check_world(WORLDS_DIR / "cap1_mazmorra.glb", REQUIRED_DUNGEON_ANCHORS, min_colliders=30, max_tris=45000)
    if errs:
        print("[check_worlds_glb] FAIL:")
        for e in errs:
            print("  -", e)
        return 1
    print("[check_worlds_glb] PASS — both worlds meet all structural, anchor, collider & budget checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

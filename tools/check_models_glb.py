#!/usr/bin/env python3
"""Validate all 21 GLB assets (characters, weapons, props) in Godot Y-up space.

Checks:
- Valid GLB v2 header & JSON chunk
- Exact world-space bounds via node TRS + POSITION accessor min/max
- Upright floor contact (Y >= -0.05) and expected heights per asset class
- Required sub-nodes (Body, Head, ArmL, ArmR, WeaponMount, LegL, LegR / Lid)
- Non-empty meshes, materials, embedded PBR images, triangle budget
- No pure-black (#000000) baseColorFactor materials
"""

from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

CHARS = {
    "hero_nilo.glb": (1.10, 1.45),
    "hero_sera.glb": (1.10, 1.45),
    "hero_bram.glb": (1.15, 1.50),
    "npc_marek.glb": (1.35, 1.70),
    "npc_vela.glb": (1.05, 1.40),
    "mob_acechador.glb": (0.98, 1.38),
    "mob_escupidor.glb": (0.95, 1.35),
    "mob_golem.glb": (1.75, 2.20),
    "mob_tejedor.glb": (1.35, 1.85),
    "boss_hombre_vacio.glb": (3.00, 3.80),
}
CHAR_NODES = ("Body", "Head", "ArmL", "ArmR", "WeaponMount", "LegL", "LegR")

WEAPONS = {
    "wpn_pistola_chispa.glb": (0.38, 0.65),
    "wpn_escopeta_cobre.glb": (0.52, 0.85),
    "wpn_rifle_runico.glb": (0.72, 1.05),
    "wpn_baculo_brasas.glb": (0.72, 1.05),
    "wpn_ballesta_doble.glb": (0.48, 0.80),
    "wpn_canon_eco.glb": (0.55, 0.90),
    "wpn_revolver_vacio.glb": (0.48, 0.80),
}

PROPS = {
    "prop_cofre.glb": (0.55, 0.95, ("Lid",)),
    "prop_moneda.glb": (0.25, 0.50, ()),
    "prop_portal.glb": (2.30, 3.20, ()),
    "prop_maniqui.glb": (1.45, 1.95, ()),
}


def _quat_to_mat4(q: list[float]) -> list[list[float]]:
    x, y, z, w = q
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _node_local_mat(node: dict[str, Any]) -> list[list[float]]:
    if "matrix" in node:
        m = node["matrix"]
        # glTF column-major -> row-major
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = node.get("translation", [0.0, 0.0, 0.0])
    r = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = node.get("scale", [1.0, 1.0, 1.0])
    rot = _quat_to_mat4(r)
    for row in range(3):
        rot[row][0] *= s[0]
        rot[row][1] *= s[1]
        rot[row][2] *= s[2]
        rot[row][3] = t[row]
    return rot


def _xf_pt(m: list[list[float]], p: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        m[0][0] * p[0] + m[0][1] * p[1] + m[0][2] * p[2] + m[0][3],
        m[1][0] * p[0] + m[1][1] * p[1] + m[1][2] * p[2] + m[1][3],
        m[2][0] * p[0] + m[2][1] * p[1] + m[2][2] * p[2] + m[2][3],
    )


def parse_glb(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) < 20:
        raise ValueError("file too short")
    magic, version, length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"bad GLB header magic={hex(magic)} ver={version}")
    if length != len(raw):
        raise ValueError(f"length mismatch header={length} file={len(raw)}")
    chunk_len, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A:
        raise ValueError("first chunk is not JSON")
    return json.loads(raw[20 : 20 + chunk_len].decode("utf-8"))


def inspect_glb(
    path: Path,
    *,
    kind: str,
    size_range: tuple[float, float],
    required_nodes: tuple[str, ...] = (),
) -> tuple[bool, str]:
    if not path.exists():
        return False, f"MISSING: {path}"
    try:
        gltf = parse_glb(path)
    except Exception as exc:
        return False, f"PARSE ERROR: {exc}"

    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    mats = gltf.get("materials", [])
    images = gltf.get("images", [])
    accessors = gltf.get("accessors", [])
    scenes = gltf.get("scenes", [])

    if not meshes or not mats:
        return False, f"empty meshes={len(meshes)} or materials={len(mats)}"

    node_names = {n.get("name", "") for n in nodes}
    missing = [req for req in required_nodes if req not in node_names]
    if missing:
        return False, f"missing nodes: {missing} (have {sorted(node_names)})"

    # Check pure-black materials
    bad_black = []
    for mat in mats:
        pbr = mat.get("pbrMetallicRoughness", {})
        if "baseColorTexture" in pbr:
            continue
        col = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        if max(col[:3]) < 0.015:
            bad_black.append(mat.get("name", "?"))
    if bad_black:
        return False, f"near-black flat materials: {bad_black}"

    # Traverse scene graph for world AABB and tri count
    lo = [1e9, 1e9, 1e9]
    hi = [-1e9, -1e9, -1e9]
    tris = 0
    ident = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]

    def visit(idx: int, parent_m: list[list[float]]):
        nonlocal tris
        node = nodes[idx]
        wm = _mat_mul(parent_m, _node_local_mat(node))
        if "mesh" in node:
            mesh = meshes[node["mesh"]]
            for prim in mesh.get("primitives", []):
                pos_i = prim.get("attributes", {}).get("POSITION")
                if pos_i is not None:
                    acc = accessors[pos_i]
                    mn, mx = acc.get("min"), acc.get("max")
                    if mn and mx:
                        for x in (mn[0], mx[0]):
                            for y in (mn[1], mx[1]):
                                for z in (mn[2], mx[2]):
                                    wx, wy, wz = _xf_pt(wm, (x, y, z))
                                    lo[0], lo[1], lo[2] = min(lo[0], wx), min(lo[1], wy), min(lo[2], wz)
                                    hi[0], hi[1], hi[2] = max(hi[0], wx), max(hi[1], wy), max(hi[2], wz)
                idx_i = prim.get("indices")
                if idx_i is not None:
                    tris += accessors[idx_i]["count"] // 3
                elif pos_i is not None:
                    tris += accessors[pos_i]["count"] // 3
        for ch in node.get("children", []):
            visit(ch, wm)

    root_nodes = scenes[0].get("nodes", []) if scenes else list(range(len(nodes)))
    for ri in root_nodes:
        visit(ri, ident)

    dx, dy, dz = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
    errors = []

    if tris < 350 or tris > 45000:
        errors.append(f"tris={tris} outside [350,45000]")
    if not images:
        errors.append("no embedded PBR images")

    if kind == "char":
        if lo[1] < -0.06 or lo[1] > 0.10:
            errors.append(f"floor Y min={lo[1]:.3f} (expected ~0)")
        if not (size_range[0] <= dy <= size_range[1]):
            errors.append(f"height={dy:.2f}m outside {size_range}")
    elif kind == "weapon":
        extent = max(dx, dy, dz)
        if not (size_range[0] <= extent <= size_range[1]):
            errors.append(f"extent={extent:.2f}m outside {size_range}")
        # Barrel should point predominantly toward -Z in Godot
        if abs(lo[2]) < abs(hi[2]) * 0.9:
            errors.append(f"barrel may be inverted (Z=[{lo[2]:.2f},{hi[2]:.2f}], want -Z forward)")
    elif kind == "prop":
        if path.name != "prop_moneda.glb" and (lo[1] < -0.06 or lo[1] > 0.08):
            errors.append(f"floor Y min={lo[1]:.3f}")
        if not (size_range[0] <= dy <= size_range[1]):
            errors.append(f"height={dy:.2f}m outside {size_range}")

    info = (
        f"tris={tris:5d} mats={len(mats):2d} imgs={len(images):2d} "
        f"size=({dx:.2f},{dy:.2f},{dz:.2f}) Y=[{lo[1]:.2f},{hi[1]:.2f}] Z=[{lo[2]:.2f},{hi[2]:.2f}] "
        f"kb={path.stat().st_size // 1024}"
    )
    if errors:
        return False, f"FAIL {info} | {'; '.join(errors)}"
    return True, f"OK   {info}"


def main() -> int:
    ok_count = 0
    total = 0
    groups = [
        ("assets/models/chars", "char", [(n, r, CHAR_NODES) for n, r in CHARS.items()]),
        ("assets/models/weapons", "weapon", [(n, r, ()) for n, r in WEAPONS.items()]),
        ("assets/models/props", "prop", [(n, (r[0], r[1]), r[2]) for n, r in PROPS.items()]),
    ]
    for folder, kind, items in groups:
        print(f"=== {folder} ===")
        for fname, rng, req in items:
            total += 1
            p = ROOT / folder / fname
            ok, msg = inspect_glb(p, kind=kind, size_range=rng, required_nodes=req)
            print(f"  {fname:<26s} {msg}")
            if ok:
                ok_count += 1
    print(f"\nSUMMARY: {ok_count}/{total} GLBs valid")
    return 0 if ok_count == total else 1


if __name__ == "__main__":
    sys.exit(main())

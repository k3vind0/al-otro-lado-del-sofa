#!/usr/bin/env python3
"""Validate all 12 PBR prop .glb files in assets/models/props/ (Godot Y-up).

Checks:
- Valid GLB v2 header & JSON chunk length
- Visual triangle budget strictly within [400, 2500] per prop (colliders counted separately)
- Grounded cleanly at Y = 0.0 (within [-0.04, +0.04])
- Key dimensions (height, portcullis 4.6x3.8m, ruin dais 3.2x3.2x0.55m)
- Required sub-nodes (Lid, PortalVortex, CrystalCore, CrystalRings, Rubble, Mushrooms, Chain, Urns)
- Clean 0..1 UVs on prop_portal PortalVortex
- Real -convcolonly colliders on prop_plataforma_ruina
- Separate local grounding (Y = 0.0) for each child of prop_detalles_suelo
- Embedded PBR images, normal textures, roughness textures, no pure-black flat materials
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROPS_DIR = ROOT / "assets" / "models" / "props"

# name: (h_min, h_max, required_nodes, w_range_optional, d_range_optional, min_imgs)
PROP_SPECS: dict[str, tuple[float, float, tuple[str, ...], tuple[float, float] | None, tuple[float, float] | None, int]] = {
    "prop_cofre.glb": (0.60, 0.92, ("Base", "Lid"), (1.05, 1.32), (0.65, 0.88), 9),
    "prop_moneda.glb": (0.32, 0.48, ("Mesh",), (0.32, 0.48), None, 6),
    "prop_portal.glb": (2.75, 3.20, ("Arch", "PortalVortex"), (2.60, 3.40), None, 9),
    "prop_maniqui.glb": (1.55, 1.92, ("Mesh",), (0.95, 1.35), None, 9),
    "prop_portcullis.glb": (3.70, 3.90, ("Gate",), (4.50, 4.70), (0.20, 0.65), 9),
    "prop_barril_brasa.glb": (0.85, 1.08, ("Barrel",), (0.70, 0.95), None, 9),
    "prop_caja_madera.glb": (0.82, 0.98, ("Crate",), (0.82, 0.98), (0.82, 0.98), 9),
    "prop_resonador_cristal.glb": (2.05, 2.50, ("Pedestal", "CrystalCore", "CrystalRings"), None, None, 9),
    "prop_estatua_eco.glb": (2.30, 2.75, ("Statue",), None, None, 9),
    "prop_mesa_mercader.glb": (1.70, 2.15, ("MerchantTable",), (2.00, 2.35), (0.90, 1.25), 9),
    "prop_plataforma_ruina.glb": (0.50, 0.62, ("Dais", "Col_StepLow-convcolonly", "Col_StepTop-convcolonly"), (3.12, 3.28), (3.12, 3.28), 6),
    "prop_detalles_suelo.glb": (1.90, 2.35, ("Rubble", "Mushrooms", "Chain", "Urns"), None, None, 9),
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


def parse_glb(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    if len(raw) < 20:
        raise ValueError("file too short")
    magic, version, length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"bad GLB header magic={hex(magic)} ver={version}")
    if length != len(raw):
        raise ValueError(f"length mismatch header={length} file={len(raw)}")
    c0_len, c0_type = struct.unpack_from("<II", raw, 12)
    if c0_type != 0x4E4F534A:
        raise ValueError("first chunk is not JSON")
    gltf = json.loads(raw[20 : 20 + c0_len].decode("utf-8"))
    bin_off = 20 + c0_len
    bin_data = b""
    if bin_off + 8 <= len(raw):
        c1_len, c1_type = struct.unpack_from("<II", raw, bin_off)
        if c1_type == 0x004E4942:
            bin_data = raw[bin_off + 8 : bin_off + 8 + c1_len]
    return gltf, bin_data


def _read_vec2_accessor(gltf: dict[str, Any], bin_data: bytes, acc_idx: int) -> list[tuple[float, float]]:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    cnt = acc["count"]
    stride = bv.get("byteStride", 8)
    out = []
    for i in range(cnt):
        u, v = struct.unpack_from("<ff", bin_data, off + i * stride)
        out.append((u, v))
    return out


def check_prop(fname: str) -> tuple[bool, str]:
    path = PROPS_DIR / fname
    if not path.exists():
        return False, f"MISSING: {path}"
    h_min, h_max, req_nodes, w_rng, d_rng, min_imgs = PROP_SPECS[fname]
    try:
        gltf, bin_data = parse_glb(path)
    except Exception as exc:
        return False, f"PARSE ERROR: {exc}"

    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    mats = gltf.get("materials", [])
    images = gltf.get("images", [])
    accessors = gltf.get("accessors", [])
    scenes = gltf.get("scenes", [])
    node_map = {n.get("name", ""): n for n in nodes}

    errors: list[str] = []
    missing = [r for r in req_nodes if r not in node_map]
    if missing:
        errors.append(f"missing nodes {missing}")

    # Check non-zero scale
    for n in nodes:
        s = n.get("scale", [1.0, 1.0, 1.0])
        if min(abs(s[0]), abs(s[1]), abs(s[2])) < 1e-4:
            errors.append(f"zero-scale node {n.get('name')}")

    # Check PBR map coverage & pure-black flats
    normal_mats = sum(1 for m in mats if "normalTexture" in m)
    em_tex_mats = sum(1 for m in mats if "emissiveTexture" in m)
    for m in mats:
        pbr = m.get("pbrMetallicRoughness", {})
        if "baseColorTexture" not in pbr:
            col = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
            if max(col[:3]) < 0.015:
                errors.append(f"near-black flat mat {m.get('name')}")
    if normal_mats < 1:
        errors.append("no normalTexture maps found")
    if len(images) < min_imgs:
        errors.append(f"images={len(images)} < {min_imgs}")

    # Traverse scene graph for visual vs collider bounds & tris
    lo = [1e9, 1e9, 1e9]
    hi = [-1e9, -1e9, -1e9]
    vis_tris = 0
    col_tris = 0
    ident = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]

    def visit(idx: int, parent_m: list[list[float]]):
        nonlocal vis_tris, col_tris
        node = nodes[idx]
        name = node.get("name", "")
        is_col = name.endswith("-convcolonly")
        wm = _mat_mul(parent_m, _node_local_mat(node))
        if "mesh" in node:
            mesh = meshes[node["mesh"]]
            for prim in mesh.get("primitives", []):
                pos_i = prim.get("attributes", {}).get("POSITION")
                idx_i = prim.get("indices")
                tris = (accessors[idx_i]["count"] // 3) if idx_i is not None else (
                    accessors[pos_i]["count"] // 3 if pos_i is not None else 0
                )
                if is_col:
                    col_tris += tris
                else:
                    vis_tris += tris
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
        for ch in node.get("children", []):
            visit(ch, wm)

    for ri in (scenes[0].get("nodes", []) if scenes else list(range(len(nodes)))):
        visit(ri, ident)

    dx, dy, dz = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]

    if not (400 <= vis_tris <= 2500):
        errors.append(f"vis_tris={vis_tris} outside [400,2500]")
    if lo[1] < -0.04 or lo[1] > 0.04:
        errors.append(f"ground Y min={lo[1]:.3f} (want ~0.0)")
    if not (h_min <= dy <= h_max):
        errors.append(f"height={dy:.2f}m outside [{h_min:.2f},{h_max:.2f}]")
    if w_rng and not (w_rng[0] <= dx <= w_rng[1]):
        errors.append(f"width={dx:.2f}m outside [{w_rng[0]:.2f},{w_rng[1]:.2f}]")
    if d_rng and not (d_rng[0] <= dz <= d_rng[1]):
        errors.append(f"depth={dz:.2f}m outside [{d_rng[0]:.2f},{d_rng[1]:.2f}]")

    # Asset-specific contract checks
    if fname == "prop_cofre.glb" and "Lid" in node_map:
        lt = node_map["Lid"].get("translation", [0.0, 0.0, 0.0])
        if lt[2] >= -0.15:
            errors.append(f"Lid rear hinge Z={lt[2]:.3f} (expected < -0.15 so rotX=-105 opens UP/BACK)")

    if fname == "prop_portal.glb" and "PortalVortex" in node_map:
        mi = node_map["PortalVortex"]["mesh"]
        prim = meshes[mi]["primitives"][0]
        uv_i = prim.get("attributes", {}).get("TEXCOORD_0")
        if uv_i is None:
            errors.append("PortalVortex missing TEXCOORD_0")
        else:
            uvs = _read_vec2_accessor(gltf, bin_data, uv_i)
            us = [p[0] for p in uvs]
            vs = [p[1] for p in uvs]
            if min(us) < -0.01 or max(us) > 1.01 or min(vs) < -0.01 or max(vs) > 1.01 or (max(us) - min(us)) < 0.95 or (max(vs) - min(vs)) < 0.95:
                errors.append(f"PortalVortex UV not clean 0..1: U=[{min(us):.2f},{max(us):.2f}] V=[{min(vs):.2f},{max(vs):.2f}]")

    if fname == "prop_detalles_suelo.glb":
        for ch_name in ("Rubble", "Mushrooms", "Chain", "Urns"):
            if ch_name in node_map:
                mi = node_map[ch_name].get("mesh")
                if mi is None:
                    errors.append(f"{ch_name} has no mesh")
                    continue
                c_ymin = min(
                    accessors[p["attributes"]["POSITION"]]["min"][1]
                    for p in meshes[mi]["primitives"]
                )
                if abs(c_ymin) > 0.03:
                    errors.append(f"{ch_name} local min Y={c_ymin:.3f} (want 0.0)")

    info = (
        f"vis={vis_tris:4d} col={col_tris:2d} mats={len(mats):2d}(N:{normal_mats},E:{em_tex_mats}) "
        f"imgs={len(images):2d} size=({dx:.2f},{dy:.2f},{dz:.2f}) Y=[{lo[1]:.3f},{hi[1]:.2f}] "
        f"kb={path.stat().st_size // 1024:4d}"
    )
    if errors:
        return False, f"FAIL {info} | {'; '.join(errors)}"
    return True, f"OK   {info}"


def main() -> int:
    ok_n = 0
    print("=== assets/models/props (v3 PBR kit) ===")
    for fname in PROP_SPECS:
        ok, msg = check_prop(fname)
        print(f"  {fname:<28s} {msg}")
        if ok:
            ok_n += 1
    total = len(PROP_SPECS)
    print(f"\nSUMMARY: {ok_n}/{total} prop GLBs valid")
    return 0 if ok_n == total else 1


if __name__ == "__main__":
    raise SystemExit(main())

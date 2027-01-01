#!/usr/bin/env python3
"""Zero-dependency glTF 2.0 (.glb) QA checker for all 5 handcrafted dioramas.

Usage:
  python tools/check_glb.py --all
  python tools/check_glb.py assets/models/mesita_de_noche.glb
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = REPO_ROOT / "assets" / "models"
MAX_TRIANGLES = 25000

ROOM_SPECS: dict[str, dict] = {
    "mesita_de_noche.glb": {
        "anchors": [
            "Camera_Anchor", "Camera_LookAt",
            "Spawn_P1", "Spawn_P2",
            "Lamp_Anchor_1", "Lamp_Switch_Anchor", "Lamp_Bulb_1",
            "Flap_Anchor_1", "Flap_Safe_Left_1", "Flap_Safe_Right_1",
            "Flap_Anchor", "Flap_Safe_Left", "Flap_Safe_Right",
            "Enemy_Spawn_1", "Enemy_Spawn_2", "Enemy_Spawn_3", "Enemy_Spawn_4",
            "Pinza_Spawn_1", "Pinza_Spawn_2",
            "Exit_Bookmark_Anchor",
        ],
        "colliders": [
            "Floor_Main_Col-convcolonly",
            "Floor_Island_Col-convcolonly",
            "Wall_Back_Col-convcolonly",
            "Wall_Left_Col-convcolonly",
            "Wall_Right_Col-convcolonly",
            "Platform_Books_Low_Col-convcolonly",
            "Platform_Books_High_Col-convcolonly",
        ],
    },
    "pasillo_calcetines.glb": {
        "anchors": [
            "Camera_Anchor", "Camera_LookAt",
            "Spawn_P1", "Spawn_P2",
            "Lamp_Anchor_1", "Lamp_Anchor_2", "Lamp_Bulb_1", "Lamp_Bulb_2",
            "Flap_Anchor_1", "Flap_Safe_Left_1", "Flap_Safe_Right_1",
            "Flap_Anchor_2", "Flap_Safe_Left_2", "Flap_Safe_Right_2",
            "Enemy_Spawn_1", "Enemy_Spawn_2", "Enemy_Spawn_3", "Enemy_Spawn_4",
            "Boss_Anchor", "Exit_Bookmark_Anchor",
        ],
        "colliders": [
            "Floor_Left_Col-convcolonly",
            "Floor_Center_Col-convcolonly",
            "Floor_Right_Col-convcolonly",
            "Wall_Back_Col-convcolonly",
            "Wall_Left_Col-convcolonly",
            "Wall_Right_Col-convcolonly",
            "Platform_Spool_L_Col-convcolonly",
            "Platform_Spool_R_Col-convcolonly",
            "Platform_RoyalStep_Col-convcolonly",
        ],
    },
    "fuerte_cojines.glb": {
        "anchors": [
            "Camera_Anchor", "Camera_LookAt",
            "Spawn_P1", "Spawn_P2",
            "Lamp_Anchor_1", "Lamp_Anchor_2", "Lamp_Bulb_1", "Lamp_Bulb_2",
            "Flap_Anchor_1", "Flap_Safe_Left_1", "Flap_Safe_Right_1",
            "Flap_Anchor_2", "Flap_Safe_Left_2", "Flap_Safe_Right_2",
            "Enemy_Spawn_1", "Enemy_Spawn_2", "Enemy_Spawn_3", "Enemy_Spawn_4",
            "Exit_Bookmark_Anchor",
        ],
        "colliders": [
            "Floor_Left_Col-convcolonly",
            "Floor_Mid_Col-convcolonly",
            "Floor_Right_Col-convcolonly",
            "Wall_Back_Col-convcolonly",
            "Wall_Left_Col-convcolonly",
            "Wall_Right_Col-convcolonly",
            "Platform_Cushion_L1_Col-convcolonly",
            "Platform_Cushion_L2_Col-convcolonly",
            "Platform_Cushion_L3_Col-convcolonly",
            "Platform_Cushion_Mid_Col-convcolonly",
            "Platform_Cushion_R1_Col-convcolonly",
            "Platform_Cushion_R2_Col-convcolonly",
            "Platform_Cushion_R3_Col-convcolonly",
        ],
    },
    "silla_ventana.glb": {
        "anchors": [
            "Camera_Anchor", "Camera_LookAt",
            "Spawn_P1", "Spawn_P2",
            "Lamp_Anchor_1", "Lamp_Anchor_2", "Lamp_Anchor_3", "Lamp_Anchor_4",
            "Lamp_Bulb_1", "Lamp_Bulb_2", "Lamp_Bulb_3", "Lamp_Bulb_4",
            "Flap_Anchor_1", "Flap_Safe_Left_1", "Flap_Safe_Right_1",
            "Flap_Anchor_2", "Flap_Safe_Left_2", "Flap_Safe_Right_2",
            "Enemy_Spawn_1", "Enemy_Spawn_2", "Enemy_Spawn_3", "Enemy_Spawn_4",
            "Boss_Anchor", "Exit_Bookmark_Anchor",
        ],
        "colliders": [
            "Floor_Left_Col-convcolonly",
            "Floor_Center_Col-convcolonly",
            "Floor_Right_Col-convcolonly",
            "Wall_Back_Col-convcolonly",
            "Wall_Left_Col-convcolonly",
            "Wall_Right_Col-convcolonly",
        ],
    },
    "escritorio_hub.glb": {
        "anchors": [
            "Camera_Anchor", "Camera_LookAt",
            "Spawn_P1", "Spawn_P2",
            "Lamp_Anchor_1", "Lamp_Bulb_1",
            "Chapter_Anchor_1", "Chapter_Anchor_2", "Chapter_Anchor_3", "Chapter_Anchor_4",
            "Exit_Bookmark_Anchor",
        ],
        "colliders": [
            "Floor_Desk_Col-convcolonly",
            "Prop_Sketchbook_Col-convcolonly",
            "Wall_Back_Col-convcolonly",
            "Wall_Left_Col-convcolonly",
            "Wall_Right_Col-convcolonly",
        ],
    },
}


def read_glb_json(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError(f"GLB too small: {len(data)} bytes")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError(f"Invalid GLB magic: {magic!r}")
    if version != 2:
        raise ValueError(f"Unsupported glTF version: {version}")
    if length != len(data):
        raise ValueError(f"Header length {length} != file length {len(data)}")
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    if chunk_type != b"JSON":
        raise ValueError(f"First chunk is not JSON: {chunk_type!r}")
    json_bytes = data[20 : 20 + chunk_len]
    return json.loads(json_bytes.decode("utf-8"))


def check_one(glb_path: Path) -> bool:
    if not glb_path.is_file():
        print(f"FAIL: File not found: {glb_path}", file=sys.stderr)
        return False

    try:
        doc = read_glb_json(glb_path)
    except Exception as exc:
        print(f"FAIL: Invalid GLB {glb_path.name} ({exc})", file=sys.stderr)
        return False

    errors: list[str] = []
    nodes = doc.get("nodes", [])
    node_names = {n.get("name", "") for n in nodes}
    spec = ROOM_SPECS.get(glb_path.name)

    if spec:
        for name in spec["anchors"]:
            if name not in node_names:
                errors.append(f"[{glb_path.name}] Missing anchor node: {name}")
        for name in spec["colliders"]:
            if name not in node_names:
                errors.append(f"[{glb_path.name}] Missing collider node: {name}")
    else:
        if not any(n.endswith("-convcolonly") for n in node_names):
            errors.append(f"[{glb_path.name}] No -convcolonly collider nodes found")

    accessors = doc.get("accessors", [])
    meshes = doc.get("meshes", [])
    total_tris = 0
    for mesh in meshes:
        for prim in mesh.get("primitives", []):
            mode = prim.get("mode", 4)
            if mode != 4:
                continue
            if "indices" in prim:
                count = accessors[prim["indices"]].get("count", 0)
                total_tris += count // 3
            elif "POSITION" in prim.get("attributes", {}):
                count = accessors[prim["attributes"]["POSITION"]].get("count", 0)
                total_tris += count // 3

    if total_tris <= 0:
        errors.append(f"[{glb_path.name}] No triangles found")
    elif total_tris > MAX_TRIANGLES:
        errors.append(f"[{glb_path.name}] Triangle count {total_tris} exceeds limit {MAX_TRIANGLES}")

    materials = doc.get("materials", [])
    images = doc.get("images", [])
    if not materials:
        errors.append(f"[{glb_path.name}] No materials found")
    else:
        for mat in materials:
            pbr = mat.get("pbrMetallicRoughness", {})
            bcf = pbr.get("baseColorFactor")
            if bcf is not None and len(bcf) >= 3:
                if bcf[0] == 0.0 and bcf[1] == 0.0 and bcf[2] == 0.0:
                    errors.append(f"[{glb_path.name}] Material '{mat.get('name', '?')}' uses pure #000000")

    embedded_pngs = [
        img for img in images
        if img.get("mimeType") == "image/png" and "bufferView" in img
    ]
    if len(embedded_pngs) < 5:
        errors.append(f"[{glb_path.name}] Expected >=5 embedded PNG textures, found {len(embedded_pngs)}")

    for node in nodes:
        t = node.get("translation")
        if t and len(t) == 3:
            x, y, z = t
            if not (-10.0 <= x <= 10.0 and -4.0 <= y <= 12.0 and -8.0 <= z <= 16.5):
                errors.append(f"[{glb_path.name}] Node '{node.get('name', '?')}' out of room envelope: {t}")

    # Quick grounding check: report min/max mesh Y bounds
    min_y = float("inf")
    max_y = float("-inf")
    for mesh in meshes:
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is None:
                continue
            lo = accessors[pos_idx].get("min")
            hi = accessors[pos_idx].get("max")
            if lo and hi and len(lo) == 3 and len(hi) == 3:
                min_y = min(min_y, lo[1])
                max_y = max(max_y, hi[1])
    if min_y < -2.0 or max_y > 6.5:
        errors.append(f"[{glb_path.name}] Unexpected mesh Y range: {min_y:.2f}..{max_y:.2f}")

    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return False

    print(
        f"OK: {glb_path.name} ({glb_path.stat().st_size} bytes, {len(nodes)} nodes, "
        f"{total_tris} tris, {len(materials)} mats, {len(embedded_pngs)} embedded PNGs, "
        f"y={min_y:.2f}..{max_y:.2f})"
    )
    return True


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python tools/check_glb.py --all | <path-to-glb>", file=sys.stderr)
        return 1
    if sys.argv[1] == "--all":
        ok = True
        for filename in ROOM_SPECS:
            if not check_one(MODELS_DIR / filename):
                ok = False
        return 0 if ok else 1
    return 0 if check_one(Path(sys.argv[1])) else 1


if __name__ == "__main__":
    raise SystemExit(main())

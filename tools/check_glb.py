#!/usr/bin/env python3
"""Zero-dependency glTF 2.0 (.glb) sanity checker for Mesita de Noche diorama."""

import json
import struct
import sys
from pathlib import Path

REQUIRED_ANCHORS = [
    "Spawn_P1",
    "Spawn_P2",
    "Lamp_Switch_Anchor",
    "Flap_Anchor",
    "Flap_Safe_Left",
    "Flap_Safe_Right",
    "Pinza_Spawn_1",
    "Pinza_Spawn_2",
    "Camera_Anchor",
]

REQUIRED_COLLIDERS = [
    "Floor_Main_Col-convcolonly",
    "Floor_Island_Col-convcolonly",
    "Wall_Back_Col-convcolonly",
    "Wall_Left_Col-convcolonly",
    "Wall_Right_Col-convcolonly",
    "Platform_Books_Low_Col-convcolonly",
    "Platform_Books_High_Col-convcolonly",
]

MAX_TRIANGLES = 8000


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


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python tools/check_glb.py <path-to-glb>", file=sys.stderr)
        return 1

    glb_path = Path(sys.argv[1])
    if not glb_path.is_file():
        print(f"FAIL: File not found: {glb_path}", file=sys.stderr)
        return 1

    try:
        doc = read_glb_json(glb_path)
    except Exception as exc:
        print(f"FAIL: Invalid GLB ({exc})", file=sys.stderr)
        return 1

    errors: list[str] = []
    nodes = doc.get("nodes", [])
    node_names = {n.get("name", "") for n in nodes}

    for name in REQUIRED_ANCHORS:
        if name not in node_names:
            errors.append(f"Missing anchor node: {name}")

    for name in REQUIRED_COLLIDERS:
        if name not in node_names:
            errors.append(f"Missing collider node: {name}")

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
        errors.append("No triangles found in GLB")
    elif total_tris > MAX_TRIANGLES:
        errors.append(f"Triangle count {total_tris} exceeds limit {MAX_TRIANGLES}")

    materials = doc.get("materials", [])
    images = doc.get("images", [])
    if not materials:
        errors.append("No materials found in GLB")
    else:
        for mat in materials:
            pbr = mat.get("pbrMetallicRoughness", {})
            bcf = pbr.get("baseColorFactor")
            if bcf is not None and len(bcf) >= 3:
                if bcf[0] == 0.0 and bcf[1] == 0.0 and bcf[2] == 0.0:
                    errors.append(f"Material '{mat.get('name', '?')}' uses pure #000000 baseColorFactor")

    has_embedded_png = any(
        img.get("mimeType") == "image/png" and "bufferView" in img for img in images
    )
    if not has_embedded_png:
        errors.append("No embedded PNG texture image found in GLB")

    # Sanity-check node translation bounds (anchors + diorama rooms sit inside generous envelope)
    for node in nodes:
        t = node.get("translation")
        if t and len(t) == 3:
            x, y, z = t
            if not (-10.0 <= x <= 10.0 and -4.0 <= y <= 12.0 and -8.0 <= z <= 14.0):
                errors.append(f"Node '{node.get('name', '?')}' translation out of room envelope: {t}")

    # Check raw mesh vertex bounds (global bounding check ignoring transforms)
    min_xyz = [float("inf")] * 3
    max_xyz = [float("-inf")] * 3
    found_bounds = False
    for mesh in meshes:
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is None:
                continue
            acc = accessors[pos_idx]
            lo, hi = acc.get("min"), acc.get("max")
            if lo and hi and len(lo) == 3 and len(hi) == 3:
                found_bounds = True
                for i in range(3):
                    min_xyz[i] = min(min_xyz[i], lo[i])
                    max_xyz[i] = max(max_xyz[i], hi[i])
    if not found_bounds:
        errors.append("Missing POSITION min/max bounds")

    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1

    print(
        f"OK: {glb_path} ({glb_path.stat().st_size} bytes, {len(nodes)} nodes, "
        f"{total_tris} tris, {len(materials)} mat(s), {len(images)} img(s), "
        f"local_bounds={min_xyz}..{max_xyz})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

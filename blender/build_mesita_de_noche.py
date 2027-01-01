"""Headless Blender 5.3 diorama generator for 'Al otro lado del Sofa' (v0).

Mirrors canonical room coordinates from data/game_constants.gd and hex colors
from data/palette.gd (never uses pure #000000 black).
"""

import math
import struct
import zlib
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PNG = REPO_ROOT / "assets" / "textures" / "palette.png"
OUT_GLB = REPO_ROOT / "assets" / "models" / "mesita_de_noche.glb"

# 4x4 swatch palette matching data/palette.gd (row-major, row 0 = top)
SWATCHES = {
    "honey": "#F2B866",        # (0, 0)
    "terracotta": "#C9714E",   # (1, 0)
    "cream_paper": "#F7EFE0",  # (2, 0)
    "solar_ochre": "#E8A838",  # (3, 0)
    "lamp_yellow": "#FFE18C",  # (0, 1)
    "soft_indigo": "#3E4670",  # (1, 1)
    "lavender_gray": "#7E829E",# (2, 1)
    "night_wall": "#4D557D",   # (3, 1)
    "kraft": "#B98E62",        # (0, 2)
    "kraft_dark": "#8C6542",   # (1, 2)
    "wood_pinza": "#C79A6B",   # (2, 2)
    "book_teal": "#4F7A82",    # (3, 2)
    "book_plum": "#7F5A78",    # (0, 3)
    "book_ochre": "#C99646",   # (1, 3)
    "pinta_coral": "#E2695A",  # (2, 3)
    "sun_gold": "#FFD95A",     # (3, 3)
}

SWATCH_ORDER = [
    "honey", "terracotta", "cream_paper", "solar_ochre",
    "lamp_yellow", "soft_indigo", "lavender_gray", "night_wall",
    "kraft", "kraft_dark", "wood_pinza", "book_teal",
    "book_plum", "book_ochre", "pinta_coral", "sun_gold",
]


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def write_palette_png(path: Path) -> None:
    """Write an exact 64x64 4x4 sRGB swatch atlas using Python stdlib only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    size = 64
    cell = 16
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter type None
        row_idx = y // cell
        for x in range(size):
            col_idx = x // cell
            swatch_name = SWATCH_ORDER[row_idx * 4 + col_idx]
            r, g, b = hex_to_rgb(SWATCHES[swatch_name])
            raw.extend((r, g, b, 255))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), level=9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png_bytes)


def swatch_uv(name: str) -> tuple[float, float]:
    idx = SWATCH_ORDER.index(name)
    col = idx % 4
    row = idx // 4
    u = (col + 0.5) / 4.0
    v = 1.0 - (row + 0.5) / 4.0
    return u, v


def g_to_b(gx: float, gy: float, gz: float) -> Vector:
    """Convert Godot Y-up coordinates to Blender Z-up coordinates."""
    return Vector((gx, -gz, gy))


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_cardboard_material(png_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name="Mat_Diorama_Palette")
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (400, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.12

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-220, 0)
    img = bpy.data.images.load(filepath=str(png_path), check_existing=True)
    img.colorspace_settings.name = "sRGB"
    img.pack()
    tex.image = img
    tex.interpolation = "Closest"
    tex.extension = "CLIP"

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat


def _ensure_mesh_object(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material | None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def _assign_uv(bm: bmesh.types.BMesh, uv_layer, swatch_name: str) -> None:
    uv = swatch_uv(swatch_name)
    for face in bm.faces:
        for loop in face.loops:
            loop[uv_layer].uv = uv


def add_box_mesh(
    name: str,
    g_min: tuple[float, float, float],
    g_max: tuple[float, float, float],
    swatch: str | None = None,
    mat: bpy.types.Material | None = None,
    bevel_width: float = 0.0,
    bevel_segments: int = 2,
    face_swatches: dict[str, str] | None = None,
) -> bpy.types.Object:
    """Create an axis-aligned box from Godot Y-up min/max corners."""
    bm = bmesh.new()
    b0 = g_to_b(g_min[0], g_min[1], g_max[2])
    b1 = g_to_b(g_max[0], g_max[1], g_min[2])
    size = Vector((b1.x - b0.x, b1.y - b0.y, b1.z - b0.z))
    center = (b0 + b1) * 0.5

    mat_xf = Matrix.Translation(center) @ Matrix.Diagonal((size.x, size.y, size.z, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat_xf)

    if bevel_width > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_width,
            offset_type="OFFSET",
            segments=bevel_segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    if swatch is not None:
        _assign_uv(bm, uv_layer, swatch)
    if face_swatches:
        for face in bm.faces:
            n = face.normal
            picked = None
            if n.z > 0.65 and "top" in face_swatches:
                picked = face_swatches["top"]
            elif n.z < -0.65 and "bottom" in face_swatches:
                picked = face_swatches["bottom"]
            elif abs(n.x) > 0.65 and "side_x" in face_swatches:
                picked = face_swatches["side_x"]
            elif abs(n.y) > 0.65 and "side_y" in face_swatches:
                picked = face_swatches["side_y"]
            if picked is not None:
                uv = swatch_uv(picked)
                for loop in face.loops:
                    loop[uv_layer].uv = uv

    return _ensure_mesh_object(name, bm, mat)


def add_cylinder_mesh(
    name: str,
    g_center: tuple[float, float, float],
    radius_bottom: float,
    radius_top: float,
    height: float,
    segments: int,
    swatch: str,
    mat: bpy.types.Material,
    rot_euler: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius_bottom,
        radius2=radius_top,
        depth=height,
    )
    rot_mat = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    trans_mat = Matrix.Translation(g_to_b(*g_center))
    bmesh.ops.transform(bm, matrix=trans_mat @ rot_mat, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    _assign_uv(bm, uv_layer, swatch)
    return _ensure_mesh_object(name, bm, mat)


def add_joined_boxes(
    name: str,
    specs: list[tuple[tuple[float, float, float], tuple[float, float, float], str, float]],
    mat: bpy.types.Material,
) -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for g_min, g_max, swatch, bevel_w in specs:
        sub = bmesh.new()
        b0 = g_to_b(g_min[0], g_min[1], g_max[2])
        b1 = g_to_b(g_max[0], g_max[1], g_min[2])
        size = Vector((b1.x - b0.x, b1.y - b0.y, b1.z - b0.z))
        center = (b0 + b1) * 0.5
        bmesh.ops.create_cube(
            sub,
            size=1.0,
            matrix=Matrix.Translation(center) @ Matrix.Diagonal((size.x, size.y, size.z, 1.0)),
        )
        if bevel_w > 0.0:
            bmesh.ops.bevel(
                sub,
                geom=list(sub.edges),
                offset=bevel_w,
                offset_type="OFFSET",
                segments=2,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
        uv = swatch_uv(swatch)
        sub_uv = sub.loops.layers.uv.new("UVMap")
        for f in sub.faces:
            for loop in f.loops:
                loop[sub_uv].uv = uv
        tmp_mesh = bpy.data.meshes.new("_tmp")
        sub.to_mesh(tmp_mesh)
        sub.free()
        bm.from_mesh(tmp_mesh)
        bpy.data.meshes.remove(tmp_mesh)

    # Ensure UV layer stays intact after from_mesh
    uv_layer = bm.loops.layers.uv.verify()
    _ = uv_layer
    return _ensure_mesh_object(name, bm, mat)


def add_anchor(name: str, gx: float, gy: float, gz: float) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.25
    empty.location = g_to_b(gx, gy, gz)
    bpy.context.collection.objects.link(empty)
    return empty


def build_diorama() -> None:
    clear_scene()
    write_palette_png(OUT_PNG)
    mat = make_cardboard_material(OUT_PNG)

    # Main diorama structural boxes (beveled craft aesthetic)
    add_box_mesh(
        "Floor_Main",
        (-5.5, -0.4, -3.2),
        (1.5, 0.0, 3.2),
        swatch="kraft",
        mat=mat,
        bevel_width=0.04,
        face_swatches={"top": "wood_pinza", "bottom": "kraft_dark", "side_x": "kraft_dark", "side_y": "kraft_dark"},
    )
    add_box_mesh(
        "Floor_Island",
        (3.1, -0.4, -3.2),
        (5.9, 0.0, 3.2),
        swatch="soft_indigo",
        mat=mat,
        bevel_width=0.04,
        face_swatches={"top": "lavender_gray", "bottom": "soft_indigo", "side_x": "soft_indigo", "side_y": "soft_indigo"},
    )
    add_box_mesh(
        "Wall_Back",
        (-5.8, -0.4, -3.5),
        (6.2, 4.4, -3.2),
        swatch="night_wall",
        mat=mat,
        bevel_width=0.04,
    )
    add_box_mesh(
        "Wall_Left",
        (-5.8, -0.4, -3.5),
        (-5.5, 4.4, 3.2),
        swatch="terracotta",
        mat=mat,
        bevel_width=0.04,
    )
    add_box_mesh(
        "Wall_Right",
        (5.9, -0.4, -3.5),
        (6.2, 4.4, 3.2),
        swatch="soft_indigo",
        mat=mat,
        bevel_width=0.04,
    )

    # Stacked hardcover book platforms (step 0.65 m < jump apex 1.09 m)
    add_box_mesh(
        "Platform_Books_Low",
        (-4.6, 0.0, -2.8),
        (-2.0, 0.65, -0.6),
        swatch="book_teal",
        mat=mat,
        bevel_width=0.03,
        face_swatches={"top": "book_teal", "side_x": "cream_paper", "side_y": "book_ochre"},
    )
    add_box_mesh(
        "Platform_Books_High",
        (-4.6, 0.65, -2.8),
        (-2.4, 1.30, -1.6),
        swatch="book_plum",
        mat=mat,
        bevel_width=0.03,
        face_swatches={"top": "book_plum", "side_x": "cream_paper", "side_y": "terracotta"},
    )

    # Cozy warm desk lamp props (visual focal point on the left)
    add_cylinder_mesh(
        "Prop_LampBase",
        (-3.95, 1.41, -2.25),
        radius_bottom=0.46,
        radius_top=0.38,
        height=0.22,
        segments=14,
        swatch="kraft_dark",
        mat=mat,
    )
    add_cylinder_mesh(
        "Prop_LampStem",
        (-3.55, 2.25, -1.90),
        radius_bottom=0.06,
        radius_top=0.05,
        height=1.95,
        segments=10,
        swatch="solar_ochre",
        mat=mat,
        rot_euler=(-0.38, 0.42, 0.0),
    )
    add_cylinder_mesh(
        "Prop_LampShade",
        (-2.90, 2.86, -1.35),
        radius_bottom=0.72,
        radius_top=0.26,
        height=0.68,
        segments=16,
        swatch="terracotta",
        mat=mat,
        rot_euler=(-0.28, 0.34, 0.0),
    )

    # Nightstand baseboard trim, warm carpet mat, and decorative wall postcard
    add_joined_boxes(
        "Prop_NightstandTrim",
        [
            ((-5.5, 0.0, -3.22), (1.5, 0.28, -3.08), "kraft_dark", 0.02),
            ((3.1, 0.0, -3.22), (5.9, 0.28, -3.08), "soft_indigo", 0.02),
            ((-4.9, 0.005, -0.35), (-0.8, 0.04, 2.15), "honey", 0.015),
            ((-4.55, 0.01, -0.05), (-1.15, 0.045, 1.85), "cream_paper", 0.01),
            ((-2.8, 2.0, -3.22), (-1.1, 3.25, -3.12), "cream_paper", 0.02),
            ((-2.62, 2.18, -3.16), (-1.28, 3.07, -3.08), "honey", 0.015),
            ((3.9, 2.4, -3.22), (4.65, 3.15, -3.10), "lamp_yellow", 0.02),
        ],
        mat=mat,
    )

    # Soft indigo folded paper curtain slats in the right shadow corner
    add_joined_boxes(
        "Prop_ShadowCurtain",
        [
            ((4.55, 0.0, -3.18), (4.95, 3.9, -2.92), "soft_indigo", 0.025),
            ((5.02, 0.0, -3.18), (5.42, 3.9, -2.86), "lavender_gray", 0.025),
            ((5.48, 0.0, -3.18), (5.88, 3.9, -2.94), "soft_indigo", 0.025),
        ],
        mat=mat,
    )

    # Shoebox cardboard rim strips framing the open front edge
    add_joined_boxes(
        "Prop_CardboardRim",
        [
            ((-5.85, 4.35, -3.55), (6.25, 4.55, -3.16), "kraft", 0.025),
            ((-5.85, 4.35, -3.55), (-5.46, 4.55, 3.25), "kraft", 0.025),
            ((5.86, 4.35, -3.55), (6.25, 4.55, 3.25), "kraft", 0.025),
            ((-5.82, -0.42, 3.15), (-5.48, 4.42, 3.28), "kraft_dark", 0.02),
            ((5.88, -0.42, 3.15), (6.22, 4.42, 3.28), "kraft_dark", 0.02),
        ],
        mat=mat,
    )

    # Exact un-beveled -convcolonly box colliders (Godot auto-imports as StaticBody3D)
    add_box_mesh("Floor_Main_Col-convcolonly", (-5.5, -0.4, -3.2), (1.5, 0.0, 3.2))
    add_box_mesh("Floor_Island_Col-convcolonly", (3.1, -0.4, -3.2), (5.9, 0.0, 3.2))
    add_box_mesh("Wall_Back_Col-convcolonly", (-5.8, -0.4, -3.5), (6.2, 4.4, -3.2))
    add_box_mesh("Wall_Left_Col-convcolonly", (-5.8, -0.4, -3.5), (-5.5, 4.4, 3.2))
    add_box_mesh("Wall_Right_Col-convcolonly", (5.9, -0.4, -3.5), (6.2, 4.4, 3.2))
    add_box_mesh("Platform_Books_Low_Col-convcolonly", (-4.6, 0.0, -2.8), (-2.0, 0.65, -0.6))
    add_box_mesh("Platform_Books_High_Col-convcolonly", (-4.6, 0.65, -2.8), (-2.4, 1.30, -1.6))

    # Gameplay anchors matching data/game_constants.gd (Godot Y-up)
    add_anchor("Spawn_P1", -1.2, 0.05, 1.2)
    add_anchor("Spawn_P2", -0.1, 0.05, 1.2)
    add_anchor("Lamp_Switch_Anchor", -3.2, 0.65, -1.0)
    add_anchor("Flap_Anchor", 1.5, 0.0, 0.0)
    add_anchor("Flap_Safe_Left", 0.9, 0.05, 0.0)
    add_anchor("Flap_Safe_Right", 3.7, 0.05, 0.0)
    add_anchor("Pinza_Spawn_1", 0.4, 0.05, -1.3)
    add_anchor("Pinza_Spawn_2", 4.8, 0.05, 1.6)
    add_anchor("Camera_Anchor", 0.2, 6.8, 9.8)

    OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"Exported {OUT_GLB} and {OUT_PNG}")


if __name__ == "__main__":
    build_diorama()

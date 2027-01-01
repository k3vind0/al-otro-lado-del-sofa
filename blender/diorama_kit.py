"""Shared handcrafted diorama kit for Blender 5.3.1 ('Al otro lado del Sofa').

All public builders accept Godot Y-up coordinates and convert cleanly via:
    g_to_b(gx, gy, gz) -> Vector((gx, -gz, gy))

Every prop is grounded with exact mathematical attachment so zero parts float,
clip, or drift crookedly. Materials wire Principled BSDF node trees directly
without deprecated `mat.use_nodes = True`.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = REPO_ROOT / "assets" / "textures"
PREVIEW_DIR = Path(r"C:\Users\LENOVO\.gemini\antigravity\brain\8510d6c9-8b68-4b79-80cf-e8ad94390f8b")


def g_to_b(gx: float, gy: float, gz: float) -> Vector:
    """Convert Godot Y-up (X right, Y up, Z toward camera) to Blender Z-up."""
    return Vector((gx, -gz, gy))


def b_to_g(v: Vector) -> tuple[float, float, float]:
    """Convert Blender Z-up to Godot Y-up tuple."""
    return (float(v.x), float(v.z), float(-v.y))


def ensure_textures() -> None:
    """Ensure assets/textures/diorama_*.png exist (calls host python if missing)."""
    sample = TEX_DIR / "diorama_wood_honey.png"
    sample2 = TEX_DIR / "diorama_sketchbook_spread.png"
    if sample.is_file() and sample2.is_file():
        return
    gen_script = REPO_ROOT / "blender" / "gen_textures.py"
    subprocess.run(["python", str(gen_script)], check=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def _load_packed_image(tex_name: str, colorspace: str = "sRGB") -> bpy.types.Image:
    path = TEX_DIR / f"diorama_{tex_name}.png"
    if not path.is_file():
        ensure_textures()
    if not path.is_file():
        raise FileNotFoundError(f"Missing texture: {path}")
    img = bpy.data.images.load(filepath=str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except RuntimeError:
        pass
    return img


class MaterialLib:
    """Caches glTF-safe Principled BSDF materials using packed craft textures."""

    def __init__(self) -> None:
        self._cache: dict[str, bpy.types.Material] = {}

    def tex(
        self,
        key: str,
        tex_name: str,
        roughness: float = 0.86,
        metallic: float = 0.0,
        specular: float = 0.25,
        emission_color: tuple[float, float, float] | None = None,
        emission_strength: float = 0.0,
        use_tex_as_emission: bool = False,
        tint: tuple[float, float, float] | None = None,
    ) -> bpy.types.Material:
        if key in self._cache:
            return self._cache[key]
        mat = bpy.data.materials.new(name=f"Mat_{key}")
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (420, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (120, 0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular

        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-360, 40)
        tex.image = _load_packed_image(tex_name)
        tex.extension = "REPEAT"

        if tint is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (tint[0], tint[1], tint[2], 1.0)
            mix.location = (-120, 80)
            nt.links.new(tex.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

        if use_tex_as_emission and emission_strength > 0.0:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif emission_color is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = (*emission_color, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        self._cache[key] = mat
        return mat

    def flat(
        self,
        key: str,
        rgb: tuple[float, float, float],
        roughness: float = 0.78,
        metallic: float = 0.0,
        emission_strength: float = 0.0,
    ) -> bpy.types.Material:
        """Solid warm color material (never pure #000000) for tiny accents/bulbs."""
        if key in self._cache:
            return self._cache[key]
        r, g, b = max(rgb[0], 0.06), max(rgb[1], 0.06), max(rgb[2], 0.06)
        mat = bpy.data.materials.new(name=f"Mat_{key}")
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = (r, g, b, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        self._cache[key] = mat
        return mat

    def defaults(self) -> dict[str, bpy.types.Material]:
        return {
            "wood_honey": self.tex("WoodHoney", "wood_honey", roughness=0.72),
            "wood_walnut": self.tex("WoodWalnut", "wood_walnut", roughness=0.68),
            "wood_indigo": self.tex("WoodIndigo", "wood_indigo", roughness=0.76),
            "cardboard": self.tex("Cardboard", "cardboard", roughness=0.90),
            "cardboard_edge": self.tex("CardboardEdge", "cardboard_edge", roughness=0.92),
            "masking_tape": self.tex("MaskingTape", "masking_tape", roughness=0.84),
            "wallpaper_night": self.tex("WallpaperNight", "wallpaper_night", roughness=0.88),
            "wallpaper_warm": self.tex("WallpaperWarm", "wallpaper_warm", roughness=0.88),
            "wallpaper_hub": self.tex("WallpaperHub", "wallpaper_hub", roughness=0.88),
            "fabric_coral": self.tex("FabricCoral", "fabric_coral", roughness=0.90),
            "fabric_teal": self.tex("FabricTeal", "fabric_teal", roughness=0.90),
            "fabric_cream": self.tex("FabricCream", "fabric_cream", roughness=0.90),
            "fabric_indigo": self.tex("FabricIndigo", "fabric_indigo", roughness=0.90),
            "fabric_ochre": self.tex("FabricOchre", "fabric_ochre", roughness=0.90),
            "fabric_plum": self.tex("FabricPlum", "fabric_plum", roughness=0.90),
            "rug_woven": self.tex("RugWoven", "rug_woven", roughness=0.92),
            "quilt_plaid": self.tex("QuiltPlaid", "quilt_plaid", roughness=0.92),
            "book_pages": self.tex("BookPages", "book_pages", roughness=0.88),
            "book_teal": self.tex("BookTeal", "book_teal", roughness=0.80),
            "book_plum": self.tex("BookPlum", "book_plum", roughness=0.80),
            "book_ochre": self.tex("BookOchre", "book_ochre", roughness=0.80),
            "book_coral": self.tex("BookCoral", "book_coral", roughness=0.80),
            "brass": self.tex("Brass", "metal_brass", roughness=0.30, metallic=0.88, specular=0.5),
            "wicker": self.tex("Wicker", "wicker_basket", roughness=0.86),
            "socks_striped": self.tex("SocksStriped", "socks_striped", roughness=0.90),
            "clock_face": self.tex("ClockFace", "clock_face", roughness=0.38, emission_color=(0.98, 0.92, 0.78), emission_strength=0.12),
            "ruler": self.tex("Ruler", "ruler", roughness=0.66),
            "window_night": self.tex("WindowNight", "window_night", roughness=0.35, use_tex_as_emission=True, emission_strength=0.95),
            "sketchbook": self.tex("Sketchbook", "sketchbook_spread", roughness=0.86),
            "postcard_moon": self.tex("PostcardMoon", "postcard_moon", roughness=0.78),
            "postcard_boat": self.tex("PostcardBoat", "postcard_boat", roughness=0.78),
            "postcard_sun": self.tex("PostcardSun", "postcard_sun", roughness=0.78),
            "flap_cardboard": self.tex("FlapCardboard", "flap_cardboard", roughness=0.90),
            "bulb_glow": self.flat("BulbGlow", (1.0, 0.89, 0.56), roughness=0.22, emission_strength=3.6),
            "star_glow": self.flat("StarGlow", (1.0, 0.87, 0.48), roughness=0.35, emission_strength=2.2),
            "lamp_enamel_terra": self.flat("LampEnamelTerra", (0.76, 0.34, 0.22), roughness=0.34, metallic=0.12),
            "lamp_enamel_teal": self.flat("LampEnamelTeal", (0.28, 0.48, 0.52), roughness=0.34, metallic=0.12),
            "lamp_inner": self.flat("LampInner", (0.98, 0.92, 0.76), roughness=0.52, emission_strength=0.55),
            "cord_braid": self.flat("CordBraid", (0.24, 0.21, 0.20), roughness=0.86),
            "ink_glass": self.flat("InkGlass", (0.19, 0.22, 0.39), roughness=0.18, metallic=0.05),
            "cork": self.flat("Cork", (0.72, 0.54, 0.36), roughness=0.94),
            "pencil_wood": self.flat("PencilWood", (0.86, 0.70, 0.48), roughness=0.78),
            "crayon_coral": self.flat("CrayonCoral", (0.88, 0.38, 0.32), roughness=0.58),
            "crayon_teal": self.flat("CrayonTeal", (0.30, 0.68, 0.65), roughness=0.58),
            "crayon_gold": self.flat("CrayonGold", (0.94, 0.75, 0.26), roughness=0.58),
            "crayon_plum": self.flat("CrayonPlum", (0.56, 0.35, 0.55), roughness=0.58),
            "crayon_sky": self.flat("CrayonSky", (0.40, 0.64, 0.82), roughness=0.58),
            "switch_red": self.flat("SwitchRed", (0.84, 0.32, 0.24), roughness=0.38),
            "paint_cream": self.flat("PaintCream", (0.95, 0.90, 0.80), roughness=0.30),
        }


def _link_obj(name: str, bm: bmesh.types.BMesh, mats: list[bpy.types.Material] | None = None, smooth: bool = False) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mats:
        for m in mats:
            obj.data.materials.append(m)
    return obj


def _box_uv(bm: bmesh.types.BMesh, scale_u: float = 0.5, scale_v: float = 0.5) -> None:
    """Clean world-space box projection UVs (consistent tiling with zero stretching!)."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale_u, co.y * scale_v
            elif ax >= ay:
                u, v = co.y * scale_u, co.z * scale_v
            else:
                u, v = co.x * scale_u, co.z * scale_v
            loop[uv_layer].uv = (u, v)


def _planar_fit_uv(bm: bmesh.types.BMesh, face_normal_filter: tuple[float, float, float] | None = None,
                   axis_u: str = "x", axis_v: str = "y", flip_v: bool = False) -> None:
    """Fit UVs [0, 1] x [0, 1] cleanly across matching faces (or all faces)."""
    uv_layer = bm.loops.layers.uv.verify()
    verts = bm.verts
    if not verts:
        return
    def _val(co: Vector, a: str) -> float:
        return getattr(co, a)
    us = [_val(v.co, axis_u) for v in verts]
    vs = [_val(v.co, axis_v) for v in verts]
    u0, u1 = min(us), max(us)
    v0, v1 = min(vs), max(vs)
    du = max(u1 - u0, 1e-5)
    dv = max(v1 - v0, 1e-5)
    for f in bm.faces:
        if face_normal_filter is not None:
            fn = Vector(face_normal_filter)
            if f.normal.dot(fn) < 0.6:
                continue
        for loop in f.loops:
            u = (_val(loop.vert.co, axis_u) - u0) / du
            v = (_val(loop.vert.co, axis_v) - v0) / dv
            if flip_v:
                v = 1.0 - v
            loop[uv_layer].uv = (u, v)


def get_godot_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    """Return exact world-space min/max bounding box in Godot Y-up."""
    pts = [b_to_g(obj.matrix_world @ Vector(corner)) for corner in obj.bound_box]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def place_on(obj: bpy.types.Object, godot_surface_y: float) -> bpy.types.Object:
    """Shift obj vertically so its bottom touches godot_surface_y flush."""
    bpy.context.view_layer.update()
    lo, _ = get_godot_bounds(obj)
    obj.location.z += (godot_surface_y - lo.y)
    return obj


def add_anchor(name: str, gx: float, gy: float, gz: float) -> bpy.types.Object:
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.25
    empty.location = g_to_b(gx, gy, gz)
    bpy.context.collection.objects.link(empty)
    return empty


def add_collider(name: str, g_min: tuple[float, float, float], g_max: tuple[float, float, float]) -> bpy.types.Object:
    """Unbeveled invisible box collider imported by Godot as StaticBody3D."""
    bm = bmesh.new()
    b0 = g_to_b(g_min[0], g_min[1], g_max[2])
    b1 = g_to_b(g_max[0], g_max[1], g_min[2])
    size = Vector((b1.x - b0.x, b1.y - b0.y, b1.z - b0.z))
    center = (b0 + b1) * 0.5
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(center) @ Matrix.Diagonal((size.x, size.y, size.z, 1.0)))
    return _link_obj(name, bm, None)


def add_cyl_collider(name: str, gx: float, gy_bot: float, gy_top: float, gz: float, radius: float, segments: int = 12) -> bpy.types.Object:
    bm = bmesh.new()
    h = gy_top - gy_bot
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=h)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(g_to_b(gx, gy_bot + h * 0.5, gz)), verts=bm.verts)
    return _link_obj(name, bm, None)


def add_box(
    name: str,
    g_min: tuple[float, float, float],
    g_max: tuple[float, float, float],
    mat: bpy.types.Material,
    side_mat: bpy.types.Material | None = None,
    bevel: float = 0.025,
    segments: int = 2,
    uv_scale: float = 0.45,
    fit_top_uv: bool = False,
    fit_front_uv: bool = False,
    smooth: bool = False,
) -> bpy.types.Object:
    bm = bmesh.new()
    b0 = g_to_b(g_min[0], g_min[1], g_max[2])
    b1 = g_to_b(g_max[0], g_max[1], g_min[2])
    size = Vector((b1.x - b0.x, b1.y - b0.y, b1.z - b0.z))
    center = (b0 + b1) * 0.5
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(center) @ Matrix.Diagonal((size.x, size.y, size.z, 1.0)))
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="OFFSET", segments=segments,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _box_uv(bm, uv_scale, uv_scale)
    if fit_top_uv:
        _planar_fit_uv(bm, (0.0, 0.0, 1.0), "x", "y", flip_v=False)
    if fit_front_uv:
        _planar_fit_uv(bm, (0.0, -1.0, 0.0), "x", "z", flip_v=False)

    mats = [mat]
    if side_mat is not None:
        mats.append(side_mat)
        for f in bm.faces:
            if abs(f.normal.z) < 0.72:
                f.material_index = 1
    return _link_obj(name, bm, mats, smooth=smooth)


def add_tube_between(
    bm: bmesh.types.BMesh,
    p0_b: Vector,
    p1_b: Vector,
    r0: float,
    r1: float,
    segments: int = 12,
    mat_idx: int = 0,
) -> None:
    vec = p1_b - p0_b
    length = vec.length
    if length < 1e-5:
        return
    sub = bmesh.new()
    bmesh.ops.create_cone(sub, cap_ends=True, cap_tris=False, segments=segments, radius1=r0, radius2=r1, depth=length)
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(vec.normalized())
    mid = (p0_b + p1_b) * 0.5
    bmesh.ops.transform(sub, matrix=Matrix.Translation(mid) @ quat.to_matrix().to_4x4(), verts=sub.verts)
    for f in sub.faces:
        f.material_index = mat_idx
    _box_uv(sub, 1.5, 1.5)
    tmp = bpy.data.meshes.new("_tmp_tube")
    sub.to_mesh(tmp)
    sub.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def add_sphere_at(bm: bmesh.types.BMesh, center_b: Vector, radius: float, seg: int = 12, rings: int = 8,
                  mat_idx: int = 0, scale: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> None:
    sub = bmesh.new()
    bmesh.ops.create_uvsphere(sub, u_segments=seg, v_segments=rings, radius=radius)
    bmesh.ops.transform(
        sub,
        matrix=Matrix.Translation(center_b) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0)),
        verts=sub.verts,
    )
    for f in sub.faces:
        f.material_index = mat_idx
    _box_uv(sub, 1.5, 1.5)
    tmp = bpy.data.meshes.new("_tmp_sph")
    sub.to_mesh(tmp)
    sub.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def add_sub_box(bm: bmesh.types.BMesh, center_b: Vector, size_b: Vector, bevel: float = 0.0,
                rot_euler: Euler | None = None, mat_idx: int = 0, uv_scale: float = 0.8) -> None:
    sub = bmesh.new()
    rot_m = rot_euler.to_matrix().to_4x4() if rot_euler is not None else Matrix.Identity(4)
    bmesh.ops.create_cube(
        sub, size=1.0,
        matrix=Matrix.Translation(center_b) @ rot_m @ Matrix.Diagonal((size_b.x, size_b.y, size_b.z, 1.0)),
    )
    if bevel > 0.0:
        bmesh.ops.bevel(sub, geom=list(sub.edges), offset=bevel, offset_type="OFFSET", segments=2,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    for f in sub.faces:
        f.material_index = mat_idx
    _box_uv(sub, uv_scale, uv_scale)
    tmp = bpy.data.meshes.new("_tmp_box")
    sub.to_mesh(tmp)
    sub.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


# ---------------------------------------------------------------------------
# Reusable handcrafted diorama props
# ---------------------------------------------------------------------------

def add_shoebox_room(
    x_min: float,
    x_max: float,
    z_min: float,
    z_max: float,
    wall_h: float,
    mats: dict[str, bpy.types.Material],
    wallpaper_key: str = "wallpaper_night",
    trim_key: str = "wood_walnut",
    side_left_key: str | None = None,
    side_right_key: str | None = None,
    skip_back_window_rect: tuple[float, float, float, float] | None = None,
) -> None:
    """3-wall crafted cardboard shoebox frame with corrugated rim, baseboards & masking tape."""
    thick = 0.28
    wp_mat = mats[wallpaper_key]
    cb_edge = mats["cardboard_edge"]
    trim_mat = mats[trim_key]
    left_mat = mats[side_left_key] if side_left_key else wp_mat
    right_mat = mats[side_right_key] if side_right_key else wp_mat

    # Back wall (interior ALWAYS shows crisp wallpaper — cardboard edges belong only on Prop_CardboardRim!)
    if skip_back_window_rect is None:
        add_box("Wall_Back", (x_min - thick, -0.4, z_min - thick), (x_max + thick, wall_h, z_min),
                wp_mat, side_mat=None, bevel=0.015, uv_scale=0.35)
    else:
        wx0, wx1, wy0, wy1 = skip_back_window_rect
        add_box("Wall_Back_Bottom", (x_min - thick, -0.4, z_min - thick), (x_max + thick, wy0, z_min),
                wp_mat, side_mat=None, bevel=0.012, uv_scale=0.35)
        add_box("Wall_Back_Top", (x_min - thick, wy1, z_min - thick), (x_max + thick, wall_h, z_min),
                wp_mat, side_mat=None, bevel=0.012, uv_scale=0.35)
        add_box("Wall_Back_Left", (x_min - thick, wy0, z_min - thick), (wx0, wy1, z_min),
                wp_mat, side_mat=None, bevel=0.012, uv_scale=0.35)
        add_box("Wall_Back_Right", (wx1, wy0, z_min - thick), (x_max + thick, wy1, z_min),
                wp_mat, side_mat=None, bevel=0.012, uv_scale=0.35)

    # Left & Right walls (interior wallpaper cleanly visible!)
    add_box("Wall_Left", (x_min - thick, -0.4, z_min - thick), (x_min, wall_h, z_max),
            left_mat, side_mat=None, bevel=0.015, uv_scale=0.35)
    add_box("Wall_Right", (x_max, -0.4, z_min - thick), (x_max + thick, wall_h, z_max),
            right_mat, side_mat=None, bevel=0.015, uv_scale=0.35)

    # Solid wooden plinth base BELOW sunken flap trays (top=-0.86) so patchwork quilt trays shine through!
    add_box("Prop_DioramaPlinth", (x_min - thick, -0.99, z_min - thick), (x_max + thick, -0.86, z_max + 0.04),
            trim_mat, side_mat=None, bevel=0.015, uv_scale=0.35)

    # Subtle outer cardboard shell strips along top & open front rims
    rim_bm = bmesh.new()
    rim_specs = [
        # Top corrugated lips
        (Vector(((x_min + x_max) * 0.5, -(z_min - thick * 0.5), wall_h + 0.04)), Vector((x_max - x_min + thick * 2.1, thick + 0.06, 0.08))),
        (Vector((x_min - thick * 0.5, -(z_min + z_max) * 0.5, wall_h + 0.04)), Vector((thick + 0.06, z_max - z_min + thick * 0.8, 0.08))),
        (Vector((x_max + thick * 0.5, -(z_min + z_max) * 0.5, wall_h + 0.04)), Vector((thick + 0.06, z_max - z_min + thick * 0.8, 0.08))),
        # Front vertical cut edges
        (Vector((x_min - thick * 0.5, -z_max - 0.02, (wall_h - 0.99) * 0.5)), Vector((thick + 0.03, 0.06, wall_h + 0.99))),
        (Vector((x_max + thick * 0.5, -z_max - 0.02, (wall_h - 0.99) * 0.5)), Vector((thick + 0.03, 0.06, wall_h + 0.99))),
    ]
    for c, s in rim_specs:
        add_sub_box(rim_bm, c, s, bevel=0.012, mat_idx=0, uv_scale=1.2)
    _link_obj("Prop_CardboardRim", rim_bm, [cb_edge])

    # Wooden baseboard molding along all 3 interior walls
    bm_trim = bmesh.new()
    trim_h = 0.24
    trim_d = 0.09
    add_sub_box(bm_trim, g_to_b((x_min + x_max) * 0.5, trim_h * 0.5, z_min + trim_d * 0.5),
                Vector((x_max - x_min, trim_d, trim_h)), bevel=0.015, mat_idx=0)
    add_sub_box(bm_trim, g_to_b(x_min + trim_d * 0.5, trim_h * 0.5, (z_min + z_max) * 0.5),
                Vector((trim_d, z_max - z_min, trim_h)), bevel=0.015, mat_idx=0)
    add_sub_box(bm_trim, g_to_b(x_max - trim_d * 0.5, trim_h * 0.5, (z_min + z_max) * 0.5),
                Vector((trim_d, z_max - z_min, trim_h)), bevel=0.015, mat_idx=0)
    # Upper crown chair rail trim
    add_sub_box(bm_trim, g_to_b((x_min + x_max) * 0.5, 1.08, z_min + 0.035),
                Vector((x_max - x_min, 0.07, 0.07)), bevel=0.01, mat_idx=0)
    _link_obj("Prop_BaseboardTrim", bm_trim, [trim_mat])

    # Corner masking-tape tabs placed cleanly high on bare upper corners
    tape_bm = bmesh.new()
    for tx in (x_min + 0.03, x_max - 0.03):
        sign = 1.0 if tx < 0 else -1.0
        for ty in (2.45, 3.35):
            add_sub_box(tape_bm, g_to_b(tx + sign * 0.09, ty, z_min + 0.018), Vector((0.24, 0.015, 0.11)),
                        bevel=0.004, rot_euler=Euler((0.0, 0.06 * sign, 0.0)), mat_idx=0, uv_scale=1.6)
            add_sub_box(tape_bm, g_to_b(tx, ty, z_min + 0.09), Vector((0.015, 0.22, 0.11)),
                        bevel=0.004, rot_euler=Euler((0.0, -0.05, 0.0)), mat_idx=0, uv_scale=1.6)
    _link_obj("Prop_MaskingTapeCorners", tape_bm, [mats["masking_tape"]])

    # Invisible room boundary colliders
    add_collider("Wall_Back_Col-convcolonly", (x_min - thick, -0.4, z_min - thick), (x_max + thick, wall_h, z_min))
    add_collider("Wall_Left_Col-convcolonly", (x_min - thick, -0.4, z_min - thick), (x_min, wall_h, z_max))
    add_collider("Wall_Right_Col-convcolonly", (x_max, -0.4, z_min - thick), (x_max + thick, wall_h, z_max))


def add_flap_cutout_tray(
    name: str,
    anchor_gx: float,
    anchor_gy: float,
    anchor_gz: float,
    z_room_min: float,
    z_room_max: float,
    mats: dict[str, bpy.types.Material],
    width: float = 1.6,
    depth_y: float = 0.85,
) -> None:
    """Cozy recessed under-desk cubby + masking-tape frame below each foldable flap gap."""
    x0, x1 = anchor_gx, anchor_gx + width
    y_bot = anchor_gy - depth_y
    # Warm quilted tray floor sitting INSIDE the sunken gap (flush above plinth!)
    add_box(f"{name}_TrayFloor", (x0 - 0.06, y_bot - 0.04, z_room_min + 0.02), (x1 + 0.06, y_bot + 0.02, z_room_max - 0.02),
            mats["quilt_plaid"], side_mat=None, bevel=0.01, uv_scale=0.55)
    # Recessed kraft walls lining the chasm
    add_box(f"{name}_InnerLeft", (x0 - 0.04, y_bot, z_room_min), (x0 + 0.01, anchor_gy - 0.01, z_room_max),
            mats["cardboard"], bevel=0.005, uv_scale=0.8)
    add_box(f"{name}_InnerRight", (x1 - 0.01, y_bot, z_room_min), (x1 + 0.04, anchor_gy - 0.01, z_room_max),
            mats["cardboard"], bevel=0.005, uv_scale=0.8)
    # Front wooden trim strip framing the cutaway front edge of the sunken channel
    add_box(f"{name}_FrontLip", (x0 - 0.04, y_bot - 0.04, z_room_max - 0.04), (x1 + 0.04, y_bot + 0.16, z_room_max + 0.05),
            mats["wood_walnut"], bevel=0.01, uv_scale=0.8)
    # Decorative bridge-lip rails in front & back outside the flap swing lane (z = +-1.15)
    bm_lip = bmesh.new()
    # Left brass hinge cleat markers on top edge along x0
    for hz in (anchor_gz - 0.72, anchor_gz, anchor_gz + 0.72):
        add_sub_box(bm_lip, g_to_b(x0 - 0.06, anchor_gy + 0.012, hz), Vector((0.18, 0.24, 0.025)),
                    bevel=0.006, mat_idx=0, uv_scale=1.5)
    # Masking tape strips marking the landing edge at x1
    for hz in (anchor_gz - 0.85, anchor_gz + 0.85):
        add_sub_box(bm_lip, g_to_b(x1 + 0.11, anchor_gy + 0.008, hz), Vector((0.24, 0.36, 0.014)),
                    bevel=0.003, mat_idx=1, uv_scale=1.8)
    # Low corrugated decorative side-guides outside the main flap opening (purely visual cue)
    add_sub_box(bm_lip, g_to_b(x0 + width * 0.5, y_bot + 0.16, z_room_min + 0.08),
                Vector((width, 0.16, 0.32)), bevel=0.01, mat_idx=2, uv_scale=0.6)
    _link_obj(f"{name}_Bezel", bm_lip, [mats["brass"], mats["masking_tape"], mats["wood_walnut"]])


def add_book(
    name: str,
    g_min: tuple[float, float, float],
    g_max: tuple[float, float, float],
    cover_mat: bpy.types.Material,
    mats: dict[str, bpy.types.Material],
    spine_side: str = "front",  # front (+Z), left (-X), right (+X), back (-Z)
    # Solid cloth spine material so embossed star cover emblem stays cleanly on top cover only!
    spine_mat: bpy.types.Material | None = None,
    add_ribbon: bool = True,
    add_col: bool = True,
) -> None:
    """Detailed cloth-bound hardcover book: overhanging covers, recessed pages, rounded ribbed spine, ribbon."""
    x0, y0, z0 = g_min
    x1, y1, z1 = g_max
    cover_t = 0.055
    overhang = 0.055
    p_x0 = x0 if spine_side == "left" else x0 + overhang
    p_x1 = x1 if spine_side == "right" else x1 - overhang
    p_z0 = z0 if spine_side == "back" else z0 + overhang
    p_z1 = z1 if spine_side == "front" else z1 - overhang

    bm = bmesh.new()
    # Bottom cover, top cover, recessed pages (mat 0 = cover, mat 1 = pages, mat 2 = brass ribs, mat 3 = ribbon, mat 4 = cloth spine)
    add_sub_box(bm, g_to_b((x0 + x1) * 0.5, y0 + cover_t * 0.5, (z0 + z1) * 0.5),
                Vector((x1 - x0, z1 - z0, cover_t)), bevel=0.014, mat_idx=0, uv_scale=0.4)
    add_sub_box(bm, g_to_b((x0 + x1) * 0.5, y1 - cover_t * 0.5, (z0 + z1) * 0.5),
                Vector((x1 - x0, z1 - z0, cover_t)), bevel=0.014, mat_idx=0, uv_scale=0.4)
    page_h = max(0.04, (y1 - y0) - cover_t * 1.95)
    add_sub_box(bm, g_to_b((p_x0 + p_x1) * 0.5, (y0 + y1) * 0.5, (p_z0 + p_z1) * 0.5),
                Vector((p_x1 - p_x0, p_z1 - p_z0, page_h)), bevel=0.008, mat_idx=1, uv_scale=0.9)

    # Rounded spine cylinder + 3 gold-foil ribs along spine
    h = y1 - y0
    r_spine = h * 0.49
    sp_idx = 4 if spine_mat is not None else 0
    if spine_side == "front":
        p_a = g_to_b(x0 + 0.02, (y0 + y1) * 0.5, z1 - 0.02)
        p_b = g_to_b(x1 - 0.02, (y0 + y1) * 0.5, z1 - 0.02)
        add_tube_between(bm, p_a, p_b, r_spine, r_spine, segments=14, mat_idx=sp_idx)
        for frac in (0.18, 0.50, 0.82):
            rx = x0 + (x1 - x0) * frac
            add_tube_between(bm, g_to_b(rx - 0.025, (y0 + y1) * 0.5, z1 - 0.015),
                             g_to_b(rx + 0.025, (y0 + y1) * 0.5, z1 - 0.015), r_spine + 0.016, r_spine + 0.016, 14, mat_idx=2)
    elif spine_side == "left":
        p_a = g_to_b(x0 + 0.02, (y0 + y1) * 0.5, z0 + 0.02)
        p_b = g_to_b(x0 + 0.02, (y0 + y1) * 0.5, z1 - 0.02)
        add_tube_between(bm, p_a, p_b, r_spine, r_spine, segments=14, mat_idx=sp_idx)
        for frac in (0.20, 0.50, 0.80):
            rz = z0 + (z1 - z0) * frac
            add_tube_between(bm, g_to_b(x0 + 0.015, (y0 + y1) * 0.5, rz - 0.025),
                             g_to_b(x0 + 0.015, (y0 + y1) * 0.5, rz + 0.025), r_spine + 0.016, r_spine + 0.016, 14, mat_idx=2)
    elif spine_side == "right":
        p_a = g_to_b(x1 - 0.02, (y0 + y1) * 0.5, z0 + 0.02)
        p_b = g_to_b(x1 - 0.02, (y0 + y1) * 0.5, z1 - 0.02)
        add_tube_between(bm, p_a, p_b, r_spine, r_spine, segments=14, mat_idx=sp_idx)
        for frac in (0.20, 0.50, 0.80):
            rz = z0 + (z1 - z0) * frac
            add_tube_between(bm, g_to_b(x1 - 0.015, (y0 + y1) * 0.5, rz - 0.025),
                             g_to_b(x1 - 0.015, (y0 + y1) * 0.5, rz + 0.025), r_spine + 0.016, r_spine + 0.016, 14, mat_idx=2)

    # Silk ribbon bookmark draping slightly out from page edge
    if add_ribbon:
        rx = x0 + (x1 - x0) * 0.62
        rz = z1 + 0.02 if spine_side != "front" else z0 - 0.02
        add_sub_box(bm, g_to_b(rx, (y0 + y1) * 0.5 + 0.02, rz),
                    Vector((0.11, 0.04, page_h * 0.55)), bevel=0.008, mat_idx=3)
        if spine_side != "front":
            add_sub_box(bm, g_to_b(rx, y0 + 0.03, z1 + 0.16), Vector((0.11, 0.28, 0.02)),
                        bevel=0.005, rot_euler=Euler((0.18, 0.0, 0.0)), mat_idx=3)

    # Fit UV neatly on top cover faces so embossed book emblem centers beautifully
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    dx_b = max(x1 - x0, 1e-5)
    dz_b = max(z1 - z0, 1e-5)
    for f in bm.faces:
        if f.material_index == 0 and f.normal.z > 0.72:
            for loop in f.loops:
                u = max(0.0, min(1.0, (loop.vert.co.x - x0) / dx_b))
                v = max(0.0, min(1.0, (loop.vert.co.y - (-z1)) / dz_b))
                loop[uv_layer].uv = (u, v)

    mat_list = [cover_mat, mats["book_pages"], mats["brass"], mats["fabric_coral"]]
    if spine_mat is not None:
        mat_list.append(spine_mat)
    _link_obj(name, bm, mat_list, smooth=False)
    if add_col:
        add_collider(f"{name}_Col-convcolonly", g_min, g_max)


def add_desk_lamp(
    name: str,
    base_gx: float,
    base_gy: float,
    base_gz: float,
    mats: dict[str, bpy.types.Material],
    aim_dir_g: tuple[float, float] = (1.0, 0.35),
    scale: float = 1.0,
    shade_key: str = "lamp_enamel_terra",
) -> tuple[float, float, float]:
    """Articulated vintage brass desk lamp grounded 100% flush on base_gy.

    Returns exact Godot Y-up position of the bulb center (`Lamp_Bulb_*`).
    """
    yaw = math.atan2(aim_dir_g[1], aim_dir_g[0])  # angle in Godot XZ plane (+X = 0, +Z = pi/2)
    dx, dz = math.cos(yaw), math.sin(yaw)

    def local_g(fwd: float, up: float, side: float = 0.0) -> Vector:
        px = base_gx + (dx * fwd - dz * side) * scale
        py = base_gy + up * scale
        pz = base_gz + (dz * fwd + dx * side) * scale
        return g_to_b(px, py, pz)

    bm = bmesh.new()
    # 0: brass, 1: wood/walnut base accent, 2: shade enamel, 3: lamp inner liner, 4: glowing bulb, 5: cord

    # Weighted stepped circular base flush on base_gy (0 -> 0.14)
    add_tube_between(bm, local_g(0.0, 0.0), local_g(0.0, 0.065), 0.36 * scale, 0.33 * scale, 20, mat_idx=1)
    add_tube_between(bm, local_g(0.0, 0.065), local_g(0.0, 0.135), 0.30 * scale, 0.22 * scale, 20, mat_idx=0)
    add_tube_between(bm, local_g(0.0, 0.135), local_g(0.0, 0.19), 0.10 * scale, 0.09 * scale, 14, mat_idx=0)

    # Articulated joints (exact mathematical connections — ZERO floating segments!)
    p_base_joint = local_g(0.0, 0.20)
    p_elbow = local_g(-0.22, 0.96)
    p_head_joint = local_g(0.46, 1.48)
    add_sphere_at(bm, p_base_joint, 0.062 * scale, mat_idx=0)
    add_sphere_at(bm, p_elbow, 0.056 * scale, mat_idx=0)
    add_sphere_at(bm, p_head_joint, 0.058 * scale, mat_idx=0)

    # Lower twin rods + upper brass arm
    add_tube_between(bm, local_g(-0.04, 0.20, 0.04), local_g(-0.24, 0.96, 0.03), 0.024 * scale, 0.022 * scale, 10, mat_idx=0)
    add_tube_between(bm, local_g(0.04, 0.20, -0.04), local_g(-0.18, 0.96, -0.03), 0.024 * scale, 0.022 * scale, 10, mat_idx=0)
    add_tube_between(bm, p_elbow, p_head_joint, 0.034 * scale, 0.028 * scale, 12, mat_idx=0)

    # Flared vintage shade aimed down and forward along exact aim vector
    shade_axis_g = Vector((dx * 0.58, -0.82, dz * 0.58)).normalized()
    shade_dir_b = Vector((shade_axis_g.x, -shade_axis_g.z, shade_axis_g.y)).normalized()

    p_chimney_top = p_head_joint - shade_dir_b * (0.11 * scale)
    p_shade_neck = p_head_joint + shade_dir_b * (0.04 * scale)
    p_shade_rim = p_head_joint + shade_dir_b * (0.48 * scale)
    p_inner_rim = p_head_joint + shade_dir_b * (0.465 * scale)
    p_bulb = p_head_joint + shade_dir_b * (0.31 * scale)

    add_tube_between(bm, p_chimney_top, p_shade_neck, 0.11 * scale, 0.15 * scale, 18, mat_idx=0)
    # Build hollow conical shade outer + cream inner liner with rolled brass lip!
    segs = 22
    outer_neck_r, outer_rim_r = 0.14 * scale, 0.44 * scale
    inner_neck_r, inner_rim_r = 0.12 * scale, 0.405 * scale
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(shade_dir_b)
    rot_m = quat.to_matrix()

    def ring_verts(center_b: Vector, rad: float) -> list[bmesh.types.BMVert]:
        vs = []
        for i in range(segs):
            a = i * (2.0 * math.pi / segs)
            v = center_b + rot_m @ Vector((math.cos(a) * rad, math.sin(a) * rad, 0.0))
            vs.append(bm.verts.new(v))
        return vs

    r_on = ring_verts(p_shade_neck, outer_neck_r)
    r_or = ring_verts(p_shade_rim, outer_rim_r)
    r_ir = ring_verts(p_inner_rim, inner_rim_r)
    r_in = ring_verts(p_shade_neck + shade_dir_b * (0.02 * scale), inner_neck_r)

    for i in range(segs):
        j = (i + 1) % segs
        f_out = bm.faces.new((r_on[i], r_on[j], r_or[j], r_or[i]))
        f_out.material_index = 2
        f_rim = bm.faces.new((r_or[i], r_or[j], r_ir[j], r_ir[i]))
        f_rim.material_index = 0
        f_inn = bm.faces.new((r_ir[i], r_ir[j], r_in[j], r_in[i]))
        f_inn.material_index = 3

    # Inner glowing frosted bulb seated snugly inside shade
    add_sphere_at(bm, p_bulb, 0.15 * scale, seg=14, rings=10, mat_idx=4)

    # Braided cord looping neatly back from base along surface
    cord_pts = [
        local_g(-0.28, 0.04, 0.04),
        local_g(-0.48, 0.025, 0.12),
        local_g(-0.68, 0.02, -0.02),
        local_g(-0.88, 0.02, -0.18),
    ]
    for a, b in zip(cord_pts, cord_pts[1:]):
        add_tube_between(bm, a, b, 0.016 * scale, 0.016 * scale, 8, mat_idx=5)

    _box_uv(bm, 0.9, 0.9)
    _link_obj(
        name, bm,
        [mats["brass"], mats["wood_walnut"], mats[shade_key], mats["lamp_inner"], mats["bulb_glow"], mats["cord_braid"]],
        smooth=True,
    )
    return b_to_g(p_bulb)


def add_lamp_switch(name: str, gx: float, gy: float, gz: float, mats: dict[str, bpy.types.Material]) -> None:
    """Chunky vintage wooden & brass toggle switch grounded flush at gy."""
    bm = bmesh.new()
    # Walnut plinth
    add_sub_box(bm, g_to_b(gx, gy + 0.045, gz), Vector((0.36, 0.36, 0.09)), bevel=0.02, mat_idx=0)
    # Brass collar plate
    add_tube_between(bm, g_to_b(gx, gy + 0.09, gz), g_to_b(gx, gy + 0.14, gz), 0.12, 0.09, 14, mat_idx=1)
    # Toggle lever angled warmly
    add_tube_between(bm, g_to_b(gx, gy + 0.12, gz), g_to_b(gx + 0.05, gy + 0.27, gz), 0.028, 0.036, 10, mat_idx=2)
    add_sphere_at(bm, g_to_b(gx + 0.06, gy + 0.28, gz), 0.055, seg=12, rings=8, mat_idx=2)
    _link_obj(name, bm, [mats["wood_walnut"], mats["brass"], mats["switch_red"]], smooth=True)


def add_brass_lantern(
    name: str,
    gx: float,
    gy: float,
    gz: float,
    mats: dict[str, bpy.types.Material],
    pedestal_h: float = 0.56,
    scale: float = 1.0,
) -> tuple[float, float, float]:
    """Ornate brass lantern on a sturdy wooden pedestal (flush on gy). Returns bulb pos."""
    bm = bmesh.new()
    # Wooden pedestal base + cap
    ph = pedestal_h * scale
    add_sub_box(bm, g_to_b(gx, gy + ph * 0.5, gz), Vector((0.46 * scale, 0.46 * scale, ph)), bevel=0.02, mat_idx=1)
    add_sub_box(bm, g_to_b(gx, gy + ph + 0.03 * scale, gz), Vector((0.52 * scale, 0.52 * scale, 0.06 * scale)), bevel=0.015, mat_idx=1)

    ly = gy + ph + 0.06 * scale
    lh = 0.54 * scale
    r_cage = 0.17 * scale
    # Brass base tray
    add_sub_box(bm, g_to_b(gx, ly + 0.03 * scale, gz), Vector((0.36 * scale, 0.36 * scale, 0.06 * scale)), bevel=0.012, mat_idx=0)
    # 4 corner brass pillars
    for sx in (-1, 1):
        for sz in (-1, 1):
            p0 = g_to_b(gx + sx * r_cage * 0.85, ly + 0.05 * scale, gz + sz * r_cage * 0.85)
            p1 = g_to_b(gx + sx * r_cage * 0.92, ly + lh, gz + sz * r_cage * 0.92)
            add_tube_between(bm, p0, p1, 0.020 * scale, 0.020 * scale, 8, mat_idx=0)
    # Glowing frosted glass core inside cage
    p_bulb = g_to_b(gx, ly + lh * 0.52, gz)
    add_sphere_at(bm, p_bulb, 0.135 * scale, seg=12, rings=8, mat_idx=2, scale=(1.0, 1.0, 1.25))
    # Pitched brass pagoda hood + finial ring
    add_tube_between(bm, g_to_b(gx, ly + lh, gz), g_to_b(gx, ly + lh + 0.20 * scale, gz), 0.27 * scale, 0.06 * scale, 4, mat_idx=0)
    add_sphere_at(bm, g_to_b(gx, ly + lh + 0.24 * scale, gz), 0.045 * scale, mat_idx=0)
    _link_obj(name, bm, [mats["brass"], mats["wood_walnut"], mats["bulb_glow"]], smooth=True)
    return b_to_g(p_bulb)


def add_rug(name: str, g_min_x: float, g_max_x: float, g_min_z: float, g_max_z: float,
            y_base: float, mats: dict[str, bpy.types.Material], rug_key: str = "rug_woven", fringes: bool = True) -> None:
    """Woven rug with fitted plaid/medallion UVs & braided tassel fringes along short ends."""
    add_box(name, (g_min_x, y_base, g_min_z), (g_max_x, y_base + 0.028, g_max_z),
            mats[rug_key], bevel=0.008, uv_scale=0.5, fit_top_uv=True)
    if fringes:
        bm = bmesh.new()
        steps = 11
        for side_x in (g_min_x - 0.09, g_max_x + 0.09):
            for i in range(steps):
                t = (i + 0.5) / steps
                fz = g_min_z + (g_max_z - g_min_z) * t
                add_sub_box(bm, g_to_b(side_x, y_base + 0.011, fz), Vector((0.20, 0.055, 0.018)), bevel=0.004, mat_idx=0)
        _link_obj(f"{name}_Fringes", bm, [mats["fabric_cream"]])


def add_alarm_clock(name: str, gx: float, gy: float, gz: float, mats: dict[str, bpy.types.Material], yaw: float = 0.0) -> None:
    """Charming twin-bell alarm clock grounded flush on gy."""
    r = 0.34
    rot_m = Matrix.Rotation(yaw, 4, "Z")
    base_b = g_to_b(gx, gy, gz)

    def pt(lx: float, ly: float, lz: float) -> Vector:
        # local Godot offset around base
        return base_b + rot_m @ Vector((lx, -lz, ly))

    bm = bmesh.new()
    # Two brass ball feet flush on gy (bottom at ly = 0.0)
    add_sphere_at(bm, pt(-0.20, 0.06, 0.0), 0.06, mat_idx=0)
    add_sphere_at(bm, pt(0.20, 0.06, 0.0), 0.06, mat_idx=0)
    # Round enamel body (center ly = 0.39)
    add_tube_between(bm, pt(0.0, 0.40, -0.14), pt(0.0, 0.40, 0.14), r, r, 22, mat_idx=1)
    # Brass front bezel ring
    add_tube_between(bm, pt(0.0, 0.40, 0.13), pt(0.0, 0.40, 0.165), r + 0.015, r + 0.015, 22, mat_idx=0)
    # Clock face disc with planar UVs mapped nicely
    sub = bmesh.new()
    bmesh.ops.create_circle(sub, cap_ends=True, cap_tris=False, segments=22, radius=r - 0.03)
    uv_l = sub.loops.layers.uv.verify()
    for f in sub.faces:
        f.material_index = 2
        for l in f.loops:
            l[uv_l].uv = (l.vert.co.x / ((r - 0.03) * 2.0) + 0.5, l.vert.co.y / ((r - 0.03) * 2.0) + 0.5)
    face_rot = Matrix.Rotation(math.pi * 0.5, 4, "X")
    bmesh.ops.transform(sub, matrix=Matrix.Translation(pt(0.0, 0.40, 0.168)) @ rot_m @ face_rot, verts=sub.verts)
    tmp = bpy.data.meshes.new("_tmp_clk")
    sub.to_mesh(tmp)
    sub.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)

    # Twin bells + curved stems + center hammer
    for sx in (-1, 1):
        add_tube_between(bm, pt(sx * 0.18, 0.66, 0.0), pt(sx * 0.27, 0.81, 0.0), 0.025, 0.022, 8, mat_idx=0)
        add_sphere_at(bm, pt(sx * 0.29, 0.83, 0.0), 0.135, seg=14, rings=8, mat_idx=0, scale=(1.0, 1.0, 0.78))
    add_tube_between(bm, pt(0.0, 0.72, 0.0), pt(0.0, 0.90, 0.0), 0.022, 0.020, 8, mat_idx=0)
    add_sphere_at(bm, pt(0.0, 0.91, 0.0), 0.045, mat_idx=0)
    _link_obj(name, bm, [mats["brass"], mats["fabric_coral"], mats["clock_face"]], smooth=True)


def add_pencil_cup(name: str, gx: float, gy: float, gz: float, mats: dict[str, bpy.types.Material]) -> None:
    """Ceramic cup holding 5 colorful sharpened pencils grounded flush on gy."""
    bm = bmesh.new()
    # Solid ceramic mug (slightly flared)
    add_tube_between(bm, g_to_b(gx, gy, gz), g_to_b(gx, gy + 0.56, gz), 0.22, 0.25, 18, mat_idx=0)
    # Recessed dark rim band
    add_tube_between(bm, g_to_b(gx, gy + 0.50, gz), g_to_b(gx, gy + 0.57, gz), 0.255, 0.26, 18, mat_idx=1)

    pencil_specs = [
        ((-0.07, 0.04), (-0.18, 0.12), 0.96, 2),
        ((0.06, -0.05), (0.19, -0.11), 1.02, 3),
        ((0.02, 0.07), (0.06, 0.18), 0.92, 4),
        ((-0.08, -0.06), (-0.16, -0.16), 0.88, 5),
        ((0.09, 0.03), (0.14, 0.08), 1.08, 6),
    ]
    for (bx, bz), (tx, tz), top_y, midx in pencil_specs:
        p0 = g_to_b(gx + bx, gy + 0.20, gz + bz)
        p1 = g_to_b(gx + tx, gy + top_y - 0.14, gz + tz)
        p2 = g_to_b(gx + tx * 1.06, gy + top_y, gz + tz * 1.06)
        add_tube_between(bm, p0, p1, 0.034, 0.034, 6, mat_idx=midx)
        add_tube_between(bm, p1, p2, 0.034, 0.005, 6, mat_idx=7)

    _link_obj(name, bm, [
        mats["paint_cream"], mats["brass"],
        mats["crayon_coral"], mats["crayon_teal"], mats["crayon_gold"], mats["crayon_plum"], mats["crayon_sky"],
        mats["pencil_wood"],
    ], smooth=False)


def add_crayon(name: str, gx: float, gy: float, gz: float, yaw: float, mat: bpy.types.Material,
               mats: dict[str, bpy.types.Material], length: float = 0.56) -> None:
    """Chunky hexagonal wax crayon resting flush on gy (radius = 0.052)."""
    r = 0.052
    dx, dz = math.cos(yaw), math.sin(yaw)
    p0 = g_to_b(gx - dx * length * 0.42, gy + r, gz - dz * length * 0.42)
    p1 = g_to_b(gx + dx * length * 0.34, gy + r, gz + dz * length * 0.34)
    p2 = g_to_b(gx + dx * length * 0.52, gy + r, gz + dz * length * 0.52)
    bm = bmesh.new()
    add_tube_between(bm, p0, p1, r, r, 6, mat_idx=0)
    add_tube_between(bm, p1, p2, r, 0.012, 6, mat_idx=0)
    # Paper wrapper band
    w0 = g_to_b(gx - dx * length * 0.24, gy + r, gz - dz * length * 0.24)
    w1 = g_to_b(gx + dx * length * 0.16, gy + r, gz + dz * length * 0.16)
    add_tube_between(bm, w0, w1, r + 0.006, r + 0.006, 8, mat_idx=1)
    _link_obj(name, bm, [mat, mats["masking_tape"]])


def add_cushion(
    name: str,
    g_min: tuple[float, float, float],
    g_max: tuple[float, float, float],
    fabric_mat: bpy.types.Material,
    mats: dict[str, bpy.types.Material],
    add_col: bool = True,
) -> None:
    """Plump tufted cushion with organic pillow bulge, piped border & top brass button."""
    x0, y0, z0 = g_min
    x1, y1, z1 = g_max
    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=4, use_grid_fill=True)
    # Pillow-puff shaping while keeping bottom flat on y0 and walkable flat center on y1!
    for v in bm.verts:
        nx, ny, nz = v.co.x * 2.0, v.co.y * 2.0, v.co.z * 2.0  # [-1, 1]
        r2 = nx * nx + ny * ny
        edge_round = 1.0 - 0.18 * (r2 ** 1.4)
        waist = 1.0 - 0.12 * (nz * nz)
        px = v.co.x * sx * waist
        py = v.co.y * sz * waist
        pz = v.co.z * sy * max(0.72, edge_round)
        # Keep top tufted dip very gentle for solid character footing
        if v.co.z > 0.25 and r2 < 0.08:
            pz -= 0.05 * (1.0 - r2 / 0.08) * sy
        v.co = Vector((cx + px, -cz + py, cy + pz))

    _box_uv(bm, 0.55, 0.55)
    for f in bm.faces:
        f.material_index = 0
    # Center stitched button on top
    add_tube_between(bm, g_to_b(cx, y1 - 0.04, cz), g_to_b(cx, y1 + 0.015, cz), 0.11, 0.11, 12, mat_idx=1)
    _link_obj(name, bm, [fabric_mat, mats["brass"]], smooth=True)
    if add_col:
        add_collider(f"{name}_Col-convcolonly", g_min, g_max)


def add_thread_spool(
    name: str,
    gx: float,
    gy_bot: float,
    gz: float,
    height: float,
    radius: float,
    thread_mat: bpy.types.Material,
    mats: dict[str, bpy.types.Material],
    add_col: bool = True,
) -> None:
    """Giant wooden thread spool platform grounded flush on gy_bot."""
    bm = bmesh.new()
    flange_h = 0.085
    # Bottom flange, wrapped colorful thread waist, top flange
    add_tube_between(bm, g_to_b(gx, gy_bot, gz), g_to_b(gx, gy_bot + flange_h, gz), radius, radius * 0.96, 22, mat_idx=0)
    add_tube_between(bm, g_to_b(gx, gy_bot + flange_h, gz), g_to_b(gx, gy_bot + height - flange_h, gz),
                     radius * 0.72, radius * 0.72, 22, mat_idx=1)
    add_tube_between(bm, g_to_b(gx, gy_bot + height - flange_h, gz), g_to_b(gx, gy_bot + height, gz),
                     radius * 0.96, radius, 22, mat_idx=0)
    # Recessed dark center spindle hole detail
    add_tube_between(bm, g_to_b(gx, gy_bot + height - 0.01, gz), g_to_b(gx, gy_bot + height + 0.012, gz),
                     radius * 0.22, radius * 0.22, 14, mat_idx=2)
    _link_obj(name, bm, [mats["wood_honey"], thread_mat, mats["wood_walnut"]], smooth=True)
    if add_col:
        add_cyl_collider(f"{name}_Col-convcolonly", gx, gy_bot, gy_bot + height, gz, radius, segments=14)


def add_laundry_basket(name: str, gx: float, gy: float, gz: float, mats: dict[str, bpy.types.Material], scale: float = 1.0) -> None:
    """Woven wicker laundry basket overflowing with folded colorful striped socks."""
    bm = bmesh.new()
    h = 1.15 * scale
    r_bot = 0.62 * scale
    r_top = 0.78 * scale
    add_tube_between(bm, g_to_b(gx, gy, gz), g_to_b(gx, gy + h, gz), r_bot, r_top, 18, mat_idx=0)
    # Braided thick top rim ring
    add_tube_between(bm, g_to_b(gx, gy + h - 0.07 * scale, gz), g_to_b(gx, gy + h + 0.05 * scale, gz),
                     r_top + 0.06 * scale, r_top + 0.06 * scale, 18, mat_idx=1)
    # Folded laundry mounds peeking out the top!
    add_sphere_at(bm, g_to_b(gx - 0.20 * scale, gy + h + 0.08 * scale, gz + 0.08 * scale), 0.36 * scale, mat_idx=2, scale=(1.1, 0.9, 0.72))
    add_sphere_at(bm, g_to_b(gx + 0.22 * scale, gy + h + 0.14 * scale, gz - 0.06 * scale), 0.34 * scale, mat_idx=3, scale=(1.0, 0.85, 0.76))
    add_sphere_at(bm, g_to_b(gx + 0.04 * scale, gy + h + 0.18 * scale, gz + 0.18 * scale), 0.28 * scale, mat_idx=4, scale=(1.1, 0.8, 0.68))
    _link_obj(name, bm, [mats["wicker"], mats["wood_walnut"], mats["socks_striped"], mats["fabric_coral"], mats["fabric_cream"]], smooth=True)


def add_sock_bunting(name: str, x0: float, x1: float, y_top: float, z: float, sag: float,
                     mats: dict[str, bpy.types.Material], count: int = 7) -> None:
    """Catenary clothesline with cute colorful striped socks pinned by wooden clothespins."""
    bm = bmesh.new()
    steps = 18
    pts = []
    for i in range(steps + 1):
        t = i / steps
        px = x0 + (x1 - x0) * t
        py = y_top - sag * 4.0 * t * (1.0 - t)
        pts.append(g_to_b(px, py, z))
    for a, b in zip(pts, pts[1:]):
        add_tube_between(bm, a, b, 0.018, 0.018, 6, mat_idx=0)
    for k in range(count):
        t = (k + 0.5) / count
        px = x0 + (x1 - x0) * t
        py = y_top - sag * 4.0 * t * (1.0 - t)
        # Cute clothespin
        add_sub_box(bm, g_to_b(px, py + 0.03, z + 0.03), Vector((0.065, 0.04, 0.20)), bevel=0.008, mat_idx=1)
        # Sock leg + foot
        m_idx = 2 if k % 2 == 0 else (3 if k % 3 == 0 else 4)
        add_sub_box(bm, g_to_b(px, py - 0.22, z + 0.01), Vector((0.20, 0.045, 0.42)), bevel=0.014, mat_idx=m_idx)
        add_sub_box(bm, g_to_b(px + 0.09, py - 0.39, z + 0.01), Vector((0.30, 0.045, 0.16)), bevel=0.014, mat_idx=m_idx)
    _link_obj(name, bm, [mats["cord_braid"], mats["wood_honey"], mats["socks_striped"], mats["fabric_coral"], mats["fabric_teal"]])


def add_star_fairy_lights(name: str, x0: float, x1: float, y_top: float, z: float, sag: float,
                          mats: dict[str, bpy.types.Material], count: int = 8) -> None:
    """Gentle sagging fairy-light wire with glowing origami stars along the upper diorama wall."""
    bm = bmesh.new()
    steps = 16
    pts = []
    for i in range(steps + 1):
        t = i / steps
        px = x0 + (x1 - x0) * t
        py = y_top - sag * 4.0 * t * (1.0 - t)
        pts.append(g_to_b(px, py, z))
    for a, b in zip(pts, pts[1:]):
        add_tube_between(bm, a, b, 0.014, 0.014, 6, mat_idx=0)
    for k in range(count):
        t = (k + 0.5) / count
        px = x0 + (x1 - x0) * t
        py = y_top - sag * 4.0 * t * (1.0 - t) - 0.11
        add_tube_between(bm, g_to_b(px, py + 0.11, z), g_to_b(px, py + 0.03, z), 0.01, 0.01, 6, mat_idx=0)
        # Cute 5-point-feel faceted star diamond
        add_sphere_at(bm, g_to_b(px, py - 0.02, z + 0.02), 0.085, seg=5, rings=3, mat_idx=1, scale=(1.0, 0.55, 1.0))
    _link_obj(name, bm, [mats["cord_braid"], mats["star_glow"]], smooth=False)


def add_framed_postcard(name: str, gx: float, gy: float, gz: float, w: float, h: float,
                        art_mat: bpy.types.Material, mats: dict[str, bpy.types.Material]) -> None:
    """Wooden-framed childhood drawing mounted flush against back wall."""
    frame_bm = bmesh.new()
    ft = 0.055
    add_sub_box(frame_bm, g_to_b(gx, gy + h * 0.5, gz + 0.02), Vector((w + ft * 2, 0.04, ft)), bevel=0.008, mat_idx=0)
    add_sub_box(frame_bm, g_to_b(gx, gy - h * 0.5, gz + 0.02), Vector((w + ft * 2, 0.04, ft)), bevel=0.008, mat_idx=0)
    add_sub_box(frame_bm, g_to_b(gx - w * 0.5 - ft * 0.5, gy, gz + 0.02), Vector((ft, 0.04, h)), bevel=0.008, mat_idx=0)
    add_sub_box(frame_bm, g_to_b(gx + w * 0.5 + ft * 0.5, gy, gz + 0.02), Vector((ft, 0.04, h)), bevel=0.008, mat_idx=0)
    _link_obj(f"{name}_Frame", frame_bm, [mats["wood_walnut"]])
    add_box(f"{name}_Art", (gx - w * 0.5, gy - h * 0.5, gz), (gx + w * 0.5, gy + h * 0.5, gz + 0.025),
            art_mat, bevel=0.0, fit_front_uv=True)


def add_draped_curtain(name: str, x_start: float, x_end: float, y_bot: float, y_top: float, z: float,
                       fabric_mat: bpy.types.Material, pleats: int = 5) -> None:
    """Soft sinusoidal pleated bedroom curtain hanging cleanly from y_top to y_bot."""
    bm = bmesh.new()
    cols = pleats * 4
    rows = 8
    grid = []
    for r in range(rows + 1):
        tv = r / rows
        gy = y_bot + (y_top - y_bot) * tv
        row_vs = []
        for c in range(cols + 1):
            tu = c / cols
            gx = x_start + (x_end - x_start) * tu
            wave = math.sin(tu * pleats * math.pi * 2.0) * 0.14 * (1.0 - 0.35 * tv)
            gz = z + 0.18 + wave
            row_vs.append(bm.verts.new(g_to_b(gx, gy, gz)))
        grid.append(row_vs)
    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 0
    _box_uv(bm, 0.65, 0.65)
    _link_obj(name, bm, [fabric_mat], smooth=True)


def add_bedroom_window(
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z_wall: float,
    mats: dict[str, bpy.types.Material],
) -> None:
    """Real recessed slatted moonlit window with mullions, deep sill, glowing night sky & curtains."""
    # Night sky pane recessed neatly behind wall plane
    add_box(f"{name}_SkyPane", (x0 - 0.05, y0 - 0.05, z_wall - 0.34), (x1 + 0.05, y1 + 0.05, z_wall - 0.25),
            mats["window_night"], bevel=0.0, fit_front_uv=True)

    # Thick cream-painted wooden casing, sill & cross mullions
    bm = bmesh.new()
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    w, h = x1 - x0, y1 - y0
    ft = 0.14
    add_sub_box(bm, g_to_b(cx, y1 + ft * 0.4, z_wall - 0.08), Vector((w + ft * 2.2, 0.32, ft)), bevel=0.015, mat_idx=0)
    add_sub_box(bm, g_to_b(cx, y0 - 0.04, z_wall + 0.04), Vector((w + ft * 1.4, 0.44, 0.14)), bevel=0.02, mat_idx=0)
    add_sub_box(bm, g_to_b(x0 - ft * 0.4, cy, z_wall - 0.08), Vector((ft, 0.32, h + ft)), bevel=0.015, mat_idx=0)
    add_sub_box(bm, g_to_b(x1 + ft * 0.4, cy, z_wall - 0.08), Vector((ft, 0.32, h + ft)), bevel=0.015, mat_idx=0)
    # Cross mullions dividing window into 4 cozy panes
    add_sub_box(bm, g_to_b(cx, cy, z_wall - 0.18), Vector((0.09, 0.10, h)), bevel=0.01, mat_idx=0)
    add_sub_box(bm, g_to_b(cx, cy + 0.08, z_wall - 0.18), Vector((w, 0.10, 0.09)), bevel=0.01, mat_idx=0)
    # Curtain rod + brass finials above window
    add_tube_between(bm, g_to_b(x0 - 0.95, y1 + 0.28, z_wall + 0.14), g_to_b(x1 + 0.95, y1 + 0.28, z_wall + 0.14),
                     0.042, 0.042, 12, mat_idx=1)
    add_sphere_at(bm, g_to_b(x0 - 1.00, y1 + 0.28, z_wall + 0.14), 0.08, mat_idx=1)
    add_sphere_at(bm, g_to_b(x1 + 1.00, y1 + 0.28, z_wall + 0.14), 0.08, mat_idx=1)
    _link_obj(f"{name}_Frame", bm, [mats["fabric_cream"], mats["brass"]])

    # Pleated side curtains flanking window
    add_draped_curtain(f"{name}_CurtainL", x0 - 0.92, x0 + 0.16, 0.0, y1 + 0.26, z_wall + 0.02, mats["fabric_indigo"], pleats=4)
    add_draped_curtain(f"{name}_CurtainR", x1 - 0.16, x1 + 0.92, 0.0, y1 + 0.26, z_wall + 0.02, mats["fabric_indigo"], pleats=4)


def add_giant_chair(
    name: str,
    gx: float,
    gy: float,
    gz: float,
    mats: dict[str, bpy.types.Material],
    seat_w: float = 2.25,
    seat_d: float = 1.40,
    seat_y: float = 1.15,
    back_h: float = 1.85,
) -> None:
    """Nostalgic Little-Nightmares-scale giant wooden bedroom chair grounded flush on gy."""
    bm = bmesh.new()
    leg_t = 0.16
    hw = seat_w * 0.5 - 0.16
    hd = seat_d * 0.5 - 0.15

    # Front legs stop cleanly beneath seat
    for sx in (-1, 1):
        add_sub_box(bm, g_to_b(gx + sx * hw, gy + seat_y * 0.5, gz + hd), Vector((leg_t, leg_t, seat_y)), bevel=0.02, mat_idx=0)
    # Back tall posts continue upward into arched backrest
    for sx in (-1, 1):
        total_h = seat_y + back_h
        add_sub_box(bm, g_to_b(gx + sx * hw, gy + total_h * 0.5, gz - hd), Vector((leg_t, leg_t, total_h)), bevel=0.022, mat_idx=0)
        add_sphere_at(bm, g_to_b(gx + sx * hw, gy + total_h + 0.06, gz - hd), 0.11, mat_idx=1)

    # Horizontal stretcher rails
    add_sub_box(bm, g_to_b(gx, gy + 0.36, gz + hd), Vector((hw * 2.0, 0.075, 0.085)), bevel=0.012, mat_idx=0)
    add_sub_box(bm, g_to_b(gx, gy + 0.36, gz - hd), Vector((hw * 2.0, 0.075, 0.085)), bevel=0.012, mat_idx=0)
    for sx in (-1, 1):
        add_sub_box(bm, g_to_b(gx + sx * hw, gy + 0.36, gz), Vector((0.075, hd * 2.0, 0.085)), bevel=0.012, mat_idx=0)

    # Planked beveled seat flush at seat_y
    seat_t = 0.14
    add_sub_box(bm, g_to_b(gx, gy + seat_y - seat_t * 0.5, gz), Vector((seat_w, seat_d, seat_t)), bevel=0.03, mat_idx=0)
    # Cozy folded cream/ochre knit throw draped softly across one corner of the chair!
    add_sub_box(bm, g_to_b(gx + 0.38, gy + seat_y + 0.05, gz + 0.12), Vector((0.95, 0.88, 0.10)),
                bevel=0.04, rot_euler=Euler((0.0, 0.0, 0.14)), mat_idx=2)

    # Arched backrest top rail + mid rail + vertical wooden slats
    add_sub_box(bm, g_to_b(gx, gy + seat_y + back_h - 0.16, gz - hd), Vector((seat_w - 0.10, 0.13, 0.24)), bevel=0.025, mat_idx=0)
    add_sub_box(bm, g_to_b(gx, gy + seat_y + 0.42, gz - hd), Vector((hw * 2.0, 0.10, 0.10)), bevel=0.015, mat_idx=0)
    for i in range(-2, 3):
        sx_pos = i * 0.36
        add_sub_box(bm, g_to_b(gx + sx_pos, gy + seat_y + (back_h - 0.14) * 0.5 + 0.18, gz - hd),
                    Vector((0.095, 0.07, back_h - 0.55)), bevel=0.012, mat_idx=0)
    _link_obj(name, bm, [mats["wood_walnut"], mats["brass"], mats["fabric_ochre"]])


def add_exit_bookmark_mat(name: str, gx: float, gy: float, gz: float, mats: dict[str, bpy.types.Material]) -> None:
    """Subtle brass & paper ribbon mat grounding the Exit_Bookmark_Anchor."""
    bm = bmesh.new()
    add_sub_box(bm, g_to_b(gx, gy + 0.012, gz), Vector((0.86, 0.56, 0.024)), bevel=0.008, mat_idx=0)
    add_sub_box(bm, g_to_b(gx, gy + 0.018, gz), Vector((0.72, 0.40, 0.020)), bevel=0.005, mat_idx=1)
    # Notched paper ribbon tails visually hint "exit bookmark"
    add_tube_between(bm, g_to_b(gx - 0.34, gy + 0.02, gz - 0.24), g_to_b(gx - 0.34, gy + 0.02, gz + 0.24), 0.025, 0.025, 8, mat_idx=2)
    add_tube_between(bm, g_to_b(gx + 0.34, gy + 0.02, gz - 0.24), g_to_b(gx + 0.34, gy + 0.02, gz + 0.24), 0.025, 0.025, 8, mat_idx=2)
    _link_obj(name, bm, [mats["fabric_cream"], mats["fabric_ochre"], mats["brass"]])


def add_ruler_prop(name: str, p_low_g: tuple[float, float, float], p_high_g: tuple[float, float, float],
                   width: float, mats: dict[str, bpy.types.Material]) -> None:
    """Beveled wooden school ruler resting flush between two points."""
    a = g_to_b(*p_low_g)
    b = g_to_b(*p_high_g)
    vec = b - a
    length = vec.length
    mid = (a + b) * 0.5
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((length, width, 0.045, 1.0)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.008, offset_type="OFFSET", segments=1,
                    profile=0.5, affect="EDGES", clamp_overlap=True)
    _planar_fit_uv(bm, (0.0, 0.0, 1.0), "x", "y")
    quat = Vector((1.0, 0.0, 0.0)).rotation_difference(vec.normalized())
    bmesh.ops.transform(bm, matrix=Matrix.Translation(mid) @ quat.to_matrix().to_4x4(), verts=bm.verts)
    _link_obj(name, bm, [mats["ruler"]])


# ---------------------------------------------------------------------------
# Camera verification, preview render & glTF export
# ---------------------------------------------------------------------------

def setup_preview_and_render(
    room_slug: str,
    cam_g: tuple[float, float, float],
    look_g: tuple[float, float, float],
    fov_deg: float,
    bulb_positions_g: list[tuple[float, float, float]],
    moon_energy: float = 1.6,
    bulb_energy: float = 180.0,
    ambient_rgb: tuple[float, float, float] = (0.14, 0.16, 0.28),
    required_ndc_anchors: list[str] | None = None,
) -> Path:
    """Set up Blender EEVEE warm-vs-indigo preview, verify frustum NDC, and render PNG."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    # Soft indigo bedtime world background (never #000000)
    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    wnt = world.node_tree
    bg = wnt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (*ambient_rgb, 1.0)
        bg.inputs["Strength"].default_value = 0.95

    # Camera matching Godot DioramaCamera FOV (vertical FOV!)
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens_unit = "FOV"
    cam_data.sensor_fit = "HORIZONTAL"
    # Convert vertical FOV (Godot) to horizontal FOV (Blender) for 16:9
    aspect = 16.0 / 9.0
    v_fov = math.radians(fov_deg)
    h_fov = 2.0 * math.atan(math.tan(v_fov * 0.5) * aspect)
    cam_data.angle = h_fov
    cam_data.clip_start = 0.2
    cam_data.clip_end = 80.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_pos = g_to_b(*cam_g)
    look_pos = g_to_b(*look_g)
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (look_pos - cam_pos).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    # Soft moonlight key (balanced so warm amber desk lamps truly shine!)
    sun_d = bpy.data.lights.new("PreviewMoon", type="SUN")
    sun_d.energy = moon_energy * 0.52
    sun_d.color = (0.72, 0.78, 1.0)
    sun_o = bpy.data.objects.new("PreviewMoon", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(48), math.radians(-18), math.radians(32)))

    # Subtle front fill so craft textures read warmly in shadow corners
    fill_d = bpy.data.lights.new("PreviewFill", type="AREA")
    fill_d.energy = 38.0
    fill_d.size = 7.5
    fill_d.color = (0.82, 0.84, 0.96)
    fill_o = bpy.data.objects.new("PreviewFill", fill_d)
    bpy.context.collection.objects.link(fill_o)
    fill_o.location = g_to_b(0.0, 5.2, 8.2)
    fill_o.rotation_euler = (look_pos - fill_o.location).to_track_quat("-Z", "Y").to_euler()

    # Warm amber point lights at every lamp/lantern bulb!
    temp_objs = [cam_obj, sun_o, fill_o]
    for i, bp in enumerate(bulb_positions_g):
        ld = bpy.data.lights.new(f"PreviewBulb_{i}", type="POINT")
        ld.energy = bulb_energy * 1.45
        ld.color = (1.0, 0.80, 0.44)
        ld.shadow_soft_size = 0.25
        lo = bpy.data.objects.new(f"PreviewBulb_{i}", ld)
        bpy.context.collection.objects.link(lo)
        lo.location = g_to_b(*bp)
        temp_objs.append(lo)

    # Hide -convcolonly colliders from preview render!
    hidden_cols = []
    for obj in bpy.data.objects:
        if obj.name.endswith("-convcolonly"):
            obj.hide_render = True
            hidden_cols.append(obj)

    bpy.context.view_layer.update()

    # Project anchors into camera NDC [-1, 1] and report!
    from bpy_extras.object_utils import world_to_camera_view
    checks = required_ndc_anchors or [o.name for o in bpy.data.objects if o.type == "EMPTY" and "Camera" not in o.name]
    print(f"\n[{room_slug}] Frustum NDC check (FOV_v={fov_deg} deg):")
    for aname in sorted(checks):
        ao = bpy.data.objects.get(aname)
        if ao is None:
            continue
        p = world_to_camera_view(scene, cam_obj, ao.location)
        status = "OK" if (0.04 <= p.x <= 0.96 and 0.04 <= p.y <= 0.96 and p.z > 0) else "WARN_EDGE"
        print(f"  {aname:24s} -> screen=({p.x:.3f}, {p.y:.3f}) depth={p.z:.2f} [{status}]")

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out_png = PREVIEW_DIR / f"preview_{room_slug}.png"
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"[{room_slug}] Rendered preview: {out_png}")

    # Remove temporary preview camera/lights so exported GLB stays super clean
    for obj in temp_objs:
        bpy.data.objects.remove(obj, do_unlink=True)
    for obj in hidden_cols:
        obj.hide_render = False
    return out_png


def export_room_glb(out_glb: Path) -> None:
    """Apply transforms safely and export GLB with embedded textures."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.select_set(True)
    if bpy.context.selected_objects:
        bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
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
    print(f"Exported GLB: {out_glb} ({out_glb.stat().st_size} bytes)")

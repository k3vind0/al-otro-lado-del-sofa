"""Build two seamless dark-atmospheric subterranean 3D worlds in Blender 5.3.

Outputs:
  - assets/models/worlds/lobby_refugio.glb
  - assets/models/worlds/cap1_mazmorra.glb
And (with --previews):
  - preview_lobby.png
  - preview_r2_antorchas.png
  - preview_r3_cristales.png
  - preview_r5_puente.png
  - preview_r6_santuario.png

Usage:
  blender --background --python blender/build_worlds.py -- --previews
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = ROOT / "assets" / "textures"
OUT_WORLDS = ROOT / "assets" / "models" / "worlds"
DEFAULT_PREVIEW_DIR = Path(
    r"C:\Users\LENOVO\.gemini\antigravity\brain\9ad18fb8-6aba-4e07-8ec3-84fce64558bf"
)


def g_to_b(gx: float, gy: float, gz: float) -> Vector:
    """Godot Y-up (gx, gy, gz) -> Blender Z-up (gx, -gz, gy)."""
    return Vector((gx, -gz, gy))


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Remove any default objects
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def make_collection(name: str, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


# ---------------------------------------------------------------------------
# Materials (Blender 5.3 compatible — NEVER use deprecated mat.use_nodes)
# ---------------------------------------------------------------------------

_IMAGE_CACHE: dict[str, bpy.types.Image] = {}


def load_image(filename: str, colorspace: str = "sRGB") -> bpy.types.Image:
    key = f"{filename}:{colorspace}"
    if key in _IMAGE_CACHE:
        return _IMAGE_CACHE[key]
    path = TEX_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing texture: {path}. Run blender/world_textures.py first.")
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    _IMAGE_CACHE[key] = img
    return img


def make_pbr_mat(
    name: str,
    albedo_file: str | None = None,
    rough_file: str | None = None,
    normal_file: str | None = None,
    emit_file: str | None = None,
    base_color=(0.3, 0.3, 0.35, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.78,
    normal_strength: float = 1.0,
    emit_color=None,
    emit_strength: float = 0.0,
    tint=None,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    if albedo_file:
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = load_image(albedo_file, "sRGB")
        tex.location = (-360, 240)
        if tint is not None:
            mix = nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (tint[0], tint[1], tint[2], 1.0)
            mix.location = (-90, 240)
            links.new(tex.outputs["Color"], mix.inputs[6])
            links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if rough_file:
        tex_r = nodes.new("ShaderNodeTexImage")
        tex_r.image = load_image(rough_file, "Non-Color")
        tex_r.location = (-360, -20)
        links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_file:
        tex_n = nodes.new("ShaderNodeTexImage")
        tex_n.image = load_image(normal_file, "Non-Color")
        tex_n.location = (-380, -300)
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-100, -300)
        links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if emit_file and emit_strength > 0.0:
        tex_e = nodes.new("ShaderNodeTexImage")
        tex_e.image = load_image(emit_file, "sRGB")
        tex_e.location = (-360, -560)
        links.new(tex_e.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    elif emit_color is not None and emit_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emit_color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength

    return mat


def build_materials() -> dict[str, bpy.types.Material]:
    _IMAGE_CACHE.clear()
    return {
        "flagstone": make_pbr_mat(
            "M_Flagstone",
            "world_flagstone_albedo.png",
            "world_flagstone_rough.png",
            "world_flagstone_normal.png",
            normal_strength=1.15,
        ),
        "dungeon_stone": make_pbr_mat(
            "M_DungeonStone",
            "world_dungeon_stone_albedo.png",
            "world_dungeon_stone_rough.png",
            "world_dungeon_stone_normal.png",
            normal_strength=1.25,
        ),
        "basalt": make_pbr_mat(
            "M_BasaltRock",
            "world_basalt_rock_albedo.png",
            "world_basalt_rock_rough.png",
            "world_basalt_rock_normal.png",
            normal_strength=1.35,
        ),
        "basalt_dark": make_pbr_mat(
            "M_BasaltAbyss",
            "world_basalt_rock_albedo.png",
            "world_basalt_rock_rough.png",
            "world_basalt_rock_normal.png",
            normal_strength=1.0,
            tint=(0.55, 0.58, 0.68),
        ),
        "mossy_stone": make_pbr_mat(
            "M_MossyStone",
            "world_mossy_stone_albedo.png",
            "world_mossy_stone_rough.png",
            "world_mossy_stone_normal.png",
            normal_strength=1.1,
        ),
        "stone_trim": make_pbr_mat(
            "M_StoneTrim",
            "world_stone_trim_albedo.png",
            "world_stone_trim_rough.png",
            "world_stone_trim_normal.png",
            normal_strength=1.0,
        ),
        "timber": make_pbr_mat(
            "M_DarkTimber",
            "world_dark_timber_albedo.png",
            "world_dark_timber_rough.png",
            "world_dark_timber_normal.png",
            normal_strength=0.95,
        ),
        "iron": make_pbr_mat(
            "M_ForgedIron",
            "world_forged_iron_albedo.png",
            "world_forged_iron_rough.png",
            "world_forged_iron_normal.png",
            metallic=0.82,
            normal_strength=0.85,
        ),
        "brass": make_pbr_mat(
            "M_AgedBrass",
            base_color=(0.46, 0.31, 0.14, 1.0),
            metallic=0.88,
            roughness=0.38,
        ),
        "crystal_teal": make_pbr_mat(
            "M_CrystalTeal",
            "world_crystal_teal_albedo.png",
            emit_file="world_crystal_teal_emit.png",
            roughness=0.16,
            emit_strength=0.82,
        ),
        "crystal_amber": make_pbr_mat(
            "M_CrystalAmber",
            "world_crystal_amber_albedo.png",
            emit_file="world_crystal_amber_emit.png",
            roughness=0.18,
            emit_strength=0.78,
        ),
        "crystal_violet": make_pbr_mat(
            "M_CrystalViolet",
            "world_crystal_violet_albedo.png",
            emit_file="world_crystal_violet_emit.png",
            roughness=0.16,
            emit_strength=0.80,
        ),
        "ember": make_pbr_mat(
            "M_ForgeEmber",
            "world_forge_ember_albedo.png",
            emit_file="world_forge_ember_emit.png",
            roughness=0.62,
            emit_strength=2.1,
        ),
        "flame": make_pbr_mat(
            "M_TorchFlame",
            base_color=(1.0, 0.36, 0.04, 1.0),
            roughness=0.45,
            emit_color=(1.0, 0.38, 0.04),
            emit_strength=2.2,
        ),
        "rune_gate": make_pbr_mat(
            "M_RuneGate",
            "world_portal_rune_albedo.png",
            emit_file="world_portal_rune_emit.png",
            roughness=0.22,
            emit_strength=1.35,
        ),
        "rune_violet": make_pbr_mat(
            "M_RuneViolet",
            base_color=(0.20, 0.10, 0.38, 1.0),
            roughness=0.28,
            emit_color=(0.52, 0.26, 0.96),
            emit_strength=1.35,
        ),
        "rune_gold": make_pbr_mat(
            "M_RuneGold",
            base_color=(0.52, 0.32, 0.08, 1.0),
            metallic=0.62,
            roughness=0.35,
            emit_color=(0.98, 0.56, 0.10),
            emit_strength=1.15,
        ),
        "rune_crimson": make_pbr_mat(
            "M_RuneCrimson",
            base_color=(0.38, 0.08, 0.10, 1.0),
            roughness=0.32,
            emit_color=(0.88, 0.16, 0.14),
            emit_strength=1.15,
        ),
        "void_sigil": make_pbr_mat(
            "M_VoidSigil",
            "world_void_sigil_albedo.png",
            emit_file="world_void_sigil_emit.png",
            roughness=0.40,
            emit_strength=1.45,
        ),
        "chasm_mist": make_pbr_mat(
            "M_ChasmMist",
            "world_chasm_mist_albedo.png",
            emit_file="world_chasm_mist_emit.png",
            roughness=0.92,
            emit_strength=1.35,
        ),
        "carpet_crimson": make_pbr_mat(
            "M_CarpetCrimson",
            "world_carpet_crimson_albedo.png",
            "world_carpet_crimson_rough.png",
            "world_carpet_crimson_normal.png",
            normal_strength=1.0,
        ),
        "banner_cloth": make_pbr_mat(
            "M_BannerCloth",
            "world_banner_cloth_albedo.png",
            "world_banner_cloth_rough.png",
            "world_banner_cloth_normal.png",
            normal_strength=0.9,
        ),
        "stone_carved": make_pbr_mat(
            "M_StoneCarved",
            "world_stone_carved_albedo.png",
            "world_stone_carved_rough.png",
            "world_stone_carved_normal.png",
            normal_strength=1.2,
        ),
        "collider": make_pbr_mat(
            "M_Collider",
            base_color=(0.15, 0.85, 0.35, 1.0),
            roughness=1.0,
        ),
    }


# ---------------------------------------------------------------------------
# Geometry batcher (bmesh helpers with world-space box UVs!)
# ---------------------------------------------------------------------------


class MeshBuilder:
    """Builds a single clean UV-mapped mesh object per material for low draw calls."""

    def __init__(self, name: str, mat: bpy.types.Material, col) -> None:
        self.name = name
        self.mat = mat
        self.col = col
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def _apply_box_uv(self, faces, uv_scale: float = 0.28) -> None:
        for f in faces:
            if not f.is_valid:
                continue
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * uv_scale, co.y * uv_scale
                elif ax >= ay:
                    u, v = co.y * uv_scale, co.z * uv_scale
                else:
                    u, v = co.x * uv_scale, co.z * uv_scale
                loop[self.uv_layer].uv = (u, v)

    def add_box_g(
        self,
        gx0: float,
        gx1: float,
        gy0: float,
        gy1: float,
        gz0: float,
        gz1: float,
        uv_scale: float = 0.28,
        bevel: float = 0.0,
    ) -> None:
        """Axis-aligned box specified in Godot Y-up min/max coordinates."""
        cx = (gx0 + gx1) * 0.5
        cy = (gy0 + gy1) * 0.5
        cz = (gz0 + gz1) * 0.5
        sx = abs(gx1 - gx0)
        sy = abs(gy1 - gy0)
        sz = abs(gz1 - gz0)
        if sx < 1e-4 or sy < 1e-4 or sz < 1e-4:
            return
        center = g_to_b(cx, cy, cz)
        mat = Matrix.Translation(center) @ Matrix.Diagonal((sx, sz, sy, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        if bevel > 0.0:
            edges = list({e for v in verts for e in v.link_edges})
            bres = bmesh.ops.bevel(
                self.bm,
                geom=edges,
                offset=bevel,
                segments=1,
                affect="EDGES",
                clamp_overlap=True,
            )
            extra = {f for v in bres["verts"] if v.is_valid for f in v.link_faces}
            faces = [f for f in set(faces) | set(bres["faces"]) | extra if f.is_valid]
        self.bm.normal_update()
        self._apply_box_uv(faces, uv_scale)

    def add_rot_box_g(
        self,
        center_g: tuple[float, float, float],
        size_g: tuple[float, float, float],
        rot_y_deg: float = 0.0,
        rot_x_deg: float = 0.0,
        rot_z_deg: float = 0.0,
        uv_scale: float = 0.28,
    ) -> None:
        """Oriented box (center & size in Godot axes, Euler applied in Godot axes)."""
        sx, sy, sz = size_g
        eul_b = Euler((math.radians(rot_x_deg), math.radians(-rot_z_deg), math.radians(rot_y_deg)), "XYZ")
        mat = Matrix.Translation(g_to_b(*center_g)) @ eul_b.to_matrix().to_4x4() @ Matrix.Diagonal((sx, sz, sy, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=mat)
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        self.bm.normal_update()
        self._apply_box_uv(faces, uv_scale)

    def add_cyl_g(
        self,
        center_g: tuple[float, float, float],
        r_bottom: float,
        r_top: float,
        height: float,
        segments: int = 8,
        rot_y_deg: float = 0.0,
        rot_x_deg: float = 0.0,
        rot_z_deg: float = 0.0,
        uv_scale: float = 0.32,
        cap: bool = True,
    ) -> None:
        eul_b = Euler((math.radians(rot_x_deg), math.radians(-rot_z_deg), math.radians(rot_y_deg)), "XYZ")
        mat = Matrix.Translation(g_to_b(*center_g)) @ eul_b.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=cap,
            cap_tris=False,
            segments=segments,
            radius1=r_bottom,
            radius2=r_top,
            depth=height,
            matrix=mat,
        )
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        self.bm.normal_update()
        self._apply_box_uv(faces, uv_scale)

    def add_rock_g(
        self,
        center_g: tuple[float, float, float],
        scale_g: tuple[float, float, float],
        seed: int,
        subdiv: int = 2,
        crag: float = 0.34,
        rot_y_deg: float = 0.0,
        uv_scale: float = 0.16,
    ) -> None:
        """Jagged faceted basalt rock crag seated cleanly."""
        rng = random.Random(seed)
        # Use low-subdiv icosphere with ridged planar cuts for sharp cave rock!
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=1.0)
        verts = res["verts"]
        # Pick 3 deterministic cleavage directions
        axes = [Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.8, 0.8))).normalized() for _ in range(3)]
        phases = [rng.uniform(0, math.tau) for _ in range(3)]
        for v in verts:
            p = v.co.copy()
            # Stratified crag displacement
            n1 = math.sin(p.dot(axes[0]) * 3.1 + phases[0]) * 0.5 + 0.5
            n2 = math.sin(p.dot(axes[1]) * 4.7 + phases[1]) * 0.5 + 0.5
            n3 = abs(math.sin(p.dot(axes[2]) * 2.5 + phases[2]))
            disp = 1.0 + (n1 * 0.55 + n2 * 0.30 - n3 * 0.45 - 0.15) * crag
            disp *= rng.uniform(0.88, 1.12)
            # Flatten bottom slightly so rock sits solid
            if p.z < -0.45:
                p.z = -0.45 + (p.z + 0.45) * 0.3
            # Taper upper peak slightly for jagged silhouette
            if p.z > 0.25:
                taper = 1.0 - (p.z - 0.25) * 0.35
                p.x *= taper
                p.y *= taper
            v.co = p * disp
        sx, sy, sz = scale_g
        eul_b = Euler((0.0, 0.0, math.radians(rot_y_deg)), "XYZ")
        mat = Matrix.Translation(g_to_b(*center_g)) @ eul_b.to_matrix().to_4x4() @ Matrix.Diagonal((sx, sz, sy, 1.0))
        bmesh.ops.transform(self.bm, matrix=mat, verts=verts)
        faces = list({f for v in verts for f in v.link_faces})
        self.bm.normal_update()
        self._apply_box_uv(faces, uv_scale)

    def add_crystal_g(
        self,
        base_g: tuple[float, float, float],
        height: float,
        radius: float,
        tilt_x_deg: float = 0.0,
        tilt_z_deg: float = 0.0,
        yaw_deg: float = 0.0,
    ) -> None:
        """Tapered hexagonal faceted cave crystal shard anchored at base_g."""
        eul = Euler((math.radians(tilt_x_deg), math.radians(-tilt_z_deg), math.radians(yaw_deg)), "XYZ")
        rot_m = eul.to_matrix().to_4x4()
        base_b = g_to_b(*base_g)
        segs = 6
        h_body = height * 0.72
        verts_bot = []
        verts_mid = []
        for i in range(segs):
            a = i * math.tau / segs
            v0 = Vector((math.cos(a) * radius * 0.85, math.sin(a) * radius * 0.85, -0.05))
            v1 = Vector((math.cos(a) * radius * 1.05, math.sin(a) * radius * 1.05, h_body))
            verts_bot.append(self.bm.verts.new(base_b + (rot_m @ v0)))
            verts_mid.append(self.bm.verts.new(base_b + (rot_m @ v1)))
        tip = self.bm.verts.new(base_b + (rot_m @ Vector((0.0, 0.0, height))))
        new_faces = []
        for i in range(segs):
            j = (i + 1) % segs
            new_faces.append(self.bm.faces.new((verts_bot[i], verts_bot[j], verts_mid[j], verts_mid[i])))
            new_faces.append(self.bm.faces.new((verts_mid[i], verts_mid[j], tip)))
        new_faces.append(self.bm.faces.new(list(reversed(verts_bot))))
        self.bm.normal_update()
        self._apply_box_uv(new_faces, uv_scale=0.55)

    def add_planar_disc_uv01_g(
        self,
        center_g: tuple[float, float, float],
        radius: float,
        segments: int = 32,
    ) -> None:
        """Horizontal upward-facing disc with exact 0..1 UVs (for Boss Void Sigil)."""
        cb = g_to_b(*center_g)
        c_vert = self.bm.verts.new(cb)
        ring = []
        for i in range(segments):
            a = i * math.tau / segments
            ring.append(self.bm.verts.new(cb + Vector((math.cos(a) * radius, math.sin(a) * radius, 0.0))))
        faces = []
        for i in range(segments):
            j = (i + 1) % segments
            f = self.bm.faces.new((c_vert, ring[i], ring[j]))
            faces.append(f)
            for loop in f.loops:
                d = loop.vert.co - cb
                u = 0.5 + d.x / (radius * 2.0)
                v = 0.5 + d.y / (radius * 2.0)
                loop[self.uv_layer].uv = (u, v)
        self.bm.normal_update()

    def add_ring_g(
        self,
        center_g: tuple[float, float, float],
        r_inner: float,
        r_outer: float,
        height: float,
        segments: int = 16,
        uv_scale: float = 0.5,
    ) -> None:
        """Hollow beveled stone/rune ring (for hero pedestals & altar inlays)."""
        cb = g_to_b(*center_g)
        z0 = cb.z - height * 0.5
        z1 = cb.z + height * 0.5
        vi0, vo0, vi1, vo1 = [], [], [], []
        for i in range(segments):
            a = i * math.tau / segments
            ca, sa = math.cos(a), math.sin(a)
            vi0.append(self.bm.verts.new(Vector((cb.x + ca * r_inner, cb.y + sa * r_inner, z0))))
            vo0.append(self.bm.verts.new(Vector((cb.x + ca * r_outer, cb.y + sa * r_outer, z0))))
            vi1.append(self.bm.verts.new(Vector((cb.x + ca * r_inner, cb.y + sa * r_inner, z1))))
            vo1.append(self.bm.verts.new(Vector((cb.x + ca * r_outer, cb.y + sa * r_outer, z1))))
        faces = []
        for i in range(segments):
            j = (i + 1) % segments
            faces.append(self.bm.faces.new((vi1[i], vo1[i], vo1[j], vi1[j])))
            faces.append(self.bm.faces.new((vo0[i], vo0[j], vo1[j], vo1[i])))
            faces.append(self.bm.faces.new((vi1[i], vi1[j], vi0[j], vi0[i])))
        self.bm.normal_update()
        self._apply_box_uv(faces, uv_scale)

    def add_vertical_quad_uv01_g(
        self,
        gx0: float,
        gx1: float,
        gy0: float,
        gy1: float,
        gz: float,
    ) -> None:
        """Vertical portal veil mapped cleanly 0..1 (no tiling seams!)."""
        # Front face facing +Z (toward South/camera)
        v0 = self.bm.verts.new(g_to_b(gx0, gy0, gz))
        v1 = self.bm.verts.new(g_to_b(gx1, gy0, gz))
        v2 = self.bm.verts.new(g_to_b(gx1, gy1, gz))
        v3 = self.bm.verts.new(g_to_b(gx0, gy1, gz))
        f = self.bm.faces.new((v0, v1, v2, v3))
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv_layer].uv = uv
        self.bm.normal_update()

    def add_floor_quad_g(
        self,
        gx0: float,
        gx1: float,
        gz0: float,
        gz1: float,
        gy: float = 0.0,
        uv_scale: float = 0.28,
    ) -> None:
        """Single crisp flat upward-facing quad at Godot height gy (minimal tris, exact UVs)."""
        v0 = self.bm.verts.new(g_to_b(gx0, gy, gz1))
        v1 = self.bm.verts.new(g_to_b(gx1, gy, gz1))
        v2 = self.bm.verts.new(g_to_b(gx1, gy, gz0))
        v3 = self.bm.verts.new(g_to_b(gx0, gy, gz0))
        f = self.bm.faces.new((v0, v1, v2, v3))
        self.bm.normal_update()
        self._apply_box_uv([f], uv_scale)

    def finalize(self) -> bpy.types.Object | None:
        if len(self.bm.faces) == 0:
            self.bm.free()
            return None
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.materials.append(self.mat)
        obj = bpy.data.objects.new(self.name, mesh)
        link_obj(obj, self.col)
        return obj


def add_collider_box(col, mat, name: str, gx0: float, gx1: float, gy0: float, gy1: float, gz0: float, gz1: float) -> bpy.types.Object:
    """Create a strict convex box collider ending in -convcolonly for Godot 4."""
    full_name = name if name.endswith("-convcolonly") else f"{name}-convcolonly"
    mb = MeshBuilder(full_name, mat, col)
    mb.add_box_g(gx0, gx1, gy0, gy1, gz0, gz1, uv_scale=0.25)
    obj = mb.finalize()
    obj.hide_render = True
    return obj


def add_anchor(col, name: str, gx: float, gy: float, gz: float) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 0.45
    emp.location = g_to_b(gx, gy, gz)
    link_obj(emp, col)
    return emp


# ---------------------------------------------------------------------------
# Reusable Architectural & Prop Builders
# ---------------------------------------------------------------------------


def build_archway_g(
    builders: dict[str, MeshBuilder],
    col_col,
    col_mat,
    name: str,
    cx: float,
    cz: float,
    width: float = 4.4,
    height: float = 4.2,
    depth: float = 1.6,
    axis: str = "Z",  # "Z" means opening passes along Z (wall runs along X)
    add_colliders: bool = True,
    with_chains: bool = True,
) -> None:
    """Gothic stone archway with voussoir segments, keystone & flanking piers."""
    trim = builders["stone_trim"]
    iron = builders["iron"]
    half_w = width * 0.5
    jamb_w = 0.85
    jamb_h = height * 0.60
    arch_r = half_w + jamb_w * 0.35

    if axis == "Z":
        # Jamb piers left & right
        for sgn in (-1.0, 1.0):
            jx0 = cx + sgn * half_w if sgn > 0 else cx - half_w - jamb_w
            jx1 = jx0 + jamb_w
            trim.add_box_g(jx0, jx1, 0.0, jamb_h, cz - depth * 0.5, cz + depth * 0.5, uv_scale=0.35, bevel=0.05)
            # Base plinth & capital
            trim.add_box_g(jx0 - 0.14, jx1 + 0.14, 0.0, 0.42, cz - depth * 0.58, cz + depth * 0.58, uv_scale=0.35)
            trim.add_box_g(jx0 - 0.16, jx1 + 0.16, jamb_h - 0.25, jamb_h + 0.14, cz - depth * 0.60, cz + depth * 0.60, uv_scale=0.35)
            if add_colliders:
                add_collider_box(col_col, col_mat, f"Col_{name}_Jamb_{'R' if sgn > 0 else 'L'}", jx0, jx1, 0.0, height + 1.0, cz - depth * 0.5, cz + depth * 0.5)

        # Curved voussoir arch (9 segments)
        segs = 9
        for i in range(segs):
            a = math.pi * (i + 0.5) / segs
            px = cx + math.cos(a) * (half_w + 0.34)
            py = jamb_h + math.sin(a) * (height - jamb_h)
            is_key = i == segs // 2
            bw = 0.92 if is_key else 0.78
            bh = 0.96 if is_key else 0.66
            bd = depth + (0.28 if is_key else 0.10)
            rot_z = math.degrees(a) - 90.0
            trim.add_rot_box_g((px, py, cz), (bw, bh, bd), rot_z_deg=rot_z, uv_scale=0.40)

        # Upper lintel header tying into cave cliff
        builders["dungeon_stone"].add_box_g(
            cx - half_w - jamb_w - 0.4,
            cx + half_w + jamb_w + 0.4,
            height + 0.35,
            height + 2.8,
            cz - depth * 0.48,
            cz + depth * 0.48,
            uv_scale=0.25,
        )

        # Subtle hanging forged iron chains from arch corners
        if with_chains:
            for sgn in (-1.0, 1.0):
                tx = cx + sgn * (half_w - 0.32)
                for k in range(5):
                    cy_link = jamb_h - 0.15 - k * 0.24
                    iron.add_rot_box_g((tx, cy_link, cz + depth * 0.42), (0.09, 0.22, 0.05 if k % 2 == 0 else 0.11), rot_y_deg=(90 if k % 2 else 0), uv_scale=1.0)
    else:
        # Opening along X (e.g. Room 3 East Cave entrance)
        for sgn in (-1.0, 1.0):
            jz0 = cz + sgn * half_w if sgn > 0 else cz - half_w - jamb_w
            jz1 = jz0 + jamb_w
            trim.add_box_g(cx - depth * 0.5, cx + depth * 0.5, 0.0, jamb_h, jz0, jz1, uv_scale=0.35, bevel=0.05)
            trim.add_box_g(cx - depth * 0.58, cx + depth * 0.58, 0.0, 0.42, jz0 - 0.14, jz1 + 0.14, uv_scale=0.35)
            trim.add_box_g(cx - depth * 0.60, cx + depth * 0.60, jamb_h - 0.25, jamb_h + 0.14, jz0 - 0.16, jz1 + 0.16, uv_scale=0.35)
            if add_colliders:
                add_collider_box(col_col, col_mat, f"Col_{name}_Jamb_{'S' if sgn > 0 else 'N'}", cx - depth * 0.5, cx + depth * 0.5, 0.0, height + 1.0, jz0, jz1)

        segs = 9
        for i in range(segs):
            a = math.pi * (i + 0.5) / segs
            pz = cz + math.cos(a) * (half_w + 0.34)
            py = jamb_h + math.sin(a) * (height - jamb_h)
            is_key = i == segs // 2
            bw = depth + (0.28 if is_key else 0.10)
            bh = 0.96 if is_key else 0.66
            bd = 0.92 if is_key else 0.78
            rot_x = -(math.degrees(a) - 90.0)
            trim.add_rot_box_g((cx, py, pz), (bw, bh, bd), rot_x_deg=rot_x, uv_scale=0.40)

        builders["dungeon_stone"].add_box_g(
            cx - depth * 0.48,
            cx + depth * 0.48,
            height + 0.35,
            height + 2.8,
            cz - half_w - jamb_w - 0.4,
            cz + half_w + jamb_w + 0.4,
            uv_scale=0.25,
        )


def add_torch_sconce_g(
    builders: dict[str, MeshBuilder],
    anchors_col,
    torch_idx: int,
    gx: float,
    gy: float,
    gz: float,
    wall_normal_xz: tuple[float, float] = (0.0, 1.0),
) -> None:
    """Wall-mounted iron sconce pointing into room + Torch_N empty at flame tip."""
    nx, nz = wall_normal_xz
    ln = max(math.hypot(nx, nz), 1e-5)
    nx, nz = nx / ln, nz / ln
    yaw = math.degrees(math.atan2(nx, nz))

    # Wall plate
    builders["iron"].add_rot_box_g((gx + nx * 0.08, gy, gz + nz * 0.08), (0.28, 0.56, 0.09), rot_y_deg=yaw, uv_scale=1.0)
    # Angled iron bracket & cup
    px = gx + nx * 0.34
    pz = gz + nz * 0.34
    builders["iron"].add_rot_box_g((px, gy - 0.05, pz), (0.10, 0.12, 0.48), rot_y_deg=yaw, uv_scale=1.0)
    builders["timber"].add_cyl_g((gx + nx * 0.44, gy + 0.22, gz + nz * 0.44), 0.045, 0.075, 0.62, segments=6, uv_scale=1.0)
    builders["iron"].add_cyl_g((gx + nx * 0.44, gy + 0.44, gz + nz * 0.44), 0.09, 0.14, 0.16, segments=6, uv_scale=1.0)
    # Sculpted 3-tongue flickering flame
    fx, fy, fz = gx + nx * 0.44, gy + 0.68, gz + nz * 0.44
    builders["flame"].add_cyl_g((fx, fy, fz), 0.10, 0.015, 0.40, segments=6, uv_scale=1.0)
    builders["flame"].add_cyl_g((fx - 0.05, fy - 0.05, fz + 0.03), 0.06, 0.01, 0.28, segments=5, rot_z_deg=16, uv_scale=1.0)
    builders["flame"].add_cyl_g((fx + 0.05, fy - 0.06, fz - 0.02), 0.055, 0.01, 0.24, segments=5, rot_x_deg=14, rot_z_deg=-15, uv_scale=1.0)
    add_anchor(anchors_col, f"Torch_{torch_idx}", fx, fy + 0.08, fz)


def add_brazier_g(
    builders: dict[str, MeshBuilder],
    anchors_col,
    torch_idx: int,
    gx: float,
    gz: float,
    height: float = 1.15,
    scale: float = 1.0,
) -> None:
    """Standing stone & iron fire brazier seated at Y = 0.0 with glowing coals & 3-tongue flame."""
    r = 0.48 * scale
    builders["stone_trim"].add_cyl_g((gx, 0.16 * scale, gz), r * 1.18, r * 0.96, 0.32 * scale, segments=8, uv_scale=0.6)
    builders["iron"].add_cyl_g((gx, height * 0.50, gz), r * 0.40, r * 0.30, height * 0.66, segments=8, uv_scale=0.8)
    builders["iron"].add_cyl_g((gx, height - 0.16 * scale, gz), r * 0.48, r * 1.12, 0.40 * scale, segments=8, uv_scale=0.8)
    builders["ember"].add_cyl_g((gx, height + 0.02 * scale, gz), r * 0.92, r * 0.62, 0.16 * scale, segments=8, uv_scale=0.8)
    # Multi-tongue flickering embers/flames
    builders["flame"].add_cyl_g((gx, height + 0.28 * scale, gz), r * 0.36, 0.02, 0.48 * scale, segments=6, uv_scale=1.0)
    builders["flame"].add_cyl_g((gx - 0.12 * scale, height + 0.22 * scale, gz + 0.06 * scale), r * 0.22, 0.015, 0.36 * scale, segments=5, rot_z_deg=18, uv_scale=1.0)
    builders["flame"].add_cyl_g((gx + 0.12 * scale, height + 0.20 * scale, gz - 0.06 * scale), r * 0.20, 0.015, 0.32 * scale, segments=5, rot_z_deg=-16, rot_x_deg=12, uv_scale=1.0)
    add_anchor(anchors_col, f"Torch_{torch_idx}", gx, height + 0.44 * scale, gz)


def add_rubble_stones_g(builders: dict[str, MeshBuilder], gx: float, gz: float, count: int = 3, spread: float = 1.2, seed: int = 1) -> None:
    rng = random.Random(seed)
    for i in range(count):
        ox = rng.uniform(-spread, spread)
        oz = rng.uniform(-spread, spread)
        sx = rng.uniform(0.24, 0.56)
        sy = rng.uniform(0.14, 0.32)
        sz = rng.uniform(0.22, 0.50)
        mb = builders["stone_trim"] if i % 2 == 0 else builders["basalt"]
        mb.add_rock_g((gx + ox, sy * 0.35, gz + oz), (sx, sy, sz), seed=seed * 31 + i, subdiv=1, crag=0.35, rot_y_deg=rng.uniform(0, 360), uv_scale=0.6)


def add_pillar_g(
    builders: dict[str, MeshBuilder],
    col_col,
    col_mat,
    name: str,
    gx: float,
    gz: float,
    height: float = 5.4,
    radius: float = 0.72,
    broken: bool = False,
    add_collider: bool = True,
) -> None:
    """Heavy fluted gothic/dungeon cover pillar with beveled plinth & capital."""
    trim = builders["stone_trim"]
    stone = builders["dungeon_stone"]
    # Ground plinth
    trim.add_box_g(gx - radius * 1.28, gx + radius * 1.28, 0.0, 0.46, gz - radius * 1.28, gz + radius * 1.28, uv_scale=0.38, bevel=0.06)
    trim.add_box_g(gx - radius * 1.10, gx + radius * 1.10, 0.46, 0.78, gz - radius * 1.10, gz + radius * 1.10, uv_scale=0.40)
    # Octagonal fluted shaft
    shaft_h = height - 1.20 if not broken else height * 0.78
    stone.add_cyl_g((gx, 0.78 + shaft_h * 0.5, gz), radius * 0.94, radius * 0.86, shaft_h, segments=8, uv_scale=0.36)
    if broken:
        # Jagged snapped cap
        trim.add_rot_box_g((gx + 0.12, 0.78 + shaft_h + 0.14, gz - 0.08), (radius * 1.2, 0.45, radius * 1.1), rot_x_deg=18, rot_z_deg=-14, uv_scale=0.45)
        # Fallen rubble drum seated beside pillar!
        stone.add_cyl_g((gx + radius * 1.45, radius * 0.52, gz + radius * 0.8), radius * 0.62, radius * 0.58, 0.72, segments=8, rot_x_deg=90, rot_y_deg=32, uv_scale=0.4)
    else:
        trim.add_box_g(gx - radius * 1.22, gx + radius * 1.22, height - 0.42, height, gz - radius * 1.22, gz + radius * 1.22, uv_scale=0.38, bevel=0.05)

    if add_collider:
        add_collider_box(col_col, col_mat, name, gx - radius * 1.15, gx + radius * 1.15, 0.0, max(height, 4.0), gz - radius * 1.15, gz + radius * 1.15)


def add_crate_barrel_cluster_g(builders: dict[str, MeshBuilder], gx: float, gz: float, seed: int) -> None:
    """Grounded dark-timber crates & iron-banded barrels seated at Y = 0.0."""
    rng = random.Random(seed)
    timber = builders["timber"]
    iron = builders["iron"]
    # Crate 1
    s = rng.uniform(0.75, 0.98)
    yaw = rng.uniform(-28, 28)
    timber.add_rot_box_g((gx, s * 0.5, gz), (s, s, s), rot_y_deg=yaw, uv_scale=0.8)
    iron.add_rot_box_g((gx, s * 0.5, gz), (s * 1.04, 0.10, s * 1.04), rot_y_deg=yaw, uv_scale=1.0)
    # Barrel beside it
    bx, bz = gx + rng.choice([-1, 1]) * (s * 0.92), gz + rng.uniform(-0.35, 0.35)
    bh = rng.uniform(0.88, 1.06)
    br = rng.uniform(0.32, 0.38)
    timber.add_cyl_g((bx, bh * 0.5, bz), br * 0.88, br * 0.92, bh, segments=8, uv_scale=0.9)
    iron.add_cyl_g((bx, bh * 0.24, bz), br * 0.94, br * 0.95, 0.08, segments=8, uv_scale=1.0)
    iron.add_cyl_g((bx, bh * 0.78, bz), br * 0.95, br * 0.94, 0.08, segments=8, uv_scale=1.0)


def add_crystal_cluster_g(
    builders: dict[str, MeshBuilder],
    gx: float,
    gz: float,
    gy: float = 0.0,
    kind: str = "crystal_teal",
    scale: float = 1.0,
    seed: int = 1,
) -> None:
    rng = random.Random(seed)
    # Dark jagged basalt rock collar grounding EVERY crystal cluster unmistakably!
    builders["basalt"].add_rock_g(
        (gx, gy + 0.14 * scale, gz),
        (0.76 * scale, 0.36 * scale, 0.72 * scale),
        seed=seed * 41 + 9,
        subdiv=1,
        crag=0.38,
        rot_y_deg=rng.uniform(0, 360),
        uv_scale=0.38,
    )
    mb = builders[kind]
    count = rng.randint(4, 5)
    for i in range(count):
        h = rng.uniform(0.95, 2.25) * scale if i == 0 else rng.uniform(0.55, 1.55) * scale
        r = rng.uniform(0.16, 0.28) * scale
        ox = rng.uniform(-0.28, 0.28) * scale if i > 0 else 0.0
        oz = rng.uniform(-0.28, 0.28) * scale if i > 0 else 0.0
        tx = rng.uniform(-22, 22) if i > 0 else rng.uniform(-8, 8)
        tz = rng.uniform(-22, 22) if i > 0 else rng.uniform(-8, 8)
        # Sink crystal base down into the basalt collar at gy - 0.05!
        mb.add_crystal_g((gx + ox, gy - 0.05, gz + oz), h, r, tilt_x_deg=tx, tilt_z_deg=tz, yaw_deg=rng.uniform(0, 360))


def add_blacksmith_forge_g(builders: dict[str, MeshBuilder], col_col, col_mat, name: str, cx: float, cz: float, facing_east: bool = True) -> None:
    """Hooded stone blacksmith forge, glowing coal bed, anvil on stump & weapon rack."""
    sgn = 1.0 if facing_east else -1.0
    stone = builders["dungeon_stone"]
    trim = builders["stone_trim"]
    iron = builders["iron"]
    ember = builders["ember"]
    timber = builders["timber"]

    # Forge hearth body behind Marek
    hx = cx - sgn * 1.55
    stone.add_box_g(hx - 0.85, hx + 0.85, 0.0, 1.15, cz - 1.35, cz + 1.35, uv_scale=0.35, bevel=0.05)
    trim.add_box_g(hx - 0.94, hx + 0.94, 0.98, 1.22, cz - 1.44, cz + 1.44, uv_scale=0.4)
    # Glowing molten coal bed
    ember.add_box_g(hx - 0.52, hx + 0.62, 1.15, 1.36, cz - 0.92, cz + 0.92, uv_scale=0.65)
    builders["flame"].add_cyl_g((hx + sgn * 0.08, 1.66, cz), 0.36, 0.06, 0.65, segments=6, uv_scale=1.0)
    # Back chimney stone hood
    stone.add_box_g(hx - 0.82, hx + 0.15, 1.15, 4.4, cz - 1.12, cz + 1.12, uv_scale=0.32)
    iron.add_box_g(hx - 0.72, hx + 0.78, 2.30, 2.52, cz - 1.18, cz + 1.18, uv_scale=0.6)
    # Angled chimney cap
    stone.add_box_g(hx - 0.65, hx + 0.55, 2.52, 6.2, cz - 0.75, cz + 0.75, uv_scale=0.32)
    add_collider_box(col_col, col_mat, f"Col_{name}_Hearth", hx - 0.9, hx + 0.9, 0.0, 4.5, cz - 1.4, cz + 1.4)

    # Anvil on iron-banded stump beside forge
    ax, az = cx - sgn * 0.05, cz + 1.35
    timber.add_cyl_g((ax, 0.34, az), 0.40, 0.36, 0.68, segments=8, uv_scale=0.8)
    iron.add_cyl_g((ax, 0.52, az), 0.39, 0.39, 0.08, segments=8, uv_scale=1.0)
    iron.add_box_g(ax - 0.24, ax + 0.24, 0.68, 0.90, az - 0.18, az + 0.18, uv_scale=1.0)
    iron.add_box_g(ax - 0.42, ax + 0.56, 0.90, 1.14, az - 0.22, az + 0.22, uv_scale=1.0, bevel=0.03)
    # Quench tub
    timber.add_cyl_g((cx - sgn * 0.45, 0.36, cz - 1.75), 0.38, 0.44, 0.72, segments=8, uv_scale=0.85)
    iron.add_cyl_g((cx - sgn * 0.45, 0.60, cz - 1.75), 0.43, 0.44, 0.07, segments=8, uv_scale=1.0)
    # Weapon rack frame behind left
    wx, wz = hx + sgn * 0.1, cz - 2.6
    timber.add_rot_box_g((wx, 0.95, wz - 0.65), (0.14, 1.9, 0.14), uv_scale=0.8)
    timber.add_rot_box_g((wx, 0.95, wz + 0.65), (0.14, 1.9, 0.14), uv_scale=0.8)
    timber.add_rot_box_g((wx, 1.55, wz), (0.10, 0.12, 1.5), uv_scale=0.8)
    timber.add_rot_box_g((wx, 0.55, wz), (0.10, 0.12, 1.5), uv_scale=0.8)
    # Subtle forged sword/halberd silhouettes
    iron.add_rot_box_g((wx + sgn * 0.09, 1.05, wz - 0.25), (0.04, 1.35, 0.10), rot_x_deg=8, uv_scale=1.0)
    iron.add_rot_box_g((wx + sgn * 0.09, 1.10, wz + 0.28), (0.04, 1.55, 0.08), rot_x_deg=-6, uv_scale=1.0)


def add_wall_with_buttresses_g(
    builders: dict[str, MeshBuilder],
    col_col,
    col_mat,
    name: str,
    gx0: float,
    gx1: float,
    gz0: float,
    gz1: float,
    height: float = 8.0,
    buttress_step: float = 4.8,
    add_collider: bool = True,
    low_south_cutaway: bool = False,
) -> None:
    """Thick carved masonry wall with plinth, cornice & gothic buttresses."""
    stone = builders["dungeon_stone"]
    trim = builders["stone_trim"]
    h_vis = 1.45 if low_south_cutaway else height

    stone.add_box_g(gx0, gx1, -0.4, h_vis, gz0, gz1, uv_scale=0.25)
    trim.add_box_g(gx0 - 0.14, gx1 + 0.14, -0.1, 0.52, gz0 - 0.14, gz1 + 0.14, uv_scale=0.35)
    trim.add_box_g(gx0 - 0.18, gx1 + 0.18, h_vis - 0.32, h_vis + 0.12, gz0 - 0.18, gz1 + 0.18, uv_scale=0.35)

    # Buttresses along longer axis
    dx = gx1 - gx0
    dz = gz1 - gz0
    if not low_south_cutaway:
        if dx >= dz and dx > buttress_step:
            n = max(1, int(dx / buttress_step))
            for i in range(1, n):
                bx = gx0 + dx * (i / n)
                trim.add_box_g(bx - 0.46, bx + 0.46, 0.0, h_vis + 0.3, gz0 - 0.38, gz1 + 0.38, uv_scale=0.32, bevel=0.04)
        elif dz > dx and dz > buttress_step:
            n = max(1, int(dz / buttress_step))
            for i in range(1, n):
                bz = gz0 + dz * (i / n)
                trim.add_box_g(gx0 - 0.38, gx1 + 0.38, 0.0, h_vis + 0.3, bz - 0.46, bz + 0.46, uv_scale=0.32, bevel=0.04)

    if add_collider:
        add_collider_box(col_col, col_mat, name, gx0, gx1, -0.2, max(height, 4.5), gz0, gz1)


def add_rock_ridge_line_g(
    basalt_mb: MeshBuilder,
    pts_xz: list[tuple[float, float]],
    base_y: float = -1.2,
    h_min: float = 5.5,
    h_max: float = 11.5,
    sx_range: tuple[float, float] = (3.4, 6.2),
    seed: int = 1,
    subdiv: int = 1,
) -> None:
    rng = random.Random(seed)
    for i, (px, pz) in enumerate(pts_xz):
        h = rng.uniform(h_min, h_max)
        rx = rng.uniform(*sx_range)
        rz = rng.uniform(*sx_range)
        basalt_mb.add_rock_g(
            (px, base_y + h * 0.42, pz),
            (rx, h * 0.58, rz),
            seed=seed * 97 + i * 17,
            subdiv=subdiv,
            crag=0.38,
            rot_y_deg=rng.uniform(0, 360),
            uv_scale=0.14,
        )


def finalize_and_export(glb_path: Path, export_cols: list, preview_fn=None) -> None:
    """Apply transforms, select all export collections (including -convcolonly), export GLB."""
    glb_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for col in export_cols:
        for obj in col.all_objects:
            obj.select_set(True)
    bpy.context.view_layer.update()
    # Apply scale/rotation cleanly on meshes only
    for obj in list(bpy.context.selected_objects):
        if obj.type == "MESH":
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.select_all(action="DESELECT")
    for col in export_cols:
        for obj in col.all_objects:
            obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"[build_worlds] Exported {glb_path} ({glb_path.stat().st_size / 1024:.1f} KB)")

    if preview_fn is not None:
        preview_fn()


# ---------------------------------------------------------------------------
# EEVEE Gameplay-Angle Preview Renderer
# ---------------------------------------------------------------------------


def setup_eevee_world(bg_rgb=(0.015, 0.018, 0.032)) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 24
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.35

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*bg_rgb, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_preview_light(col, name: str, pos_g, color, energy: float, radius: float = 0.35) -> None:
    ldata = bpy.data.lights.new(name=name, type="POINT")
    ldata.color = color
    ldata.energy = energy
    ldata.shadow_soft_size = radius
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = g_to_b(*pos_g)
    link_obj(lobj, col)


def add_preview_sun(col, rot_euler_deg=(48, 0, -28), color=(0.55, 0.65, 0.90), energy: float = 1.2) -> None:
    ldata = bpy.data.lights.new(name="MoonFill", type="SUN")
    ldata.color = color
    ldata.energy = energy
    lobj = bpy.data.objects.new("MoonFill", ldata)
    lobj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_euler_deg), "XYZ")
    link_obj(lobj, col)


def render_camera_shot(col, out_path: Path, target_g, cam_offset_g=(0.0, 11.5, 10.5), fov_deg: float = 42.0) -> None:
    cam_pos = g_to_b(target_g[0] + cam_offset_g[0], target_g[1] + cam_offset_g[1], target_g[2] + cam_offset_g[2])
    tgt_pos = g_to_b(*target_g)
    cdata = bpy.data.cameras.new(name="PreviewCam")
    # Match Godot Camera3D vertical FOV!
    cdata.sensor_fit = "VERTICAL"
    cdata.lens_unit = "FOV"
    cdata.angle = math.radians(fov_deg)
    cdata.clip_end = 250.0
    cobj = bpy.data.objects.new("PreviewCam", cdata)
    cobj.location = cam_pos
    direction = tgt_pos - cam_pos
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_obj(cobj, col)
    bpy.context.scene.camera = cobj
    bpy.context.scene.render.filepath = str(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cobj, do_unlink=True)
    print(f"[preview] Rendered {out_path}")


# ---------------------------------------------------------------------------
# WORLD 1: lobby_refugio.glb
# ---------------------------------------------------------------------------


def build_lobby(preview_dir: Path | None) -> None:
    clear_scene()
    mats = build_materials()
    col_geo = make_collection("Geometry")
    col_col = make_collection("Colliders")
    col_anc = make_collection("Anchors")

    b = {k: MeshBuilder(f"Lobby_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    # Seamless vast dark subterranean basalt skirt (NEVER lets camera see sky/void!)
    b["basalt_dark"].add_floor_quad_g(-36.0, 36.0, -34.0, 34.0, gy=-1.15, uv_scale=0.14)
    # Recessed stone terrace around playable sanctuary
    b["mossy_stone"].add_box_g(-13.0, 13.0, -1.15, -0.25, -12.0, 12.0, uv_scale=0.22)

    # Playable sanctuary floor (X ∈ [-10, 10], Z ∈ [-9, 9], Y = 0.0)
    b["flagstone"].add_box_g(-10.2, 10.2, -0.4, 0.0, -9.2, 9.2, uv_scale=0.28)
    # Subtle inlaid courtyard runner leading from Spawn to Runic Gate
    b["stone_trim"].add_box_g(-2.2, 2.2, -0.02, 0.035, -7.8, 3.0, uv_scale=0.35, bevel=0.02)
    b["mossy_stone"].add_box_g(-10.2, -7.2, -0.02, 0.025, 4.5, 9.0, uv_scale=0.30)
    b["mossy_stone"].add_box_g(7.2, 10.2, -0.02, 0.025, 4.5, 9.0, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_Lobby", -10.5, 10.5, -0.5, 0.0, -9.5, 9.5)

    # Enclosing thick carved dungeon masonry walls (North, West, East full >= 8.5m; South cutaway parapet for camera!)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Wall_N_L", -11.6, -2.5, -10.8, -8.8, height=9.2, buttress_step=4.4)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Wall_N_R", 2.5, 11.6, -10.8, -8.8, height=9.2, buttress_step=4.4)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Wall_N_Back", -3.2, 3.2, -11.8, -9.8, height=9.4, buttress_step=5.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Wall_W", -12.0, -9.9, -10.8, 10.8, height=8.8, buttress_step=4.8)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Wall_E", 9.9, 12.0, -10.8, 10.8, height=8.8, buttress_step=4.8)
    # South cutaway carved stone parapet (1.45m visual, 4.5m invisible collider!)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Wall_S", -11.6, 11.6, 8.9, 10.6, height=4.5, low_south_cutaway=True)
    # Heavy corner piers framing the sanctuary
    for sx in (-10.0, 10.0):
        for sz, ph in ((-9.0, 10.0), (9.0, 2.8)):
            add_pillar_g(b, col_col, mats["collider"], f"Col_Corner_{int(sx)}_{int(sz)}", sx, sz, height=ph, radius=1.05, broken=(sz > 0), add_collider=False)

    # Dramatic Runic Dungeon Gate Archway on North (X=0, Z=-7.8)
    build_archway_g(b, col_col, mats["collider"], "LobbyGate", 0.0, -8.6, width=4.6, height=5.4, depth=2.0, axis="Z", add_colliders=True)
    # Glowing runic portal veil mapped cleanly 0..1 (single centered vortex, ZERO crosshair seam!)
    b["rune_gate"].add_vertical_quad_uv01_g(-2.22, 2.22, 0.02, 5.10, -8.70)
    # Carved rune stones flanking the gate
    b["rune_gate"].add_box_g(-2.78, -2.52, 1.2, 3.3, -7.52, -7.42, uv_scale=0.5)
    b["rune_gate"].add_box_g(2.52, 2.78, 1.2, 3.3, -7.52, -7.42, uv_scale=0.5)

    # Blacksmith Forge & Anvil Alcove on West (Marek at -6.2, 0.05, -2.0)
    add_blacksmith_forge_g(b, col_col, mats["collider"], "LobbyForge", -6.8, -2.0, facing_east=True)

    # 3 Carved Hero Selection Pedestals (dark stone plinth + glowing inlaid RING — never flat white slab!)
    pedestals = [
        ("Nilo", -4.0, 4.2, "rune_gold"),
        ("Sera", 0.0, 5.8, "rune_crimson"),
        ("Bram", 4.0, 4.2, "rune_gate"),
    ]
    for hero_name, px, pz, accent in pedestals:
        b["stone_trim"].add_cyl_g((px, 0.025, pz), 1.38, 1.28, 0.05, segments=12, uv_scale=0.45)
        b["basalt_dark"].add_cyl_g((px, 0.045, pz), 1.06, 1.02, 0.02, segments=12, uv_scale=0.55)
        b[accent].add_ring_g((px, 0.055, pz), 0.90, 1.04, 0.022, segments=16, uv_scale=0.45)
        b["brass"].add_ring_g((px, 0.052, pz), 1.06, 1.15, 0.02, segments=16, uv_scale=0.6)
        # Carved miniature corner rune bollards
        b["stone_trim"].add_cyl_g((px - 1.02, 0.24, pz - 0.88), 0.16, 0.11, 0.48, segments=6, uv_scale=0.7)
        b["stone_trim"].add_cyl_g((px + 1.02, 0.24, pz - 0.88), 0.16, 0.11, 0.48, segments=6, uv_scale=0.7)

    # Wall-base rubble stones for organic masonry-to-floor grounding
    for rx, rz, sd in [(-8.6, -7.2, 51), (8.6, -7.2, 52), (-9.0, 2.2, 53), (9.0, -2.5, 54), (-2.6, -7.4, 55), (2.6, -7.4, 56)]:
        add_rubble_stones_g(b, rx, rz, count=3, spread=0.9, seed=sd)

    # Studio-grade Lobby upgrades: embroidered crimson rug, tattered banners, forge bellows & bottles shelf
    def _add_uv01_floor_rug(mb: MeshBuilder, x0: float, x1: float, z0: float, z1: float, y: float = 0.042) -> None:
        v0 = mb.bm.verts.new(g_to_b(x0, y, z1))
        v1 = mb.bm.verts.new(g_to_b(x1, y, z1))
        v2 = mb.bm.verts.new(g_to_b(x1, y, z0))
        v3 = mb.bm.verts.new(g_to_b(x0, y, z0))
        f = mb.bm.faces.new((v0, v1, v2, v3))
        for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
            loop[mb.uv_layer].uv = uv
        mb.bm.normal_update()

    _add_uv01_floor_rug(b["carpet_crimson"], -1.65, 1.65, -7.2, 2.75, y=0.044)
    # Tattered heraldic banners flanking Runic Gate & East/West walls
    for bx, bz, yaw in [(-6.2, -8.55, 0.0), (6.2, -8.55, 0.0), (-9.65, -1.5, 90.0), (9.65, -1.5, -90.0)]:
        b["iron"].add_rot_box_g((bx, 5.2, bz), (1.55, 0.09, 0.09), rot_y_deg=yaw, uv_scale=1.0)
        b["banner_cloth"].add_rot_box_g((bx, 3.65, bz), (1.28, 3.0, 0.05), rot_y_deg=yaw, uv_scale=0.33)
        b["brass"].add_rot_box_g((bx, 2.12, bz), (1.32, 0.12, 0.06), rot_y_deg=yaw, uv_scale=1.0)
    # Blacksmith forge bellows, tongs/shelf & glowing potion flasks on West alcove
    b["timber"].add_rot_box_g((-8.15, 0.92, -0.15), (0.58, 0.42, 0.72), rot_y_deg=18, uv_scale=0.9)
    b["brass"].add_cyl_g((-7.82, 0.96, -0.25), 0.05, 0.09, 0.24, segments=6, rot_z_deg=-80, uv_scale=1.0)
    b["timber"].add_box_g(-9.85, -9.20, 1.35, 1.46, -4.4, -2.9, uv_scale=0.9)
    for bi, (bz, mat_k) in enumerate([(-4.1, "crystal_teal"), (-3.65, "crystal_amber"), (-3.25, "rune_crimson")]):
        b[mat_k].add_cyl_g((-9.48, 1.62, bz), 0.10, 0.07, 0.28, segments=8, uv_scale=0.8)
        b["iron"].add_cyl_g((-9.48, 1.79, bz), 0.045, 0.055, 0.09, segments=6, uv_scale=1.0)
    # Hanging iron chains flanking the Runic Gate arch
    for sx in (-6.8, 6.8):
        for k in range(8):
            b["iron"].add_rot_box_g((sx, 7.6 - k * 0.34, -7.8), (0.10, 0.28, 0.06 if k % 2 == 0 else 0.12), rot_y_deg=(90 if k % 2 else 0), uv_scale=1.0)

    # Decorative carved relief wainscot band along North/East/West walls
    b["stone_carved"].add_box_g(-10.1, -2.6, 0.50, 1.65, -8.85, -8.55, uv_scale=0.35)
    b["stone_carved"].add_box_g(2.6, 10.1, 0.50, 1.65, -8.85, -8.55, uv_scale=0.35)
    b["stone_carved"].add_box_g(-9.95, -9.65, 0.50, 1.65, -8.6, 8.6, uv_scale=0.35)
    b["stone_carved"].add_box_g(9.65, 9.95, 0.50, 1.65, -8.6, 8.6, uv_scale=0.35)

    # Training Dummy target mat on East (Dummy_Anchor = 6.2, 0.05, 0.5)
    b["mossy_stone"].add_cyl_g((6.2, 0.015, 0.5), 2.1, 2.0, 0.03, segments=10, uv_scale=0.35)
    b["timber"].add_box_g(8.5, 9.5, 0.0, 0.65, -1.8, 2.8, uv_scale=0.7)
    add_crate_barrel_cluster_g(b, 8.6, 4.6, seed=11)
    add_crate_barrel_cluster_g(b, -8.3, 6.2, seed=12)
    add_crate_barrel_cluster_g(b, 8.1, -6.5, seed=13)
    add_crate_barrel_cluster_g(b, -8.2, -6.4, seed=14)

    # Two grand interior flanking pillars framing the Runic Gate
    add_pillar_g(b, col_col, mats["collider"], "Col_Lobby_Pil_NW", -4.8, -5.2, height=6.8, radius=0.68, broken=False)
    add_pillar_g(b, col_col, mats["collider"], "Col_Lobby_Pil_NE", 4.8, -5.2, height=6.8, radius=0.68, broken=False)

    # Cave crystal clusters & glowing moss atmosphere
    add_crystal_cluster_g(b, -8.6, -7.8, kind="crystal_amber", scale=0.85, seed=21)
    add_crystal_cluster_g(b, 8.6, -7.6, kind="crystal_teal", scale=0.95, seed=22)
    add_crystal_cluster_g(b, 9.0, 6.8, kind="crystal_teal", scale=0.75, seed=23)
    add_crystal_cluster_g(b, -9.0, 1.8, kind="crystal_amber", scale=0.65, seed=24)

    # Towering jagged basalt cave outer rim pushed cleanly OUTSIDE masonry walls (ZERO wall clipping!)
    rng = random.Random(42)
    rim_n = [(x, rng.uniform(-26.0, -19.0)) for x in range(-28, 30, 5)]
    rim_n2 = [(x + 2, rng.uniform(-20.5, -17.5)) for x in range(-22, 24, 6)]
    rim_w = [(rng.uniform(-26.0, -19.2), z) for z in range(-18, 22, 5)]
    rim_e = [(rng.uniform(19.2, 26.0), z) for z in range(-18, 22, 5)]
    rim_s = [(x, rng.uniform(15.5, 23.0)) for x in range(-26, 28, 6)]
    add_rock_ridge_line_g(b["basalt"], rim_n, base_y=-1.2, h_min=9.0, h_max=16.5, sx_range=(4.0, 6.2), seed=101, subdiv=2)
    add_rock_ridge_line_g(b["basalt"], rim_n2, base_y=-0.8, h_min=6.5, h_max=12.0, sx_range=(3.2, 4.8), seed=102, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], rim_w, base_y=-1.2, h_min=7.0, h_max=14.0, sx_range=(3.8, 5.8), seed=103, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], rim_e, base_y=-1.2, h_min=7.0, h_max=14.0, sx_range=(3.8, 5.8), seed=104, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], rim_s, base_y=-1.4, h_min=1.2, h_max=3.0, sx_range=(3.6, 5.6), seed=105, subdiv=1)

    # Exact required Torch_1..Torch_8 at wall sconces & braziers
    add_torch_sconce_g(b, col_anc, 1, -3.5, 2.7, -8.8, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 2, 3.5, 2.7, -8.8, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 3, -9.9, 2.7, -5.2, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 4, 9.9, 2.7, -5.2, (-1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 5, -9.9, 2.7, 3.2, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 6, 9.9, 2.7, 3.2, (-1.0, 0.0))
    add_brazier_g(b, col_anc, 7, -4.4, -3.0, height=1.12)
    add_brazier_g(b, col_anc, 8, 4.4, -3.0, height=1.12)

    # Exact Required Anchor Empties (Godot Y-up)
    add_anchor(col_anc, "Spawn_Lobby", 0.0, 0.05, 4.5)
    add_anchor(col_anc, "Hero_Pedestal_Nilo", -4.0, 0.05, 4.2)
    add_anchor(col_anc, "Hero_Pedestal_Sera", 0.0, 0.05, 5.8)
    add_anchor(col_anc, "Hero_Pedestal_Bram", 4.0, 0.05, 4.2)
    add_anchor(col_anc, "NPC_Marek_Anchor", -6.2, 0.05, -2.0)
    add_anchor(col_anc, "Dummy_Anchor", 6.2, 0.05, 0.5)
    add_anchor(col_anc, "Gate_Dungeon_Anchor", 0.0, 0.05, -7.2)

    for mb in b.values():
        mb.finalize()

    def _render_lobby():
        if preview_dir is None:
            return
        setup_eevee_world(bg_rgb=(0.015, 0.018, 0.032))
        col_lgt = make_collection("PreviewLights")
        add_preview_sun(col_lgt, (50, 0, -25), (0.50, 0.62, 0.92), energy=1.35)
        for obj in col_anc.objects:
            if obj.name.startswith("Torch_"):
                gp = (obj.location.x, obj.location.z, -obj.location.y)
                add_preview_light(col_lgt, f"L_{obj.name}", gp, (1.0, 0.56, 0.20), energy=680.0, radius=0.45)
        add_preview_light(col_lgt, "L_Forge", (-7.0, 2.2, -2.0), (1.0, 0.40, 0.12), energy=1150.0, radius=0.7)
        add_preview_light(col_lgt, "L_Gate", (0.0, 2.8, -7.2), (0.24, 0.95, 0.90), energy=820.0, radius=0.9)
        render_camera_shot(col_lgt, preview_dir / "preview_lobby.png", target_g=(0.0, 0.6, 0.4), cam_offset_g=(0.0, 12.2, 13.8), fov_deg=42.0)

    finalize_and_export(OUT_WORLDS / "lobby_refugio.glb", [col_geo, col_col, col_anc], _render_lobby if preview_dir else None)


# ---------------------------------------------------------------------------
# WORLD 2: cap1_mazmorra.glb (6 Connected Seamless Subterranean Chambers)
# ---------------------------------------------------------------------------


def build_dungeon(preview_dir: Path | None) -> None:
    clear_scene()
    mats = build_materials()
    col_geo = make_collection("Geometry")
    col_col = make_collection("Colliders")
    col_anc = make_collection("Anchors")

    b = {k: MeshBuilder(f"Dung_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}
    rng = random.Random(2027)
    torch_num = [1]

    def next_torch() -> int:
        n = torch_num[0]
        torch_num[0] += 1
        return n

    # ------------------------------------------------------------------
    # CONTINUOUS OUTER DARK ROCK SKIRT (NO floating room slab anywhere!)
    # Split cleanly around the R5 chasm (X ∈ [-38, 38], Z ∈ [-106, -80])!
    # ------------------------------------------------------------------
    b["basalt_dark"].add_floor_quad_g(-50.0, 56.0, -81.0, 42.0, gy=-1.15, uv_scale=0.10)
    b["basalt_dark"].add_floor_quad_g(-52.0, 52.0, -178.0, -105.0, gy=-1.15, uv_scale=0.10)
    # Abyssal Chasm Floor deep below Room 5 bridge (Y = -12.0!)
    b["chasm_mist"].add_floor_quad_g(-46.0, 46.0, -110.0, -78.0, gy=-12.0, uv_scale=0.09)
    # Side chasm rock ledges & vertical cliff drops framing the chasm depth
    b["basalt"].add_box_g(-50.0, -4.5, -12.5, -1.15, -81.5, -79.0, uv_scale=0.18)
    b["basalt"].add_box_g(4.5, 50.0, -12.5, -1.15, -81.5, -79.0, uv_scale=0.18)
    b["basalt"].add_box_g(-50.0, -4.5, -12.5, -1.15, -107.0, -104.5, uv_scale=0.18)
    b["basalt"].add_box_g(4.5, 50.0, -12.5, -1.15, -107.0, -104.5, uv_scale=0.18)
    # Glowing subterranean crystals far down in the abyss for vertical awe!
    for cx, cz, sd in [(-12, -90, 501), (11, -93, 502), (-9, -98, 503), (14, -88, 504), (-16, -95, 505)]:
        add_crystal_cluster_g(b, cx, cz, gy=-12.0, kind="crystal_teal", scale=2.2, seed=sd)

    # ------------------------------------------------------------------
    # ROOM 1 — R1_Entrada (X ∈ [-8, 8], Z ∈ [0, 14])
    # ------------------------------------------------------------------
    b["flagstone"].add_box_g(-8.4, 8.4, -0.45, 0.0, -0.2, 14.4, uv_scale=0.28)
    b["mossy_stone"].add_box_g(-8.2, -4.0, -0.02, 0.025, 1.0, 13.0, uv_scale=0.30)
    b["mossy_stone"].add_box_g(4.0, 8.2, -0.02, 0.025, 6.0, 13.5, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R1", -8.5, 8.5, -0.5, 0.0, -0.5, 14.5)

    # Descending mossy entry steps behind player (Z=14..19.5 rising gently)
    for i in range(6):
        z0 = 14.0 + i * 0.9
        y_top = (i + 1) * 0.34
        b["stone_trim"].add_box_g(-4.2, 4.2, -0.4, y_top, z0, z0 + 0.95, uv_scale=0.32)

    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R1_Wall_W", -10.2, -8.0, -1.0, 15.0, height=7.8)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R1_Wall_E", 8.0, 10.2, -1.0, 15.0, height=7.8)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R1_Wall_N_L", -10.0, -2.2, -1.8, 0.0, height=8.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R1_Wall_N_R", 2.2, 10.0, -1.8, 0.0, height=8.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R1_Wall_S", -10.0, 10.0, 14.0, 15.6, height=4.5, low_south_cutaway=True)

    # Ancient carved Runic Lore Stele moved off-center to West flank (X=-3.8, Z=4.2) so North walkway is 100% OPEN!
    # Clean recessed stone frame + thin inlaid non-tiled rune_gold glyph bars (zero crosshair tiling!).
    b["stone_trim"].add_rot_box_g((-3.8, 0.18, 4.2), (2.15, 0.36, 1.05), rot_y_deg=26, uv_scale=0.38)
    b["basalt"].add_rot_box_g((-3.8, 1.52, 4.2), (1.58, 2.48, 0.44), rot_y_deg=26, rot_x_deg=-4, uv_scale=0.45)
    b["stone_trim"].add_rot_box_g((-3.8, 2.80, 4.12), (1.76, 0.24, 0.56), rot_y_deg=26, rot_x_deg=-4, uv_scale=0.42)
    # Recessed ancient golden rune bars facing Southeast toward center walkway
    ca, sa = math.cos(math.radians(26)), math.sin(math.radians(26))
    for lx, ly, bw, bh in [(-0.42, 1.62, 0.08, 1.38), (0.0, 1.68, 0.10, 1.68), (0.42, 1.56, 0.08, 1.24), (0.0, 2.18, 0.92, 0.07), (0.0, 1.20, 0.72, 0.07)]:
        rx = -3.8 + lx * ca + 0.24 * sa
        rz = 4.2 - lx * sa + 0.24 * ca
        b["rune_gold"].add_rot_box_g((rx, ly, rz), (bw, bh, 0.06), rot_y_deg=26, rot_x_deg=-4, uv_scale=0.8)
    add_collider_box(col_col, mats["collider"], "Col_R1_LoreTablet", -4.65, -2.95, 0.0, 3.0, 3.45, 4.95)

    add_pillar_g(b, col_col, mats["collider"], "Col_R1_Pil_W", -5.2, 7.5, height=5.8, radius=0.72, broken=True)
    add_pillar_g(b, col_col, mats["collider"], "Col_R1_Pil_E", 5.4, 4.2, height=6.2, radius=0.70, broken=False)
    add_crate_barrel_cluster_g(b, -6.5, 2.0, seed=201)
    add_crate_barrel_cluster_g(b, 6.4, 11.2, seed=202)
    add_crystal_cluster_g(b, -6.8, 12.2, kind="crystal_teal", scale=0.85, seed=203)
    add_crystal_cluster_g(b, 6.6, 1.6, kind="crystal_amber", scale=0.75, seed=204)

    add_torch_sconce_g(b, col_anc, next_torch(), -3.4, 2.6, 0.0, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 3.4, 2.6, 0.0, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, next_torch(), -8.0, 2.6, 9.0, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 8.0, 2.6, 9.0, (-1.0, 0.0))

    # Corridor 1->2 (X ∈ [-2.2, 2.2], Z ∈ [-6, 0])
    b["flagstone"].add_box_g(-2.6, 2.6, -0.45, 0.0, -6.2, 0.2, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_C12", -2.6, 2.6, -0.5, 0.0, -6.5, 0.5)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C12_W", -4.2, -2.2, -6.2, 0.0, height=5.8)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C12_E", 2.2, 4.2, -6.2, 0.0, height=5.8)
    build_archway_g(b, col_col, mats["collider"], "Arch_R1N", 0.0, -0.6, width=4.4, height=4.4, depth=1.5, axis="Z", add_colliders=False)
    build_archway_g(b, col_col, mats["collider"], "Arch_R2S", 0.0, -5.6, width=4.4, height=4.4, depth=1.5, axis="Z", add_colliders=False)

    # ------------------------------------------------------------------
    # ROOM 2 — R2_Antorchas (X ∈ [-11, 11], Z ∈ [-24, -6])
    # ------------------------------------------------------------------
    b["flagstone"].add_box_g(-11.4, 11.4, -0.45, 0.0, -24.4, -5.6, uv_scale=0.28)
    b["stone_trim"].add_box_g(-2.2, 2.2, -0.02, 0.03, -24.0, -6.0, uv_scale=0.35)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R2", -11.5, 11.5, -0.5, 0.0, -24.5, -5.5)

    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R2_Wall_W", -13.2, -11.0, -25.4, -4.8, height=8.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R2_Wall_E", 11.0, 13.2, -25.4, -4.8, height=8.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R2_Wall_N_L", -13.0, -2.2, -26.0, -24.0, height=8.4)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R2_Wall_N_R", 2.2, 13.0, -26.0, -24.0, height=8.4)
    # South cutaway parapet split around corridor opening
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R2_Wall_S_L", -13.0, -2.2, -6.0, -4.4, height=4.5, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R2_Wall_S_R", 2.2, 13.0, -6.0, -4.4, height=4.5, low_south_cutaway=True)

    # 4 Symmetric Cover Pillars (-convcolonly!)
    for ix, sx in enumerate((-4.6, 4.6)):
        for iz, sz in enumerate((-12.0, -18.0)):
            add_pillar_g(b, col_col, mats["collider"], f"Col_R2_Pil_{ix}_{iz}", sx, sz, height=5.8, radius=0.76, broken=(ix == 1 and iz == 0))

    add_crate_barrel_cluster_g(b, -9.2, -8.2, seed=211)
    add_crate_barrel_cluster_g(b, 9.2, -8.4, seed=212)
    add_crate_barrel_cluster_g(b, -9.3, -22.2, seed=213)
    # R2 wall-base rubble & central stone medallion
    b["stone_trim"].add_ring_g((0.0, 0.036, -15.0), 2.1, 2.65, 0.03, segments=16, uv_scale=0.45)
    for rx, rz, sd in [(-9.5, -14.5, 221), (9.5, -14.5, 222), (-9.8, -22.8, 223), (9.8, -22.8, 224), (-4.6, -15.0, 225)]:
        add_rubble_stones_g(b, rx, rz, count=3, spread=1.0, seed=sd)
    add_brazier_g(b, col_anc, next_torch(), -7.8, -15.0, height=1.18)
    add_brazier_g(b, col_anc, next_torch(), 7.8, -15.0, height=1.18)
    add_torch_sconce_g(b, col_anc, next_torch(), -4.0, 2.7, -24.0, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 4.0, 2.7, -24.0, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, next_torch(), -11.0, 2.7, -15.0, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 11.0, 2.7, -15.0, (-1.0, 0.0))

    # Corridor 2->3 (Z ∈ [-32, -24])
    b["flagstone"].add_box_g(-2.6, 2.6, -0.45, 0.0, -32.2, -23.8, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_C23", -2.6, 2.6, -0.5, 0.0, -32.5, -23.5)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C23_W", -4.2, -2.2, -32.2, -24.0, height=6.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C23_E", 2.2, 4.2, -32.2, -24.0, height=6.0)
    build_archway_g(b, col_col, mats["collider"], "Arch_R2N", 0.0, -24.6, width=4.4, height=4.5, depth=1.5, axis="Z", add_colliders=False)
    build_archway_g(b, col_col, mats["collider"], "Arch_R3S", 0.0, -31.6, width=4.4, height=4.5, depth=1.5, axis="Z", add_colliders=False)

    # ------------------------------------------------------------------
    # ROOM 3 — R3_Cristales (X ∈ [-12, 12], Z ∈ [-54, -32]) + East Cave (X ∈ [12, 24], Z ∈ [-47, -39])
    # ------------------------------------------------------------------
    b["mossy_stone"].add_box_g(-12.4, 12.4, -0.45, 0.0, -54.4, -31.6, uv_scale=0.25)
    b["flagstone"].add_box_g(-4.2, 4.2, -0.02, 0.025, -54.0, -32.0, uv_scale=0.28)
    b["mossy_stone"].add_box_g(12.0, 24.4, -0.45, 0.0, -47.4, -38.6, uv_scale=0.26)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R3", -12.5, 12.5, -0.5, 0.0, -54.5, -31.5)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R3_Cave", 12.0, 24.5, -0.5, 0.0, -47.5, -38.5)

    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_W", -14.2, -12.0, -55.4, -31.0, height=8.6)
    # East wall split for companion alcove doorway Z ∈ [-45.2, -40.8]
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_E_N", 12.0, 14.2, -55.4, -45.2, height=8.4)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_E_S", 12.0, 14.2, -40.8, -31.0, height=8.4)
    build_archway_g(b, col_col, mats["collider"], "Arch_R3Cave", 12.8, -43.0, width=4.4, height=4.4, depth=1.6, axis="X", add_colliders=False)
    # East Companion Cave Walls
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3C_N", 12.0, 25.5, -49.0, -47.0, height=6.8)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3C_S", 12.0, 25.5, -39.0, -37.2, height=4.5, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3C_E", 24.0, 26.2, -49.0, -37.2, height=7.2)

    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_N_L", -14.0, -2.2, -56.0, -54.0, height=8.6)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_N_R", 2.2, 14.0, -56.0, -54.0, height=8.6)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_S_L", -14.0, -2.2, -32.0, -30.4, height=4.5, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R3_Wall_S_R", 2.2, 14.0, -32.0, -30.4, height=4.5, low_south_cutaway=True)

    # Crystal Stalagmite Combat Cover Clusters & Glowing Veins (richer crystalline cavern showcase!)
    for i, (cx, cz, kind, sc) in enumerate([
        (-5.2, -39.5, "crystal_teal", 1.55),
        (5.2, -46.8, "crystal_amber", 1.50),
        (-10.2, -35.2, "crystal_teal", 1.80),
        (9.8, -35.0, "crystal_amber", 1.65),
        (-10.4, -52.0, "crystal_amber", 1.75),
        (10.0, -51.8, "crystal_teal", 1.80),
        (-10.6, -43.5, "crystal_teal", 1.50),
        (9.6, -48.8, "crystal_teal", 1.25),
        (-3.6, -51.5, "crystal_amber", 1.15),
        (3.8, -34.6, "crystal_teal", 1.15),
        (21.8, -45.5, "crystal_teal", 1.55),
        (21.8, -40.5, "crystal_amber", 1.35),
        (18.0, -46.2, "crystal_teal", 1.10),
    ]):
        add_crystal_cluster_g(b, cx, cz, kind=kind, scale=sc, seed=300 + i * 7)
        if i < 2:
            # Cover rocks & colliders for the 2 interior tactical crystal clusters
            b["basalt"].add_rock_g((cx, 0.55, cz), (1.35, 0.85, 1.35), seed=350 + i, subdiv=1, crag=0.32)
            add_collider_box(col_col, mats["collider"], f"Col_R3_RockCover_{i}", cx - 1.25, cx + 1.25, 0.0, 3.0, cz - 1.25, cz + 1.25)
    # Leading-line rune stones guiding player East into Vela's rescue alcove!
    for sx in (6.5, 9.2, 11.8, 14.4, 16.8):
        b["stone_trim"].add_rot_box_g((sx, 0.03, -43.0), (1.35, 0.05, 1.95), rot_y_deg=(sx * 3.0) % 10 - 5, uv_scale=0.45)
        b["crystal_teal"].add_box_g(sx - 0.14, sx + 0.14, 0.03, 0.06, -43.14, -42.86, uv_scale=0.5)
    for rx, rz, sd in [(-9.5, -39.0, 361), (-8.5, -46.0, 362), (7.5, -36.5, 363), (19.0, -42.5, 364)]:
        add_rubble_stones_g(b, rx, rz, count=3, spread=1.1, seed=sd)

    add_torch_sconce_g(b, col_anc, next_torch(), -4.6, 2.7, -54.0, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 4.6, 2.7, -54.0, (0.0, 1.0))
    add_brazier_g(b, col_anc, next_torch(), 16.5, -45.6, height=1.10)
    add_brazier_g(b, col_anc, next_torch(), 16.5, -40.4, height=1.10)

    # Corridor 3->4 (Z ∈ [-60, -54])
    b["flagstone"].add_box_g(-2.6, 2.6, -0.45, 0.0, -60.2, -53.8, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_C34", -2.6, 2.6, -0.5, 0.0, -60.5, -53.5)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C34_W", -4.2, -2.2, -60.2, -54.0, height=6.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C34_E", 2.2, 4.2, -60.2, -54.0, height=6.0)
    build_archway_g(b, col_col, mats["collider"], "Arch_R3N", 0.0, -54.6, width=4.4, height=4.4, depth=1.5, axis="Z", add_colliders=False)
    build_archway_g(b, col_col, mats["collider"], "Arch_R4S", 0.0, -59.6, width=4.4, height=4.4, depth=1.5, axis="Z", add_colliders=False)

    # ------------------------------------------------------------------
    # ROOM 4 — R4_Forjador (Safe Mid-Dungeon Camp: X ∈ [-9, 9], Z ∈ [-76, -60])
    # ------------------------------------------------------------------
    b["flagstone"].add_box_g(-9.4, 9.4, -0.45, 0.0, -76.4, -59.6, uv_scale=0.28)
    b["stone_trim"].add_box_g(-2.2, 2.2, -0.02, 0.03, -76.0, -60.0, uv_scale=0.35)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R4", -9.5, 9.5, -0.5, 0.0, -76.5, -59.5)

    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R4_Wall_W", -11.2, -9.0, -77.4, -58.8, height=8.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R4_Wall_E", 9.0, 11.2, -77.4, -58.8, height=8.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R4_Wall_N_L", -11.0, -2.2, -78.0, -76.0, height=8.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R4_Wall_N_R", 2.2, 11.0, -78.0, -76.0, height=8.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R4_Wall_S_L", -11.0, -2.2, -60.0, -58.4, height=4.5, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R4_Wall_S_R", 2.2, 11.0, -60.0, -58.4, height=4.5, low_south_cutaway=True)

    add_blacksmith_forge_g(b, col_col, mats["collider"], "R4Forge", -5.6, -69.0, facing_east=True)
    add_crate_barrel_cluster_g(b, 7.2, -64.0, seed=401)
    add_crate_barrel_cluster_g(b, 7.4, -73.2, seed=402)
    add_crystal_cluster_g(b, -7.2, -73.5, kind="crystal_amber", scale=0.80, seed=403)
    add_brazier_g(b, col_anc, next_torch(), -3.6, -73.6, height=1.10)
    add_brazier_g(b, col_anc, next_torch(), 3.6, -73.6, height=1.10)
    add_torch_sconce_g(b, col_anc, next_torch(), -9.0, 2.7, -64.5, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 9.0, 2.7, -64.5, (-1.0, 0.0))

    # Corridor 4->5 (Z ∈ [-82, -76])
    b["flagstone"].add_box_g(-2.6, 2.6, -0.45, 0.0, -82.2, -75.8, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_C45", -2.6, 2.6, -0.5, 0.0, -82.5, -75.5)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C45_W", -4.2, -2.2, -82.2, -76.0, height=6.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C45_E", 2.2, 4.2, -82.2, -76.0, height=6.0)
    build_archway_g(b, col_col, mats["collider"], "Arch_R4N", 0.0, -76.6, width=4.4, height=4.5, depth=1.5, axis="Z", add_colliders=False)
    build_archway_g(b, col_col, mats["collider"], "Arch_R5S", 0.0, -81.6, width=4.4, height=4.6, depth=1.6, axis="Z", add_colliders=False)

    # ------------------------------------------------------------------
    # ROOM 5 — R5_Puente (Narrow Cavern Bridge over Abyss: X ∈ [-4.5, 4.5], Z ∈ [-104, -82])
    # ------------------------------------------------------------------
    b["flagstone"].add_box_g(-4.5, 4.5, -0.75, 0.0, -104.2, -81.8, uv_scale=0.28)
    # Stone bridge structural under-arch fascia & deep descending piers into chasm (-12m)!
    b["stone_trim"].add_box_g(-4.85, 4.85, -1.25, -0.55, -104.0, -82.0, uv_scale=0.25)
    for pz in (-85.5, -93.0, -100.5):
        for sx in (-3.6, 3.6):
            b["dungeon_stone"].add_box_g(sx - 0.95, sx + 0.95, -12.4, -0.75, pz - 0.95, pz + 0.95, uv_scale=0.24)
    # Continuous stone stanchions + pier-to-pier wrought-iron guardrails (ZERO floating bars!)
    post_zs = (-82.6, -85.5, -93.0, -100.5, -103.4)
    for side in (-1.0, 1.0):
        rx = side * 4.22
        for pz in post_zs:
            b["stone_trim"].add_box_g(rx - 0.32, rx + 0.32, 0.0, 1.72, pz - 0.38, pz + 0.38, uv_scale=0.40, bevel=0.03)
            b["iron"].add_box_g(rx - 0.24, rx + 0.24, 1.72, 1.84, pz - 0.26, pz + 0.26, uv_scale=0.9)
        for z_a, z_b in zip(post_zs[:-1], post_zs[1:]):
            zc = (z_a + z_b) * 0.5
            span = abs(z_b - z_a)
            # Lower & upper wrought-iron rails spanning directly into adjacent stone stanchions
            b["iron"].add_box_g(rx - 0.055, rx + 0.055, 1.12, 1.22, zc - span * 0.5, zc + span * 0.5, uv_scale=0.9)
            b["iron"].add_box_g(rx - 0.06, rx + 0.06, 1.50, 1.60, zc - span * 0.5, zc + span * 0.5, uv_scale=0.9)
            # Vertical balusters inside each bay
            n_bal = 2 if span > 4.0 else 1
            for bi in range(1, n_bal + 1):
                bz = z_a + (z_b - z_a) * (bi / (n_bal + 1))
                b["iron"].add_box_g(rx - 0.04, rx + 0.04, 0.72, 1.58, bz - 0.04, bz + 0.04, uv_scale=1.0)
    # Low broken stone parapets visually framing abyss (player can SEE the depth!)
    for side in (-1.0, 1.0):
        px0 = side * 4.5 - (0.55 if side > 0 else 0.0)
        px1 = px0 + 0.55
        for seg_z0, seg_z1, seg_h in [(-84.8, -82.0, 0.85), (-92.2, -86.4, 0.72), (-99.8, -94.0, 0.82), (-104.0, -101.2, 0.88)]:
            b["stone_trim"].add_box_g(px0, px1, 0.0, seg_h, seg_z0, seg_z1, uv_scale=0.38, bevel=0.04)
        # Full-height invisible guardrail colliders so player can't walk off bridge!
        add_collider_box(col_col, mats["collider"], f"Col_R5_Rail_{'E' if side > 0 else 'W'}", side * 4.5 - (0.0 if side > 0 else 0.8), side * 4.5 + (0.8 if side > 0 else 0.0), 0.0, 4.0, -104.5, -81.5)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R5", -4.7, 4.7, -0.8, 0.0, -104.5, -81.5)

    # Sharp jagged canyon rock cliffs soaring far left & right of chasm (visible dramatic depth!)
    add_rock_ridge_line_g(b["basalt"], [(-18, -88), (-23, -96), (-19, -103), (-27, -92)], base_y=-12.0, h_min=17.0, h_max=29.0, sx_range=(4.2, 6.8), seed=511, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], [(18, -87), (24, -95), (19, -102), (28, -92)], base_y=-12.0, h_min=17.0, h_max=29.0, sx_range=(4.2, 6.8), seed=512, subdiv=1)

    add_brazier_g(b, col_anc, next_torch(), -3.4, -85.5, height=1.12, scale=0.85)
    add_brazier_g(b, col_anc, next_torch(), 3.4, -85.5, height=1.12, scale=0.85)
    add_brazier_g(b, col_anc, next_torch(), -3.4, -93.0, height=1.12, scale=0.85)
    add_brazier_g(b, col_anc, next_torch(), 3.4, -93.0, height=1.12, scale=0.85)

    # Corridor 5->6 (Z ∈ [-110, -104])
    b["flagstone"].add_box_g(-2.6, 2.6, -0.45, 0.0, -110.2, -103.8, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Floor_C56", -2.6, 2.6, -0.5, 0.0, -110.5, -103.5)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C56_W", -4.2, -2.2, -110.2, -104.0, height=6.8)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_C56_E", 2.2, 4.2, -110.2, -104.0, height=6.8)
    build_archway_g(b, col_col, mats["collider"], "Arch_R5N", 0.0, -104.6, width=4.4, height=5.0, depth=1.8, axis="Z", add_colliders=False)
    build_archway_g(b, col_col, mats["collider"], "Arch_R6S", 0.0, -109.6, width=4.6, height=5.4, depth=2.0, axis="Z", add_colliders=False)

    # ------------------------------------------------------------------
    # ROOM 6 — R6_Santuario (Colossal Octagonal Boss Cathedral: X ∈ [-15, 15], Z ∈ [-142, -110])
    # ------------------------------------------------------------------
    b["flagstone"].add_box_g(-15.5, 15.5, -0.5, 0.0, -142.5, -109.5, uv_scale=0.25)
    add_collider_box(col_col, mats["collider"], "Col_Floor_R6", -15.6, 15.6, -0.5, 0.0, -142.6, -109.4)
    # Dramatic 12m Runic Void Sigil inlaid flush at center of Boss Arena (0, 0.012, -126)!
    b["void_sigil"].add_planar_disc_uv01_g((0.0, 0.015, -126.0), radius=6.4, segments=32)
    b["stone_trim"].add_cyl_g((0.0, 0.004, -126.0), 6.95, 6.75, 0.02, segments=16, uv_scale=0.30)

    # Towering Cathedral Walls (North/West/East >= 10.5m; South cutaway parapet for boss sightline!)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R6_Wall_W", -17.4, -15.0, -143.5, -108.5, height=11.0, buttress_step=5.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R6_Wall_E", 15.0, 17.4, -143.5, -108.5, height=11.0, buttress_step=5.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R6_Wall_N", -17.4, 17.4, -144.8, -142.0, height=12.0, buttress_step=5.4)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R6_Wall_S_L", -17.4, -2.4, -110.0, -108.2, height=4.5, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_R6_Wall_S_R", 2.4, 17.4, -110.0, -108.2, height=4.5, low_south_cutaway=True)

    # 6 Grand Fluted Broken Columns flanking LEFT & RIGHT wings (0,60,120,180,240,300 -> N/S sightlines 100% CLEAR!)
    for idx in range(6):
        ang = math.radians(idx * 60.0)
        px = math.cos(ang) * 11.4
        pz = -126.0 + math.sin(ang) * 11.0
        add_pillar_g(b, col_col, mats["collider"], f"Col_R6_Pil_{idx}", px, pz, height=9.4 if idx % 2 == 0 else 7.6, radius=0.92, broken=(idx in (1, 4)))

    # Northern Altar Dais for Chapter 2 Portal (dark carved stone + thin glowing violet border ring!)
    b["stone_trim"].add_box_g(-5.6, 5.6, -0.1, 0.05, -141.6, -135.4, uv_scale=0.32, bevel=0.05)
    b["basalt_dark"].add_box_g(-4.8, 4.8, 0.03, 0.06, -140.9, -136.1, uv_scale=0.35)
    b["rune_violet"].add_ring_g((0.0, 0.068, -138.5), 2.1, 2.38, 0.025, segments=20, uv_scale=0.45)
    # Subtle glowing runway line leading from Boss Void Sigil to Portal Altar
    b["rune_violet"].add_box_g(-0.18, 0.18, 0.008, 0.022, -136.2, -132.4, uv_scale=0.5)
    # Grand portal frame backdrop monolith behind portal anchor
    build_archway_g(b, col_col, mats["collider"], "BossPortalFrame", 0.0, -139.8, width=4.8, height=6.0, depth=1.7, axis="Z", add_colliders=False)
    for rx, rz, sd in [(-11.8, -118.0, 611), (11.8, -118.0, 612), (-12.5, -134.5, 613), (12.5, -134.5, 614)]:
        add_rubble_stones_g(b, rx, rz, count=4, spread=1.4, seed=sd)

    # Violet Void Crystal Veins erupting from the boss cathedral corners!
    for i, (cx, cz, sc) in enumerate([(-13.4, -139.6, 1.8), (13.4, -139.6, 1.75), (-13.6, -113.0, 1.45), (13.6, -113.0, 1.45)]):
        add_crystal_cluster_g(b, cx, cz, kind="crystal_violet", scale=sc, seed=600 + i)

    add_brazier_g(b, col_anc, next_torch(), -7.8, -114.2, height=1.35, scale=1.18)
    add_brazier_g(b, col_anc, next_torch(), 7.8, -114.2, height=1.35, scale=1.18)
    add_brazier_g(b, col_anc, next_torch(), -7.8, -137.8, height=1.35, scale=1.18)
    add_brazier_g(b, col_anc, next_torch(), 7.8, -137.8, height=1.35, scale=1.18)
    add_torch_sconce_g(b, col_anc, next_torch(), -15.0, 3.6, -126.0, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, next_torch(), 15.0, 3.6, -126.0, (-1.0, 0.0))

    # ------------------------------------------------------------------
    # MASSIVE SURROUNDING SUBTERRANEAN CAVE CLIFF RIDGES (ALL SIDES!)
    # ------------------------------------------------------------------
    west_ridge = []
    east_ridge = []
    for z in range(20, -80, -8):
        west_ridge.append((rng.uniform(-29.0, -20.5), z))
        east_x = rng.uniform(32.5, 39.0) if -52 <= z <= -34 else rng.uniform(20.5, 30.0)
        east_ridge.append((east_x, z))
    for z in range(-108, -152, -8):
        west_ridge.append((rng.uniform(-31.0, -24.5), z))
        east_ridge.append((rng.uniform(24.5, 31.0), z))
    north_ridge = [(x, rng.uniform(-160.0, -152.0)) for x in range(-28, 30, 6)]
    south_ridge = [(x, rng.uniform(22.5, 29.0)) for x in range(-26, 28, 6)]

    add_rock_ridge_line_g(b["basalt"], west_ridge, base_y=-1.2, h_min=8.0, h_max=17.5, sx_range=(4.4, 7.6), seed=701, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], east_ridge, base_y=-1.2, h_min=8.0, h_max=17.5, sx_range=(4.4, 7.6), seed=702, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], north_ridge, base_y=-1.2, h_min=11.0, h_max=20.5, sx_range=(4.8, 8.2), seed=703, subdiv=2)
    add_rock_ridge_line_g(b["basalt"], south_ridge, base_y=-1.2, h_min=2.0, h_max=4.2, sx_range=(4.0, 6.6), seed=704, subdiv=1)

    # Note: exact 28 torches across the 6 rooms: R1(4)+R2(6)+R3(4)+R4(4)+R5(4)+R6(6) = 28
    assert torch_num[0] - 1 == 28, f"Expected 28 torches, got {torch_num[0] - 1}"

    # ------------------------------------------------------------------
    # EXACT REQUIRED ANCHOR EMPTIES (Godot Y-up)
    # ------------------------------------------------------------------
    anchors = [
        # Room 1
        ("Spawn_Run", 0.0, 0.05, 10.5),
        ("R1_Lore_Anchor", 0.0, 0.05, 4.5),
        ("R1_Door_N", 0.0, 0.0, -3.0),
        # Room 2
        ("R2_Center", 0.0, 0.0, -15.0),
        ("R2_Trigger", 0.0, 0.0, -10.0),
        ("R2_Door_S", 0.0, 0.0, -6.0),
        ("R2_Door_N", 0.0, 0.0, -24.0),
        ("R2_Spawn_1", -6.5, 0.05, -18.5),
        ("R2_Spawn_2", 6.5, 0.05, -18.5),
        ("R2_Spawn_3", -7.2, 0.05, -12.5),
        ("R2_Spawn_4", 7.2, 0.05, -12.5),
        ("R2_Spawn_5", 0.0, 0.05, -20.5),
        ("R2_Chest_Gold", 7.5, 0.05, -20.0),
        # Room 3
        ("R3_Center", 0.0, 0.0, -43.0),
        ("R3_Trigger", 0.0, 0.0, -36.0),
        ("R3_Door_S", 0.0, 0.0, -32.0),
        ("R3_Door_N", 0.0, 0.0, -54.0),
        ("R3_Spawn_1", -7.0, 0.05, -39.0),
        ("R3_Spawn_2", 7.0, 0.05, -39.0),
        ("R3_Spawn_3", -7.5, 0.05, -47.0),
        ("R3_Spawn_4", 7.0, 0.05, -47.0),
        ("R3_Spawn_5", 0.0, 0.05, -49.5),
        ("R3_Spawn_6", 0.0, 0.05, -41.0),
        ("R3_Companion_Anchor", 19.5, 0.05, -43.0),
        ("R3_Chest_Gold", -8.5, 0.05, -49.0),
        # Room 4
        ("R4_Center", 0.0, 0.0, -68.0),
        ("R4_NPC_Marek", -4.8, 0.05, -69.0),
        ("R4_Chest_Rare", 5.2, 0.05, -69.0),
        ("R4_Door_S", 0.0, 0.0, -60.0),
        ("R4_Door_N", 0.0, 0.0, -76.0),
        # Room 5
        ("R5_Center", 0.0, 0.0, -93.0),
        ("R5_Trigger", 0.0, 0.0, -86.0),
        ("R5_Door_S", 0.0, 0.0, -82.0),
        ("R5_Door_N", 0.0, 0.0, -104.0),
        ("R5_Spawn_1", -2.5, 0.05, -90.0),
        ("R5_Spawn_2", 2.5, 0.05, -90.0),
        ("R5_Spawn_3", -2.5, 0.05, -96.0),
        ("R5_Spawn_4", 2.5, 0.05, -96.0),
        ("R5_Spawn_5", 0.0, 0.05, -98.0),
        ("R5_Chest_Gold", 0.0, 0.05, -100.0),
        # Room 6
        ("R6_Center", 0.0, 0.0, -126.0),
        ("R6_Trigger", 0.0, 0.0, -115.0),
        ("R6_Door_S", 0.0, 0.0, -110.0),
        ("R6_Boss_Spawn", 0.0, 0.05, -129.0),
        ("R6_Boss_Add_1", -9.0, 0.05, -122.0),
        ("R6_Boss_Add_2", 9.0, 0.05, -122.0),
        ("R6_Boss_Add_3", -8.5, 0.05, -132.0),
        ("R6_Boss_Add_4", 8.5, 0.05, -132.0),
        ("R6_Boss_Drop_Anchor", 0.0, 0.05, -126.0),
        ("R6_Portal_Cap2", 0.0, 0.05, -138.5),
    ]
    for name, gx, gy, gz in anchors:
        add_anchor(col_anc, name, gx, gy, gz)

    for mb in b.values():
        mb.finalize()

    def _render_dungeon():
        if preview_dir is None:
            return
        setup_eevee_world(bg_rgb=(0.014, 0.016, 0.028))
        col_lgt = make_collection("PreviewLights")
        add_preview_sun(col_lgt, (50, 0, -25), (0.50, 0.60, 0.90), energy=1.18)
        for obj in col_anc.objects:
            if obj.name.startswith("Torch_"):
                gp = (obj.location.x, obj.location.z, -obj.location.y)
                add_preview_light(col_lgt, f"L_{obj.name}", gp, (1.0, 0.54, 0.18), energy=780.0, radius=0.45)
        add_preview_light(col_lgt, "L_Crys_R3_A", (-5.2, 2.2, -39.5), (0.20, 0.96, 0.92), energy=950.0, radius=0.8)
        add_preview_light(col_lgt, "L_Crys_R3_B", (5.2, 2.2, -46.8), (1.0, 0.64, 0.20), energy=900.0, radius=0.8)
        add_preview_light(col_lgt, "L_Crys_Cave", (19.5, 2.5, -43.0), (0.28, 0.95, 0.90), energy=850.0, radius=0.9)
        add_preview_light(col_lgt, "L_Abyss_1", (-10.0, -6.5, -93.0), (0.16, 0.78, 0.95), energy=2400.0, radius=3.0)
        add_preview_light(col_lgt, "L_Abyss_2", (10.0, -6.5, -93.0), (0.16, 0.78, 0.95), energy=2400.0, radius=3.0)
        add_preview_light(col_lgt, "L_Boss_Sigil", (0.0, 4.0, -126.0), (0.62, 0.36, 1.0), energy=1250.0, radius=1.5)
        add_preview_light(col_lgt, "L_Boss_Portal", (0.0, 3.8, -138.0), (0.56, 0.30, 1.0), energy=1300.0, radius=1.4)

        render_camera_shot(col_lgt, preview_dir / "preview_r2_antorchas.png", target_g=(0.0, 0.8, -15.5), cam_offset_g=(0.0, 11.5, 11.5), fov_deg=42.0)
        render_camera_shot(col_lgt, preview_dir / "preview_r3_cristales.png", target_g=(2.5, 0.8, -43.0), cam_offset_g=(0.0, 12.0, 13.0), fov_deg=42.0)
        render_camera_shot(col_lgt, preview_dir / "preview_r5_puente.png", target_g=(0.0, 0.2, -93.0), cam_offset_g=(0.0, 11.5, 12.0), fov_deg=42.0)
        render_camera_shot(col_lgt, preview_dir / "preview_r6_santuario.png", target_g=(0.0, 1.2, -127.0), cam_offset_g=(0.0, 13.5, 15.5), fov_deg=44.0)

    finalize_and_export(OUT_WORLDS / "cap1_mazmorra.glb", [col_geo, col_col, col_anc], _render_dungeon if preview_dir else None)


# ---------------------------------------------------------------------------
# V3 MODULAR SUBCHAPTER KIT (ROOM_PITCH = 30.0m, 24x24m rooms + 6m corridors)
# ---------------------------------------------------------------------------


def add_uv01_floor_panel_g(mb: MeshBuilder, x0: float, x1: float, z0: float, z1: float, y: float = 0.04) -> None:
    v0 = mb.bm.verts.new(g_to_b(x0, y, z1))
    v1 = mb.bm.verts.new(g_to_b(x1, y, z1))
    v2 = mb.bm.verts.new(g_to_b(x1, y, z0))
    v3 = mb.bm.verts.new(g_to_b(x0, y, z0))
    f = mb.bm.faces.new((v0, v1, v2, v3))
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[mb.uv_layer].uv = uv
    mb.bm.normal_update()


def add_banner_g(b: dict[str, MeshBuilder], x: float, z: float, y_top: float = 5.4, yaw_deg: float = 0.0) -> None:
    b["iron"].add_rot_box_g((x, y_top, z), (1.42, 0.09, 0.09), rot_y_deg=yaw_deg, uv_scale=1.0)
    b["banner_cloth"].add_rot_box_g((x, y_top - 1.48, z), (1.18, 2.85, 0.05), rot_y_deg=yaw_deg, uv_scale=0.34)
    b["brass"].add_rot_box_g((x, y_top - 2.94, z), (1.22, 0.12, 0.06), rot_y_deg=yaw_deg, uv_scale=1.0)


def add_chain_drop_g(b: dict[str, MeshBuilder], x: float, z: float, y_top: float = 7.4, links: int = 8) -> None:
    for k in range(links):
        b["iron"].add_rot_box_g((x, y_top - k * 0.34, z), (0.10, 0.28, 0.06 if k % 2 == 0 else 0.12), rot_y_deg=(90 if k % 2 else 0), uv_scale=1.0)


def build_modular_24_shell(
    b: dict[str, MeshBuilder],
    col_col,
    col_mat,
    col_anc,
    floor_mat: str = "flagstone",
    wall_h: float = 8.4,
    with_outer_cliffs: bool = True,
    seed: int = 1,
) -> None:
    """Standard 24m x 24m modular room (X,Z in [-12,12]) with 4.8m doorways on N/S/E/W.

    Outer dark basalt skirt stays strictly within [-15, 15] so ROOM_PITCH=30.0
    rooms snap together cleanly with ZERO overlap & ZERO visible outer void!
    """
    half = 12.0
    door_half = 2.4  # 4.8m doorway!
    # Continuous non-overlapping basalt skirt flush with ROOM_PITCH=30.0 neighbors
    b["basalt_dark"].add_floor_quad_g(-15.0, 15.0, -15.0, 15.0, gy=-1.15, uv_scale=0.14)
    b[floor_mat].add_box_g(-12.2, 12.2, -0.5, 0.0, -12.2, 12.2, uv_scale=0.28)
    add_collider_box(col_col, col_mat, "Col_Floor_Main", -12.4, 12.4, -0.5, 0.0, -12.4, 12.4)

    # Stone cross-walkway accent framing all 4 doorways cleanly
    b["stone_trim"].add_box_g(-2.4, 2.4, -0.02, 0.028, -12.0, 12.0, uv_scale=0.35)
    b["stone_trim"].add_box_g(-12.0, 12.0, -0.02, 0.028, -2.4, 2.4, uv_scale=0.35)

    # North wall split around Door_N ([-2.4, 2.4])
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_N_L", -14.0, -door_half, -14.0, -half, height=wall_h, buttress_step=4.8)
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_N_R", door_half, 14.0, -14.0, -half, height=wall_h, buttress_step=4.8)
    build_archway_g(b, col_col, col_mat, "Arch_N", 0.0, -12.8, width=4.8, height=4.6, depth=1.8, axis="Z", add_colliders=False)

    # South cutaway parapet split around Door_S (low visual for camera sightlines, tall collider!)
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_S_L", -14.0, -door_half, half, 13.8, height=4.8, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_S_R", door_half, 14.0, half, 13.8, height=4.8, low_south_cutaway=True)

    # West wall split around Door_W
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_W_N", -14.0, -half, -14.0, -door_half, height=wall_h, buttress_step=4.8)
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_W_S", -14.0, -half, door_half, 14.0, height=wall_h, buttress_step=4.8)
    build_archway_g(b, col_col, col_mat, "Arch_W", -12.8, 0.0, width=4.8, height=4.6, depth=1.8, axis="X", add_colliders=False)

    # East wall split around Door_E
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_E_N", half, 14.0, -14.0, -door_half, height=wall_h, buttress_step=4.8)
    add_wall_with_buttresses_g(b, col_col, col_mat, "Col_Wall_E_S", half, 14.0, door_half, 14.0, height=wall_h, buttress_step=4.8)
    build_archway_g(b, col_col, col_mat, "Arch_E", 12.8, 0.0, width=4.8, height=4.6, depth=1.8, axis="X", add_colliders=False)

    # Decorative carved wainscot trim along N/W/E interior walls
    for x0, x1 in ((-12.0, -3.4), (3.4, 12.0)):
        b["stone_carved"].add_box_g(x0, x1, 0.45, 1.55, -12.05, -11.78, uv_scale=0.35)
    for z0, z1 in ((-12.0, -3.4), (3.4, 12.0)):
        b["stone_carved"].add_box_g(-12.05, -11.78, 0.45, 1.55, z0, z1, uv_scale=0.35)
        b["stone_carved"].add_box_g(11.78, 12.05, 0.45, 1.55, z0, z1, uv_scale=0.35)

    # Heavy corner piers grounding the room silhouette
    for sx in (-12.0, 12.0):
        for sz, ph in ((-12.0, wall_h + 0.8), (12.0, 2.8)):
            add_pillar_g(b, col_col, col_mat, f"Corner_{int(sx)}_{int(sz)}", sx, sz, height=ph, radius=1.02, broken=(sz > 0), add_collider=False)

    if with_outer_cliffs:
        # Corner basalt rock mounds kept strictly inside [-14.8, 14.8] so adjacent rooms NEVER clip!
        rng = random.Random(seed)
        for sx, sz in [(-13.8, -13.8), (13.8, -13.8), (-14.2, -7.8), (14.2, -7.8), (-14.2, 7.8), (14.2, 7.8)]:
            h = rng.uniform(5.5, 9.2)
            b["basalt"].add_rock_g((sx, -0.8 + h * 0.42, sz), (2.2, h * 0.56, 2.2), seed=seed * 73 + int(sx * 3 + sz), subdiv=1, crag=0.38)

    # Standard 4 doorway anchors
    add_anchor(col_anc, "Door_N", 0.0, 0.0, -12.0)
    add_anchor(col_anc, "Door_S", 0.0, 0.0, 12.0)
    add_anchor(col_anc, "Door_E", 12.0, 0.0, 0.0)
    add_anchor(col_anc, "Door_W", -12.0, 0.0, 0.0)


def build_mod_room_start(preview_dir: Path | None = None) -> None:
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModStart_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    build_modular_24_shell(b, col_col, mats["collider"], col_anc, floor_mat="flagstone", wall_h=8.4, seed=901)
    # Carved Stele of the 4 Seals off-center West (walkways 100% open!)
    b["stone_trim"].add_rot_box_g((-6.4, 0.22, -6.2), (2.3, 0.44, 1.15), rot_y_deg=32, uv_scale=0.38)
    b["basalt"].add_rot_box_g((-6.4, 1.65, -6.2), (1.72, 2.65, 0.48), rot_y_deg=32, rot_x_deg=-4, uv_scale=0.45)
    b["stone_trim"].add_rot_box_g((-6.4, 2.98, -6.28), (1.92, 0.24, 0.60), rot_y_deg=32, rot_x_deg=-4, uv_scale=0.42)
    # 4 Seal glowing golden emblems across the stele face!
    ca, sa = math.cos(math.radians(32)), math.sin(math.radians(32))
    for i, (lx, ly, mk) in enumerate([(-0.44, 2.02, "rune_gold"), (0.44, 2.02, "crystal_teal"), (-0.44, 1.24, "crystal_violet"), (0.44, 1.24, "rune_crimson")]):
        rx = -6.4 + lx * ca + 0.26 * sa
        rz = -6.2 - lx * sa + 0.26 * ca
        b[mk].add_rot_box_g((rx, ly, rz), (0.30, 0.30, 0.06), rot_y_deg=32, rot_x_deg=-4, uv_scale=0.9)
    add_collider_box(col_col, mats["collider"], "Col_Start_Stele", -7.4, -5.4, 0.0, 3.2, -7.2, -5.2)

    # Ruined entrance stairs inset in NW corner + moss & crates + banners
    for i in range(4):
        b["stone_trim"].add_box_g(-10.8, -7.6, 0.0, 0.30 * (i + 1), 6.2 + i * 0.85, 7.1 + i * 0.85, uv_scale=0.35)
    b["mossy_stone"].add_box_g(-11.8, -5.8, -0.02, 0.025, 4.6, 11.4, uv_scale=0.28)
    b["mossy_stone"].add_box_g(6.0, 11.8, -0.02, 0.025, -11.4, -5.2, uv_scale=0.28)
    add_crate_barrel_cluster_g(b, 8.6, 8.2, seed=911)
    add_crystal_cluster_g(b, 9.2, -8.8, kind="crystal_teal", scale=1.05, seed=912)
    add_crystal_cluster_g(b, -9.2, -9.2, kind="crystal_amber", scale=0.85, seed=913)
    add_banner_g(b, -5.2, -11.68, y_top=5.6, yaw_deg=0.0)
    add_banner_g(b, 5.2, -11.68, y_top=5.6, yaw_deg=0.0)
    add_rubble_stones_g(b, -8.0, -3.5, count=4, spread=1.2, seed=914)
    add_rubble_stones_g(b, 8.2, 4.2, count=3, spread=1.1, seed=915)
    add_uv01_floor_panel_g(b["carpet_crimson"], -1.6, 1.6, -4.5, 4.5, y=0.042)

    add_torch_sconce_g(b, col_anc, 1, -3.8, 2.8, -11.9, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 2, 3.8, 2.8, -11.9, (0.0, 1.0))
    add_brazier_g(b, col_anc, 3, -5.6, 4.8, height=1.15)
    add_brazier_g(b, col_anc, 4, 5.6, 4.8, height=1.15)
    add_anchor(col_anc, "Spawn_Center", 0.0, 0.05, 0.0)

    for mb in b.values():
        mb.finalize()
    finalize_and_export(OUT_WORLDS / "mod_room_start.glb", [col_geo, col_col, col_anc])


def build_mod_room_combat_a(preview_dir: Path | None = None) -> None:
    """Damp gothic stone pillar arena with moss cracks, chains, rubble & wall alcoves."""
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModCombA_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    build_modular_24_shell(b, col_col, mats["collider"], col_anc, floor_mat="flagstone", wall_h=8.8, seed=1001)
    # 4 symmetric cover pillars leaving huge wide center combat ring & all 4 doorways clear!
    for ix, sx in enumerate((-5.4, 5.4)):
        for iz, sz in enumerate((-5.4, 5.4)):
            add_pillar_g(b, col_col, mats["collider"], f"Col_CombA_Pil_{ix}_{iz}", sx, sz, height=6.4, radius=0.82, broken=(ix == 1 and iz == 0))
    b["stone_trim"].add_ring_g((0.0, 0.036, 0.0), 2.8, 3.35, 0.03, segments=20, uv_scale=0.45)
    b["mossy_stone"].add_box_g(-11.8, -7.8, -0.02, 0.026, -11.8, -6.4, uv_scale=0.26)
    b["mossy_stone"].add_box_g(7.8, 11.8, -0.02, 0.026, 6.2, 11.8, uv_scale=0.26)
    add_chain_drop_g(b, -8.8, -11.2, y_top=7.8, links=9)
    add_chain_drop_g(b, 8.8, -11.2, y_top=7.8, links=9)
    add_banner_g(b, -6.6, -11.68, y_top=5.8, yaw_deg=0.0)
    add_banner_g(b, 6.6, -11.68, y_top=5.8, yaw_deg=0.0)
    add_crate_barrel_cluster_g(b, -9.6, -9.2, seed=1011)
    add_crate_barrel_cluster_g(b, 9.6, -9.0, seed=1012)
    add_crate_barrel_cluster_g(b, -9.5, 9.0, seed=1013)
    for rx, rz, sd in [(-8.6, 4.4, 1021), (8.8, -4.6, 1022), (-4.2, -9.8, 1023), (4.5, 9.6, 1024)]:
        add_rubble_stones_g(b, rx, rz, count=4, spread=1.1, seed=sd)

    add_torch_sconce_g(b, col_anc, 1, -4.0, 2.8, -11.9, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 2, 4.0, 2.8, -11.9, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 3, -11.9, 2.8, -5.2, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 4, 11.9, 2.8, -5.2, (-1.0, 0.0))
    add_brazier_g(b, col_anc, 5, -8.8, 0.0, height=1.15)
    add_brazier_g(b, col_anc, 6, 8.8, 0.0, height=1.15)

    for i, (gx, gz) in enumerate([(-7.8, -7.8), (7.8, -7.8), (-8.4, 5.2), (8.4, 5.2), (0.0, -7.4), (0.0, 7.2)], 1):
        add_anchor(col_anc, f"Spawn_{i}", gx, 0.05, gz)
    for i, (gx, gz) in enumerate([(-3.2, -8.8), (3.2, -8.8), (-9.2, -2.6), (9.2, -2.6), (-3.2, 8.6), (3.2, 8.6)], 1):
        add_anchor(col_anc, f"Prop_{i}", gx, 0.05, gz)

    for mb in b.values():
        mb.finalize()

    def _render():
        if preview_dir is None:
            return
        setup_eevee_world(bg_rgb=(0.015, 0.018, 0.032))
        col_lgt = make_collection("PreviewLights")
        add_preview_sun(col_lgt, (50, 0, -25), (0.50, 0.62, 0.90), energy=1.15)
        for obj in col_anc.objects:
            if obj.name.startswith("Torch_"):
                gp = (obj.location.x, obj.location.z, -obj.location.y)
                add_preview_light(col_lgt, f"L_{obj.name}", gp, (1.0, 0.54, 0.18), energy=780.0, radius=0.45)
        render_camera_shot(col_lgt, preview_dir / "preview_mod_combat_a.png", target_g=(0.0, 0.8, 0.0), cam_offset_g=(0.0, 13.0, 15.0), fov_deg=42.0)

    finalize_and_export(OUT_WORLDS / "mod_room_combat_a.glb", [col_geo, col_col, col_anc], _render if preview_dir else None)


def build_mod_room_combat_b(preview_dir: Path | None = None) -> None:
    """Bioluminescent crystal cavern grotto with stepped basalt ledges & reflective pools."""
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModCombB_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    build_modular_24_shell(b, col_col, mats["collider"], col_anc, floor_mat="mossy_stone", wall_h=8.8, seed=1101)
    # Wet slate rune paths crisscrossing crystal cavern
    b["flagstone"].add_box_g(-3.0, 3.0, -0.02, 0.025, -12.0, 12.0, uv_scale=0.28)
    b["flagstone"].add_box_g(-12.0, 12.0, -0.02, 0.025, -3.0, 3.0, uv_scale=0.28)

    # 2 interior tactical basalt-crystal cover outcrops (crystals bursting cleanly from rock top!)
    for i, (cx, cz, kind) in enumerate([(-5.8, -5.8, "crystal_teal"), (5.8, 5.8, "crystal_amber")]):
        b["basalt"].add_rock_g((cx, 0.52, cz), (1.35, 0.85, 1.35), seed=1120 + i, subdiv=1, crag=0.35)
        add_crystal_cluster_g(b, cx, cz, gy=0.55, kind=kind, scale=1.45, seed=1110 + i)
        add_collider_box(col_col, mats["collider"], f"Col_CombB_Cover_{i}", cx - 1.3, cx + 1.3, 0.0, 3.0, cz - 1.3, cz + 1.3)

    # Perimeter bioluminescent crystal clusters erupting from rock collars
    for i, (cx, cz, kind, sc) in enumerate([
        (-9.6, -9.4, "crystal_amber", 1.7),
        (9.6, -9.4, "crystal_teal", 1.75),
        (-9.8, 9.2, "crystal_teal", 1.6),
        (9.6, 9.2, "crystal_amber", 1.55),
        (-9.8, -3.8, "crystal_teal", 1.25),
        (9.8, 3.8, "crystal_teal", 1.25),
        (5.4, -9.8, "crystal_amber", 1.20),
        (-5.4, 9.8, "crystal_amber", 1.15),
    ]):
        add_crystal_cluster_g(b, cx, cz, kind=kind, scale=sc, seed=1130 + i * 7)
    for rx, rz, sd in [(-6.0, 6.2, 1151), (6.0, -6.2, 1152), (-8.5, 4.0, 1153), (8.5, -4.0, 1154)]:
        add_rubble_stones_g(b, rx, rz, count=4, spread=1.2, seed=sd)

    add_torch_sconce_g(b, col_anc, 1, -4.2, 2.8, -11.9, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 2, 4.2, 2.8, -11.9, (0.0, 1.0))
    add_torch_sconce_g(b, col_anc, 3, -11.9, 2.8, 5.2, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 4, 11.9, 2.8, 5.2, (-1.0, 0.0))
    add_brazier_g(b, col_anc, 5, 5.6, -5.6, height=1.12)
    add_brazier_g(b, col_anc, 6, -5.6, 5.6, height=1.12)

    for i, (gx, gz) in enumerate([(-8.0, 0.0), (8.0, 0.0), (0.0, -8.2), (0.0, 8.2), (6.2, -7.2), (-6.2, 7.2)], 1):
        add_anchor(col_anc, f"Spawn_{i}", gx, 0.05, gz)
    for i, (gx, gz) in enumerate([(-3.5, -8.5), (3.5, -8.5), (-8.6, -4.2), (8.6, -4.2), (-3.5, 8.5), (3.5, 8.5)], 1):
        add_anchor(col_anc, f"Prop_{i}", gx, 0.05, gz)

    for mb in b.values():
        mb.finalize()

    def _render():
        if preview_dir is None:
            return
        setup_eevee_world(bg_rgb=(0.014, 0.020, 0.032))
        col_lgt = make_collection("PreviewLights")
        add_preview_sun(col_lgt, (50, 0, -25), (0.48, 0.62, 0.90), energy=1.1)
        for obj in col_anc.objects:
            if obj.name.startswith("Torch_"):
                gp = (obj.location.x, obj.location.z, -obj.location.y)
                add_preview_light(col_lgt, f"L_{obj.name}", gp, (1.0, 0.56, 0.20), energy=680.0, radius=0.45)
        add_preview_light(col_lgt, "L_Teal1", (-5.8, 2.2, -5.8), (0.20, 0.96, 0.92), energy=980.0, radius=0.8)
        add_preview_light(col_lgt, "L_Amb1", (5.8, 2.2, 5.8), (1.0, 0.66, 0.20), energy=920.0, radius=0.8)
        add_preview_light(col_lgt, "L_Teal2", (9.6, 2.4, -9.4), (0.20, 0.96, 0.92), energy=850.0, radius=0.8)
        render_camera_shot(col_lgt, preview_dir / "preview_mod_combat_b.png", target_g=(0.0, 0.8, 0.0), cam_offset_g=(0.0, 13.0, 15.0), fov_deg=42.0)

    finalize_and_export(OUT_WORLDS / "mod_room_combat_b.glb", [col_geo, col_col, col_anc], _render if preview_dir else None)


def build_mod_room_special(preview_dir: Path | None = None) -> None:
    """Intimate vaulted sanctuary chamber for Treasure / Marek / Taro / Oraculo / Vela / Statue."""
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModSpec_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    build_modular_24_shell(b, col_col, mats["collider"], col_anc, floor_mat="flagstone", wall_h=8.6, seed=1201)
    # Ornate inlaid circular sanctuary floor + crimson rug cross!
    add_uv01_floor_panel_g(b["carpet_crimson"], -1.6, 1.6, -7.8, 7.8, y=0.044)
    add_uv01_floor_panel_g(b["carpet_crimson"], -7.8, 7.8, -1.6, 1.6, y=0.042)
    b["stone_trim"].add_cyl_g((0.0, 0.02, 0.0), 3.6, 3.4, 0.04, segments=16, uv_scale=0.35)
    b["basalt_dark"].add_cyl_g((0.0, 0.038, 0.0), 2.9, 2.8, 0.02, segments=16, uv_scale=0.45)
    b["rune_gold"].add_ring_g((0.0, 0.052, 0.0), 2.65, 2.82, 0.02, segments=24, uv_scale=0.5)

    # Framing vaulted columns at corners
    for sx in (-6.8, 6.8):
        for sz in (-6.8, 6.8):
            add_pillar_g(b, col_col, mats["collider"], f"Col_Spec_Pil_{int(sx)}_{int(sz)}", sx, sz, height=6.8, radius=0.68, broken=False)
    for bx, bz, yaw in [(-4.8, -11.68, 0), (4.8, -11.68, 0), (-11.68, -4.8, 90), (11.68, -4.8, -90)]:
        add_banner_g(b, bx, bz, y_top=5.6, yaw_deg=yaw)
    add_crystal_cluster_g(b, -9.8, -9.6, kind="crystal_amber", scale=1.05, seed=1211)
    add_crystal_cluster_g(b, 9.8, -9.6, kind="crystal_teal", scale=1.05, seed=1212)
    add_crate_barrel_cluster_g(b, -9.6, 9.2, seed=1213)
    add_crate_barrel_cluster_g(b, 9.6, 9.2, seed=1214)

    add_brazier_g(b, col_anc, 1, -4.4, -4.4, height=1.18)
    add_brazier_g(b, col_anc, 2, 4.4, -4.4, height=1.18)
    add_brazier_g(b, col_anc, 3, -4.4, 4.4, height=1.18)
    add_brazier_g(b, col_anc, 4, 4.4, 4.4, height=1.18)

    add_anchor(col_anc, "Special_Center", 0.0, 0.05, 0.0)
    add_anchor(col_anc, "Side_Prop_1", -6.2, 0.05, -2.5)
    add_anchor(col_anc, "Side_Prop_2", 6.2, 0.05, -2.5)
    add_anchor(col_anc, "Side_Prop_3", 0.0, 0.05, -6.2)

    for mb in b.values():
        mb.finalize()
    finalize_and_export(OUT_WORLDS / "mod_room_special.glb", [col_geo, col_col, col_anc])


def build_mod_room_corridor() -> None:
    """6.0m long x 4.8m wide arched stone tunnel with iron grates & 2 sconces."""
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModCorr_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    b["basalt_dark"].add_floor_quad_g(-6.2, 6.2, -3.0, 3.0, gy=-1.15, uv_scale=0.16)
    b["flagstone"].add_box_g(-2.8, 2.8, -0.5, 0.0, -3.0, 3.0, uv_scale=0.30)
    add_collider_box(col_col, mats["collider"], "Col_Corr_Floor", -2.8, 2.8, -0.5, 0.0, -3.1, 3.1)

    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Corr_W", -4.6, -2.4, -3.0, 3.0, height=6.4, buttress_step=4.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Corr_E", 2.4, 4.6, -3.0, 3.0, height=6.4, buttress_step=4.0)
    # Recessed wrought-iron side grates & twin end archways
    for sgn in (-1.0, 1.0):
        for bi in (-1.2, -0.6, 0.0, 0.6, 1.2):
            b["iron"].add_box_g(sgn * 2.34 - 0.04, sgn * 2.34 + 0.04, 1.8, 3.2, bi - 0.04, bi + 0.04, uv_scale=1.0)
    build_archway_g(b, col_col, mats["collider"], "Corr_Arch_N", 0.0, -2.35, width=4.8, height=4.6, depth=1.3, axis="Z", add_colliders=False)
    build_archway_g(b, col_col, mats["collider"], "Corr_Arch_S", 0.0, 2.35, width=4.8, height=4.6, depth=1.3, axis="Z", add_colliders=False)

    add_torch_sconce_g(b, col_anc, 1, -2.4, 2.6, 0.0, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 2, 2.4, 2.6, 0.0, (-1.0, 0.0))

    for mb in b.values():
        mb.finalize()
    finalize_and_export(OUT_WORLDS / "mod_room_corridor.glb", [col_geo, col_col, col_anc])


def build_mod_door_plug() -> None:
    """5.2m wide x 6.5m tall x 2.2m thick carved stone & rock plug wall + collider."""
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModPlug_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    b["dungeon_stone"].add_box_g(-2.6, 2.6, -0.4, 6.4, -1.0, 1.0, uv_scale=0.28)
    b["stone_carved"].add_box_g(-2.55, 2.55, 0.45, 1.60, -1.12, 1.12, uv_scale=0.35)
    b["stone_trim"].add_box_g(-2.68, 2.68, -0.1, 0.48, -1.18, 1.18, uv_scale=0.36)
    b["stone_trim"].add_box_g(-2.68, 2.68, 5.9, 6.48, -1.18, 1.18, uv_scale=0.36)
    add_rubble_stones_g(b, 0.0, 1.25, count=3, spread=1.4, seed=1301)
    add_collider_box(col_col, mats["collider"], "Col_Door_Plug", -2.65, 2.65, -0.4, 6.8, -1.1, 1.1)

    for mb in b.values():
        mb.finalize()
    finalize_and_export(OUT_WORLDS / "mod_door_plug.glb", [col_geo, col_col, col_anc])


def build_mod_room_boss(preview_dir: Path | None = None) -> None:
    """Monumental 30m x 30m subterranean boss cathedral for 1-5 El Hombre Vacio."""
    clear_scene()
    mats = build_materials()
    col_geo, col_col, col_anc = make_collection("Geometry"), make_collection("Colliders"), make_collection("Anchors")
    b = {k: MeshBuilder(f"ModBoss_{k}", m, col_geo) for k, m in mats.items() if k != "collider"}

    # Deep misty abyss surrounding the cathedral (zero visible outer edge!)
    b["chasm_mist"].add_floor_quad_g(-36.0, 36.0, -36.0, 36.0, gy=-10.0, uv_scale=0.08)
    b["flagstone"].add_box_g(-15.5, 15.5, -0.6, 0.0, -15.5, 15.5, uv_scale=0.25)
    add_collider_box(col_col, mats["collider"], "Col_Boss_Floor", -15.6, 15.6, -0.6, 0.0, -15.6, 15.6)

    # Carved basalt Void Sigil inlaid cleanly ABOVE hollow stone collar ring (ZERO z-occlusion!)
    b["stone_trim"].add_ring_g((0.0, 0.016, 0.0), 6.75, 7.35, 0.032, segments=32, uv_scale=0.32)
    b["void_sigil"].add_planar_disc_uv01_g((0.0, 0.024, 0.0), radius=6.82, segments=36)

    # Towering cathedral masonry walls (North/West/East >= 11m; South cutaway parapet around Door_S=+15.0)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Boss_W", -17.4, -15.0, -17.0, 16.5, height=11.5, buttress_step=5.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Boss_E", 15.0, 17.4, -17.0, 16.5, height=11.5, buttress_step=5.2)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Boss_N", -17.4, 17.4, -17.6, -15.0, height=12.4, buttress_step=5.4)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Boss_S_L", -17.4, -2.4, 15.0, 16.8, height=5.0, low_south_cutaway=True)
    add_wall_with_buttresses_g(b, col_col, mats["collider"], "Col_Boss_S_R", 2.4, 17.4, 15.0, 16.8, height=5.0, low_south_cutaway=True)

    # 6 grand fluted broken columns flanking LEFT & RIGHT wings (60k deg -> N/S 100% open!)
    for idx in range(6):
        ang = math.radians(idx * 60.0)
        px = math.cos(ang) * 11.8
        pz = math.sin(ang) * 11.2
        add_pillar_g(b, col_col, mats["collider"], f"Col_Boss_Pil_{idx}", px, pz, height=9.8 if idx % 2 == 0 else 7.8, radius=0.96, broken=(idx in (1, 4)))

    # Hanging iron chains & tattered banners
    for sx in (-10.2, 10.2):
        add_chain_drop_g(b, sx, -14.2, y_top=10.6, links=12)
        add_banner_g(b, sx, -14.68, y_top=7.6, yaw_deg=0.0)
    # Carved stone relief bands & violet crystals inside basalt collars
    b["stone_carved"].add_box_g(-15.0, 15.0, 0.5, 1.8, -15.05, -14.75, uv_scale=0.32)
    for i, (cx, cz, sc) in enumerate([(-13.2, -13.0, 1.85), (13.2, -13.0, 1.85), (-13.4, 12.6, 1.55), (13.4, 12.6, 1.55)]):
        add_crystal_cluster_g(b, cx, cz, kind="crystal_violet", scale=sc, seed=1400 + i)

    # Northern Portal Dais (Portal_Cap2 = (0, 0.05, -11.5))
    b["stone_trim"].add_box_g(-5.8, 5.8, -0.1, 0.05, -14.6, -8.4, uv_scale=0.32, bevel=0.05)
    b["basalt_dark"].add_box_g(-5.0, 5.0, 0.03, 0.06, -13.9, -9.1, uv_scale=0.35)
    b["rune_violet"].add_ring_g((0.0, 0.068, -11.5), 2.1, 2.38, 0.025, segments=20, uv_scale=0.45)
    b["rune_violet"].add_box_g(-0.18, 0.18, 0.008, 0.022, -9.4, -6.7, uv_scale=0.5)
    build_archway_g(b, col_col, mats["collider"], "BossPortalFrame", 0.0, -13.0, width=4.8, height=6.2, depth=1.8, axis="Z", add_colliders=False)

    # Surrounding abyssal jagged rock spires outside walls
    add_rock_ridge_line_g(b["basalt"], [(-24, -18), (-26, -6), (-25, 8), (24, -18), (26, -6), (25, 8)], base_y=-10.0, h_min=16.0, h_max=28.0, sx_range=(4.5, 7.0), seed=1411, subdiv=1)
    add_rock_ridge_line_g(b["basalt"], [(-18, -24), (-6, -26), (6, -26), (18, -24)], base_y=-10.0, h_min=18.0, h_max=30.0, sx_range=(4.8, 7.5), seed=1412, subdiv=1)

    add_brazier_g(b, col_anc, 1, -8.2, 11.4, height=1.35, scale=1.18)
    add_brazier_g(b, col_anc, 2, 8.2, 11.4, height=1.35, scale=1.18)
    add_brazier_g(b, col_anc, 3, -8.2, -10.8, height=1.35, scale=1.18)
    add_brazier_g(b, col_anc, 4, 8.2, -10.8, height=1.35, scale=1.18)
    add_torch_sconce_g(b, col_anc, 5, -14.9, 3.6, -5.0, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 6, 14.9, 3.6, -5.0, (-1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 7, -14.9, 3.6, 5.0, (1.0, 0.0))
    add_torch_sconce_g(b, col_anc, 8, 14.9, 3.6, 5.0, (-1.0, 0.0))

    add_anchor(col_anc, "Door_S", 0.0, 0.0, 15.0)
    add_anchor(col_anc, "Boss_Spawn", 0.0, 0.05, -2.5)
    add_anchor(col_anc, "Boss_Add_1", -9.5, 0.05, 4.0)
    add_anchor(col_anc, "Boss_Add_2", 9.5, 0.05, 4.0)
    add_anchor(col_anc, "Boss_Add_3", -9.5, 0.05, -7.0)
    add_anchor(col_anc, "Boss_Add_4", 9.5, 0.05, -7.0)
    add_anchor(col_anc, "Boss_Drop_Anchor", 0.0, 0.05, 0.0)
    add_anchor(col_anc, "Portal_Cap2", 0.0, 0.05, -11.5)

    for mb in b.values():
        mb.finalize()

    def _render():
        if preview_dir is None:
            return
        setup_eevee_world(bg_rgb=(0.012, 0.012, 0.025))
        col_lgt = make_collection("PreviewLights")
        add_preview_sun(col_lgt, (50, 0, -25), (0.48, 0.56, 0.90), energy=1.05)
        for obj in col_anc.objects:
            if obj.name.startswith("Torch_"):
                gp = (obj.location.x, obj.location.z, -obj.location.y)
                add_preview_light(col_lgt, f"L_{obj.name}", gp, (1.0, 0.54, 0.18), energy=820.0, radius=0.45)
        add_preview_light(col_lgt, "L_Sigil", (0.0, 4.0, 0.0), (0.64, 0.36, 1.0), energy=1300.0, radius=1.5)
        add_preview_light(col_lgt, "L_Portal", (0.0, 3.8, -11.5), (0.58, 0.30, 1.0), energy=1350.0, radius=1.4)
        render_camera_shot(col_lgt, preview_dir / "preview_mod_boss.png", target_g=(0.0, 1.0, -1.0), cam_offset_g=(0.0, 14.5, 17.5), fov_deg=44.0)

    finalize_and_export(OUT_WORLDS / "mod_room_boss.glb", [col_geo, col_col, col_anc], _render if preview_dir else None)


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--previews", action="store_true")
    ap.add_argument("--preview-dir", type=str, default=str(DEFAULT_PREVIEW_DIR))
    ap.add_argument("--only", choices=["all", "lobby", "dungeon", "modular", "v3"], default="v3")
    return ap.parse_args(argv)


def main() -> None:
    args = parse_args()
    pdir = Path(args.preview_dir) if args.previews else None
    if args.only in ("all", "lobby", "v3"):
        build_lobby(pdir)
    if args.only in ("all", "dungeon"):
        build_dungeon(pdir)
    if args.only in ("all", "modular", "v3"):
        build_mod_room_start(pdir)
        build_mod_room_combat_a(pdir)
        build_mod_room_combat_b(pdir)
        build_mod_room_special(pdir)
        build_mod_room_corridor()
        build_mod_door_plug()
        build_mod_room_boss(pdir)


if __name__ == "__main__":
    main()

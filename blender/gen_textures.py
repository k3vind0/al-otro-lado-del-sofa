#!/usr/bin/env python3
"""Generate warm, tactile handcrafted diorama textures (PIL + numpy).

Outputs tileable and bespoke PNG textures into assets/textures/diorama_*.png.
Strictly avoids pure #000000 black (uses warm umber / soft indigo shadows).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
TEX_DIR = REPO_ROOT / "assets" / "textures"


def _clamp_u8(arr: np.ndarray) -> np.ndarray:
    return np.clip(arr, 18, 255).astype(np.uint8)


def _hex(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32)


def _tileable_noise(size: int, seed: int, freq: int = 8) -> np.ndarray:
    """Simple smooth periodic value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((freq, freq), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size * freq
    x0 = np.floor(xx).astype(int) % freq
    y0 = np.floor(yy).astype(int) % freq
    x1 = (x0 + 1) % freq
    y1 = (y0 + 1) % freq
    fx = xx - np.floor(xx)
    fy = yy - np.floor(yy)
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    n00 = grid[y0, x0]
    n10 = grid[y0, x1]
    n01 = grid[y1, x0]
    n11 = grid[y1, x1]
    nx0 = n00 * (1.0 - sx) + n10 * sx
    nx1 = n01 * (1.0 - sx) + n11 * sx
    return nx0 * (1.0 - sy) + nx1 * sy


def _fbm(size: int, seed: int, octaves: tuple[int, ...] = (4, 8, 16, 32)) -> np.ndarray:
    total = np.zeros((size, size), dtype=np.float32)
    weight = 0.0
    amp = 1.0
    for i, f in enumerate(octaves):
        total += _tileable_noise(size, seed + i * 37, f) * amp
        weight += amp
        amp *= 0.5
    return total / weight


def _save(img: Image.Image, name: str) -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    path = TEX_DIR / f"diorama_{name}.png"
    img.convert("RGB").save(path, format="PNG", optimize=True)


def gen_wood(name: str, base_hex: str, grain_hex: str, groove_hex: str, planks: int, seed: int, size: int = 384) -> None:
    base = _hex(base_hex)
    grain = _hex(grain_hex)
    groove = _hex(groove_hex)

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n_lo = _fbm(size, seed, (4, 8, 16))
    n_hi = _tileable_noise(size, seed + 99, 32)
    # Periodic horizontal grain waves along X
    plank_h = size / planks
    plank_idx = np.floor(yy / plank_h).astype(int)
    rng = np.random.default_rng(seed + 5)
    plank_tint = rng.uniform(-0.07, 0.07, size=planks).astype(np.float32)[plank_idx]
    plank_phase = rng.uniform(0, 6.28, size=planks).astype(np.float32)[plank_idx]

    rings = np.sin((yy * 0.24 + n_lo * 14.0 + plank_phase) + np.sin(xx * 2.0 * math.pi / size * 2.0) * 1.4)
    grain_mask = np.clip(0.5 + 0.5 * rings, 0.0, 1.0) ** 1.6
    streak = _tileable_noise(size, seed + 201, 64) * 0.10 + (n_hi - 0.5) * 0.08

    col = base[None, None, :] * (1.0 - 0.34 * grain_mask[:, :, None]) + grain[None, None, :] * (0.34 * grain_mask[:, :, None])
    col *= (1.0 + plank_tint[:, :, None] + streak[:, :, None])

    # Subtle plank grooves + vertical butt joints staggered per plank
    local_y = np.mod(yy, plank_h)
    groove_y = (local_y < 2.2) | (local_y > plank_h - 1.5)
    joint_x = ((plank_idx * 173 + 67) % size)
    groove_x = np.abs(xx - joint_x) < 1.5
    mask_g = groove_y | groove_x
    col[mask_g] = col[mask_g] * 0.42 + groove * 0.58

    # Soft specular wood pore highlight just below groove
    hi_y = (local_y >= 2.2) & (local_y < 4.0)
    col[hi_y] += 9.0

    # A couple gentle wood knots
    for _ in range(3):
        kx = float(rng.uniform(0.1, 0.9) * size)
        ky = float(rng.uniform(0.1, 0.9) * size)
        dx = np.minimum(np.abs(xx - kx), size - np.abs(xx - kx)) / 18.0
        dy = np.minimum(np.abs(yy - ky), size - np.abs(yy - ky)) / 7.5
        d2 = dx * dx + dy * dy
        knot = np.exp(-d2 * 1.8)
        col = col * (1.0 - 0.28 * knot[:, :, None]) + groove[None, None, :] * (0.28 * knot[:, :, None])

    _save(Image.fromarray(_clamp_u8(col)), name)


def gen_cardboard(size: int = 384) -> None:
    base = _hex("#C3986B")
    rib = _hex("#A67C52")
    fleck_light = _hex("#E1C29B")
    fleck_dark = _hex("#7B5738")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    flute = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi * 24.0 / size))
    n = _fbm(size, 42, (4, 8, 16, 32))
    col = base[None, None, :] * (0.88 + 0.16 * n[:, :, None])
    col = col * (1.0 - 0.20 * flute[:, :, None]) + rib[None, None, :] * (0.20 * flute[:, :, None])

    rng = np.random.default_rng(77)
    speck = rng.random((size, size))
    col[speck > 0.985] = fleck_light
    col[speck < 0.014] = fleck_dark

    _save(Image.fromarray(_clamp_u8(col)), "cardboard")


def gen_cardboard_edge(size: int = 256) -> None:
    outer = _hex("#C99E70")
    inner_wave = _hex("#B28357")
    hollow = _hex("#5B412D")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n = _fbm(size, 108, (8, 16, 32))

    col = np.broadcast_to(outer, (size, size, 3)).copy()
    col *= (0.90 + 0.14 * n[:, :, None])

    # Three-layer corrugated sandwich repeating vertically
    band_y = np.mod(yy, size / 4.0) / (size / 4.0)
    wave = 0.5 + 0.28 * np.sin(xx * (2.0 * math.pi * 14.0 / size))
    in_core = (band_y > 0.20) & (band_y < 0.80)
    on_wave = np.abs(band_y - wave) < 0.10
    col[in_core] = hollow * (0.90 + 0.18 * n[in_core, None])
    col[in_core & on_wave] = inner_wave * (0.92 + 0.16 * n[in_core & on_wave, None])
    _save(Image.fromarray(_clamp_u8(col)), "cardboard_edge")


def gen_masking_tape(size: int = 256) -> None:
    base = _hex("#F2E4C2")
    dark = _hex("#DCC89E")
    n = _fbm(size, 19, (4, 8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    crinkle = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi * 10.0 / size) + n * 4.5)
    col = base[None, None, :] * (0.90 + 0.14 * crinkle[:, :, None])
    col = col * 0.82 + dark[None, None, :] * 0.18 * n[:, :, None]
    _save(Image.fromarray(_clamp_u8(col)), "masking_tape")


def gen_wallpaper(name: str, stripe_a: str, stripe_b: str, motif_hex: str, size: int = 384) -> None:
    a = _hex(stripe_a)
    b = _hex(stripe_b)
    m = _hex(motif_hex)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n = _fbm(size, 63, (8, 16, 32))
    stripe_w = size / 8.0
    in_b = (np.floor(xx / stripe_w).astype(int) % 2) == 1
    col = np.where(in_b[:, :, None], b[None, None, :], a[None, None, :]).copy()
    # Subtle fine pinstripe border
    edge = np.mod(xx, stripe_w) < 2.2
    col[edge] = col[edge] * 0.82 + m * 0.18
    # Paper fiber texture
    col *= (0.93 + 0.12 * n[:, :, None])

    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    mc = tuple(int(v) for v in m)
    # Delicate tiny stars & dots scattered cleanly in stripes
    cols = 8
    rows = 6
    for r in range(rows):
        for c in range(cols):
            cx = int((c + 0.5) * stripe_w)
            cy = int((r + 0.5 + (0.5 if c % 2 else 0.0)) * (size / rows)) % size
            if c % 2 == 1:
                pts = []
                for k in range(8):
                    ang = k * math.pi / 4.0
                    rad = 6.5 if k % 2 == 0 else 2.6
                    pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
                draw.polygon(pts, fill=mc)
            else:
                draw.ellipse((cx - 2.4, cy - 2.4, cx + 2.4, cy + 2.4), fill=mc)
    _save(img, name)


def gen_fabric(name: str, base_hex: str, weave_hex: str, seed: int, size: int = 256) -> None:
    base = _hex(base_hex)
    wv = _hex(weave_hex)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n = _fbm(size, seed, (4, 8, 16))
    twill = 0.5 + 0.5 * np.sin((xx + yy) * (2.0 * math.pi * 24.0 / size))
    cross = 0.5 + 0.5 * np.sin((xx - yy) * (2.0 * math.pi * 24.0 / size))
    pattern = 0.55 * twill + 0.45 * cross
    col = base[None, None, :] * (1.0 - 0.22 * pattern[:, :, None]) + wv[None, None, :] * (0.22 * pattern[:, :, None])
    col *= (0.91 + 0.14 * n[:, :, None])
    _save(Image.fromarray(_clamp_u8(col)), name)


def gen_rug_woven(size: int = 512) -> None:
    cream = _hex("#F2E4CC")
    honey = _hex("#E7AE5E")
    coral = _hex("#C9684B")
    teal = _hex("#4F7E86")
    indigo = _hex("#46507A")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size

    weave_x = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi * 64.0 / size))
    weave_y = 0.5 + 0.5 * np.sin(yy * (2.0 * math.pi * 32.0 / size))
    weave = 0.88 + 0.12 * (0.6 * weave_x + 0.4 * weave_y)
    n = _fbm(size, 33, (8, 16, 32))

    col = np.broadcast_to(cream, (size, size, 3)).copy()
    # Outer coral border
    border = np.maximum(np.abs(u - 0.5), np.abs(v - 0.5))
    col[border > 0.36] = honey
    col[border > 0.42] = coral
    col[border > 0.465] = indigo

    # Inner cozy horizontal stripes & diamonds
    for y0, y1, c in [(0.16, 0.21, teal), (0.24, 0.28, coral), (0.72, 0.76, coral), (0.79, 0.84, teal)]:
        m = (v > y0) & (v < y1) & (border < 0.36)
        col[m] = c

    # Center diamond medallion
    du = np.abs(u - 0.5)
    dv = np.abs(v - 0.5)
    d = du * 1.1 + dv * 1.45
    col[(d < 0.28) & (d >= 0.20)] = honey
    col[(d < 0.20) & (d >= 0.12)] = teal
    col[d < 0.12] = coral
    col[d < 0.05] = cream

    col *= weave[:, :, None] * (0.93 + 0.12 * n[:, :, None])
    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    # Dashed cream quilting stitches around border
    st = (242, 228, 204)
    for i in range(18, size - 18, 16):
        draw.line((i, 52, i + 8, 52), fill=st, width=2)
        draw.line((i, size - 52, i + 8, size - 52), fill=st, width=2)
        draw.line((52, i, 52, i + 8), fill=st, width=2)
        draw.line((size - 52, i, size - 52, i + 8), fill=st, width=2)
    _save(img, "rug_woven")


def gen_quilt_plaid(size: int = 384) -> None:
    colors = [_hex("#E8B26A"), _hex("#C97156"), _hex("#5B8790"), _hex("#F2E5CF"), _hex("#656D96")]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cell = size // 4
    gx = (xx // cell).astype(int)
    gy = (yy // cell).astype(int)
    col = np.zeros((size, size, 3), dtype=np.float32)
    pattern = [
        [0, 3, 2, 1],
        [3, 1, 4, 0],
        [2, 4, 0, 3],
        [1, 0, 3, 2],
    ]
    for r in range(4):
        for c in range(4):
            mask = (gy == r) & (gx == c)
            col[mask] = colors[pattern[r][c]]

    weave = 0.90 + 0.12 * np.sin((xx + yy) * (2.0 * math.pi * 24.0 / size))
    n = _fbm(size, 84, (8, 16, 32))
    col *= weave[:, :, None] * (0.93 + 0.10 * n[:, :, None])
    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    cream = (248, 239, 222)
    for k in range(4):
        pos = k * cell
        for s in range(0, size, 12):
            draw.line((pos, s, pos, s + 6), fill=cream, width=2)
            draw.line((s, pos, s + 6, pos), fill=cream, width=2)
    _save(img, "quilt_plaid")


def gen_book_pages(size: int = 256) -> None:
    base = _hex("#F4E7CE")
    line = _hex("#CBB592")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    n = _fbm(size, 15, (4, 8, 16))
    stripes = 0.5 + 0.5 * np.sin(yy * (2.0 * math.pi * 28.0 / size) + n * 1.2)
    col = base[None, None, :] * (1.0 - 0.30 * stripes[:, :, None]) + line[None, None, :] * (0.30 * stripes[:, :, None])
    col *= (0.95 + 0.08 * n[:, :, None])
    _save(Image.fromarray(_clamp_u8(col)), "book_pages")


def gen_book_cover(name: str, cover_hex: str, accent_hex: str, size: int = 384) -> None:
    c_base = _hex(cover_hex)
    c_gold = _hex(accent_hex)
    n = _fbm(size, 55, (8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    linen = 0.92 + 0.08 * (np.sin(xx * 1.5) * np.sin(yy * 1.5))
    col = c_base[None, None, :] * linen[:, :, None] * (0.90 + 0.16 * n[:, :, None])
    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    gold = tuple(int(v) for v in c_gold)
    # Embossed double border + central emblem
    draw.rectangle((22, 22, size - 22, size - 22), outline=gold, width=4)
    draw.rectangle((36, 36, size - 36, size - 36), outline=gold, width=2)
    cx, cy = size // 2, size // 2
    draw.ellipse((cx - 56, cy - 56, cx + 56, cy + 56), outline=gold, width=3)
    pts = []
    for k in range(10):
        ang = k * math.pi / 5.0 - math.pi / 2.0
        rad = 38 if k % 2 == 0 else 16
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw.polygon(pts, fill=gold)
    # Corner rosettes
    for px, py in [(44, 44), (size - 44, 44), (44, size - 44), (size - 44, size - 44)]:
        draw.ellipse((px - 10, py - 10, px + 10, py + 10), fill=gold)
    _save(img, name)


def gen_metal_brass(size: int = 256) -> None:
    base = _hex("#D8A64E")
    hi = _hex("#F2CD7B")
    pat = _hex("#8C652D")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    brush = _tileable_noise(size, 91, 64) * 0.5 + 0.5 * _tileable_noise(size, 92, 16)
    streak = 0.5 + 0.5 * np.sin(yy * (2.0 * math.pi * 18.0 / size) + brush * 3.0)
    col = base[None, None, :] * (0.85 + 0.22 * streak[:, :, None])
    col = col * 0.85 + hi[None, None, :] * 0.15 * brush[:, :, None]
    pat_m = np.clip((0.38 - brush) * 2.5, 0.0, 0.35)
    col = col * (1.0 - pat_m[:, :, None]) + pat[None, None, :] * pat_m[:, :, None]
    _save(Image.fromarray(_clamp_u8(col)), "metal_brass")


def gen_wicker(size: int = 256) -> None:
    reed_a = _hex("#C99B66")
    reed_b = _hex("#A67848")
    shadow = _hex("#6B4B2E")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cell_x = xx / 32.0
    cell_y = yy / 16.0
    ix = np.floor(cell_x).astype(int)
    iy = np.floor(cell_y).astype(int)
    fx = cell_x - np.floor(cell_x)
    fy = cell_y - np.floor(cell_y)

    # Rounded reed arch per brick row
    offset = (iy % 2) * 0.5
    fx2 = np.mod(cell_x + offset, 1.0)
    arch = np.sin(fx2 * math.pi) * np.sin(fy * math.pi)
    shade = 0.35 + 0.65 * np.clip(arch, 0.0, 1.0)
    base = np.where(((ix + iy) % 2)[:, :, None] == 0, reed_a, reed_b)
    col = shadow[None, None, :] * (1.0 - shade[:, :, None]) + base * shade[:, :, None]
    _save(Image.fromarray(_clamp_u8(col)), "wicker_basket")


def gen_socks_striped(size: int = 256) -> None:
    stripes = [_hex("#E26B58"), _hex("#F5E7CE"), _hex("#5BA39D"), _hex("#F0BA5A"), _hex("#4E5A88")]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    band = (np.floor(yy / (size / 10.0)).astype(int)) % len(stripes)
    col = np.zeros((size, size, 3), dtype=np.float32)
    for i, sc in enumerate(stripes):
        col[band == i] = sc
    rib = 0.88 + 0.14 * np.sin(xx * (2.0 * math.pi * 24.0 / size))
    col *= rib[:, :, None]
    _save(Image.fromarray(_clamp_u8(col)), "socks_striped")


def gen_clock_face(size: int = 256) -> None:
    img = Image.new("RGB", (size, size), (247, 238, 218))
    draw = ImageDraw.Draw(img)
    cx, cy = size // 2, size // 2
    draw.ellipse((10, 10, size - 10, size - 10), fill=(250, 243, 226), outline=(188, 140, 66), width=8)
    for i in range(12):
        ang = i * math.pi / 6.0 - math.pi / 2.0
        r_out = size * 0.41
        r_in = size * (0.31 if i % 3 == 0 else 0.35)
        w = 6 if i % 3 == 0 else 3
        draw.line(
            (cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in,
             cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out),
            fill=(74, 62, 54),
            width=w,
        )
    # Cozy bedtime 9:15 clock hands
    draw.line((cx, cy, cx - 54, cy - 10), fill=(62, 68, 104), width=8)
    draw.line((cx, cy, cx + 68, cy - 30), fill=(201, 102, 74), width=6)
    draw.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=(214, 162, 72))
    _save(img, "clock_face")


def gen_ruler(size_w: int = 512, size_h: int = 128) -> None:
    base = _hex("#E7B86E")
    grain = _hex("#CA954C")
    yy, xx = np.mgrid[0:size_h, 0:size_w].astype(np.float32)
    wave = 0.5 + 0.5 * np.sin(yy * 0.35 + np.sin(xx * 0.04) * 2.0)
    col = base[None, None, :] * (1.0 - 0.22 * wave[:, :, None]) + grain[None, None, :] * (0.22 * wave[:, :, None])
    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    ink = (92, 64, 42)
    for i in range(16, size_w - 16, 8):
        idx = (i - 16) // 8
        h = 34 if idx % 8 == 0 else (22 if idx % 4 == 0 else 13)
        draw.line((i, 0, i, h), fill=ink, width=2)
    _save(img, "ruler")


def gen_window_night(size: int = 512) -> None:
    top = _hex("#2D355C")
    mid = _hex("#465386")
    bot = _hex("#6B76A8")
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    t = yy / size
    sky = np.where(
        (t < 0.55)[:, :, None],
        top[None, None, :] * (1.0 - (t / 0.55)[:, :, None]) + mid[None, None, :] * (t / 0.55)[:, :, None],
        mid[None, None, :] * (1.0 - ((t - 0.55) / 0.45)[:, :, None]) + bot[None, None, :] * ((t - 0.55) / 0.45)[:, :, None],
    )
    # Soft radial moonlight halo in the sky before drawing the clean crescent mask
    mx, my = 152.0, 146.0
    dist_m = np.sqrt((xx - mx) ** 2 + (yy - my) ** 2)
    halo = np.exp(-((dist_m / 96.0) ** 2)) * 0.42
    sky = sky * (1.0 - halo[:, :, None]) + _hex("#FFEBB0")[None, None, :] * halo[:, :, None]

    # Clean crescent mask using alpha composite (zero doughnut seam!)
    moon_r = 46.0
    outer = dist_m <= moon_r
    inner = np.sqrt((xx - (mx + 22.0)) ** 2 + (yy - (my - 14.0)) ** 2) <= (moon_r * 0.90)
    crescent = outer & (~inner)
    col = sky.copy()
    col[crescent] = _hex("#FFF2C6")

    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    # Soft painted night clouds
    for cx, cy, rw in [(345, 240, 95), (140, 355, 110), (390, 385, 80)]:
        draw.ellipse((cx - rw, cy - 22, cx + rw, cy + 22), fill=(96, 108, 152))
        draw.ellipse((cx - rw * 0.6, cy - 36, cx + rw * 0.4, cy + 16), fill=(112, 124, 168))
    # Sparkling stars
    rng = np.random.default_rng(123)
    for _ in range(44):
        sx = int(rng.uniform(22, size - 22))
        sy = int(rng.uniform(20, size * 0.72))
        if math.hypot(sx - mx, sy - my) < 64:
            continue
        sr = int(rng.choice([2, 3, 4]))
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(255, 244, 204))
    # Subtle slanted rain droplets on glass
    for _ in range(36):
        rx = int(rng.uniform(12, size - 12))
        ry = int(rng.uniform(10, size - 30))
        draw.line((rx, ry, rx - 5, ry + 18), fill=(166, 184, 224), width=2)
    _save(img.filter(ImageFilter.GaussianBlur(radius=0.45)), "window_night")


def gen_sketchbook_spread(w: int = 768, h: int = 512) -> None:
    """Open giant sketchbook map with 4 illustrated regions and dashed trail (no text!)."""
    img = Image.new("RGB", (w, h), (246, 236, 214))
    draw = ImageDraw.Draw(img)
    # Subtle notebook dot grid
    for y in range(28, h - 20, 26):
        for x in range(28, w - 20, 26):
            draw.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(214, 198, 174))

    # Gentle center gutter shadow
    arr = np.array(img, dtype=np.float32)
    xx = np.arange(w, dtype=np.float32)[None, :]
    gutter = np.exp(-((xx - w * 0.5) / 36.0) ** 2)
    arr = arr * (1.0 - 0.24 * gutter[:, :, None]) + np.array([152, 128, 102])[None, None, :] * (0.24 * gutter[:, :, None])
    # Soft watercolor region washes
    yy = np.mgrid[0:h, 0:w][0].astype(np.float32)
    xx_g = np.mgrid[0:h, 0:w][1].astype(np.float32)
    washes = [
        (0.22 * w, 0.65 * h, 96, _hex("#F4C46D"), 0.42),   # Mesita warm honey
        (0.41 * w, 0.30 * h, 90, _hex("#82B9B4"), 0.35),   # Calcetines teal
        (0.61 * w, 0.62 * h, 98, _hex("#DE8B7A"), 0.38),   # Fuerte coral
        (0.79 * w, 0.32 * h, 92, _hex("#8A95C4"), 0.42),   # Ventana indigo
    ]
    for cx, cy, rad, wc, alpha in washes:
        d = np.sqrt((xx_g - cx) ** 2 + (yy - cy) ** 2) / rad
        m = np.clip(1.0 - d * d, 0.0, 1.0) * alpha
        arr = arr * (1.0 - m[:, :, None]) + wc[None, None, :] * m[:, :, None]

    img = Image.fromarray(_clamp_u8(arr))
    draw = ImageDraw.Draw(img)

    # Dashed hand-drawn journey trail between the 4 chapters
    nodes = [(int(0.22 * w), int(0.65 * h)), (int(0.41 * w), int(0.30 * h)),
             (int(0.61 * w), int(0.62 * h)), (int(0.79 * w), int(0.32 * h))]
    for i in range(len(nodes) - 1):
        x0, y0 = nodes[i]
        x1, y1 = nodes[i + 1]
        steps = 16
        for s in range(0, steps, 2):
            t0 = s / steps
            t1 = min(1.0, (s + 1.0) / steps)
            mx = math.sin(t0 * math.pi) * (-22 if i % 2 == 0 else 22)
            mx1 = math.sin(t1 * math.pi) * (-22 if i % 2 == 0 else 22)
            draw.line(
                (x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0 + mx,
                 x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1 + mx1),
                fill=(128, 92, 62), width=5,
            )

    # Cute miniature hand-drawn map icons (lamp, socks, pillow fort, moon window)
    # 1: Tiny desk lamp
    x, y = nodes[0]
    draw.ellipse((x - 32, y - 32, x + 32, y + 32), outline=(146, 98, 48), width=4)
    draw.polygon([(x - 16, y - 6), (x + 16, y - 6), (x + 8, y - 20), (x - 8, y - 20)], fill=(208, 108, 72))
    draw.line((x, y - 6, x, y + 18), fill=(116, 80, 44), width=5)
    draw.ellipse((x - 14, y + 12, x + 14, y + 22), fill=(116, 80, 44))
    # 2: Tiny striped sock
    x, y = nodes[1]
    draw.ellipse((x - 32, y - 32, x + 32, y + 32), outline=(68, 118, 122), width=4)
    draw.rectangle((x - 10, y - 18, x + 8, y + 12), fill=(226, 107, 88))
    draw.ellipse((x - 10, y + 2, x + 22, y + 18), fill=(226, 107, 88))
    draw.line((x - 10, y - 6, x + 8, y - 6), fill=(247, 239, 224), width=4)
    # 3: Tiny pillow fort tent
    x, y = nodes[2]
    draw.ellipse((x - 32, y - 32, x + 32, y + 32), outline=(182, 86, 68), width=4)
    draw.polygon([(x, y - 20), (x - 22, y + 16), (x + 22, y + 16)], fill=(242, 200, 118), outline=(154, 102, 54), width=3)
    draw.polygon([(x, y - 2), (x - 10, y + 16), (x + 10, y + 16)], fill=(118, 124, 166))
    # 4: Tiny moonlit window
    x, y = nodes[3]
    draw.ellipse((x - 32, y - 32, x + 32, y + 32), outline=(74, 84, 132), width=4)
    draw.rectangle((x - 16, y - 16, x + 16, y + 16), fill=(68, 78, 124), outline=(154, 114, 72), width=3)
    draw.line((x, y - 16, x, y + 16), fill=(154, 114, 72), width=2)
    draw.line((x - 16, y, x + 16, y), fill=(154, 114, 72), width=2)
    draw.ellipse((x - 12, y - 12, x - 2, y - 2), fill=(255, 232, 152))

    # Compass rose star in lower left corner
    rx, ry = 74, h - 68
    pts = []
    for k in range(8):
        ang = k * math.pi / 4.0
        rad = 26 if k % 2 == 0 else 9
        pts.append((rx + math.cos(ang) * rad, ry + math.sin(ang) * rad))
    draw.polygon(pts, fill=(198, 134, 78), outline=(120, 82, 52), width=2)
    _save(img, "sketchbook_spread")


def gen_postcard_art(name: str, variant: int, size: int = 256) -> None:
    """Charming framed child-crayon wall postcard (zero text!)."""
    if variant == 0:
        img = Image.new("RGB", (size, size), (76, 86, 134))
        draw = ImageDraw.Draw(img)
        draw.ellipse((50, 36, 118, 104), fill=(255, 230, 146))
        draw.ellipse((74, 28, 138, 92), fill=(76, 86, 134))
        draw.ellipse((-20, 148, 190, 300), fill=(96, 124, 138))
        draw.ellipse((110, 162, 300, 300), fill=(78, 104, 122))
        draw.polygon([(148, 172), (178, 138), (208, 172)], fill=(208, 118, 86))
        draw.rectangle((158, 172, 198, 206), fill=(242, 224, 192))
        draw.rectangle((172, 182, 186, 196), fill=(255, 222, 118))
    elif variant == 1:
        img = Image.new("RGB", (size, size), (244, 212, 148))
        draw = ImageDraw.Draw(img)
        draw.ellipse((150, 28, 226, 104), fill=(238, 142, 76))
        draw.rectangle((0, 168, size, size), fill=(86, 148, 152))
        draw.polygon([(70, 172), (168, 172), (146, 202), (92, 202)], fill=(198, 102, 74))
        draw.polygon([(118, 170), (118, 92), (168, 156)], fill=(248, 240, 222))
    else:
        img = Image.new("RGB", (size, size), (108, 138, 148))
        draw = ImageDraw.Draw(img)
        draw.ellipse((78, 68, 178, 168), fill=(246, 204, 104))
        draw.polygon([(128, 42), (142, 76), (114, 76)], fill=(232, 126, 98))
        draw.ellipse((-40, 185, 296, 300), fill=(116, 152, 116))
    # Subtle cream paper border
    draw = ImageDraw.Draw(img)
    draw.rectangle((8, 8, size - 8, size - 8), outline=(246, 236, 218), width=14)
    _save(img, name)


def gen_flap_surface(size: int = 256) -> None:
    base = _hex("#C3976A")
    n = _fbm(size, 404, (4, 8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    rib = 0.90 + 0.14 * np.sin(xx * (2.0 * math.pi * 18.0 / size))
    col = base[None, None, :] * rib[:, :, None] * (0.90 + 0.14 * n[:, :, None])
    img = Image.fromarray(_clamp_u8(col))
    draw = ImageDraw.Draw(img)
    # Subtle cream dashed fold guide along left hinge + drawn star
    for y in range(18, size - 18, 18):
        draw.line((20, y, 20, y + 10), fill=(242, 228, 198), width=4)
    draw.rectangle((4, 4, size - 4, size - 4), outline=(146, 106, 68), width=6)
    cx, cy = size // 2 + 12, size // 2
    pts = []
    for k in range(10):
        ang = k * math.pi / 5.0 - math.pi / 2.0
        rad = 42 if k % 2 == 0 else 18
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw.polygon(pts, outline=(244, 228, 194), width=4)
    _save(img, "flap_cardboard")


def generate_all() -> list[Path]:
    gen_wood("wood_honey", "#D7A46B", "#B37A45", "#6E4A2C", planks=5, seed=11)
    gen_wood("wood_walnut", "#8E6342", "#67452C", "#422C1D", planks=4, seed=27)
    gen_wood("wood_indigo", "#5B648B", "#464E72", "#323859", planks=5, seed=39)
    gen_cardboard()
    gen_cardboard_edge()
    gen_masking_tape()
    gen_wallpaper("wallpaper_night", "#464F79", "#55608F", "#B6A888")
    gen_wallpaper("wallpaper_warm", "#C98D68", "#D9A47B", "#F5E2B8")
    gen_wallpaper("wallpaper_hub", "#637E86", "#739098", "#F1DDB2")
    gen_fabric("fabric_coral", "#D4725E", "#B65746", seed=101)
    gen_fabric("fabric_teal", "#56838B", "#40656D", seed=102)
    gen_fabric("fabric_cream", "#EFE2CB", "#D6C4A4", seed=103)
    gen_fabric("fabric_indigo", "#4C5582", "#384066", seed=104)
    gen_fabric("fabric_ochre", "#D9A14E", "#BA8338", seed=105)
    gen_fabric("fabric_plum", "#845E7D", "#684862", seed=106)
    gen_rug_woven()
    gen_quilt_plaid()
    gen_book_pages()
    gen_book_cover("book_teal", "#4A7880", "#F0C872")
    gen_book_cover("book_plum", "#7B5676", "#F2CE84")
    gen_book_cover("book_ochre", "#C69044", "#FAF0D4")
    gen_book_cover("book_coral", "#C36652", "#F5D996")
    gen_metal_brass()
    gen_wicker()
    gen_socks_striped()
    gen_clock_face()
    gen_ruler()
    gen_window_night()
    gen_sketchbook_spread()
    gen_postcard_art("postcard_moon", 0)
    gen_postcard_art("postcard_boat", 1)
    gen_postcard_art("postcard_sun", 2)
    gen_flap_surface()
    paths = sorted(TEX_DIR.glob("diorama_*.png"))
    print(f"Generated {len(paths)} diorama textures in {TEX_DIR}")
    return paths


if __name__ == "__main__":
    generate_all()

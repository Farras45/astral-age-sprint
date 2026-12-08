#!/usr/bin/env python3
"""ASTRAL AGE — One Minute of Star Magic.
Code-rendered vertical pilot (1080x1920, 30 fps, 60 s) for the
make.fun bounty "Astral Age Sprint: One Minute of Star Magic".

Everything is drawn in code with PIL/numpy: starfields, nebulae, the
hooded traveller, portals, comets and galaxy spirals. No borrowed
footage, music, art, logos or characters. Sound is synthesized
separately by audio.py and muxed in by ffmpeg.

Usage:
  python3 render.py [--seconds S] [--fps F] [--out video.mp4] [--audio audio.wav]
"""
import argparse
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
DURATION = 60.0
SHOT_LEN = DURATION / 8.0  # 7.5 s per shot

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

rng = random.Random(1987)
np_rng = np.random.default_rng(1987)

# ---------------------------------------------------------------- layers

def _radial_sprite(size, color, core=1.0):
    """Soft radial glow sprite, RGBA."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2.0
    r = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / (size / 2.0)
    a = np.clip(1.0 - r, 0.0, 1.0) ** 2.2 * 255 * core
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0] = color[0]
    arr[..., 1] = color[1]
    arr[..., 2] = color[2]
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


GLOW_GOLD = _radial_sprite(256, (255, 214, 130))
GLOW_CYAN = _radial_sprite(256, (130, 220, 255))
GLOW_VIOLET = _radial_sprite(256, (196, 150, 255))
GLOW_PINK = _radial_sprite(256, (255, 150, 205))
GLOW_WHITE = _radial_sprite(256, (255, 255, 240))


def _sky():
    """Vertical gradient sky, deep indigo to violet-teal horizon."""
    top = np.array([10, 6, 32], dtype=np.float32)
    mid = np.array([38, 18, 74], dtype=np.float32)
    low = np.array([74, 30, 96], dtype=np.float32)
    hor = np.array([24, 62, 96], dtype=np.float32)
    t = np.linspace(0, 1, H, dtype=np.float32)
    col = np.zeros((H, 3), dtype=np.float32)
    m1 = t < 0.45
    m2 = (t >= 0.45) & (t < 0.8)
    m3 = t >= 0.8
    col[m1] = top + (mid - top) * (t[m1] / 0.45)[:, None]
    col[m2] = mid + (low - mid) * ((t[m2] - 0.45) / 0.35)[:, None]
    col[m3] = low + (hor - low) * ((t[m3] - 0.8) / 0.2)[:, None]
    img = np.repeat(col[:, None, :], W, axis=1)
    return Image.fromarray(img.astype(np.uint8), "RGB")


def _nebula():
    """Soft coloured nebula clouds on a transparent layer."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    blobs = [
        (0.22, 0.20, 520, (255, 110, 170), 46),
        (0.78, 0.30, 620, (90, 140, 255), 40),
        (0.55, 0.12, 420, (170, 90, 255), 42),
        (0.15, 0.55, 480, (40, 190, 200), 30),
        (0.85, 0.62, 540, (255, 150, 90), 26),
        (0.45, 0.42, 380, (255, 90, 140), 30),
    ]
    for fx, fy, rad, col, alpha in blobs:
        s = rad * 2
        spr = _radial_sprite(s, col, core=alpha / 255.0 * 1.6)
        layer.alpha_composite(spr, (int(fx * W - rad), int(fy * H - rad)))
    return layer.filter(ImageFilter.GaussianBlur(60))


def _stars():
    """Static starfield layer (RGBA) + bright-star list for twinkling."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bright = []
    for _ in range(650):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H * 0.82)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        b = rng.randint(120, 255)
        warm = rng.random() < 0.25
        col = (255, 230, 190, b) if warm else (220, 235, 255, b)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if r >= 2 and rng.random() < 0.5:
            bright.append((x, y, r, col))
    # a few cross-flare stars
    for _ in range(14):
        x = rng.uniform(60, W - 60)
        y = rng.uniform(60, H * 0.7)
        L = rng.uniform(10, 22)
        col = (255, 255, 255, 235)
        d.line([x - L, y, x + L, y], fill=col, width=2)
        d.line([x, y - L, x, y + L], fill=col, width=2)
        bright.append((x, y, 3, col))
    return layer, bright


def _ridge():
    """Jagged crystal ridge along the bottom, RGBA silhouette."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(0, H)]
    x = 0
    base = H * 0.86
    while x < W:
        step = rng.uniform(50, 150)
        peak = base - rng.uniform(0, 190)
        pts.append((x + step / 2, peak))
        pts.append((x + step, base + rng.uniform(-30, 40)))
        x += step
    pts.append((W, H))
    d.polygon(pts, fill=(8, 6, 24, 255))
    # crystal spires
    for cx in (150, 480, 880):
        hgt = rng.uniform(150, 260)
        d.polygon(
            [(cx - 26, base + 10), (cx, base - hgt), (cx + 26, base + 10)],
            fill=(14, 10, 38, 255),
        )
        d.line([(cx - 26, base + 10), (cx, base - hgt)], fill=(120, 90, 200, 160), width=2)
    return layer


def _vignette():
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (x - W / 2) / (W / 2)
    dy = (y - H / 2) / (H / 2)
    r = np.sqrt(dx * dx + dy * dy)
    a = np.clip((r - 0.62) * 220, 0, 110).astype(np.uint8)
    arr[..., 3] = a
    return Image.fromarray(arr, "RGBA")


SKY = _sky()
NEBULA = _nebula()
STARS, BRIGHT = _stars()
RIDGE = _ridge()
VIGNETTE = _vignette()

# ---------------------------------------------------------------- helpers

def paste_glow(img, sprite, cx, cy, size, alpha=255):
    if size <= 0:
        return
    s = sprite.resize((size, size), Image.LANCZOS)
    if alpha < 255:
        a = s.split()[3].point(lambda v: v * alpha // 255)
        s.putalpha(a)
    img.alpha_composite(s, (int(cx - size / 2), int(cy - size / 2)))


def draw_text_tracked(img, text, font_path, size, cx, cy, fill, tracking=0,
                      glow=None):
    """Letterspaced centred text, optional soft glow behind it."""
    font = ImageFont.truetype(font_path, size)
    widths = []
    for ch in text:
        widths.append(font.getlength(ch))
    total = sum(widths) + tracking * (len(text) - 1)
    if glow is not None:
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(layer)
        x = cx - total / 2
        for ch, w in zip(text, widths):
            dl.text((x, cy - size / 2), ch, font=font, fill=glow)
            x += w + tracking
        layer = layer.filter(ImageFilter.GaussianBlur(size // 9 + 2))
        img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    x = cx - total / 2
    for ch, w in zip(text, widths):
        d.text((x, cy - size / 2), ch, font=font, fill=fill)
        x += w + tracking


def draw_traveller(d, img, x, y, s, pose="look", t=0.0, rim=(150, 120, 255)):
    """Hooded traveller silhouette. (x, y) = ground point under the figure.
    s = figure height in px. pose: look | raise | conduct | walk | float."""
    Hf = s
    # rim-light offset copy, then dark body on top
    for ox, oy, col in ((3, -2, rim + (90,)), (0, 0, (13, 10, 31, 255))):
        pts = [
            (x - 0.10 * Hf + ox, y - 0.34 * Hf + oy),
            (x + 0.10 * Hf + ox, y - 0.34 * Hf + oy),
            (x + 0.17 * Hf + ox, y + 0.30 * Hf + oy),
            (x + 0.13 * Hf + math.sin(t * 1.4) * 3 + ox, y + 0.44 * Hf + oy),
            (x + 0.05 * Hf + ox, y + 0.40 * Hf + oy),
            (x - 0.05 * Hf + ox, y + 0.44 * Hf + oy),
            (x - 0.13 * Hf + math.sin(t * 1.4 + 1.0) * 3 + ox, y + 0.40 * Hf + oy),
            (x - 0.17 * Hf + ox, y + 0.30 * Hf + oy),
        ]
        d.polygon(pts, fill=col)
    # hood: pointed cowl
    hx, hy = x, y - 0.44 * Hf
    d.ellipse([hx - 0.075 * Hf, hy - 0.075 * Hf, hx + 0.075 * Hf, hy + 0.075 * Hf],
              fill=(13, 10, 31, 255))
    d.polygon(
        [(hx - 0.07 * Hf, hy - 0.02 * Hf), (hx + 0.015 * Hf, hy - 0.13 * Hf),
         (hx + 0.085 * Hf, hy - 0.03 * Hf)],
        fill=(13, 10, 31, 255),
    )
    # face shadow + glowing eyes
    d.ellipse([hx - 0.045 * Hf, hy - 0.045 * Hf, hx + 0.045 * Hf, hy + 0.045 * Hf],
              fill=(4, 3, 12, 255))
    eye_y = hy - 0.005 * Hf
    for ex in (-0.018 * Hf, 0.018 * Hf):
        d.ellipse([hx + ex - 2.2, eye_y - 2.2, hx + ex + 2.2, eye_y + 2.2],
                  fill=(170, 230, 255, 255))
    # sash
    d.line([(x - 0.115 * Hf, y - 0.06 * Hf), (x + 0.115 * Hf, y - 0.06 * Hf)],
           fill=(212, 175, 105, 220), width=max(2, int(0.012 * Hf)))
    if pose == "raise":
        # right arm up, sleeve to a raised hand
        hx2, hy2 = x + 0.10 * Hf, y - 0.34 * Hf
        hx3, hy3 = x + 0.30 * Hf, y - 0.62 * Hf
        d.line([hx2, hy2, hx3, hy3], fill=(13, 10, 31, 255),
               width=max(6, int(0.045 * Hf)))
        paste_glow(img, GLOW_GOLD, hx3, hy3, int(0.34 * Hf))
        d.ellipse([hx3 - 7, hy3 - 7, hx3 + 7, hy3 + 7], fill=(255, 240, 200, 255))
        return (hx3, hy3)
    if pose == "conduct":
        for sgn in (-1, 1):
            ax, ay = x + sgn * 0.10 * Hf, y - 0.32 * Hf
            bx, by = x + sgn * 0.34 * Hf, y - 0.44 * Hf + sgn * 6
            d.line([ax, ay, bx, by], fill=(13, 10, 31, 255),
                   width=max(6, int(0.045 * Hf)))
        return None
    if pose == "walk":
        # staff in the right hand
        sx = x + 0.20 * Hf
        d.line([(sx, y + 0.42 * Hf), (sx, y - 0.72 * Hf)],
               fill=(60, 42, 26, 255), width=max(4, int(0.02 * Hf)))
        paste_glow(img, GLOW_CYAN, sx, y - 0.78 * Hf, int(0.30 * Hf))
        d.ellipse([sx - 8, y - 0.78 * Hf - 8, sx + 8, y - 0.78 * Hf + 8],
                  fill=(200, 240, 255, 255))
        return None
    return None


def spiral_points(cx, cy, t, n=260, turns=2.6, rmax=430):
    pts = []
    for i in range(n):
        f = i / n
        ang = f * turns * 2 * math.pi + t * 0.55
        r = 26 + f * rmax
        px = cx + math.cos(ang) * r
        py = cy + math.sin(ang) * r * 0.62
        pts.append((px, py, f))
    return pts


# ---------------------------------------------------------------- shots

def base_frame(drift=0.0, twinkle=0.0):
    img = SKY.convert("RGBA")
    img.alpha_composite(NEBULA, (int(drift), 0))
    img.alpha_composite(STARS)
    if twinkle:
        d = ImageDraw.Draw(img)
        for i, (x, y, r, col) in enumerate(BRIGHT):
            a = 0.55 + 0.45 * math.sin(twinkle * 2.0 + i * 1.7)
            cc = col[:3] + (int(col[3] * a),)
            d.ellipse([x - r, y - r, x + r, y + r], fill=cc)
    return img


def shot_1(t):
    """Opening: wide sky, traveller on the ridge, title fades in."""
    img = base_frame(drift=-t * 2.0, twinkle=t)
    d = ImageDraw.Draw(img)
    img.alpha_composite(RIDGE, (0, 0))
    draw_traveller(d, img, W * 0.46, H * 0.845, 340, pose="look", t=t)
    # shooting star
    if 4.2 < t < 5.6:
        f = (t - 4.2) / 1.4
        sx = W * (0.15 + 0.7 * f)
        sy = H * (0.10 + 0.10 * f)
        d.line([sx, sy, sx - 90, sy - 26], fill=(255, 255, 255, 220), width=3)
        paste_glow(img, GLOW_WHITE, sx, sy, 60)
    a = min(1.0, max(0.0, (t - 1.0) / 2.0))
    if a > 0:
        al = int(255 * a)
        draw_text_tracked(img, "ASTRAL AGE", FONT_BOLD, 92, W // 2, int(H * 0.30),
                          (255, 244, 214, al), tracking=26,
                          glow=(255, 170, 90, int(140 * a)))
    a2 = min(1.0, max(0.0, (t - 3.2) / 1.8))
    if a2 > 0:
        draw_text_tracked(img, "A PILOT IN STAR MAGIC", FONT_SERIF, 34, W // 2,
                          int(H * 0.355), (210, 225, 255, int(230 * a2)), tracking=10)
    img.alpha_composite(VIGNETTE)
    return img


def shot_2(t):
    """The orb ignites in the traveller's raised palm."""
    img = base_frame(drift=-14 - t * 1.5, twinkle=t)
    d = ImageDraw.Draw(img)
    img.alpha_composite(RIDGE, (0, 40))
    glow = min(1.0, max(0.0, (t - 1.6) / 2.2))
    hand = draw_traveller(d, img, W * 0.5, H * 0.82, 620, pose="raise", t=t)
    if hand:
        hx, hy = hand
        if glow > 0:
            paste_glow(img, GLOW_GOLD, hx, hy, int(120 + 260 * glow),
                       alpha=int(120 + 135 * glow))
            paste_glow(img, GLOW_WHITE, hx, hy, int(60 + 90 * glow))
        d.ellipse([hx - 12, hy - 12, hx + 12, hy + 12], fill=(255, 246, 220, 255))
    # rising motes
    for i in range(26):
        f = ((t * 0.35 + i / 26.0) % 1.0)
        mx = W * 0.5 + math.sin(i * 2.3) * 260 * (0.4 + f)
        my = H * 0.82 - f * 700
        r = 2 + 3 * (1 - f)
        d.ellipse([mx - r, my - r, mx + r, my + r],
                  fill=(255, 220, 160, int(200 * (1 - f))))
    img.alpha_composite(VIGNETTE)
    return img


def shot_3(t):
    """Portal arch of cyan light; the traveller walks toward it."""
    img = base_frame(drift=-26 - t, twinkle=t)
    d = ImageDraw.Draw(img)
    img.alpha_composite(RIDGE, (0, 60))
    cx, cy = W * 0.52, H * 0.66
    # portal arch
    grow = min(1.0, t / 2.5)
    for k in range(5, 0, -1):
        w = int(10 + k * 7)
        al = int(50 + 150 * grow / k)
        d.arc([cx - 300, cy - 330, cx + 300, cy + 330], start=180, end=360,
              fill=(120, 210, 255, al), width=w)
    paste_glow(img, GLOW_CYAN, cx, cy - 120, int(420 * grow), alpha=int(150 * grow))
    paste_glow(img, GLOW_VIOLET, cx, cy - 40, int(300 * grow), alpha=int(110 * grow))
    # constellation ring, slowly turning
    for i in range(9):
        ang = i / 9 * 2 * math.pi + t * 0.25
        px = cx + math.cos(ang) * 380
        py = cy - 140 + math.sin(ang) * 200
        d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(220, 240, 255, 220))
        nx = cx + math.cos(ang + 2 * math.pi / 9) * 380
        ny = cy - 140 + math.sin(ang + 2 * math.pi / 9) * 200
        d.line([px, py, nx, ny], fill=(150, 200, 255, 90), width=2)
    tx = W * (0.24 + 0.16 * min(1.0, t / 6.0))
    draw_traveller(d, img, tx, H * 0.86, 380, pose="walk", t=t)
    img.alpha_composite(VIGNETTE)
    return img


def shot_4(t):
    """Floating among the rings; a comet streaks past."""
    img = base_frame(drift=-34 - t * 1.2, twinkle=t)
    d = ImageDraw.Draw(img)
    # ringed planet, upper right
    px, py, pr = W * 0.74, H * 0.24, 150
    paste_glow(img, GLOW_PINK, px, py, 560, alpha=90)
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(232, 150, 190, 255))
    d.ellipse([px - pr * 0.55, py - pr * 0.55, px + pr * 0.2, py + pr * 0.2],
              fill=(255, 205, 225, 160))
    d.ellipse([px - 260, py - 34, px + 260, py + 34], outline=(255, 220, 180, 200),
              width=7)
    d.ellipse([px - 200, py - 22, px + 200, py + 22], outline=(255, 220, 180, 120),
              width=4)
    # traveller floats, bobbing
    bob = math.sin(t * 1.1) * 26
    draw_traveller(d, img, W * 0.38, H * 0.62 + bob, 420, pose="float", t=t)
    paste_glow(img, GLOW_CYAN, W * 0.38, H * 0.62 + bob - 190, 200, alpha=110)
    # orbit rings around the traveller
    for k, (rr, tilt) in enumerate(((150, 0.5), (210, 0.35))):
        d.ellipse([W * 0.38 - rr, H * 0.62 + bob - rr * tilt,
                   W * 0.38 + rr, H * 0.62 + bob + rr * tilt],
                  outline=(160, 220, 255, 110), width=3)
    # comet
    if 2.6 < t < 4.4:
        f = (t - 2.6) / 1.8
        sx = W * (0.05 + 0.85 * f)
        sy = H * (0.42 - 0.22 * f)
        for k in range(12, 0, -1):
            al = int(200 * (1 - k / 13))
            d.line([sx - k * 16, sy + k * 5, sx - (k - 1) * 16, sy + (k - 1) * 5],
                   fill=(255, 250, 230, al), width=5)
        paste_glow(img, GLOW_WHITE, sx, sy, 110)
    img.alpha_composite(VIGNETTE)
    return img


def shot_5(t):
    """Close-up: the hooded face, star eyes, crystal amulet."""
    img = base_frame(drift=-44 - t * 0.8, twinkle=t)
    d = ImageDraw.Draw(img)
    paste_glow(img, GLOW_VIOLET, W * 0.5, H * 0.42, 900, alpha=120)
    # giant hood
    Hf = 1150
    x, y = W * 0.5, H * 0.62
    d.polygon([(x - 0.42 * Hf, y + 0.55 * Hf), (x - 0.30 * Hf, y - 0.30 * Hf),
               (x + 0.30 * Hf, y - 0.30 * Hf), (x + 0.42 * Hf, y + 0.55 * Hf)],
              fill=(13, 10, 31, 255))
    d.ellipse([x - 0.16 * Hf, y - 0.52 * Hf, x + 0.16 * Hf, y - 0.20 * Hf],
              fill=(13, 10, 31, 255))
    d.polygon([(x - 0.15 * Hf, y - 0.40 * Hf), (x + 0.03 * Hf, y - 0.62 * Hf),
               (x + 0.18 * Hf, y - 0.38 * Hf)], fill=(13, 10, 31, 255))
    d.ellipse([x - 0.10 * Hf, y - 0.44 * Hf, x + 0.10 * Hf, y - 0.24 * Hf],
              fill=(4, 3, 12, 255))
    # star eyes
    for ex in (-0.045 * Hf, 0.045 * Hf):
        paste_glow(img, GLOW_CYAN, x + ex, y - 0.34 * Hf, 90, alpha=200)
        d.ellipse([x + ex - 7, y - 0.34 * Hf - 7, x + ex + 7, y - 0.34 * Hf + 7],
                  fill=(200, 245, 255, 255))
    # amulet
    ay = y + 0.02 * Hf
    paste_glow(img, GLOW_GOLD, x, ay, 260, alpha=170)
    d.polygon([(x, ay - 34), (x + 26, ay), (x, ay + 34), (x - 26, ay)],
              fill=(255, 214, 130, 255))
    d.polygon([(x, ay - 34), (x + 26, ay), (x, ay + 34), (x - 26, ay)],
              outline=(255, 250, 220, 255), width=3)
    # rising particles
    for i in range(30):
        f = ((t * 0.3 + i / 30.0) % 1.0)
        mx = x + math.sin(i * 2.7) * 320 * (0.5 + f)
        my = y + 0.5 * Hf - f * 900
        r = 2 + 3 * (1 - f)
        d.ellipse([mx - r, my - r, mx + r, my + r],
                  fill=(190, 220, 255, int(190 * (1 - f))))
    img.alpha_composite(VIGNETTE)
    return img


def shot_6(t):
    """Conducting a galaxy spiral of stardust."""
    img = base_frame(drift=-50 - t, twinkle=t)
    d = ImageDraw.Draw(img)
    img.alpha_composite(RIDGE, (0, 90))
    cx, cy = W * 0.5, H * 0.40
    # spiral grows and turns
    grow = min(1.0, t / 3.0)
    for px, py, f in spiral_points(cx, cy, t, rmax=int(430 * grow)):
        r = 2 + 4 * (1 - f)
        col = (255, 200, 120, 230) if f < 0.5 else (170, 140, 255, 230)
        d.ellipse([px - r, py - r, px + r, py + r], fill=col)
    paste_glow(img, GLOW_VIOLET, cx, cy, 420, alpha=130)
    paste_glow(img, GLOW_GOLD, cx, cy, 180, alpha=170)
    draw_traveller(d, img, W * 0.5, H * 0.88, 400, pose="conduct", t=t)
    img.alpha_composite(VIGNETTE)
    return img


def shot_7(t):
    """Before the great star-gate."""
    img = base_frame(drift=-58 - t * 0.8, twinkle=t)
    d = ImageDraw.Draw(img)
    img.alpha_composite(RIDGE, (0, 30))
    cx, cy = W * 0.5, H * 0.46
    # gate: radiant vertical beam
    flare = min(1.0, t / 2.0)
    paste_glow(img, GLOW_WHITE, cx, cy, int(700 * flare + 100), alpha=int(200 * flare))
    paste_glow(img, GLOW_GOLD, cx, cy, int(1100 * flare + 100), alpha=int(120 * flare))
    for ang in range(0, 360, 30):
        a = math.radians(ang + t * 6)
        x2 = cx + math.cos(a) * 520
        y2 = cy + math.sin(a) * 520
        d.line([cx, cy, x2, y2], fill=(255, 240, 200, int(60 * flare)), width=5)
    d.ellipse([cx - 150, cy - 260, cx + 150, cy + 260],
              outline=(255, 245, 210, int(230 * flare)), width=10)
    d.ellipse([cx - 110, cy - 210, cx + 110, cy + 210],
              outline=(255, 220, 160, int(150 * flare)), width=5)
    d.ellipse([cx - 60, cy - 60, cx + 60, cy + 60], fill=(255, 252, 240, 255))
    draw_traveller(d, img, W * 0.5, H * 0.87, 330, pose="look", t=t)
    img.alpha_composite(VIGNETTE)
    return img


def shot_8(t):
    """Ending: walking home under twin moons, orb light trailing."""
    img = base_frame(drift=-64 - t * 0.6, twinkle=t)
    d = ImageDraw.Draw(img)
    img.alpha_composite(RIDGE, (0, 0))
    # twin moons
    for mx, my, mr in ((W * 0.24, H * 0.16, 74), (W * 0.78, H * 0.11, 54)):
        paste_glow(img, GLOW_WHITE, mx, my, mr * 4, alpha=110)
        d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(238, 236, 220, 255))
        d.ellipse([mx - mr * 0.4, my - mr * 0.3, mx - mr * 0.1, my],
                  fill=(210, 208, 190, 255))
        d.ellipse([mx + mr * 0.1, my + mr * 0.2, mx + mr * 0.45, my + mr * 0.45],
                  fill=(210, 208, 190, 255))
    # trailing orb light
    for i in range(10):
        f = i / 10.0
        tx = W * (0.30 + 0.34 * min(1.0, t / 6.5)) - f * 260
        ty = H * 0.855 - f * 30 + math.sin(t * 2 + i) * 4
        r = 3 + 5 * (1 - f)
        d.ellipse([tx - r, ty - r, tx + r, ty + r],
                  fill=(150, 220, 255, int(200 * (1 - f))))
    tx = W * (0.30 + 0.34 * min(1.0, t / 6.5))
    draw_traveller(d, img, tx, H * 0.865, 330, pose="walk", t=t)
    a = min(1.0, max(0.0, (t - 4.6) / 1.8))
    if a > 0:
        draw_text_tracked(img, "ASTRAL AGE", FONT_BOLD, 54, W // 2, int(H * 0.90),
                          (255, 244, 214, int(235 * a)), tracking=18,
                          glow=(255, 170, 90, int(120 * a)))
    img.alpha_composite(VIGNETTE)
    return img


SHOTS = [shot_1, shot_2, shot_3, shot_4, shot_5, shot_6, shot_7, shot_8]
FADE = 0.6  # crossfade seconds at each shot boundary


def frame_at(t):
    t = max(0.0, min(DURATION - 1e-6, t))
    idx = int(t // SHOT_LEN)
    local = t - idx * SHOT_LEN
    img = SHOTS[idx](local)
    if idx > 0 and local < FADE:
        prev = SHOTS[idx - 1](SHOT_LEN - FADE + local)
        img = Image.blend(prev.convert("RGB"), img.convert("RGB"),
                          local / FADE).convert("RGBA")
    return img.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=DURATION)
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--out", default="video.mp4")
    ap.add_argument("--audio", default="audio.wav")
    args = ap.parse_args()

    n = int(args.seconds * args.fps)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(args.fps), "-i", "-",
        "-i", args.audio,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", "-shortest", args.out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        t = i / args.fps
        frame = frame_at(t)
        proc.stdin.write(frame.tobytes())
        if i % 150 == 0:
            print(f"frame {i}/{n} t={t:.1f}s", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed with code {proc.returncode}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()

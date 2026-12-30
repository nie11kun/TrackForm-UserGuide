"""Douyin-Safe-Zone 1080x1920 Vector HUD & Dual Cover Renderer for bell_housing_blender.

STRICT Douyin UI Safe Zone:
  - All 2D cards, pills, curve boxes, and finale CTA boxes sit strictly in x ∈ [48, 884]
    (width <= 836px, leaving >= 196px right margin for Douyin interaction icons).
  - Video HUD frames stay strictly above y = 1350px (subtitles sit at y ≈ 1384px,
    Douyin bottom caption starts at y = 1480px).

ALL engineering metrics loaded dynamically from facts.json & data.npz.
Colors of the 3-arc CAD blueprint match the glowing 3D ribs identically:
  Arc 0 (R9.39): Cyan (8, 178, 224)
  Arc 1 (R12.01): Gold (222, 152, 0)
  Arc 2 (R40.19): Orange (232, 82, 8)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR_PRO = r"C:\Users\Marco Nie\Development\WorkProgram\InterferenceGrindingDressing\animate_video\chengqi\fonts"
FONT_DIR_SHARED = os.path.abspath(os.path.join(HERE, "..", "shared", "fonts"))
RENDER_DIR = os.path.join(HERE, "render")
HUD_DIR = os.path.join(RENDER_DIR, "hud")
OUTPUT_DIR = os.path.join(HERE, "output")
os.makedirs(HUD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

W, H = 1080, 1920
FPS = 60
TOTAL_FRAMES = 3120

# Strict Douyin safe zone boundaries
SAFE_X0 = 48
SAFE_X1 = 884   # width = 836px (right margin 196px)

FACTS = json.load(open(os.path.join(HERE, "facts.json"), encoding="utf-8"))
DATA = np.load(os.path.join(HERE, "data.npz"))

_FC: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def _load_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key in _FC:
        return _FC[key]
    p_blk = os.path.join(FONT_DIR_PRO, "NotoSansSC-Black.ttf")
    p_bld = os.path.join(FONT_DIR_PRO, "NotoSansSC-Bold.ttf")
    p_vf = os.path.join(FONT_DIR_SHARED, "NotoSansSC-VF.ttf")
    if kind == "blk" and os.path.exists(p_blk):
        f = ImageFont.truetype(p_blk, size)
    elif kind == "bld" and os.path.exists(p_bld):
        f = ImageFont.truetype(p_bld, size)
    else:
        f = ImageFont.truetype(p_vf, size)
        try:
            f.set_variation_by_axes([850 if kind == "blk" else 650])
        except Exception:
            pass
    _FC[key] = f
    return f


def f_blk(s: int): return _load_font("blk", s)
def f_bld(s: int): return _load_font("bld", s)


# Frosted pearl-white Swiss metrology palette (anti-glare <= 238 so zero clipped glare!)
C_PANEL = (224, 233, 244, 236)
C_BORDER = (46, 102, 174, 155)
C_SHADOW = (10, 22, 40, 58)
C_INK = (12, 22, 38, 255)
C_MUTED = (60, 82, 110, 245)
C_NAVY = (15, 32, 58, 238)
C_WHITE = (238, 243, 249, 255)

C_BLUE = (0, 110, 214, 255)
C_CYAN = (8, 178, 224, 255)
C_CYAN_LIGHT = (146, 230, 255, 255)
C_GOLD = (222, 152, 0, 255)
C_ORANGE = (232, 82, 8, 255)
C_RED = (218, 30, 44, 255)
C_GREEN = (0, 152, 88, 255)


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def fade_alpha(f: int, f0: int, f1: int, fi: int = 12, fo: int = 12) -> float:
    if f < f0 or f > f1:
        return 0.0
    a = 1.0
    if fi > 0 and f < f0 + fi:
        a = min(a, (f - f0) / fi)
    if fo > 0 and f > f1 - fo:
        a = min(a, (f1 - f) / fo)
    return max(0.0, min(1.0, a))


def apply_alpha(img: Image.Image, alpha: float) -> Image.Image:
    if alpha >= 0.999:
        return img
    if alpha <= 0.001:
        return Image.new("RGBA", img.size, (0, 0, 0, 0))
    r, g, b, a = img.split()
    a = a.point(lambda v: int(v * alpha))
    return Image.merge("RGBA", (r, g, b, a))


def round_panel(draw: ImageDraw.ImageDraw, box, radius=20, fill=C_PANEL, outline=C_BORDER, width=3, shadow=True):
    if shadow:
        draw.rounded_rectangle((box[0] + 3, box[1] + 5, box[2] + 3, box[3] + 5), radius=radius, fill=C_SHADOW)
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def pill(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, fnt, fg=C_WHITE, bg=C_NAVY, border=None, px=22, py=10):
    bb = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    bx = (x, y, min(SAFE_X1, x + tw + px * 2), y + th + py * 2)
    bcol = border if border else (fg[0], fg[1], fg[2], 145)
    draw.rounded_rectangle(bx, radius=(bx[3] - bx[1]) // 2, fill=bg, outline=bcol, width=2)
    draw.text((x + px, y + py - bb[1]), text, font=fnt, fill=fg)
    return bx


def draw_centered(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, fnt, fill, stroke_fill=None, stroke_w=0):
    bb = draw.textbbox((0, 0), text, font=fnt, stroke_width=stroke_w)
    tw = bb[2] - bb[0]
    if stroke_fill and stroke_w > 0:
        draw.text((cx - tw // 2, y - bb[1]), text, font=fnt, fill=fill, stroke_fill=stroke_fill, stroke_width=stroke_w)
    else:
        draw.text((cx - tw // 2, y - bb[1]), text, font=fnt, fill=fill)


def draw_curve_pts(ld: ImageDraw.ImageDraw, pts, to_px, color, width=6, dashed=False):
    p = [to_px(float(x), float(y)) for x, y in pts]
    if len(p) < 2:
        return
    if not dashed:
        ld.line(p, fill=color, width=width, joint="curve")
    else:
        for i in range(0, len(p) - 2, 4):
            ld.line([p[i], p[min(i + 2, len(p) - 1)]], fill=color, width=width)


def draw_curve_box(draw: ImageDraw.ImageDraw, box, x_range, y_range, curves,
                   show_ball=False, show_45=False, grid_step=2.0,
                   title_left="", title_right="", loupe=None, h_lines=None):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=16, fill=(234, 240, 246, 248), outline=(138, 166, 198, 190), width=2)
    pl, pr, pt, pb = 22, 22, 42, 18
    px0, py0, px1, py1 = x0 + pl, y0 + pt, x1 - pr, y1 - pb
    pw, ph = px1 - px0, py1 - py0
    xr0, xr1 = x_range
    yr0, yr1 = y_range
    s = min(pw / (xr1 - xr0), ph / (yr1 - yr0))
    cx, cy = (px0 + px1) * 0.5, (py0 + py1) * 0.5
    xm, ym = (xr0 + xr1) * 0.5, (yr0 + yr1) * 0.5

    def to_px(x, y):
        return (cx + (x - xm) * s, cy - (y - ym) * s)

    layer = Image.new("RGBA", draw._image.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for gx in np.arange(math.ceil(xr0 / grid_step) * grid_step, xr1 + 1e-6, grid_step):
        a, b = to_px(gx, yr0), to_px(gx, yr1)
        if px0 <= a[0] <= px1:
            ld.line([a, b], fill=(214, 226, 240, 180), width=1)
    for gy in np.arange(math.ceil(yr0 / grid_step) * grid_step, yr1 + 1e-6, grid_step):
        a, b = to_px(xr0, gy), to_px(xr1, gy)
        if py0 <= a[1] <= py1:
            ld.line([a, b], fill=(214, 226, 240, 180), width=1)
    ld.line([to_px(0, yr0), to_px(0, yr1)], fill=(128, 154, 184, 185), width=2)

    if h_lines:
        for yv, col, lbl in h_lines:
            a, b = to_px(xr0, yv), to_px(xr1, yv)
            ld.line([a, b], fill=col, width=2)
            if lbl:
                ld.text((px0 + 6, a[1] - 20), lbl, font=f_bld(18), fill=col)

    if show_ball:
        br = float(FACTS["rb"])
        bc_u = float(FACTS["hud_ball_u"])
        bx0, by0 = to_px(-br, bc_u + br)
        bx1, by1 = to_px(br, bc_u - br)
        ld.ellipse([min(bx0, bx1), min(by0, by1), max(bx0, bx1), max(by0, by1)],
                   fill=(234, 185, 73, 28), outline=(188, 130, 16, 190), width=3)
        if show_45:
            ang = math.radians(float(FACTS["arc3_alpha_deg"]))
            p0 = to_px(0, bc_u)
            for sgn in (-1.0, 1.0):
                pc = to_px(sgn * br * math.sin(ang), bc_u - br * math.cos(ang))
                ld.line([p0, pc], fill=C_GOLD, width=3)
                ld.ellipse([pc[0] - 7, pc[1] - 7, pc[0] + 7, pc[1] + 7], fill=C_GOLD, outline=C_WHITE, width=2)

    for pts, col, w, dashed in curves:
        draw_curve_pts(ld, pts, to_px, col, width=w, dashed=dashed)

    mask = Image.new("L", draw._image.size, 0)
    ImageDraw.Draw(mask).rectangle((px0, py0, px1, py1), fill=255)
    bg = Image.new("RGBA", draw._image.size, (234, 240, 246, 250))
    bg.alpha_composite(layer)
    draw._image.paste(bg, (0, 0), mask)

    if title_left:
        draw.text((x0 + 18, y0 + 10), title_left, font=f_bld(22), fill=C_MUTED)
    if title_right:
        bb = draw.textbbox((0, 0), title_right, font=f_blk(22))
        draw.text((x1 - 18 - (bb[2] - bb[0]), y0 + 10), title_right, font=f_blk(22), fill=C_BLUE)

    if loupe is not None:
        lx, ly, lr, fx_c, fy_c, mag, label_txt = loupe
        ps = to_px(fx_c, fy_c)
        draw.ellipse([ps[0] - 12, ps[1] - 12, ps[0] + 12, ps[1] + 12], outline=C_GREEN, width=3)
        draw.line([ps, (lx - lr * 0.65, ly + lr * 0.42)], fill=C_GREEN, width=3)
        draw.ellipse([lx - lr + 3, ly - lr + 4, lx + lr + 3, ly + lr + 4], fill=C_SHADOW)
        draw.ellipse([lx - lr, ly - lr, lx + lr, ly + lr], fill=(236, 241, 247, 252), outline=C_GREEN, width=4)
        s_l = s * mag

        def to_lp(x, y):
            return (lx + (x - fx_c) * s_l, ly - (y - fy_c) * s_l)

        for pts, col, w, dashed in curves:
            seg = []
            lw = w + 3 if col == C_BLUE else w + 1
            for x, y in pts:
                ux, uy = to_lp(float(x), float(y))
                if math.hypot(ux - lx, uy - ly) <= lr - 8:
                    seg.append((ux, uy))
                else:
                    if len(seg) >= 2:
                        draw.line(seg, fill=col, width=lw, joint="curve")
                    seg = []
            if len(seg) >= 2:
                draw.line(seg, fill=col, width=lw, joint="curve")
        draw_centered(draw, int(lx), int(ly - lr + 10), f"{mag}× 放大", f_blk(21), C_GREEN)
        if label_txt:
            draw_centered(draw, int(lx), int(ly + lr - 36), label_txt, f_blk(24), C_INK)


def draw_legend(draw: ImageDraw.ImageDraw, x: int, y: int, items):
    cx = x
    for col, label in items:
        draw.line([(cx, y + 13), (cx + 26, y + 13)], fill=col, width=6)
        draw.text((cx + 34, y), label, font=f_bld(22), fill=C_INK)
        bb = draw.textbbox((0, 0), label, font=f_bld(22))
        cx += 34 + (bb[2] - bb[0]) + 22


def render_frame_hud(f: int) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # ---- Act 1 (f 0..479, 0.00-8.00s): Conflict hook ----
    if 0 <= f <= 479:
        a = fade_alpha(f, 0, 479, fi=0, fo=14)
        if f < 192:
            pill(d, SAFE_X0, 128, "八球哥特式深腔钟形壳 · 盲端防撞刀", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)
            round_panel(d, (SAFE_X0, 186, SAFE_X1, 358), radius=20, fill=(255, 245, 245, 242), outline=C_RED, width=4)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 206,
                          f"切入角差 {FACTS['angle_diff_int']}° 直接撞断！", f_blk(46), C_RED)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 274,
                          f"20° 刀颈被压至 Ø{FACTS['cl20_min_1d']:.1f} mm · 38° 稳守 Ø{FACTS['cl38_min_1d']:.1f} mm",
                          f_bld(25), C_INK)
        else:
            pill(d, SAFE_X0, 128, "三维半剖 · 8 条哥特式双圆弧深槽", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)
            round_panel(d, (SAFE_X0, 186, SAFE_X1, 326), radius=20, fill=C_PANEL, outline=C_BLUE, width=3)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 206,
                          f"内球 Φ{FACTS['sphere_1d']:.1f} · 深腔 {FACTS['width']:.0f} mm · 8 颗钢球", f_blk(34), C_INK)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 262,
                          f"配 Φ{FACTS['ball_2d']:.2f} 轴承钢球 · 节圆 Φ{FACTS['pcd_1d']:.1f} mm", f_bld(25), C_BLUE)
        img = apply_alpha(img, a)

    # ---- Act 2 (f 480..959, 8.00-16.00s): Datum trap + Gothic-arch section ----
    elif 480 <= f <= 959:
        a = fade_alpha(f, 484, 959, fi=14, fo=14)
        pill(d, SAFE_X0, 128, "步骤 01 · 基准避坑与哥特式双圆弧截面", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)
        if f < 720:
            round_panel(d, (SAFE_X0, 184, SAFE_X1, 616), radius=20)
            d.text((SAFE_X0 + 22, 200), "双圆弧尖底截面（1:1）", font=f_blk(30), fill=C_INK)
            sg = DATA["std_groove"]
            n_draw = max(2, int(len(sg) * ease_out((f - 486) / 65.0)))
            draw_curve_box(
                d, (SAFE_X0 + 18, 246, SAFE_X1 - 18, 540),
                x_range=(-10.4, 10.4), y_range=(-9.6, 0.2),
                curves=[(sg[:n_draw], C_BLUE, 6, False)],
                show_ball=(f >= 540), show_45=(f >= 575), grid_step=2.0,
                title_left="1:1 法向坐标 (mm)", title_right="双圆弧尖底",
            )
            draw_legend(d, SAFE_X0 + 22, 558, [
                (C_BLUE, "哥特式球道"),
                (C_GOLD, f"45° 接触 · 尖底油隙 {FACTS['sec_clr_um']} μm"),
            ])
        else:
            round_panel(d, (SAFE_X0, 184, SAFE_X1, 368), radius=20, fill=(255, 249, 240, 242), outline=C_ORANGE, width=4)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 204,
                          f"偏心 {FACTS['track_offset']:.2f} mm · O / O' 误选基准差 {FACTS['pcd_datum_diff_2d']:.2f} mm！",
                          f_blk(28), C_ORANGE)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 258,
                          f"青环：球面中心 O · 橙环：球道中心 O'", f_bld(24), C_INK)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 306,
                          f"开口倒角 {FACTS['mouth_chamfer']:.1f} mm × {FACTS['mouth_angle']:.0f}° · 防干涉基准", f_bld(23), C_BLUE)
        img = apply_alpha(img, a)

    # ---- Act 3 (f 960..1499, 16.00-25.00s): b20 clash vs b38 safe corridor ----
    elif 960 <= f <= 1499:
        a = fade_alpha(f, 964, 1499, fi=14, fo=14)
        pill(d, SAFE_X0, 128, "步骤 02 · 盲端刀颈干涉包络对比", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)
        is_safe = f >= 1230
        bcol = C_GREEN if is_safe else C_RED
        round_panel(d, (SAFE_X0, 184, SAFE_X1, 560), radius=20, outline=bcol, width=4)

        if not is_safe:
            d.text((SAFE_X0 + 22, 200), f"β = 20° 盲端刀颈骤降 · 撞腔", font=f_blk(30), fill=C_RED)
            pill(d, SAFE_X1 - 156, 194, f"Ø{FACTS['cl20_min_1d']:.1f} mm", f_blk(24), fg=C_WHITE, bg=C_RED, border=C_RED, px=16, py=7)
        else:
            d.text((SAFE_X0 + 22, 200), f"β = 38° 避开腔口 · 刚性翻倍", font=f_blk(30), fill=C_GREEN)
            pill(d, SAFE_X1 - 156, 194, f"Ø{FACTS['cl38_min_1d']:.1f} mm", f_blk(24), fg=C_WHITE, bg=C_GREEN, border=C_GREEN, px=16, py=7)

        # 1:1 Clearance curve: w (mm) vs allowed neck diameter (mm)
        w20 = np.asarray(DATA["cl20_w"], float)
        d20 = 2.0 * np.asarray(DATA["cl20_rho"], float)
        w38 = np.asarray(DATA["cl38_w"], float)
        d38 = 2.0 * np.asarray(DATA["cl38_rho"], float)
        c20 = np.column_stack([w20[w20 <= 46.0], d20[w20 <= 46.0]])
        c38 = np.column_stack([w38[w38 <= 46.0], d38[w38 <= 46.0]])
        curves = [(c20, C_RED, 5, not is_safe)]
        if is_safe:
            curves.append((c38, C_GREEN, 6, False))
        draw_curve_box(
            d, (SAFE_X0 + 18, 246, SAFE_X1 - 18, 492),
            x_range=(0.0, 46.0), y_range=(4.0, 26.0),
            curves=curves, grid_step=10.0,
            title_left="刀轴距球心 w → 允许颈径 Ø (mm)", title_right="PASS" if is_safe else "CLASH",
            h_lines=[(float(FACTS["cl38_head_d"]), (120, 140, 165, 220), f"刀头 Ø{FACTS['cl38_head_d']:.1f}")],
        )

        # Progress bar comparison at bottom of card
        bx0, by0, bx1, by1 = SAFE_X0 + 22, 508, SAFE_X1 - 22, 536
        d.rounded_rectangle((bx0, by0, bx1, by1), radius=10, fill=(224, 232, 242, 255))
        ratio = (float(FACTS["cl38_min_d"]) / 20.0) if is_safe else (float(FACTS["cl20_min_d"]) / 20.0)
        fw = int((bx1 - bx0) * max(0.1, min(1.0, ratio)))
        d.rounded_rectangle((bx0, by0, bx0 + fw, by1), radius=10, fill=bcol)
        img = apply_alpha(img, a)

    # ---- Act 4 (f 1500..2159, 25.00-36.00s): Standalone 3D 3-Arc Cutter Showcase ----
    elif 1500 <= f <= 2159:
        a = fade_alpha(f, 1504, 2159, fi=14, fo=14)
        pill(d, SAFE_X0, 128, "步骤 03 · 独立计算 3 段相切圆弧成型刀", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)

        if f < 1830:
            # Beat 1: Macro orbit card showing 1-arc FAIL -> 3-arc G1 tangent colors
            round_panel(d, (SAFE_X0, 184, SAFE_X1, 410), radius=20, outline=C_ORANGE, width=3)
            d.text((SAFE_X0 + 22, 200), "单圆弧 vs 三段 G1 相切圆弧", font=f_blk(30), fill=C_INK)
            pill(d, SAFE_X1 - 196, 194, f"误差降 {FACTS['err_ratio_int']} 倍", f_blk(23), fg=C_WHITE, bg=C_ORANGE, border=C_ORANGE, px=16, py=6)
            # 3 colored arc badges matching the 3D glowing meridian ribs!
            rs = FACTS["arc3_Rs_2d"]
            badges = [
                (C_CYAN,   f"Arc 1  R{rs[0]:.2f} mm"),
                (C_GOLD,   f"Arc 2  R{rs[1]:.2f} mm"),
                (C_ORANGE, f"Arc 3  R{rs[2]:.2f} mm"),
            ]
            bw = (SAFE_X1 - SAFE_X0 - 60) // 3
            for i, (col, txt) in enumerate(badges):
                x0 = SAFE_X0 + 20 + i * (bw + 10)
                d.rounded_rectangle((x0, 260, x0 + bw, 318), radius=12, fill=(255, 255, 255, 248), outline=col, width=3)
                draw_centered(d, x0 + bw // 2, 276, txt, f_blk(21), col)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 342,
                          f"单弧 R{FACTS['arc1_R_2d']:.2f}：{FACTS['arc1_dev_1d']:.1f} μm FAIL  →  三弧：{FACTS['arc3_dev_um']:.2f} μm PASS",
                          f_blk(25), C_INK)
        else:
            # Beat 2: 1:1 CAD profile blueprint DIRECTLY ABOVE the upright 3D cutter!
            round_panel(d, (SAFE_X0, 184, SAFE_X1, 616), radius=20, outline=C_GREEN, width=3)
            d.text((SAFE_X0 + 22, 200), "1:1 三段圆弧 CAD 蓝图", font=f_blk(30), fill=C_INK)
            pill(d, SAFE_X1 - 178, 194, f"{FACTS['arc3_dev_um']:.2f} μm ✓", f_blk(23), fg=C_WHITE, bg=C_GREEN, border=C_GREEN, px=16, py=6)

            s0 = np.asarray(DATA["arc3_seg0_rz"], float)
            s1 = np.asarray(DATA["arc3_seg1_rz"], float)
            s2 = np.asarray(DATA["arc3_seg2_rz"], float)
            # Symmetric upright profile (mirror left & right) matching upright 3D cutter below!
            curves = [
                (s0, C_CYAN, 7, False), (np.column_stack([-s0[:, 0], s0[:, 1]]), C_CYAN, 7, False),
                (s1, C_GOLD, 7, False), (np.column_stack([-s1[:, 0], s1[:, 1]]), C_GOLD, 7, False),
                (s2, C_ORANGE, 7, False), (np.column_stack([-s2[:, 0], s2[:, 1]]), C_ORANGE, 7, False),
            ]
            # Flat tip cap line
            tr = float(FACTS["arc3_tip_d"]) * 0.5
            tz = float(FACTS["arc3_tip_z"])
            curves.append((np.array([[-tr, tz], [tr, tz]]), (40, 62, 92, 230), 4, False))
            draw_curve_box(
                d, (SAFE_X0 + 18, 246, SAFE_X1 - 18, 536),
                x_range=(-11.5, 11.5), y_range=(-1.2, 10.2),
                curves=curves, grid_step=2.0,
                title_left=f"刀头 Ø{FACTS['arc3_cyl_1d']:.1f} · 平端 Ø{FACTS['arc3_tip_2d']:.2f}",
                title_right="1:1 镜像下方 3D",
            )
            rs = FACTS["arc3_Rs_2d"]
            draw_legend(d, SAFE_X0 + 22, 554, [
                (C_CYAN, f"R{rs[0]:.2f}"),
                (C_GOLD, f"R{rs[1]:.2f}"),
                (C_ORANGE, f"R{rs[2]:.2f}"),
                (C_GREEN, f"平端刀尖"),
            ])
        img = apply_alpha(img, a)

    # ---- Act 5 (f 2160..2609, 36.00-43.50s): Cutting + 8-ball seating metrology ----
    elif 2160 <= f <= 2609:
        a = fade_alpha(f, 2164, 2609, fi=12, fo=14)
        if f < 2400:
            pill(d, SAFE_X0, 128, "整腔精铣 · 38° 全行程扫掠成形", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)
            prog = (f - 2160) / float(2399 - 2160)
            round_panel(d, (SAFE_X0, 184, SAFE_X1, 294), radius=18)
            d.text((SAFE_X0 + 24, 198), f"8 条哥特式深槽精铣进度", font=f_blk(26), fill=C_INK)
            d.text((SAFE_X1 - 102, 198), f"{int(prog * 100):3d}%", font=f_blk(28), fill=C_BLUE)
            bx0, by0, bx1, by1 = SAFE_X0 + 24, 246, SAFE_X1 - 24, 272
            d.rounded_rectangle((bx0, by0, bx1, by1), radius=10, fill=(224, 234, 244, 255))
            d.rounded_rectangle((bx0, by0, bx0 + max(18, int((bx1 - bx0) * prog)), by1), radius=10, fill=C_BLUE)
        else:
            pill(d, SAFE_X0, 128, "激光复检 · 八颗钢球错相往复落座", f_bld(24), fg=C_WHITE, bg=C_GREEN, border=C_WHITE)
            round_panel(d, (SAFE_X0, 184, SAFE_X1, 356), radius=20, outline=C_GREEN, width=3)
            metrics = [
                ("接触角", f"{FACTS['arc3_alpha_1d']:.1f}°", "目标 45° ✓", C_GREEN),
                ("槽底油隙", f"{FACTS['arc3_clr_um']} μm", "30–95 ✓", C_BLUE),
                ("实测节圆", f"{FACTS['arc3_pcd']:.3f}", "±0.020 ✓", C_ORANGE),
            ]
            cw = (SAFE_X1 - SAFE_X0) // 3
            for i, (lbl, val, sub, col) in enumerate(metrics):
                cx = SAFE_X0 + i * cw + cw // 2
                if i > 0:
                    d.line([(SAFE_X0 + i * cw, 206), (SAFE_X0 + i * cw, 336)], fill=(175, 196, 218, 175), width=2)
                draw_centered(d, cx, 200, lbl, f_bld(22), C_MUTED)
                draw_centered(d, cx, 236, val, f_blk(42), col)
                draw_centered(d, cx, 296, sub, f_bld(21), C_INK)
        img = apply_alpha(img, a)

    # ---- Act 6 (f 2610..3119, 43.50-52.00s): Dual-hero + Douyin safe-zone CTA ----
    elif 2610 <= f <= 3119:
        a = fade_alpha(f, 2616, 3119, fi=14, fo=10)
        pill(d, SAFE_X0, 128, "一键直出 · 三段圆弧加工刀型", f_bld(24), fg=C_CYAN_LIGHT, bg=C_NAVY)
        if f >= 2880:
            p = ease_out((f - 2880) / 18.0)
            y_off = int((1.0 - p) * -22)
            round_panel(d, (SAFE_X0, 192 + y_off, SAFE_X1, 498 + y_off), radius=24, fill=C_PANEL, outline=C_BLUE, width=4)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 224 + y_off,
                          "你切钟形壳深腔球道，用哪种刀型？", f_blk(34), C_INK)
            draw_centered(d, (SAFE_X0 + SAFE_X1) // 2, 278 + y_off,
                          f"38° 防撞 Ø{FACTS['cl38_min_1d']:.1f} mm · 三弧 {FACTS['arc3_dev_um']:.2f} μm · 节圆 {FACTS['arc3_pcd']:.3f}",
                          f_bld(23), C_MUTED)
            # Two concrete low-friction choices strictly inside x ∈ [48, 884]
            b_w = (SAFE_X1 - SAFE_X0 - 66) // 2
            bx1 = SAFE_X0 + 22
            bx2 = bx1 + b_w + 22
            d.rounded_rectangle((bx1, 340 + y_off, bx1 + b_w, 460 + y_off), radius=18,
                                fill=(238, 222, 224, 255), outline=C_RED, width=3)
            draw_centered(d, bx1 + b_w // 2, 362 + y_off, "扣 1 · 单圆弧修刀", f_blk(30), C_RED)
            draw_centered(d, bx1 + b_w // 2, 410 + y_off, f"超差 {FACTS['arc1_dev_1d']:.1f} μm 易偏", f_bld(21), C_MUTED)

            d.rounded_rectangle((bx2, 340 + y_off, bx2 + b_w, 460 + y_off), radius=18,
                                fill=(214, 238, 226, 255), outline=C_GREEN, width=4)
            draw_centered(d, bx2 + b_w // 2, 362 + y_off, "扣 3 · 三段相切圆弧", f_blk(30), C_GREEN)
            draw_centered(d, bx2 + b_w // 2, 410 + y_off, f"精度 {FACTS['arc3_dev_um']:.2f} μm 直出", f_bld(21), C_INK)
        img = apply_alpha(img, a)

    return img


def render_cover(scene_4k_path: str, out_9x16: str, out_3x4: str):
    base = Image.open(scene_4k_path).convert("RGBA")

    def build_one(width: int, height: int, out_path: str):
        bg = base.resize((width, height), Image.Resampling.LANCZOS) if height == 1920 else \
            base.resize((1080, 1920), Image.Resampling.LANCZOS).crop((0, 320, 1080, 320 + height))
        # Soft slate-blue scrim (NO heavy black vignette)
        scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sd = ImageDraw.Draw(scrim)
        top_h = int(height * 0.44)
        for y in range(top_h):
            p = 1.0 - y / top_h
            sd.line([(0, y), (width, y)], fill=(22, 38, 60, int(118 * (p ** 1.15))))
        bot_y0 = int(height * 0.80)
        for y in range(bot_y0, height):
            p = (y - bot_y0) / max(1, height - bot_y0)
            sd.line([(0, y), (width, y)], fill=(20, 34, 54, int(136 * (p ** 1.2))))
        canvas = Image.alpha_composite(bg, scrim)
        d = ImageDraw.Draw(canvas)

        top_pad = 92 if height == 1920 else 44
        pill(d, 56, top_pad, f"八球哥特式深腔钟形壳 · Φ{FACTS['ball_2d']:.2f} 钢球 · 38° 三段圆弧",
             f_bld(25), fg=C_CYAN_LIGHT, bg=C_NAVY, px=24, py=11)

        title_y = 172 if height == 1920 else 118
        d.text((56, title_y), "切入角差 18° 直接撞断", font=f_blk(68 if height == 1920 else 62),
               fill=C_WHITE, stroke_width=6, stroke_fill=(14, 28, 48, 220))
        d.text((56, title_y + (94 if height == 1920 else 82)), f"三段圆弧成型刀 {FACTS['arc3_dev_um']:.2f} μm",
               font=f_blk(58 if height == 1920 else 52), fill=(255, 206, 92, 255),
               stroke_width=5, stroke_fill=(14, 28, 48, 220))

        # 1:1 Gothic-arch comparison card ONLY on tall 9:16 cover (keeps 3:4 unobstructed!)
        if height == 1920:
            round_panel(d, (52, 382, 1028, 826), radius=24)
            sg, s1, s3 = DATA["std_groove"], DATA["sim_arc1"], DATA["sim_arc3"]
            draw_curve_box(
                d, (74, 404, 1006, 758), (-10.4, 10.4), (-9.6, -0.2),
                [(sg, C_BLUE, 7, False), (s1, C_RED, 4, True), (s3, C_GREEN, 5, True)],
                show_ball=True, show_45=True, grid_step=2.0,
                title_left="1:1 哥特式双圆弧仿真 (mm)", title_right="45° 接触区",
                loupe=(842, 578, 128, float(FACTS["loupe_y"]), float(FACTS["loupe_u"]), 20, f"{FACTS['arc3_dev_um']:.2f} μm"),
            )
            draw_legend(d, 80, 774, [
                (C_BLUE, "设计槽"),
                (C_RED, f"单弧 {FACTS['arc1_dev_1d']:.1f} μm"),
                (C_GREEN, f"三弧 {FACTS['arc3_dev_um']:.2f} μm"),
            ])

        # Bottom KPI bar
        ky0 = height - (220 if height == 1920 else 166)
        round_panel(d, (52, ky0, width - 52, height - 38), radius=22)
        kpis = [
            ("防撞刀颈", f"Ø{FACTS['cl20_min_1d']:.1f}→Ø{FACTS['cl38_min_1d']:.1f}", "mm (20°→38°)", C_ORANGE),
            ("单弧超差", f"{FACTS['arc1_dev_1d']:.1f}", "μm (FAIL)", C_RED),
            ("三弧精度", f"{FACTS['arc3_dev_um']:.2f}", f"μm (降 {FACTS['err_ratio_int']} 倍)", C_GREEN),
        ]
        cw = (width - 104) // 3
        for i, (lbl, val, unit, col) in enumerate(kpis):
            cx = 52 + i * cw + cw // 2
            if i > 0:
                d.line([(52 + i * cw, ky0 + 22), (52 + i * cw, height - 60)], fill=(166, 188, 214, 180), width=2)
            draw_centered(d, cx, ky0 + 18, lbl, f_bld(24 if height == 1920 else 20), C_MUTED)
            draw_centered(d, cx, ky0 + (58 if height == 1920 else 46), val, f_blk(44 if height == 1920 else 36), col)
            draw_centered(d, cx, ky0 + (120 if height == 1920 else 92), unit, f_bld(22 if height == 1920 else 18), C_INK)

        canvas.convert("RGB").save(out_path, quality=95)
        print(f"OK Saved cover: {out_path} ({width}x{height})")

    build_one(1080, 1920, out_9x16)
    build_one(1080, 1260, out_3x4)


def _save_one_hud(f: int) -> int:
    out = os.path.join(HUD_DIR, f"hud_{f:04d}.png")
    render_frame_hud(f).save(out)
    return f


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--cover-in", default=os.path.join(RENDER_DIR, "cover_scene_4k.png"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()

    if args.cover:
        out9 = os.path.join(OUTPUT_DIR, "BellHousing_8Ball_Cover_9x16.png")
        out3 = os.path.join(OUTPUT_DIR, "BellHousing_8Ball_Cover_3x4.png")
        render_cover(args.cover_in, out9, out3)
        return

    if args.all:
        print(f"Rendering {TOTAL_FRAMES} Douyin-safe HUD frames with {args.workers} workers...")
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for done, _ in enumerate(ex.map(_save_one_hud, range(TOTAL_FRAMES), chunksize=24), 1):
                if done % 600 == 0 or done == TOTAL_FRAMES:
                    print(f"  HUD progress: {done}/{TOTAL_FRAMES}", flush=True)
        print("OK All HUD frames rendered.")


if __name__ == "__main__":
    main()

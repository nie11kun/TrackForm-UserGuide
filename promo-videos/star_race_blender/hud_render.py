"""4K Vector HUD & Custom Portrait Cover renderer for star_race_blender.
BRIGHT FROSTED PEARL-WHITE SWISS METROLOGY EDITION — Mobile-First Oversized Typography!

ALL values dynamically loaded from facts.json & data.npz (brand-new Phi68.4 / Phi22.225 / R13.080 set).
NO artificial curve distortion — all profile curves plotted 1:1 with honest 20x loupe.
"""
import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = r"C:\Users\Marco Nie\Development\WorkProgram\InterferenceGrindingDressing\animate_video\chengqi\fonts"
RENDER_DIR = os.path.join(HERE, "render")
HUD_DIR = os.path.join(RENDER_DIR, "hud_4k")
OUTPUT_DIR = os.path.join(HERE, "output")
os.makedirs(HUD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

W, H = 2160, 3840
FPS = 30
TOTAL_FRAMES = 1995

FACTS = json.load(open(os.path.join(HERE, "facts.json"), encoding="utf-8"))
DATA = np.load(os.path.join(HERE, "data.npz"))

_FC = {}


def font(name, size):
    key = (name, size)
    if key not in _FC:
        _FC[key] = ImageFont.truetype(os.path.join(FONT_DIR, name), size)
    return _FC[key]


def f_cn_blk(s): return font("NotoSansSC-Black.ttf", s)
def f_cn_bld(s): return font("NotoSansSC-Bold.ttf", s)


C_PANEL = (248, 251, 255, 240)
C_PANEL_BORDER = (38, 92, 168, 138)
C_SHADOW = (14, 28, 48, 44)
C_INK = (11, 20, 36, 255)
C_MUTED = (66, 86, 114, 245)
C_NAVY = (14, 30, 56, 236)
C_WHITE = (255, 255, 255, 255)

C_BLUE = (0, 112, 214, 255)
C_ORANGE = (228, 72, 0, 255)
C_RED = (214, 28, 42, 255)
C_GREEN = (0, 148, 88, 255)
C_GOLD = (205, 132, 0, 255)
C_CYAN_LIGHT = (118, 226, 255, 255)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def fade_alpha(f, f0, f1, fade_in=10, fade_out=10):
    if f < f0 or f > f1:
        return 0.0
    a = 1.0
    if fade_in > 0 and f < f0 + fade_in:
        a = min(a, (f - f0) / fade_in)
    if fade_out > 0 and f > f1 - fade_out:
        a = min(a, (f1 - f) / fade_out)
    return max(0.0, min(1.0, a))


def round_panel(draw, box, radius=38, fill=C_PANEL, outline=C_PANEL_BORDER, width=5, shadow=True):
    if shadow:
        sb = (box[0] + 6, box[1] + 10, box[2] + 6, box[3] + 10)
        draw.rounded_rectangle(sb, radius=radius, fill=C_SHADOW)
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def pill(draw, x, y, text, fnt, fg=C_WHITE, bg=C_NAVY, border=None, pad_x=42, pad_y=20):
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bx = (x, y, x + tw + pad_x * 2, y + th + pad_y * 2)
    bcol = border if border else (fg[0], fg[1], fg[2], 140)
    draw.rounded_rectangle(bx, radius=(bx[3] - bx[1]) // 2, fill=bg, outline=bcol, width=4)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=fnt, fill=fg)
    return bx


def draw_curve_pts(draw, pts, to_px, color, width=12, dashed=False):
    p = [to_px(x, y) for x, y in pts]
    if len(p) < 2:
        return
    if not dashed:
        draw.line(p, fill=color, width=width, joint="curve")
    else:
        for i in range(0, len(p) - 2, 4):
            draw.line([p[i], p[min(i + 2, len(p) - 1)]], fill=color, width=width)


def draw_curve_box(draw, box, x_range, y_range, curves, show_ball=False, show_44=False,
                   grid=True, loupe=None, title_left="", title_right="", grid_step=2.0):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=28, fill=(255, 255, 255, 250), outline=(145, 170, 200, 180), width=4)
    pad_l, pad_r, pad_t, pad_b = 54, 54, 88, 44
    px0, py0, px1, py1 = x0 + pad_l, y0 + pad_t, x1 - pad_r, y1 - pad_b
    pw, ph = px1 - px0, py1 - py0

    xr0, xr1 = x_range
    yr0, yr1 = y_range
    s = min(pw / (xr1 - xr0), ph / (yr1 - yr0))
    cx, cy = (px0 + px1) * 0.5, (py0 + py1) * 0.5
    xmid, ymid = (xr0 + xr1) * 0.5, (yr0 + yr1) * 0.5

    def to_px(x, y):
        return (cx + (x - xmid) * s, cy - (y - ymid) * s)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    if grid:
        for gx in np.arange(math.ceil(xr0 / grid_step) * grid_step, xr1 + 1e-6, grid_step):
            a, b = to_px(gx, yr0), to_px(gx, yr1)
            if px0 <= a[0] <= px1:
                ld.line([a, b], fill=(208, 220, 234, 175), width=2)
        for gy in np.arange(math.ceil(yr0 / grid_step) * grid_step, yr1 + 1e-6, grid_step):
            a, b = to_px(xr0, gy), to_px(xr1, gy)
            if py0 <= a[1] <= py1:
                ld.line([a, b], fill=(208, 220, 234, 175), width=2)
        ld.line([to_px(0, yr0), to_px(0, yr1)], fill=(120, 145, 175, 190), width=3)

    if show_ball:
        br = float(FACTS["rb"])
        bc_u = float(FACTS["hud_ball_u"])
        bx0, by0 = to_px(-br, bc_u + br)
        bx1, by1 = to_px(br, bc_u - br)
        ld.ellipse([min(bx0, bx1), min(by0, by1), max(bx0, bx1), max(by0, by1)],
                   fill=(0, 112, 214, 16), outline=(48, 86, 134, 175), width=5)
        if show_44:
            ang = math.radians(float(FACTS["opt_alpha_deg"]))
            p0 = to_px(0, bc_u)
            for sgn in (-1.0, 1.0):
                pc = to_px(sgn * br * math.sin(ang), bc_u - br * math.cos(ang))
                ld.line([p0, pc], fill=C_GOLD, width=5)
                ld.ellipse([pc[0] - 14, pc[1] - 14, pc[0] + 14, pc[1] + 14],
                           fill=C_GOLD, outline=C_WHITE, width=4)

    for pts, col, w, dashed in curves:
        draw_curve_pts(ld, pts, to_px, col, width=w, dashed=dashed)

    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rectangle((px0, py0, px1, py1), fill=255)
    bg_white = Image.new("RGBA", (W, H), (255, 255, 255, 252))
    bg_white.alpha_composite(layer)
    draw._image.paste(bg_white, (0, 0), mask)

    if title_left:
        draw.text((x0 + 34, y0 + 20), title_left, font=f_cn_bld(50), fill=C_MUTED)
    if title_right:
        bb = draw.textbbox((0, 0), title_right, font=f_cn_bld(50))
        draw.text((x1 - 34 - (bb[2] - bb[0]), y0 + 20), title_right, font=f_cn_bld(50), fill=C_BLUE)

    if loupe is not None:
        lx, ly, lr, fx_c, fy_c, mag, label_txt = loupe
        pt_src = to_px(fx_c, fy_c)
        draw.ellipse([pt_src[0] - 26, pt_src[1] - 26, pt_src[0] + 26, pt_src[1] + 26],
                     outline=C_GREEN, width=6)
        draw.line([pt_src, (lx - lr * 0.65, ly + lr * 0.45)], fill=C_GREEN, width=5)
        draw.ellipse([lx - lr + 5, ly - lr + 8, lx + lr + 5, ly + lr + 8], fill=C_SHADOW)
        draw.ellipse([lx - lr, ly - lr, lx + lr, ly + lr],
                     fill=(255, 255, 255, 252), outline=C_GREEN, width=9)
        s_l = s * mag

        def to_lp(x, y):
            return (lx + (x - fx_c) * s_l, ly - (y - fy_c) * s_l)

        for pts, col, w, dashed in curves:
            lp_pts = []
            lw_use = w + 7 if col == C_BLUE else w + 2
            for x, y in pts:
                ux, uy = to_lp(x, y)
                if math.hypot(ux - lx, uy - ly) <= lr - 16:
                    lp_pts.append((ux, uy))
                else:
                    if len(lp_pts) >= 2:
                        draw.line(lp_pts, fill=col, width=lw_use, joint="curve")
                    lp_pts = []
            if len(lp_pts) >= 2:
                draw.line(lp_pts, fill=col, width=lw_use, joint="curve")
        lt = f"{mag}× 放大"
        blt = draw.textbbox((0, 0), lt, font=f_cn_blk(50))
        draw.text((lx - (blt[2] - blt[0]) / 2, ly - lr + 24), lt, font=f_cn_blk(50), fill=C_GREEN)
        if label_txt:
            bb = draw.textbbox((0, 0), label_txt, font=f_cn_blk(64))
            draw.text((lx - (bb[2] - bb[0]) / 2, ly + lr - 98), label_txt, font=f_cn_blk(64), fill=C_INK)


def draw_legend_row(draw, x, y, items):
    cx = x
    for col, label in items:
        draw.line([(cx, y + 32), (cx + 58, y + 32)], fill=col, width=14)
        draw.text((cx + 74, y), label, font=f_cn_bld(52), fill=C_INK)
        bb = draw.textbbox((0, 0), label, font=f_cn_bld(52))
        cx += 74 + (bb[2] - bb[0]) + 50


def draw_disclaimer(draw, y=1722):
    txt = "* 数据与曲线均为三维仿真计算结果"
    bb = draw.textbbox((0, 0), txt, font=f_cn_bld(38))
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0 = W - 88 - tw - 24
    draw.rounded_rectangle((x0, y - 6, W - 76, y + th + 14), radius=14, fill=(248, 251, 255, 224))
    draw.text((x0 + 14, y - bb[1] + 2), txt, font=f_cn_bld(38), fill=(26, 44, 70, 235))


def draw_leader(draw, p_anchor, p_box, title, sub, accent=C_BLUE):
    ax, ay = p_anchor
    bx, by = p_box
    draw.ellipse([ax - 16, ay - 16, ax + 16, ay + 16], fill=accent, outline=C_WHITE, width=5)
    mid_x = (ax + bx) * 0.5
    draw.line([(ax, ay), (mid_x, by), (bx, by)], fill=accent, width=6)
    w_box, h_box = 720, 184
    rx0 = bx if bx > ax else bx - w_box
    rx0 = max(56, min(W - 56 - w_box, rx0))
    round_panel(draw, (rx0, by - h_box // 2, rx0 + w_box, by + h_box // 2),
                radius=28, fill=C_PANEL, outline=accent, width=5)
    draw.text((rx0 + 34, by - 68), title, font=f_cn_blk(56), fill=C_INK)
    draw.text((rx0 + 34, by + 10), sub, font=f_cn_bld(50), fill=accent)


def _apply_alpha(img, alpha):
    if alpha >= 0.999:
        return img
    if alpha <= 0.001:
        return Image.new("RGBA", (W, H), (0, 0, 0, 0))
    r, g, b, a = img.split()
    a = a.point(lambda v: int(v * alpha))
    return Image.merge("RGBA", (r, g, b, a))


# ============================================================================ Per-Frame HUD Composition
def render_frame_hud(f):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if 0 <= f <= 215:
        a = fade_alpha(f, 0, 215, fade_in=0, fade_out=8)
        if a > 0:
            if f <= 105:
                pill(draw, 84, 404, "汽车球笼星形套 · 六槽椭圆球道成型刀",
                     f_cn_bld(52), fg=C_CYAN_LIGHT, bg=C_NAVY)
                round_panel(draw, (84, 520, 2076, 810), radius=34, fill=(255, 246, 246, 245), outline=C_RED, width=7)
                t_hook = f"铣星形套，刀做大 {FACTS['r_diff_2d']:.2f}mm？"
                bh = draw.textbbox((0, 0), t_hook, font=f_cn_blk(88))
                draw.text(((W - (bh[2] - bh[0])) / 2, 574), t_hook, font=f_cn_blk(88), fill=C_RED)
                t_sub = f"钢球 R{FACTS['rb_2d']:.2f} · 成型刀反而做到 R{FACTS['opt_R_2d']:.2f}"
                bs = draw.textbbox((0, 0), t_sub, font=f_cn_bld(52))
                draw.text(((W - (bs[2] - bs[0])) / 2, 702), t_sub, font=f_cn_bld(52), fill=C_INK)
            else:
                pill(draw, 84, 404, f"汽车球笼星形套 · {FACTS['setting_int']}° 斜切成型刀",
                     f_cn_bld(52), fg=C_CYAN_LIGHT, bg=C_NAVY)
                round_panel(draw, (84, 520, 2076, 810), radius=34, fill=(255, 248, 242, 245), outline=C_ORANGE, width=6)
                t_ev = f"照抄球刀差 {FACTS['naive_ball_int']} μm · 照抄槽底差 {FACTS['naive_grv_int']} μm"
                be = draw.textbbox((0, 0), t_ev, font=f_cn_blk(64))
                draw.text(((W - (be[2] - be[0])) / 2, 582), t_ev, font=f_cn_blk(64), fill=C_RED)
                t_ev2 = f"反推 R{FACTS['opt_R_2d']:.2f} 大弧刀 · 6 槽钢球零卡死"
                be2 = draw.textbbox((0, 0), t_ev2, font=f_cn_bld(54))
                draw.text(((W - (be2[2] - be2[0])) / 2, 696), t_ev2, font=f_cn_bld(54), fill=C_INK)
            img = _apply_alpha(img, a)

    elif 225 <= f <= 284:
        p = ease_out((f - 225) / 10.0)
        a = fade_alpha(f, 225, 284, fade_in=5, fade_out=10)
        y_off = int((1.0 - p) * 56)
        t1 = f"{FACTS['setting_int']}° 成型刀设计"
        t2 = f"做大 {FACTS['r_diff_2d']:.2f} mm 反而准"
        b1 = draw.textbbox((0, 0), t1, font=f_cn_blk(148))
        b2 = draw.textbbox((0, 0), t2, font=f_cn_blk(110))
        draw.text(((W - (b1[2] - b1[0])) / 2, 630 + y_off), t1, font=f_cn_blk(148), fill=C_INK,
                  stroke_width=14, stroke_fill=C_WHITE)
        draw.text(((W - (b2[2] - b2[0])) / 2, 855 + y_off), t2, font=f_cn_blk(110), fill=C_ORANGE,
                  stroke_width=12, stroke_fill=C_WHITE)
        pill(draw, (W - 1080) // 2, 1050 + y_off, "固定节椭圆球道星形套刀型全过程", f_cn_bld(54), fg=C_WHITE, bg=C_NAVY)
        img = _apply_alpha(img, a)

    elif 285 <= f <= 464:
        a = fade_alpha(f, 288, 464, fade_in=8, fade_out=10)
        if f < 370:
            pill(draw, 84, 404, "工件参数 · 固定节椭圆球道星形套", f_cn_bld(54), fg=C_CYAN_LIGHT, bg=C_NAVY)
            if f >= 298:
                draw_leader(draw, (640, 2260), (540, 860), f"外球 Φ{FACTS['sphere_1d']:.1f}", f"宽 {FACTS['width']:.1f} · 内孔 Φ{FACTS['bore_1d']:.1f}", C_BLUE)
            if f >= 322:
                draw_leader(draw, (1240, 1980), (1400, 780), "6 条偏心弧槽", f"节圆 Φ{FACTS['pcd_1d']:.1f} mm", C_ORANGE)
        else:
            pill(draw, 84, 404, "球道微距 · 钢球精密配合", f_cn_bld(54), fg=C_WHITE, bg=C_GOLD, border=C_WHITE)
            round_panel(draw, (84, 524, 2040, 720), radius=32, fill=C_PANEL, outline=C_GOLD, width=6)
            t_g = f"大钢球 Φ{FACTS['ball_2d']:.2f} mm · 节圆 Φ{FACTS['pcd_1d']:.1f} mm"
            bg = draw.textbbox((0, 0), t_g, font=f_cn_blk(64))
            draw.text(((W - (bg[2] - bg[0])) / 2, 582), t_g, font=f_cn_blk(64), fill=C_INK)
        img = _apply_alpha(img, a)

    elif 465 <= f <= 734:
        a = fade_alpha(f, 470, 734, fade_in=12, fade_out=10)
        pill(draw, 84, 396, "步骤 01 · 垂直剖切提取椭圆截面", f_cn_bld(54), fg=C_CYAN_LIGHT, bg=C_NAVY)
        round_panel(draw, (64, 520, 2096, 1696), radius=38)
        draw.text((118, 558), "标准椭圆球道截面（1:1）", font=f_cn_blk(72), fill=C_INK)
        sg = DATA["std_groove"]
        n_draw = max(2, int(len(sg) * ease_out((f - 485) / 55.0)))
        draw_curve_box(
            draw, (108, 686, 2052, 1430),
            x_range=(-12.8, 12.8), y_range=(-12.0, 0.2),
            curves=[(sg[:n_draw], C_BLUE, 14, False)],
            show_ball=(f >= 570), show_44=(f >= 600), grid_step=2.0,
            title_left="1:1 真实坐标 (mm)", title_right=f"槽宽 {FACTS['contact_span_1d']:.1f}",
        )
        draw_legend_row(draw, 122, 1468, [(C_BLUE, "标准椭圆球道"), (C_GOLD, f"44° 钢球接触 (Φ{FACTS['ball_2d']:.2f})")])
        draw.text((122, 1574), f"目标接触角 {FACTS['pressure_angle']:.0f}°  ·  槽底油隙 {FACTS['opt_clr_um']} μm",
                  font=f_cn_blk(60), fill=C_ORANGE)
        draw_disclaimer(draw)
        img = _apply_alpha(img, a)

    elif 735 <= f <= 1034:
        a = fade_alpha(f, 740, 1034, fade_in=10, fade_out=10)
        pill(draw, 84, 396, f"步骤 02 · {FACTS['setting_int']}° 空间贴合区解析", f_cn_bld(52), fg=C_WHITE, bg=C_ORANGE, border=C_WHITE)
        round_panel(draw, (84, 514, 1980, 774), radius=32, fill=C_PANEL, outline=C_ORANGE, width=6)
        if f < 856:
            draw.text((130, 548), f"{FACTS['setting_int']}° 成型刀沿弧槽切入", font=f_cn_blk(68), fill=C_INK)
            draw.text((130, 656), f"安装角 {FACTS['setting_int']}° · 空间贴合区拉成三维弯弧", font=f_cn_bld(52), fill=C_ORANGE)
        else:
            draw.text((130, 548), f"三维空间贴合弧 · 跨宽 {FACTS['contact_span_1d']:.1f} mm", font=f_cn_blk(66), fill=C_INK)
            draw.text((130, 656), f"沿弧总长 {FACTS['contact_arc_len_mm']:.1f} mm · 蓝线为子午基准", font=f_cn_bld(52), fill=C_BLUE)
        img = _apply_alpha(img, a)

    elif 1035 <= f <= 1379:
        a = fade_alpha(f, 1040, 1379, fade_in=10, fade_out=10)
        pill(draw, 84, 396, f"核心验证 · 为什么必须做大 {FACTS['r_diff_2d']:.2f} mm？", f_cn_bld(52), fg=C_CYAN_LIGHT, bg=C_NAVY)
        round_panel(draw, (64, 520, 2096, 1700), radius=38)

        sg = DATA["std_groove"]
        sim_nb = DATA["sim_naive_ball"]
        sim_ng = DATA["sim_naive_groove"]
        if f < 1140:
            draw.text((118, 558), f"同半径球刀 R{FACTS['rb_2d']:.2f}", font=f_cn_blk(72), fill=C_INK)
            pill(draw, 1420, 548, f"超差 {FACTS['naive_ball_int']} μm", f_cn_blk(58), fg=C_WHITE, bg=C_RED, border=C_RED)
            draw_curve_box(draw, (108, 686, 2052, 1430), (-12.8, 12.8), (-12.0, -0.4),
                           [(sg, C_BLUE, 13, False), (sim_nb, C_RED, 13, True)],
                           grid_step=2.0, title_left="1:1 真实模拟 (mm)", title_right="FAIL")
            draw_legend_row(draw, 122, 1468, [(C_BLUE, "标准椭圆槽"), (C_RED, "同半径球刀模拟")])
            draw.text((122, 1574), f"最大误差 {FACTS['naive_ball_dev_um']:.1f} μm · 槽底顶隙 0 μm 卡死",
                      font=f_cn_blk(56), fill=C_RED)
        elif f < 1245:
            draw.text((118, 558), f"照抄槽底半径 R{FACTS['groove_r_2d']:.2f}", font=f_cn_blk(70), fill=C_INK)
            pill(draw, 1420, 548, f"超差 {FACTS['naive_grv_int']} μm", f_cn_blk(58), fg=C_WHITE, bg=C_RED, border=C_RED)
            draw_curve_box(draw, (108, 686, 2052, 1430), (-12.8, 12.8), (-12.0, -0.4),
                           [(sg, C_BLUE, 13, False), (sim_ng, C_RED, 13, True)],
                           grid_step=2.0, title_left="1:1 真实模拟 (mm)", title_right="FAIL")
            draw_legend_row(draw, 122, 1468, [(C_BLUE, "标准椭圆槽"), (C_RED, "照抄槽底模拟")])
            draw.text((122, 1574), f"最大误差 {FACTS['naive_grv_dev_um']:.1f} μm · 节圆超差至 {FACTS['pcd_ng']:.2f}",
                      font=f_cn_blk(56), fill=C_RED)
        else:
            opt_prof = np.column_stack([DATA["cutter_opt_r"], DATA["cutter_opt_z"]])
            nb_prof = np.column_stack([DATA["cutter_nb_r"], DATA["cutter_nb_z"]])
            draw.text((118, 558), f"反推 {FACTS['setting_int']}° 大圆弧刀型", font=f_cn_blk(72), fill=C_INK)
            pill(draw, 1400, 548, f"R{FACTS['opt_R_2d']:.2f} mm", f_cn_blk(58), fg=C_WHITE, bg=C_ORANGE, border=C_ORANGE)
            draw_curve_box(draw, (108, 686, 2052, 1430), (7.6, 12.4), (-2.6, 7.6),
                           [(nb_prof, C_RED, 12, True), (opt_prof, C_ORANGE, 15, False)],
                           grid_step=1.0, title_left="1:1 刀具母线 (r, z)", title_right=f"{FACTS['setting_int']}° 偏心")
            draw_legend_row(draw, 122, 1468, [(C_RED, f"球刀 R{FACTS['rb_2d']:.2f}"), (C_ORANGE, f"大弧刀 R{FACTS['opt_R_2d']:.2f}")])
            draw.text((122, 1574), f"刀弧放大 +{FACTS['r_diff_2d']:.2f} mm · 圆心内偏 {FACTS['opt_rc']:.2f} mm",
                      font=f_cn_blk(58), fill=C_ORANGE)
        draw_disclaimer(draw)
        img = _apply_alpha(img, a)

    elif 1380 <= f <= 1709:
        a = fade_alpha(f, 1386, 1709, fade_in=10, fade_out=10)
        if f < 1514:
            pill(draw, 84, 404, "步骤 03 · 六刃硬质合金大圆弧刀", f_cn_bld(54), fg=C_CYAN_LIGHT, bg=C_NAVY)
            round_panel(draw, (84, 534, 1780, 816), radius=34, fill=C_PANEL, outline=C_ORANGE, width=6)
            draw.text((132, 574), f"Φ{FACTS['opt_cyl_1d']:.1f} 六刃 R{FACTS['opt_R_2d']:.2f}", font=f_cn_blk(72), fill=C_INK)
            draw.text((132, 690), f"刀尖 Φ{FACTS['opt_tip_d']:.2f} · 玫瑰金 PVD 涂层", font=f_cn_bld(54), fill=C_ORANGE)
        else:
            pill(draw, 84, 404, f"整机精铣 · {FACTS['setting_int']}° 自下而上成形", f_cn_bld(54), fg=C_CYAN_LIGHT, bg=C_NAVY)
            if f >= 1650:
                pill(draw, 84, 536, "SLOW MOTION · 六刃切齿微距", f_cn_bld(50), fg=C_WHITE, bg=C_ORANGE)
        img = _apply_alpha(img, a)

    elif 1710 <= f <= 1994:
        if f < 1875:
            a = fade_alpha(f, 1715, 1874, fade_in=10, fade_out=10)
            pill(draw, 84, 396, "仿真验证 · 44° 钢球落座精度复核", f_cn_bld(54), fg=C_WHITE, bg=C_GREEN, border=C_WHITE)
            round_panel(draw, (64, 520, 2096, 1700), radius=38)
            draw.text((118, 558), "三曲线 1:1 叠加验证", font=f_cn_blk(74), fill=C_INK)
            if f >= 1800:
                pill(draw, 1560, 548, "仿真合格", f_cn_blk(58), fg=C_WHITE, bg=C_GREEN, border=C_GREEN)
            sg = DATA["std_groove"]
            sim_opt = DATA["sim_opt"]
            sim_nb = DATA["sim_naive_ball"]
            draw_curve_box(
                draw, (108, 686, 2052, 1430), (-12.8, 12.8), (-12.0, -0.4),
                [(sg, C_BLUE, 15, False), (sim_nb, C_RED, 9, True), (sim_opt, C_GREEN, 10, True)],
                show_ball=True, show_44=True, grid_step=2.0,
                title_left="1:1 真实输出 (mm)", title_right=f"{FACTS['setting_int']}° 精铣",
                loupe=(1670, 1030, 295, float(FACTS["loupe_y"]), float(FACTS["loupe_u"]), 20, f"{FACTS['opt_dev_um']:.2f} μm"),
            )
            draw_legend_row(draw, 122, 1468, [(C_BLUE, "标准椭圆槽"), (C_RED, "照抄球刀"), (C_GREEN, f"R{FACTS['opt_R_2d']:.2f} 模拟")])
            draw.text((122, 1574), f"最大误差 {FACTS['opt_dev_um']:.2f} μm · 接触角 {FACTS['opt_alpha_deg']:.1f}° · 油隙 {FACTS['opt_clr_um']} μm",
                      font=f_cn_blk(52), fill=C_GREEN)
            draw_disclaimer(draw)
            img = _apply_alpha(img, a)
        else:
            a = fade_alpha(f, 1878, 1994, fade_in=12, fade_out=8)
            round_panel(draw, (120, 560, 2040, 1000), radius=42, fill=C_PANEL, outline=C_BLUE, width=6)
            t1 = f"刀做大 {FACTS['r_diff_2d']:.2f} mm，槽反而准"
            t2 = "专注球道刀型算法 · 扣 1 钟形壳 / 扣 2 斜球道"
            b1 = draw.textbbox((0, 0), t1, font=f_cn_blk(96))
            b2 = draw.textbbox((0, 0), t2, font=f_cn_bld(56))
            draw.text(((W - (b1[2] - b1[0])) / 2, 650), t1, font=f_cn_blk(96), fill=C_INK)
            draw.text(((W - (b2[2] - b2[0])) / 2, 822), t2, font=f_cn_bld(56), fill=C_BLUE)
            img = _apply_alpha(img, a)

    return img


# ============================================================================ Custom 4K Portrait Cover
def render_cover_hud():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pill(draw, 96, 210,
         f"固定节星形套 · Φ{FACTS['ball_2d']:.2f} 钢球 · {FACTS['setting_int']}° 成型铣刀",
         f_cn_bld(54), fg=C_CYAN_LIGHT, bg=C_NAVY, pad_x=48, pad_y=24)

    draw.text((96, 368), f"{FACTS['setting_int']}° 成型刀设计", font=f_cn_blk(148), fill=C_INK,
              stroke_width=14, stroke_fill=C_WHITE)
    draw.text((96, 568), f"做大 {FACTS['r_diff_2d']:.2f} mm 反而准", font=f_cn_blk(120), fill=C_ORANGE,
              stroke_width=12, stroke_fill=C_WHITE)

    round_panel(draw, (64, 780, 2096, 1790), radius=40)
    sg, sim_opt, sim_nb = DATA["std_groove"], DATA["sim_opt"], DATA["sim_naive_ball"]
    draw_curve_box(
        draw, (108, 828, 2052, 1610), (-12.8, 12.8), (-12.0, -0.4),
        [(sg, C_BLUE, 16, False), (sim_nb, C_RED, 9, True), (sim_opt, C_GREEN, 10, True)],
        show_ball=True, show_44=True, grid_step=2.0,
        title_left="1:1 真实算法曲线 (mm)", title_right="44° 接触区",
        loupe=(1670, 1180, 295, float(FACTS["loupe_y"]), float(FACTS["loupe_u"]), 20, f"{FACTS['opt_dev_um']:.2f} μm"),
    )
    draw_legend_row(draw, 124, 1656, [(C_BLUE, "标准椭圆槽"), (C_RED, f"照抄球刀 R{FACTS['rb_2d']:.2f}"), (C_GREEN, f"R{FACTS['opt_R_2d']:.2f} 模拟")])

    round_panel(draw, (64, 3200, 2096, 3620), radius=42)
    kpis = [
        ("刀弧放大", f"{FACTS['rb_2d']:.2f}→{FACTS['opt_R_2d']:.2f}", f"mm (+{FACTS['r_diff_2d']:.2f})", C_ORANGE),
        ("照抄槽底", f"{FACTS['naive_grv_int']}", "μm (卡死)", C_RED),
        ("模拟精度", f"{FACTS['opt_dev_um']:.2f}", f"μm ({FACTS['opt_alpha_deg']:.1f}° ✓)", C_GREEN),
    ]
    cw = (2096 - 64) // 3
    for i, (lbl, val, unit, col) in enumerate(kpis):
        cx = 64 + i * cw + cw // 2
        if i > 0:
            draw.line([(64 + i * cw, 3260), (64 + i * cw, 3560)], fill=(155, 178, 205, 170), width=4)
        bl = draw.textbbox((0, 0), lbl, font=f_cn_bld(54))
        bv = draw.textbbox((0, 0), val, font=f_cn_blk(90))
        bu = draw.textbbox((0, 0), unit, font=f_cn_bld(48))
        draw.text((cx - (bl[2] - bl[0]) / 2, 3240), lbl, font=f_cn_bld(54), fill=C_MUTED)
        draw.text((cx - (bv[2] - bv[0]) / 2, 3338), val, font=f_cn_blk(90), fill=col)
        draw.text((cx - (bu[2] - bu[0]) / 2, 3494), unit, font=f_cn_bld(48), fill=C_INK)

    return img


def composite_png(scene_png, hud_img, out_png, downscale_1080=False):
    base = Image.open(scene_png).convert("RGB")
    if base.size != (W, H):
        base = base.resize((W, H), Image.Resampling.LANCZOS)
    comp = Image.alpha_composite(base.convert("RGBA"), hud_img).convert("RGB")
    comp.save(out_png)
    if downscale_1080:
        out_1080 = out_png.replace("_4k.png", ".png")
        comp.resize((1080, 1920), Image.Resampling.LANCZOS).save(out_1080)
        return out_1080
    return out_png


def _save_one_hud(f):
    out = os.path.join(HUD_DIR, f"hud_{f:04d}.png")
    if os.path.exists(out):
        return f
    render_frame_hud(f).save(out)
    return f


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--cover-in", default=os.path.join(RENDER_DIR, "cover_scene_4k.png"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--frame", type=int, default=None)
    ap.add_argument("--comp", nargs=2, metavar=("SCENE_PNG", "OUT_PNG"))
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()

    if args.cover:
        hud = render_cover_hud()
        hud.save(os.path.join(RENDER_DIR, "cover_hud_4k.png"))
        scene_c = args.cover_in
        if os.path.exists(scene_c):
            out4k = os.path.join(RENDER_DIR, "star_race_cover_4k.png")
            out1k = composite_png(scene_c, hud, out4k, downscale_1080=True)
            print(f"OK Saved {out4k} and {out1k}")
        return

    if args.frame is not None and args.comp:
        hud = render_frame_hud(args.frame)
        composite_png(args.comp[0], hud, args.comp[1], downscale_1080=False)
        print(f"OK Composited frame {args.frame} -> {args.comp[1]}")
        return

    if args.all:
        print(f"Rendering {TOTAL_FRAMES} bright pearl 4K HUD frames using {args.workers} workers...")
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            done = 0
            for _ in ex.map(_save_one_hud, range(TOTAL_FRAMES), chunksize=16):
                done += 1
                if done % 300 == 0 or done == TOTAL_FRAMES:
                    print(f"  HUD progress: {done}/{TOTAL_FRAMES}", flush=True)
        print("OK All HUD frames rendered.")


if __name__ == "__main__":
    main()

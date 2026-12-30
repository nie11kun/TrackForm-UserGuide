"""Pre-render quantitative QA gate for bell_housing_blender.

Renders 20 representative keyframes across all 6 acts / 12 shots via Blender 5.3 OptiX,
composites matching Douyin-safe HUD + simulated subtitle bar (y=1384px), computes
luminance histogram stats (avg_mean 75-98, <15 < 1.0%, >248 < 2.0%), and writes
4 contact sheets WITH dotted red x=905px & yellow y=1480px safe-zone guides (QA only!).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES_DIR = os.path.join(HERE, "scenes")
QA_DIR = os.path.join(HERE, "render", "qa")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
FONT_CN = os.path.abspath(os.path.join(HERE, "..", "shared", "fonts", "NotoSansSC-VF.ttf"))
os.makedirs(QA_DIR, exist_ok=True)

sys.path.insert(0, HERE)
import hud_render as HR

TL = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))

SAMPLES = [
    ("act1.blend", "act1_hook",        60),
    ("act1.blend", "act1_clash_hold",  150),
    ("act1.blend", "act1_ext_full",    240),
    ("act1.blend", "act1_half_open",   400),
    ("act2.blend", "act2_axial",       580),
    ("act2.blend", "act2_axial_beads", 680),
    ("act2.blend", "act2_datum_OO",    840),
    ("act3.blend", "act3_b20_low",     1040),
    ("act3.blend", "act3_b20_pinch",   1170),
    ("act3.blend", "act3_b38_high",    1340),
    ("act3.blend", "act3_b38_safe",    1440),
    ("act4.blend", "act4_orbit_a",     1580),
    ("act4.blend", "act4_orbit_b",     1740),
    ("act4.blend", "act4_profile_1",   1920),
    ("act4.blend", "act4_profile_2",   2100),
    ("act5.blend", "act5_cut_mid",     2280),
    ("act5.blend", "act5_balls_laser", 2520),
    ("act6.blend", "act6_dual_hero",   2740),
    ("act6.blend", "act6_cta_a",       2960),
    ("act6.blend", "act6_cta_b",       3080),
]


def luma_stats(im: Image.Image) -> dict:
    arr = np.asarray(im, dtype=np.float32)
    y = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    return {
        "mean": float(y.mean()),
        "p5": float(np.percentile(y, 5)),
        "p50": float(np.percentile(y, 50)),
        "p95": float(np.percentile(y, 95)),
        "crushed_pct": float((y < 15.0).mean() * 100.0),
        "clipped_pct": float((y > 248.0).mean() * 100.0),
    }


def draw_sim_subtitle(im: Image.Image, frame_idx: int) -> Image.Image:
    t = frame_idx / 60.0
    seg = None
    for s in TL["segments"]:
        if s["start"] <= t <= s["end"] + 0.12:
            seg = s
            break
    if seg is None:
        return im
    out = im.copy()
    d = ImageDraw.Draw(out)
    fnt = ImageFont.truetype(FONT_CN, 44)
    try:
        fnt.set_variation_by_axes([750])
    except Exception:
        pass
    lines = [ln.rstrip("，。") for ln in seg["subtitle"] if ln]
    # Show the single active chunk matching assemble.py (<= 13 chars, single line at y=1384!)
    frac = max(0.0, min(0.999, (t - seg["start"]) / max(0.1, seg["end"] - seg["start"])))
    ln = lines[min(len(lines) - 1, int(frac * len(lines)))]
    cx = 36 + (1080 - 36 - 184) // 2
    y = 1390
    bb = d.textbbox((0, 0), ln, font=fnt, stroke_width=4)
    tw = bb[2] - bb[0]
    d.text((cx - tw // 2, y), ln, font=fnt, fill=(238, 243, 249), stroke_width=4, stroke_fill=(12, 20, 34))
    return out


def draw_safe_guides(im: Image.Image) -> Image.Image:
    out = im.copy()
    d = ImageDraw.Draw(out)
    for yy in range(0, 1920, 24):
        d.line([(905, yy), (905, min(yy + 12, 1920))], fill=(255, 72, 112), width=3)
    for xx in range(0, 1080, 24):
        d.line([(xx, 1480), (min(xx + 12, 1080), 1480)], fill=(255, 212, 56), width=3)
    return out


def render_keyframes():
    by_blend: dict[str, list[tuple[str, int]]] = {}
    for b, lbl, fr in SAMPLES:
        by_blend.setdefault(b, []).append((lbl, fr))

    for bname, items in by_blend.items():
        blend_path = os.path.join(SCENES_DIR, bname)
        assert os.path.exists(blend_path), f"Missing {blend_path}"
        py_lines = [
            "import bpy",
            "sc=bpy.context.scene",
            "prefs=bpy.context.preferences.addons['cycles'].preferences",
            "prefs.compute_device_type='OPTIX'",
            "prefs.refresh_devices()",
            "[setattr(d,'use',d.type=='OPTIX') for d in prefs.devices]",
            "sc.cycles.device='GPU'",
            "sc.cycles.samples=20",
            "sc.cycles.use_adaptive_sampling=True",
            "sc.cycles.adaptive_threshold=0.030",
            "sc.cycles.use_denoising=True",
            "sc.cycles.denoiser='OPTIX'",
            "sc.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'",
            "sc.render.resolution_x=1080",
            "sc.render.resolution_y=1920",
            "sc.render.image_settings.file_format='PNG'",
            "sc.render.image_settings.color_mode='RGB'",
            "sc.render.image_settings.color_depth='8'",
        ]
        for lbl, fr in items:
            out_raw = os.path.join(QA_DIR, f"raw_{lbl}.png").replace("\\", "/")
            py_lines.append(f"sc.frame_set({fr}); sc.render.filepath='{out_raw}'; bpy.ops.render.render(write_still=True)")
        expr = ";".join(py_lines)
        print(f"Rendering QA keyframes for {bname} ({len(items)} frames)...", flush=True)
        subprocess.run([BLENDER, "-b", blend_path, "--python-expr", expr],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    render_keyframes()
    stats_all = []
    imgs = []
    print("=== Bell Housing Blender QA Luminance Report ===")
    for bname, lbl, fr in SAMPLES:
        raw_p = os.path.join(QA_DIR, f"raw_{lbl}.png")
        base = Image.open(raw_p).convert("RGBA")
        hud = HR.render_frame_hud(fr)
        comp = Image.alpha_composite(base, hud).convert("RGB")
        comp = draw_sim_subtitle(comp, fr)
        st = luma_stats(comp)
        stats_all.append(st)
        print(
            f"  {lbl:18s} (f{fr:04d}, {fr/60:5.2f}s) | mean={st['mean']:5.1f} | "
            f"P5={st['p5']:4.1f} P50={st['p50']:5.1f} P95={st['p95']:5.1f} | "
            f"<15={st['crushed_pct']:4.2f}% >248={st['clipped_pct']:4.2f}%"
        )
        imgs.append((lbl, fr, comp))
        if lbl in ("act1_hook", "act3_b20_pinch", "act4_orbit_a", "act4_profile_1", "act5_cut_mid", "act6_cta_a"):
            short = lbl.replace("act1_", "").replace("act3_", "").replace("act4_", "").replace("act5_", "").replace("act6_", "")
            comp.save(os.path.join(QA_DIR, f"spot_{short}.png"))

    avg_mean = float(np.mean([s["mean"] for s in stats_all]))
    max_crushed = float(np.max([s["crushed_pct"] for s in stats_all]))
    max_clipped = float(np.max([s["clipped_pct"] for s in stats_all]))
    passed = (75.0 <= avg_mean <= 98.0) and (max_crushed < 1.0) and (max_clipped < 2.0)
    print(f"=== SUMMARY: avg_mean={avg_mean:.1f} [75-98], max_crushed={max_crushed:.2f}% [<1%], max_clipped={max_clipped:.2f}% [<2%] => {'PASS' if passed else 'FAIL'} ===")

    tw, th = 540, 960
    for s_idx in range(4):
        chunk = imgs[s_idx * 5:(s_idx + 1) * 5]
        sheet = Image.new("RGB", (tw * len(chunk), th), (24, 38, 56))
        d = ImageDraw.Draw(sheet)
        for i, (lbl, fr, im) in enumerate(chunk):
            guided = draw_safe_guides(im)
            sheet.paste(guided.resize((tw, th), Image.Resampling.LANCZOS), (i * tw, 0))
            d.rectangle([i * tw + 8, 8, i * tw + 300, 40], fill=(15, 28, 46))
            d.text((i * tw + 16, 15), f"{lbl} (f{fr:04d} / {fr/60:.2f}s)", fill=(186, 230, 253))
        out_p = os.path.join(QA_DIR, f"qa_sheet_{s_idx + 1}.png")
        sheet.save(out_p)
        print("Saved:", out_p)

    if not passed:
        sys.exit(2)


if __name__ == "__main__":
    main()

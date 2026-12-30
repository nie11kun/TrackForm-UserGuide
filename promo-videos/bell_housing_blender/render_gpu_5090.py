"""Parallel RTX 5090 OptiX Cycles 60fps Renderer for bell_housing_blender.
Renders 3,120 frames (1080x1920 @ 60fps) + 4K hero cover scene (2160x3840 @ 64 samples).
Supports crash-resumable skipping of already rendered valid PNGs.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES_DIR = os.path.join(HERE, "scenes")
FRAMES_DIR = os.path.join(HERE, "render", "frames")
COVER_OUT = os.path.join(HERE, "render", "cover_scene_4k.png")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

TOTAL_FRAMES = 3120

ACT_RANGES = [
    ("act1.blend", 0,    479,  3),
    ("act2.blend", 480,  959,  3),
    ("act3.blend", 960,  1499, 3),
    ("act4.blend", 1500, 2159, 3),
    ("act5.blend", 2160, 2609, 3),
    ("act6.blend", 2610, 3119, 3),
]


def make_chunks():
    chunks = []
    for bname, f0, f1, n_ch in ACT_RANGES:
        total = f1 - f0 + 1
        step = (total + n_ch - 1) // n_ch
        for i in range(n_ch):
            a = f0 + i * step
            b = min(f1, a + step - 1)
            if a <= b:
                chunks.append((bname, a, b))
    return chunks


def chunk_done(f0: int, f1: int) -> bool:
    for f in range(f0, f1 + 1):
        p = os.path.join(FRAMES_DIR, f"f_{f:04d}.png")
        if not os.path.exists(p) or os.path.getsize(p) < 4000:
            return False
    return True


def build_startup_expr(samples: int, threshold: float, res_x: int, res_y: int) -> str:
    out_pat = os.path.join(FRAMES_DIR, "f_").replace("\\", "/")
    return (
        "import bpy;"
        "sc=bpy.context.scene;"
        "prefs=bpy.context.preferences.addons['cycles'].preferences;"
        "prefs.compute_device_type='OPTIX';"
        "prefs.refresh_devices();"
        "[setattr(d,'use',d.type=='OPTIX') for d in prefs.devices];"
        "sc.cycles.device='GPU';"
        f"sc.cycles.samples={samples};"
        "sc.cycles.use_adaptive_sampling=True;"
        f"sc.cycles.adaptive_threshold={threshold};"
        f"sc.cycles.adaptive_min_samples={max(6, samples // 3)};"
        "sc.cycles.use_denoising=True;"
        "sc.cycles.denoiser='OPTIX';"
        "sc.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL';"
        "sc.cycles.use_auto_tile=False;"
        "sc.cycles.max_bounces=4;"
        "sc.cycles.diffuse_bounces=1;"
        "sc.cycles.glossy_bounces=3;"
        "sc.cycles.transmission_bounces=4;"
        "sc.cycles.transparent_max_bounces=8;"
        "sc.cycles.volume_bounces=0;"
        "sc.render.use_motion_blur=False;"
        "sc.render.use_persistent_data=True;"
        f"sc.render.resolution_x={res_x};"
        f"sc.render.resolution_y={res_y};"
        "sc.render.resolution_percentage=100;"
        "sc.render.image_settings.file_format='PNG';"
        "sc.render.image_settings.color_mode='RGB';"
        "sc.render.image_settings.color_depth='8';"
        "sc.render.image_settings.compression=0;"
        f"sc.render.filepath='{out_pat}';"
        "sc.render.use_overwrite=False;"
        "sc.render.use_placeholder=False;"
    )


def render_cover():
    if os.path.exists(COVER_OUT) and os.path.getsize(COVER_OUT) > 50000:
        print(f"  [SKIP] cover.blend -> {COVER_OUT}", flush=True)
        return
    blend_path = os.path.join(SCENES_DIR, "cover.blend")
    out_fwd = COVER_OUT.replace("\\", "/")
    expr = (
        "import bpy;"
        "sc=bpy.context.scene;"
        "prefs=bpy.context.preferences.addons['cycles'].preferences;"
        "prefs.compute_device_type='OPTIX';"
        "prefs.refresh_devices();"
        "[setattr(d,'use',d.type=='OPTIX') for d in prefs.devices];"
        "sc.cycles.device='GPU';"
        "sc.cycles.samples=64;"
        "sc.cycles.use_adaptive_sampling=True;"
        "sc.cycles.adaptive_threshold=0.015;"
        "sc.cycles.use_denoising=True;"
        "sc.cycles.denoiser='OPTIX';"
        "sc.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL';"
        "sc.render.resolution_x=2160;"
        "sc.render.resolution_y=3840;"
        "sc.render.image_settings.file_format='PNG';"
        "sc.render.image_settings.color_mode='RGB';"
        "sc.render.image_settings.color_depth='8';"
        f"sc.render.filepath='{out_fwd}';"
        "bpy.ops.render.render(write_still=True)"
    )
    t0 = time.time()
    proc = subprocess.run([BLENDER, "-b", blend_path, "--python-expr", expr],
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"cover.blend render FAILED:\n{proc.stderr[-800:]}")
    print(f"  [OK] cover.blend 4K rendered in {time.time()-t0:.1f}s -> {COVER_OUT}", flush=True)


def run_chunk(bname, f0, f1, samples, threshold, res_x, res_y):
    if chunk_done(f0, f1):
        return (bname, f0, f1, 0.0, "SKIP")
    blend_path = os.path.join(SCENES_DIR, bname)
    expr = build_startup_expr(samples, threshold, res_x, res_y)
    cmd = [BLENDER, "-b", blend_path, "--python-expr", expr, "-s", str(f0), "-e", str(f1), "-a"]
    t0 = time.time()
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    dt = time.time() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"Chunk {bname} [{f0}..{f1}] FAILED:\n{proc.stderr[-800:]}")
    return (bname, f0, f1, dt, "OK")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--samples", type=int, default=20)
    ap.add_argument("--threshold", type=float, default=0.030)
    ap.add_argument("--cover-only", action="store_true")
    args = ap.parse_args()

    os.makedirs(FRAMES_DIR, exist_ok=True)
    render_cover()
    if args.cover_only:
        return

    chunks = make_chunks()
    todo = [c for c in chunks if not chunk_done(c[1], c[2])]
    print(f"RTX 5090 Parallel 60fps Render: {len(todo)}/{len(chunks)} chunks pending | workers={args.workers} | samples={args.samples}", flush=True)
    t_start = time.time()
    done_frames = sum(c[2] - c[1] + 1 for c in chunks if chunk_done(c[1], c[2]))

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(run_chunk, b, f0, f1, args.samples, args.threshold, 1080, 1920): (b, f0, f1)
            for b, f0, f1 in chunks
        }
        for fut in as_completed(futs):
            b, f0, f1, dt, status = fut.result()
            n_f = f1 - f0 + 1
            if status == "OK":
                done_frames += n_f
                print(f"  [OK] {b:10s} [{f0:4d}..{f1:4d}] ({n_f:3d}f) in {dt:5.1f}s ({n_f/max(dt,0.01):.2f} fps) | total {done_frames}/{TOTAL_FRAMES} ({time.time()-t_start:.0f}s)", flush=True)
            else:
                print(f"  [SKIP] {b:10s} [{f0:4d}..{f1:4d}]", flush=True)

    missing = [f for f in range(TOTAL_FRAMES) if not os.path.exists(os.path.join(FRAMES_DIR, f"f_{f:04d}.png")) or os.path.getsize(os.path.join(FRAMES_DIR, f"f_{f:04d}.png")) < 4000]
    if missing:
        print(f"ERROR: Missing/invalid {len(missing)} frames! First few: {missing[:10]}")
        sys.exit(1)
    print(f"ALL {TOTAL_FRAMES} FRAMES VERIFIED in {time.time()-t_start:.1f}s!")


if __name__ == "__main__":
    main()

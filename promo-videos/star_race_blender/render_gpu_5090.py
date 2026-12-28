"""Parallel RTX 5090 OptiX Cycles Animation Renderer for star_race_blender."""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES_DIR = os.path.join(HERE, "scenes")
FRAMES_DIR = os.path.join(HERE, "render", "frames")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

TOTAL_FRAMES = 1995

ACT_RANGES = [
    ("act1.blend",  0,    215,  2),
    ("title.blend", 216,  284,  1),
    ("act2.blend",  285,  464,  2),
    ("act3.blend",  465,  734,  2),
    ("act4.blend",  735,  1034, 2),
    ("act5.blend",  1035, 1379, 2),
    ("act6.blend",  1380, 1709, 2),
    ("act7.blend",  1710, 1994, 2),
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


def chunk_done(f0, f1):
    for f in range(f0, f1 + 1):
        p = os.path.join(FRAMES_DIR, f"f_{f:04d}.png")
        if not os.path.exists(p) or os.path.getsize(p) < 4000:
            return False
    return True


def build_startup_expr(samples, threshold, res_x, res_y):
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
        raise RuntimeError(f"Chunk {bname} [{f0}..{f1}] FAILED (rc={proc.returncode}):\n{proc.stderr[-800:]}")
    return (bname, f0, f1, dt, "OK")


def gpu_status():
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,power.draw,clocks.gr,memory.used,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, check=True,
        )
        return r.stdout.strip()
    except Exception:
        return "n/a"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--samples", type=int, default=28)
    ap.add_argument("--threshold", type=float, default=0.025)
    ap.add_argument("--res", nargs=2, type=int, default=[1080, 1920])
    args = ap.parse_args()

    os.makedirs(FRAMES_DIR, exist_ok=True)
    rx, ry = args.res
    chunks = make_chunks()
    todo = [c for c in chunks if not chunk_done(c[1], c[2])]
    print(f"RTX 5090 Parallel Render: {len(todo)}/{len(chunks)} chunks pending | "
          f"workers={args.workers} | {rx}x{ry} | samples={args.samples} thr={args.threshold}")
    print(f"Initial GPU: {gpu_status()}", flush=True)

    t_start = time.time()
    done_frames = sum(c[2] - c[1] + 1 for c in chunks if chunk_done(c[1], c[2]))

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(run_chunk, b, f0, f1, args.samples, args.threshold, rx, ry): (b, f0, f1)
            for b, f0, f1 in chunks
        }
        for fut in as_completed(futs):
            b, f0, f1, dt, status = fut.result()
            n_f = f1 - f0 + 1
            if status == "OK":
                done_frames += n_f
                fps_chunk = n_f / max(dt, 0.01)
                elapsed = time.time() - t_start
                print(f"  [OK] {b:11s} [{f0:4d}..{f1:4d}] ({n_f:3d}f) in {dt:5.1f}s ({fps_chunk:.2f} fps) | "
                      f"total {done_frames}/{TOTAL_FRAMES} ({elapsed:.0f}s) | GPU: {gpu_status()}", flush=True)
            else:
                print(f"  [SKIP] {b:11s} [{f0:4d}..{f1:4d}]", flush=True)

    missing = [f for f in range(TOTAL_FRAMES) if not os.path.exists(os.path.join(FRAMES_DIR, f"f_{f:04d}.png")) or os.path.getsize(os.path.join(FRAMES_DIR, f"f_{f:04d}.png")) < 4000]
    if missing:
        print(f"ERROR: Missing/invalid {len(missing)} frames! First few: {missing[:10]}")
        sys.exit(1)
    total_s = time.time() - t_start
    print(f"\nALL {TOTAL_FRAMES} FRAMES VERIFIED in {total_s:.1f}s ({TOTAL_FRAMES/max(total_s,1):.2f} fps effective)!")


if __name__ == "__main__":
    main()

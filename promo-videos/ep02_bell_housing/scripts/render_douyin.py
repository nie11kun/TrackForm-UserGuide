"""Render Ep 02 Douyin 50s viral cut (1080x1920 @ 60fps) on GPU via Playwright
and encode with hardware h264_nvenc + mastered 48kHz stereo female-voice audio.
"""
from __future__ import annotations

import functools
import http.server
import json
import math
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SERVE_ROOT = os.path.abspath(os.path.join(ROOT, ".."))
OUT_DIR = os.path.join(ROOT, "output")
TMP_DIR = os.path.join(ROOT, "data", "_render_chunks_douyin")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=SERVE_ROOT)
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    return httpd, port


def render_chunk(args):
    chunk_idx, start_f, end_f, port, fps, chunk_path = args
    url = f"http://127.0.0.1:{port}/ep02_bell_housing/app/douyin.html"
    ff_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "-",
        "-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "16", "-b:v", "0",
        "-pix_fmt", "yuv420p", "-an",
        chunk_path,
    ]
    proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
    t0 = time.perf_counter()
    count = end_f - start_f

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--use-gl=angle",
                "--use-angle=d3d11",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
                "--force_high_performance_gpu",
            ],
        )
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_function("() => window.__READY__ === true || window.__BOOT_ERROR__", timeout=60000)
        boot_err = page.evaluate("() => window.__BOOT_ERROR__ || null")
        if boot_err:
            raise RuntimeError(f"Chunk {chunk_idx} boot error: {boot_err}")

        gpu = page.evaluate("""() => {
            const gl = document.getElementById('gl').getContext('webgl2');
            const ext = gl && gl.getExtension('WEBGL_debug_renderer_info');
            return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown';
        }""")
        print(f"  [worker {chunk_idx}] GPU: {gpu}", flush=True)

        for idx, f in enumerate(range(start_f, end_f)):
            page.evaluate("(f) => { window.renderFrame(f); }", f)
            jpg_bytes = page.screenshot(type="jpeg", quality=98)
            proc.stdin.write(jpg_bytes)
            if (idx + 1) % 300 == 0 or (idx + 1) == count:
                dt = time.perf_counter() - t0
                fps_eff = (idx + 1) / max(dt, 1e-6)
                print(f"  [worker {chunk_idx}] {idx + 1}/{count} frames ({dt:.1f}s, {fps_eff:.2f} fps)", flush=True)

        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg chunk {chunk_idx} exited with code {ret}")
    return chunk_path


def main():
    workers = 2 if "--workers=1" not in sys.argv else 1
    with open(os.path.join(ROOT, "data", "timeline_douyin.json"), encoding="utf-8") as f:
        tl = json.load(f)

    total_frames = int(tl["totalFrames"])
    fps = int(tl["fps"])
    audio_path = os.path.join(ROOT, "data", "master_audio_douyin.wav")
    final_mp4 = os.path.join(OUT_DIR, "TrackForm_EP02_BellHousing_Douyin_9x16.mp4")

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)

    httpd, port = start_server()
    print(f"=== Rendering EP02 Douyin {total_frames} frames @ {fps}fps using {workers} GPU worker(s) ===")
    t0 = time.perf_counter()

    try:
        step = math.ceil(total_frames / workers)
        tasks = []
        for w in range(workers):
            sf = w * step
            ef = min(total_frames, (w + 1) * step)
            if sf < ef:
                tasks.append((w, sf, ef, port, fps, os.path.join(TMP_DIR, f"chunk_{w}.mp4")))

        if len(tasks) == 1:
            chunk_paths = [render_chunk(tasks[0])]
        else:
            with ProcessPoolExecutor(max_workers=len(tasks)) as pool:
                chunk_paths = list(pool.map(render_chunk, tasks))
    finally:
        httpd.shutdown()

    concat_txt = os.path.join(TMP_DIR, "concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for cp in chunk_paths:
            f.write(f"file '{cp.replace(os.sep, '/')}'\n")

    print("=== Muxing NVENC video + mastered Douyin audio ===")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-f", "concat", "-safe", "0", "-i", concat_txt,
            "-i", audio_path,
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-shortest",
            final_mp4,
        ],
        check=True,
    )

    dt_all = time.perf_counter() - t0
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    size_mb = os.path.getsize(final_mp4) / (1024 * 1024)
    print(f"=== DONE: {final_mp4} ({size_mb:.2f} MB) in {dt_all:.1f}s ===")


if __name__ == "__main__":
    main()

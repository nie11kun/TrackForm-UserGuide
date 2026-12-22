"""Capture 20 keyframe screenshots across all 7 Acts in headless GPU Chromium
and stitch them into 4 labeled contact sheets + 3 spot-check full-res PNGs.
"""
from __future__ import annotations

import functools
import http.server
import io
import json
import os
import socketserver
import threading
import time
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT_DIR = os.path.join(ROOT, "data", "_qa")
os.makedirs(OUT_DIR, exist_ok=True)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=os.path.abspath(os.path.join(ROOT, "..")))
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    return httpd, port


def main():
    with open(os.path.join(ROOT, "data", "timeline.json"), encoding="utf-8") as f:
        tl = json.load(f)

    acts = tl["acts"]
    # Pick 20 representative timestamps across Acts 1..7
    samples = []
    fracs_map = {
        "act1": [0.18, 0.48, 0.80],
        "act2": [0.20, 0.55, 0.85],
        "act3": [0.15, 0.38, 0.78],
        "act4": [0.18, 0.48, 0.84],
        "act5": [0.22, 0.55, 0.85],
        "act6": [0.20, 0.55, 0.85],
        "act7": [0.35, 0.88],
    }
    for a in acts:
        for fr in fracs_map[a["id"]]:
            t = a["start"] + (a["end"] - a["start"]) * fr
            samples.append((f"{a['id']}@{fr:.2f}", round(t, 3)))

    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/ep01_inner_race/app/index.html"
    errors = []
    imgs = []

    try:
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
            page.on("pageerror", lambda e: errors.append(f"PAGEERROR: {e}"))
            page.on("console", lambda m: errors.append(f"CONSOLE {m.type}: {m.text}") if m.type == "error" else None)

            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_function("() => window.__READY__ === true || window.__BOOT_ERROR__", timeout=45000)
            boot_err = page.evaluate("() => window.__BOOT_ERROR__ || null")
            if boot_err:
                raise RuntimeError(f"Boot failed: {boot_err}")
            gpu = page.evaluate("""() => {
                const gl = document.getElementById('gl').getContext('webgl2');
                const ext = gl && gl.getExtension('WEBGL_debug_renderer_info');
                return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown';
            }""")
            print("Active WebGL2 GPU:", gpu)

            t0 = time.perf_counter()
            for idx, (label, ts) in enumerate(samples):
                page.evaluate("(t) => { window.renderAtTime(t); }", ts)
                raw = page.screenshot(type="png")
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                imgs.append((label, ts, im))

                # Save 3 full-res spot frames
                if label.startswith("act3@0.38"):
                    im.save(os.path.join(OUT_DIR, "spot_act3_cut.png"))
                elif label.startswith("act4@0.84"):
                    im.save(os.path.join(OUT_DIR, "spot_act4_ac10000.png"))
                elif label.startswith("act5@0.55"):
                    im.save(os.path.join(OUT_DIR, "spot_act5_evl.png"))

            dt = time.perf_counter() - t0
            print(f"Captured {len(imgs)} keyframes in {dt:.2f}s ({dt/len(imgs)*1000:.0f} ms/frame)")
            browser.close()
    finally:
        httpd.shutdown()

    if errors:
        print("Browser console/page errors:", errors)

    # Stitch into 4 horizontal 5-frame contact sheets (540x960 per tile -> 2700x960)
    tw, th = 540, 960
    for s_idx in range(4):
        chunk = imgs[s_idx * 5 : (s_idx + 1) * 5]
        sheet = Image.new("RGB", (tw * len(chunk), th), (8, 12, 20))
        draw = ImageDraw.Draw(sheet)
        for i, (lbl, ts, im) in enumerate(chunk):
            tile = im.resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(tile, (i * tw, 0))
            draw.rectangle([i * tw + 8, 8, i * tw + 240, 42], fill=(4, 10, 22))
            draw.text((i * tw + 16, 16), f"{lbl} ({ts:.2f}s)", fill=(103, 232, 249))
        out_path = os.path.join(OUT_DIR, f"qa_sheet_{s_idx + 1}.png")
        sheet.save(out_path)
        print("Saved:", out_path)


if __name__ == "__main__":
    main()

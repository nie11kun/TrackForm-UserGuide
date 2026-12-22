"""Capture 20 keyframes across all 6 acts / 8 camera cuts of the Douyin 50s cut,
report luminance/dynamic-range stats, and overlay subtle dotted Douyin UI safe-zone
guides (x=905px right icon bar, y=1480px bottom caption bar) ONLY on QA sheets.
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
import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SERVE_ROOT = os.path.abspath(os.path.join(ROOT, ".."))
OUT_DIR = os.path.join(ROOT, "data", "_qa")
os.makedirs(OUT_DIR, exist_ok=True)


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


def draw_safe_guides(im: Image.Image) -> Image.Image:
    out = im.copy()
    d = ImageDraw.Draw(out)
    # Right Douyin icon bar starts ~x=905px; bottom caption zone ~y=1480px
    for yy in range(0, 1920, 24):
        d.line([(905, yy), (905, min(yy + 12, 1920))], fill=(255, 80, 120), width=3)
    for xx in range(0, 1080, 24):
        d.line([(xx, 1480), (min(xx + 12, 1080), 1480)], fill=(255, 210, 60), width=3)
    return out


def main():
    with open(os.path.join(ROOT, "data", "timeline_douyin.json"), encoding="utf-8") as f:
        tl = json.load(f)

    acts = tl["acts"]
    samples = []
    fracs_map = {
        "act1": [0.16, 0.48, 0.80],
        "act2": [0.22, 0.60, 0.88],
        "act3": [0.22, 0.42, 0.72],
        "act4": [0.14, 0.36, 0.62, 0.88],  # extra frame for standalone 3D cutter showcase!
        "act5": [0.22, 0.46, 0.78],
        "act6": [0.18, 0.45, 0.72, 0.94],
    }
    for a in acts:
        for fr in fracs_map[a["id"]]:
            t = a["start"] + (a["end"] - a["start"]) * fr
            samples.append((f"{a['id']}@{fr:.2f}", round(t, 3)))

    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/ep02_bell_housing/app/douyin.html"
    errors = []
    imgs = []
    stats_all = []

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
            page.wait_for_function("() => window.__READY__ === true || window.__BOOT_ERROR__", timeout=60000)
            boot_err = page.evaluate("() => window.__BOOT_ERROR__ || null")
            if boot_err:
                raise RuntimeError(f"Boot failed: {boot_err}")
            gpu = page.evaluate("""() => {
                const gl = document.getElementById('gl').getContext('webgl2');
                const ext = gl && gl.getExtension('WEBGL_debug_renderer_info');
                return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown';
            }""")
            print("Active WebGL2 GPU:", gpu)
            print("=== Douyin 50s Cut Luminance & Dynamic-Range Report ===")

            t0 = time.perf_counter()
            for label, ts in samples:
                page.evaluate("(t) => { window.renderAtTime(t); }", ts)
                raw = page.screenshot(type="png")
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                st = luma_stats(im)
                stats_all.append(st)
                print(
                    f"  {label:10s} ({ts:5.2f}s) | mean={st['mean']:5.1f} | "
                    f"P5={st['p5']:4.1f} P50={st['p50']:5.1f} P95={st['p95']:5.1f} | "
                    f"<15={st['crushed_pct']:4.2f}% >248={st['clipped_pct']:4.2f}%"
                )
                imgs.append((label, ts, im))

                if label.startswith("act1@0.16"):
                    im.save(os.path.join(OUT_DIR, "douyin_spot_hook.png"))
                elif label.startswith("act4@0.14"):
                    im.save(os.path.join(OUT_DIR, "douyin_spot_cutter_orbit.png"))
                elif label.startswith("act4@0.88"):
                    im.save(os.path.join(OUT_DIR, "douyin_spot_cutter_profile.png"))
                elif label.startswith("act5@0.46"):
                    im.save(os.path.join(OUT_DIR, "douyin_spot_cut.png"))
                elif label.startswith("act6@0.72"):
                    im.save(os.path.join(OUT_DIR, "douyin_spot_finale.png"))

            dt = time.perf_counter() - t0
            print(f"Captured {len(imgs)} keyframes in {dt:.2f}s ({dt/len(imgs)*1000:.0f} ms/frame)")
            browser.close()
    finally:
        httpd.shutdown()

    avg_mean = np.mean([s["mean"] for s in stats_all])
    max_crushed = np.max([s["crushed_pct"] for s in stats_all])
    max_clipped = np.max([s["clipped_pct"] for s in stats_all])
    print(f"=== SUMMARY: avg_mean={avg_mean:.1f}, max_crushed={max_crushed:.2f}%, max_clipped={max_clipped:.2f}% ===")

    if errors:
        print("Browser console/page errors:", errors)

    tw, th = 540, 960
    for s_idx in range(4):
        chunk = imgs[s_idx * 5 : (s_idx + 1) * 5]
        sheet = Image.new("RGB", (tw * len(chunk), th), (24, 38, 56))
        draw = ImageDraw.Draw(sheet)
        for i, (lbl, ts, im) in enumerate(chunk):
            guided = draw_safe_guides(im)
            tile = guided.resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(tile, (i * tw, 0))
            draw.rectangle([i * tw + 8, 8, i * tw + 245, 42], fill=(15, 28, 46))
            draw.text((i * tw + 16, 16), f"{lbl} ({ts:.2f}s)", fill=(186, 230, 253))
        out_path = os.path.join(OUT_DIR, f"douyin_qa_sheet_{s_idx + 1}.png")
        sheet.save(out_path)
        print("Saved:", out_path)


if __name__ == "__main__":
    main()

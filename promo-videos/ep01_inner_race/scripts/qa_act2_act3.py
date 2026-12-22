"""Multi-frame QA for Act 2 (contact curve macro zoom) and Act 3 (back-side cutting)."""
from __future__ import annotations

import functools
import http.server
import io
import json
import os
import socketserver
import threading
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


def capture_strip(page, act, fracs, out_name, spot_frac=None, spot_name=None):
    tw, th = 540, 960
    sheet = Image.new("RGB", (tw * len(fracs), th), (8, 12, 20))
    draw = ImageDraw.Draw(sheet)
    for i, fr in enumerate(fracs):
        t = act["start"] + (act["end"] - act["start"]) * fr
        page.evaluate("(t) => { window.renderAtTime(t); }", round(t, 4))
        im = Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB")
        if spot_frac is not None and abs(fr - spot_frac) < 1e-6 and spot_name:
            im.save(os.path.join(OUT_DIR, spot_name))
        tile = im.resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(tile, (i * tw, 0))
        draw.rectangle([i * tw + 8, 8, i * tw + 240, 40], fill=(4, 10, 22))
        draw.text((i * tw + 16, 16), f"{act['id']}@{fr:.2f} ({t:.2f}s)", fill=(103, 232, 249))
    out_path = os.path.join(OUT_DIR, out_name)
    sheet.save(out_path)
    print("Saved:", out_path)


def main():
    with open(os.path.join(ROOT, "data", "timeline.json"), encoding="utf-8") as f:
        tl = json.load(f)
    acts = {a["id"]: a for a in tl["acts"]}

    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/ep01_inner_race/app/index.html"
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
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_function("() => window.__READY__ === true", timeout=45000)

            capture_strip(page, acts["act2"], [0.15, 0.40, 0.65, 0.88], "qa_act2_contact.png", spot_frac=0.65, spot_name="spot_act2_contact.png")
            capture_strip(page, acts["act3"], [0.08, 0.20, 0.30, 0.40, 0.49], "qa_act3_cutting.png", spot_frac=0.30, spot_name="spot_act3_cut_back.png")
            browser.close()
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    main()

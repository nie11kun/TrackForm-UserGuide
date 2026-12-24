"""Render bright wide-latitude hero covers for Ep 04 EVL12508M Skewed Outer Race:
- TrackForm_EP04_Cover_9x16.png (1080x1920)
- TrackForm_EP04_Cover_3x4.png  (1080x1260)
"""
from __future__ import annotations

import functools
import http.server
import io
import os
import socketserver
import threading
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SERVE_ROOT = os.path.abspath(os.path.join(ROOT, ".."))
OUT_DIR = os.path.join(ROOT, "output")
FONT_CN = os.path.join(SERVE_ROOT, "shared", "fonts", "NotoSansSC-VF.ttf")
FONT_EN = os.path.join(SERVE_ROOT, "shared", "fonts", "bahnschrift.ttf")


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


def capture_hero_bg() -> Image.Image:
    httpd, port = start_server()
    url = f"http://127.0.0.1:{port}/ep04_vl_outer_race/app/index.html"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--use-gl=angle", "--use-angle=d3d11", "--enable-webgl", "--ignore-gpu-blocklist", "--force_high_performance_gpu"],
            )
            page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)
            page.evaluate("""() => {
                // Dual-hero composition (EVL12508M outer race + glowing single-arc cutter) cleanly without overlays
                const acts = window.__TIMELINE__.acts;
                window.renderAtTime(acts[5].start + 0.5 * (acts[5].end - acts[5].start));
                document.getElementById('topHud').style.display = 'none';
                document.getElementById('finaleOverlay').style.display = 'none';
                document.getElementById('subtitleWrap').style.display = 'none';
                document.getElementById('hud2d').style.display = 'none';
                window.__ENG__.studio.render();
            }""")
            raw = page.screenshot(type="png")
            browser.close()
    finally:
        httpd.shutdown()
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def draw_centered_text(draw, cx, y, text, font, fill, stroke_fill=(15, 28, 46, 215), stroke_width=4):
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    draw.text((cx - (bbox[2] - bbox[0]) // 2, y), text, font=font, fill=fill, stroke_fill=stroke_fill, stroke_width=stroke_width)


def build_cover(hero_bg: Image.Image, width: int, height: int, out_path: str):
    canvas = Image.new("RGBA", (width, height), (24, 38, 56, 255))
    bg = hero_bg.copy() if height == 1920 else hero_bg.crop((0, 120, 1080, 120 + height))
    canvas.paste(bg, (0, 0))

    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    grad_top = int(height * 0.56)
    for y in range(grad_top, height):
        alpha = int(min(150, (((y - grad_top) / (height - grad_top)) ** 1.35) * 150))
        sd.line([(0, y), (width, y)], fill=(20, 34, 52, alpha))
    for y in range(0, 180):
        sd.line([(0, y), (width, y)], fill=(20, 34, 52, int((1 - y / 180) * 85)))
    canvas = Image.alpha_composite(canvas, scrim)

    draw = ImageDraw.Draw(canvas)
    f_badge = ImageFont.truetype(FONT_EN, 24)
    f_title = ImageFont.truetype(FONT_CN, 64 if height == 1920 else 56)
    f_sub = ImageFont.truetype(FONT_CN, 34 if height == 1920 else 30)
    f_pill = ImageFont.truetype(FONT_CN, 27 if height == 1920 else 24)
    try:
        f_title.set_variation_by_axes([850])
        f_sub.set_variation_by_axes([650])
        f_pill.set_variation_by_axes([700])
    except Exception:
        pass

    top_y = 66 if height == 1920 else 22
    pill_text = "EVL12508M · SKEWED OUTER RACE CUTTER"
    pb = draw.textbbox((0, 0), pill_text, font=f_badge)
    pw = pb[2] - pb[0] + 46
    draw.rounded_rectangle([width // 2 - pw // 2, top_y, width // 2 + pw // 2, top_y + 48], radius=24, fill=(15, 28, 46, 188), outline=(186, 230, 253, 185), width=2)
    draw_centered_text(draw, width // 2, top_y + 11, pill_text, f_badge, (224, 242, 254, 255), stroke_width=0)

    base_y = 1265 if height == 1920 else 1010
    draw_centered_text(draw, width // 2, base_y, "套用36°竟直接咬死？", f_title, (255, 255, 255, 255), stroke_width=5)
    draw_centered_text(draw, width // 2, base_y + (96 if height == 1920 else 84), "VL 8槽11°斜筒形壳 · 精度暴涨 116 倍", f_sub, (186, 230, 253, 255), stroke_width=3)

    chip_y = base_y + (170 if height == 1920 else 146)
    chip_txt = "174.7 μm → 1.51 μm · 单圆弧一把搞定"
    cb = draw.textbbox((0, 0), chip_txt, font=f_pill)
    cw = cb[2] - cb[0] + 56
    draw.rounded_rectangle([width // 2 - cw // 2, chip_y, width // 2 + cw // 2, chip_y + 56], radius=18, fill=(14, 116, 144, 198), outline=(186, 230, 253, 215), width=2)
    draw_centered_text(draw, width // 2, chip_y + 13, chip_txt, f_pill, (255, 255, 255, 255), stroke_width=0)

    canvas.convert("RGB").save(out_path, quality=95)
    print("Saved cover:", out_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bg = capture_hero_bg()
    build_cover(bg, 1080, 1920, os.path.join(OUT_DIR, "TrackForm_EP04_Cover_9x16.png"))
    build_cover(bg, 1080, 1260, os.path.join(OUT_DIR, "TrackForm_EP04_Cover_3x4.png"))


if __name__ == "__main__":
    main()

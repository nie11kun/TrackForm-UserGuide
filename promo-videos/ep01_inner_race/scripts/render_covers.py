"""Render matching pure-content cover images on RTX 5090:
- TrackForm_Cover_9x16.png (1080x1920, Douyin vertical cover)
- TrackForm_Cover_3x4.png  (1080x1260, WeChat Channels 3:4 feed cover)
Zero software-promo wording, zero URLs, zero DM solicitation.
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
OUT_DIR = os.path.join(ROOT, "output")
FONT_CN = os.path.abspath(os.path.join(ROOT, "..", "shared", "fonts", "NotoSansSC-VF.ttf"))
FONT_EN = os.path.abspath(os.path.join(ROOT, "..", "shared", "fonts", "bahnschrift.ttf"))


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


def capture_hero_bg() -> Image.Image:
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

            page.evaluate("""() => {
                document.getElementById('topHud').style.display = 'none';
                document.getElementById('finaleOverlay').style.display = 'none';
                document.getElementById('subtitleWrap').style.display = 'none';
                document.getElementById('hud2d').style.display = 'none';

                const { studio, ac3300, evl } = window.__ENG__;
                evl.root.visible = false;
                ac3300.root.visible = true;
                ac3300.wireMesh.visible = false;
                ac3300.workMat.opacity = 1;
                ac3300.workMat.transparent = false;
                ac3300.toolMat.opacity = 1;
                ac3300.toolMat.transparent = false;
                ac3300.updateCut(null);
                ac3300.toolMesh.visible = true;
                ac3300.setToolByU(0.54, 1.15);
                ac3300.setBallsByU(0.18, true, 1.0);
                ac3300.root.rotation.set(-0.26, 0.16, 0.08);
                studio.camera.position.set(-56, 56, 208);
                studio.camera.lookAt(4, -22, 0);
                studio.render();
            }""")
            raw = page.screenshot(type="png")
            browser.close()
    finally:
        httpd.shutdown()
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def draw_centered_text(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, font: ImageFont.FreeTypeFont, fill, stroke_fill=(4, 9, 20, 230), stroke_width=4):
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw = bbox[2] - bbox[0]
    draw.text((cx - tw // 2, y), text, font=font, fill=fill, stroke_fill=stroke_fill, stroke_width=stroke_width)


def build_cover(hero_bg: Image.Image, width: int, height: int, out_path: str):
    canvas = Image.new("RGBA", (width, height), (4, 7, 13, 255))
    bg = hero_bg.copy() if height == 1920 else hero_bg.crop((0, 120, 1080, 120 + height))
    canvas.paste(bg, (0, 0))

    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    grad_top = int(height * 0.50)
    for y in range(grad_top, height):
        p = (y - grad_top) / (height - grad_top)
        alpha = int(min(235, (p ** 1.25) * 235))
        sd.line([(0, y), (width, y)], fill=(4, 8, 18, alpha))
    for y in range(0, 220):
        alpha = int((1 - y / 220) * 155)
        sd.line([(0, y), (width, y)], fill=(4, 8, 18, alpha))
    canvas = Image.alpha_composite(canvas, scrim)

    draw = ImageDraw.Draw(canvas)
    f_badge = ImageFont.truetype(FONT_EN, 25)
    f_title = ImageFont.truetype(FONT_CN, 64 if height == 1920 else 58)
    f_sub = ImageFont.truetype(FONT_CN, 36 if height == 1920 else 32)
    f_pill = ImageFont.truetype(FONT_CN, 28 if height == 1920 else 25)
    try:
        f_title.set_variation_by_axes([850])
        f_sub.set_variation_by_axes([650])
        f_pill.set_variation_by_axes([700])
    except Exception:
        pass

    top_y = 148 if height == 1920 else 58
    pill_text = "PRECISION CV-JOINT FORM CUTTER"
    pb = draw.textbbox((0, 0), pill_text, font=f_badge)
    pw = pb[2] - pb[0] + 44
    draw.rounded_rectangle([width // 2 - pw // 2, top_y, width // 2 + pw // 2, top_y + 46], radius=23, fill=(8, 22, 44, 200), outline=(56, 189, 248, 175), width=2)
    draw_centered_text(draw, width // 2, top_y + 10, pill_text, f_badge, (103, 232, 249, 255), stroke_width=0)

    base_y = 1090 if height == 1920 else 775
    draw_centered_text(draw, width // 2, base_y, "球道成型刀具设计", f_title, (255, 255, 255, 255), stroke_width=5)
    draw_centered_text(draw, width // 2, base_y + (94 if height == 1920 else 84), "微米级精度 · 三维切削与落座仿真", f_sub, (125, 211, 252, 255), stroke_width=3)

    chip_y = base_y + (168 if height == 1920 else 146)
    chip_txt = "刃口差 2 μm · 接触角就会超差"
    cb = draw.textbbox((0, 0), chip_txt, font=f_pill)
    cw = cb[2] - cb[0] + 56
    draw.rounded_rectangle([width // 2 - cw // 2, chip_y, width // 2 + cw // 2, chip_y + 56], radius=16, fill=(14, 116, 144, 145), outline=(56, 189, 248, 205), width=2)
    draw_centered_text(draw, width // 2, chip_y + 12, chip_txt, f_pill, (240, 249, 255, 255), stroke_width=0)

    canvas.convert("RGB").save(out_path, quality=95)
    print("Saved cover:", out_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    hero_bg = capture_hero_bg()
    build_cover(hero_bg, 1080, 1920, os.path.join(OUT_DIR, "TrackForm_Cover_9x16.png"))
    build_cover(hero_bg, 1080, 1260, os.path.join(OUT_DIR, "TrackForm_Cover_3x4.png"))


if __name__ == "__main__":
    main()

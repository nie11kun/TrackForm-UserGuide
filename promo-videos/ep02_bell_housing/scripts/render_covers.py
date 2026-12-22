"""Render bright wide-latitude hero covers for Ep 02 Bell Housing:
- TrackForm_EP02_Cover_9x16.png (1080x1920, Douyin vertical cover)
- TrackForm_EP02_Cover_3x4.png  (1080x1260, WeChat Channels 3:4 feed cover)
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
    url = f"http://127.0.0.1:{port}/ep02_bell_housing/app/index.html"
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
            page.wait_for_function("() => window.__READY__ === true", timeout=60000)

            page.evaluate("""() => {
                document.getElementById('topHud').style.display = 'none';
                document.getElementById('finaleOverlay').style.display = 'none';
                document.getElementById('subtitleWrap').style.display = 'none';
                document.getElementById('hud2d').style.display = 'none';

                const { studio, bellHalf, bellFull, b20Tool } = window.__ENG__;
                bellFull.mesh.visible = false;
                b20Tool.mesh.visible = false;
                bellHalf.root.visible = true;
                bellHalf.updateCut(null);
                bellHalf.toolMesh.visible = true;
                bellHalf.setToolByU(0.56, 1.05);
                bellHalf.setBallsByU(0.22, true, 1.0);
                bellHalf.root.rotation.set(0.08, 0.04, 0.0);
                studio.cavityFillLight.position.set(-44, 20, -36);
                studio.cavityFillLight.intensity = 1.55;
                studio.camera.position.set(-206, 56, -92);
                studio.camera.lookAt(12, -26, 10);
                studio.render();
            }""")
            raw = page.screenshot(type="png")
            browser.close()
    finally:
        httpd.shutdown()
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def draw_centered_text(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, font: ImageFont.FreeTypeFont, fill, stroke_fill=(15, 28, 46, 210), stroke_width=4):
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw = bbox[2] - bbox[0]
    draw.text((cx - tw // 2, y), text, font=font, fill=fill, stroke_fill=stroke_fill, stroke_width=stroke_width)


def build_cover(hero_bg: Image.Image, width: int, height: int, out_path: str):
    canvas = Image.new("RGBA", (width, height), (36, 53, 76, 255))
    bg = hero_bg.copy() if height == 1920 else hero_bg.crop((0, 120, 1080, 120 + height))
    canvas.paste(bg, (0, 0))

    # Soft translucent slate scrim (NO heavy black vignette!) preserving bright wide-latitude feel
    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    grad_top = int(height * 0.56)
    for y in range(grad_top, height):
        p = (y - grad_top) / (height - grad_top)
        alpha = int(min(148, (p ** 1.35) * 148))
        sd.line([(0, y), (width, y)], fill=(22, 36, 56, alpha))
    for y in range(0, 180):
        alpha = int((1 - y / 180) * 88)
        sd.line([(0, y), (width, y)], fill=(22, 36, 56, alpha))
    canvas = Image.alpha_composite(canvas, scrim)

    draw = ImageDraw.Draw(canvas)
    f_badge = ImageFont.truetype(FONT_EN, 25)
    f_title = ImageFont.truetype(FONT_CN, 68 if height == 1920 else 60)
    f_sub = ImageFont.truetype(FONT_CN, 36 if height == 1920 else 32)
    f_pill = ImageFont.truetype(FONT_CN, 28 if height == 1920 else 25)
    try:
        f_title.set_variation_by_axes([850])
        f_sub.set_variation_by_axes([650])
        f_pill.set_variation_by_axes([700])
    except Exception:
        pass

    top_y = 148 if height == 1920 else 58
    pill_text = "BELL HOUSING · AC2600i FORM CUTTER"
    pb = draw.textbbox((0, 0), pill_text, font=f_badge)
    pw = pb[2] - pb[0] + 46
    draw.rounded_rectangle(
        [width // 2 - pw // 2, top_y, width // 2 + pw // 2, top_y + 48],
        radius=24, fill=(15, 28, 46, 186), outline=(186, 230, 253, 185), width=2
    )
    draw_centered_text(draw, width // 2, top_y + 11, pill_text, f_badge, (224, 242, 254, 255), stroke_width=0)

    base_y = 1135 if height == 1920 else 895
    draw_centered_text(draw, width // 2, base_y, "钟形壳深腔成型刀", f_title, (255, 255, 255, 255), stroke_width=5)
    draw_centered_text(draw, width // 2, base_y + (98 if height == 1920 else 86), "0.82 μm 亚微米精度 · 防撞刀三维仿真", f_sub, (186, 230, 253, 255), stroke_width=3)

    chip_y = base_y + (174 if height == 1920 else 150)
    chip_txt = "切入角选错 · 盲端直接撞刀"
    cb = draw.textbbox((0, 0), chip_txt, font=f_pill)
    cw = cb[2] - cb[0] + 58
    draw.rounded_rectangle(
        [width // 2 - cw // 2, chip_y, width // 2 + cw // 2, chip_y + 58],
        radius=18, fill=(14, 116, 144, 195), outline=(186, 230, 253, 215), width=2
    )
    draw_centered_text(draw, width // 2, chip_y + 13, chip_txt, f_pill, (255, 255, 255, 255), stroke_width=0)

    canvas.convert("RGB").save(out_path, quality=95)
    print("Saved cover:", out_path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    hero_bg = capture_hero_bg()
    build_cover(hero_bg, 1080, 1920, os.path.join(OUT_DIR, "TrackForm_EP02_Cover_9x16.png"))
    build_cover(hero_bg, 1080, 1260, os.path.join(OUT_DIR, "TrackForm_EP02_Cover_3x4.png"))


if __name__ == "__main__":
    main()

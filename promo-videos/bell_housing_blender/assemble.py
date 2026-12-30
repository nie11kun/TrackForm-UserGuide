"""Assemble final bell_housing_blender Douyin 60fps deliverable:
  1. output/BellHousing_8Ball_Blender_Douyin_9x16.mp4 (1080x1920 @ 60fps, H.264 High crf16, yuv420p, bt709, -14 LUFS)
  2. output/BellHousing_8Ball_Cover_9x16.png & output/BellHousing_8Ball_Cover_3x4.png
  3. render/qa/final_mp4_qa.png (12-frame contact sheet from final encoded MP4 + safe-zone guides + luminance stats)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(HERE, "render")
FRAMES_DIR = os.path.join(RENDER_DIR, "frames")
HUD_DIR = os.path.join(RENDER_DIR, "hud")
QA_DIR = os.path.join(RENDER_DIR, "qa")
OUTPUT_DIR = os.path.join(HERE, "output")
FONTS_DIR = r"C:\Users\Marco Nie\Development\WorkProgram\InterferenceGrindingDressing\animate_video\chengqi\fonts"
os.makedirs(QA_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

TL = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))
FPS = 60


def ass_time(s: float) -> str:
    s = max(0.0, float(s))
    hh = int(s // 3600)
    mm = int((s % 3600) // 60)
    ss = s % 60.0
    return f"{hh}:{mm:02d}:{ss:05.2f}"


def write_ass(path: str):
    # Strictly inside Douyin safe zone: left=36, right=184 (max x=896 < 905), MarginV=472 (bottom y=1448 < 1480)
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Noto Sans SC,56,&H00F2ECE6,&H000000FF,&H000E1828,&H96000000,1,0,0,0,100,100,1,0,1,3.8,2.0,2,36,184,484,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for seg in TL["segments"]:
        lines = [ln.rstrip("，。") for ln in seg["subtitle"] if ln]
        n = len(lines)
        t0 = float(seg["start"])
        t1 = float(seg["end"]) + 0.08
        if n == 1:
            ev.append(f"Dialogue: 0,{ass_time(t0)},{ass_time(t1)},Sub,,0,0,0,,{{\\fad(60,80)}}{lines[0]}")
        else:
            # Split cleanly into single-line subtitle chunks (<= 13 chars each!)
            total_c = sum(len(x) for x in lines)
            cur = t0
            for idx, ln in enumerate(lines):
                dt = (t1 - t0) * (len(ln) / max(1, total_c))
                nxt = t1 if idx == n - 1 else cur + dt
                ev.append(f"Dialogue: 0,{ass_time(cur)},{ass_time(nxt)},Sub,,0,0,0,,{{\\fad(50,60)}}{ln}")
                cur = nxt
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(head + "\n".join(ev) + "\n")


def extract_final_qa(mp4_path: str):
    times = [0.9, 2.8, 6.2, 9.8, 13.8, 18.2, 22.8, 26.8, 32.8, 38.0, 41.8, 49.5]
    tw, th = 360, 640
    cols, rows = 6, 2
    sheet = Image.new("RGB", (tw * cols, th * rows), (24, 38, 56))
    d = ImageDraw.Draw(sheet)
    stats = []
    for i, ts in enumerate(times):
        tmp = os.path.join(QA_DIR, f"_mp4_{i:02d}.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", mp4_path, "-frames:v", "1", tmp], check=True)
        im = Image.open(tmp).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        y = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        stats.append((y.mean(), (y < 15.0).mean() * 100.0, (y > 248.0).mean() * 100.0))
        gd = ImageDraw.Draw(im)
        for yy in range(0, 1920, 24):
            gd.line([(905, yy), (905, min(yy + 12, 1920))], fill=(255, 72, 112), width=3)
        for xx in range(0, 1080, 24):
            gd.line([(xx, 1480), (min(xx + 12, 1080), 1480)], fill=(255, 212, 56), width=3)
        r, c = divmod(i, cols)
        sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (c * tw, r * th))
        d.rectangle([c * tw + 6, r * th + 6, c * tw + 135, r * th + 32], fill=(15, 28, 46))
        d.text((c * tw + 12, r * th + 12), f"t={ts:.2f}s  Y={y.mean():.0f}", fill=(186, 230, 253))
        os.remove(tmp)
    out_qa = os.path.join(QA_DIR, "final_mp4_qa.png")
    sheet.save(out_qa)
    avg_y = float(np.mean([s[0] for s in stats]))
    max_cr = float(np.max([s[1] for s in stats]))
    max_cl = float(np.max([s[2] for s in stats]))
    print(f"OK Saved {out_qa} | avg_mean={avg_y:.1f} [75-98], max_crushed={max_cr:.2f}% [<1%], max_clipped={max_cl:.2f}% [<2%]")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    mix_wav = os.path.join(RENDER_DIR, "mix.wav")
    ass_path = os.path.join(HERE, "subs.ass")
    out_mp4 = os.path.join(OUTPUT_DIR, "BellHousing_8Ball_Blender_Douyin_9x16.mp4")

    assert os.path.exists(mix_wav), f"Missing {mix_wav}"
    assert os.path.exists(os.path.join(FRAMES_DIR, "f_0000.png")), "Missing rendered Cycles frames"
    assert os.path.exists(os.path.join(HUD_DIR, "hud_0000.png")), "Missing rendered HUD frames"

    write_ass(ass_path)
    fonts_esc = FONTS_DIR.replace("\\", "/").replace(":", r"\:")
    fc = (
        "[0:v]format=gbrp[base];"
        "[1:v]format=rgba[hud];"
        "[base][hud]overlay=format=auto,format=rgb24,"
        f"subtitles=subs.ass:fontsdir='{fonts_esc}',format=yuv420p[v]"
    )
    print("Encoding final 1080x1920 @ 60fps Douyin MP4...")
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(FRAMES_DIR, "f_%04d.png"),
        "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(HUD_DIR, "hud_%04d.png"),
        "-i", mix_wav,
        "-filter_complex", fc,
        "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "16",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        out_mp4,
    ], check=True, cwd=HERE)
    print(f"OK {out_mp4} ({os.path.getsize(out_mp4)/1024/1024:.1f} MB)")

    extract_final_qa(out_mp4)


if __name__ == "__main__":
    main()

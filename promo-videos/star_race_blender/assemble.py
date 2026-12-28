"""Assemble final star_race_blender deliverables:
  1. render/star_race_4k_portrait_10bit.mp4     (2160x3840 @ 30fps, hevc_nvenc Main10 yuv420p10le, Rec.709, -14 LUFS)
  2. render/star_race_blender_douyin_1080p.mp4  (1080x1920 @ 30fps, libx264 High crf16 yuv420p, Rec.709, -14 LUFS)
  3. Copies 1080p release & custom cover to output/
  4. Lowered ASS subtitles MarginV=420 cleanly below macro cutter-groove contact zones!
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(HERE, "render")
FRAMES_DIR = os.path.join(RENDER_DIR, "frames")
HUD_DIR = os.path.join(RENDER_DIR, "hud_4k")
OUTPUT_DIR = os.path.join(HERE, "output")
FONTS_DIR = r"C:\Users\Marco Nie\Development\WorkProgram\InterferenceGrindingDressing\animate_video\chengqi\fonts"
os.makedirs(OUTPUT_DIR, exist_ok=True)

TL = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))
FPS = 30


def ass_time(s):
    s = max(0.0, float(s))
    hh = int(s // 3600)
    mm = int((s % 3600) // 60)
    ss = s % 60.0
    return f"{hh}:{mm:02d}:{ss:05.2f}"


def write_ass(path):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Noto Sans SC,64,&H00F8FAFF,&H000000FF,&H000A0D14,&H96000000,1,0,0,0,100,100,2,0,1,4.0,2.5,2,64,96,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for seg in TL["segments"]:
        lines = [ln.rstrip("，。") for ln in seg["subtitle"]]
        txt = r"\N".join(ln for ln in lines if ln)
        t0 = max(0.0, seg["start"] - 0.05)
        t1 = seg["end"] + 0.18
        if t0 < 7.20 < t1:
            t1 = 7.18
        ev.append(
            f"Dialogue: 0,{ass_time(t0)},{ass_time(t1)},Sub,,0,0,0,,"
            f"{{\\fad(80,120)}}{txt}"
        )
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(head + "\n".join(ev) + "\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    mix_wav = os.path.join(RENDER_DIR, "mix.wav")
    ass_path = os.path.join(HERE, "subs.ass")
    out_4k = os.path.join(RENDER_DIR, "star_race_4k_portrait_10bit.mp4")
    out_1080 = os.path.join(RENDER_DIR, "star_race_blender_douyin_1080p.mp4")
    out_cover = os.path.join(RENDER_DIR, "star_race_cover.png")

    assert os.path.exists(mix_wav), f"Missing {mix_wav}"
    assert os.path.exists(os.path.join(FRAMES_DIR, "f_0000.png")), "Missing rendered Cycles frames"
    assert os.path.exists(os.path.join(HUD_DIR, "hud_0000.png")), "Missing rendered 4K HUD frames"

    write_ass(ass_path)
    print(f"OK Wrote {ass_path}")

    fonts_esc = FONTS_DIR.replace("\\", "/").replace(":", r"\:")

    print("Encoding 4K 10-bit HEVC NVENC master (2160x3840 @ 30fps)...")
    fc_4k = (
        "[0:v]scale=2160:3840:flags=lanczos,format=gbrp[base];"
        "[1:v]format=rgba,split[h1][h2];"
        "[h2]premultiply=inplace=1,format=gbrp,gblur=sigma=5[glow];"
        "[base][h1]overlay=format=auto,format=gbrp[ov];"
        "[ov][glow]blend=all_mode=screen:all_opacity=0.06,format=rgb24,"
        f"subtitles=subs.ass:fontsdir='{fonts_esc}',format=p010le[v]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(FRAMES_DIR, "f_%04d.png"),
        "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(HUD_DIR, "hud_%04d.png"),
        "-i", mix_wav,
        "-filter_complex", fc_4k,
        "-map", "[v]", "-map", "2:a",
        "-c:v", "hevc_nvenc",
        "-profile:v", "main10",
        "-preset", "p6",
        "-rc", "vbr",
        "-cq", "14",
        "-b:v", "45M",
        "-maxrate", "70M",
        "-tag:v", "hvc1",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k",
        "-shortest", "-movflags", "+faststart",
        out_4k,
    ], check=True, cwd=HERE)
    print(f"OK {out_4k} ({os.path.getsize(out_4k)/1024/1024:.1f} MB)")

    print("Encoding 1080x1920 @ 30fps Douyin H.264 High release...")
    fc_1080 = (
        "[0:v]scale=1080:1920:flags=lanczos,format=gbrp[base];"
        "[1:v]scale=1080:1920:flags=lanczos,format=rgba,split[h1][h2];"
        "[h2]premultiply=inplace=1,format=gbrp,gblur=sigma=3[glow];"
        "[base][h1]overlay=format=auto,format=gbrp[ov];"
        "[ov][glow]blend=all_mode=screen:all_opacity=0.06,format=rgb24,"
        f"subtitles=subs.ass:fontsdir='{fonts_esc}',format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(FRAMES_DIR, "f_%04d.png"),
        "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(HUD_DIR, "hud_%04d.png"),
        "-i", mix_wav,
        "-filter_complex", fc_1080,
        "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264",
        "-profile:v", "high",
        "-preset", "slow",
        "-crf", "16",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "256k",
        "-shortest", "-movflags", "+faststart",
        out_1080,
    ], check=True, cwd=HERE)
    print(f"OK {out_1080} ({os.path.getsize(out_1080)/1024/1024:.1f} MB)")

    shutil.copy2(out_1080, os.path.join(OUTPUT_DIR, "star_race_blender_douyin_1080p.mp4"))
    if os.path.exists(out_cover):
        shutil.copy2(out_cover, os.path.join(OUTPUT_DIR, "star_race_cover.png"))
        print(f"OK Preserved custom cover {out_cover} ({os.path.getsize(out_cover)/1024:.0f} KB)")


if __name__ == "__main__":
    main()

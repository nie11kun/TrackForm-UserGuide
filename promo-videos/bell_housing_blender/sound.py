"""bell_housing_blender sound design & -14 LUFS master mix.

Reuses licensed Mixkit music from ../star_race_blender/music/ and real Mixkit SFX
from InterferenceGrindingDressing/animate_video/{nut2x,micro}/sfx.
Synced across all 6 acts (52.00 s total, 0.45 s crisp tail).

Run with:
    "C:\\Users\\Marco Nie\\AppData\\Local\\Programs\\Python\\Python314\\python.exe" promo-videos\\bell_housing_blender\\sound.py
"""
import json
import os
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
STAR_MUSIC_DIR = os.path.abspath(os.path.join(HERE, "..", "star_race_blender", "music"))
IGD_ANIM = r"C:\Users\Marco Nie\Development\WorkProgram\InterferenceGrindingDressing\animate_video"
NUT2X_MUSIC_DIR = os.path.join(IGD_ANIM, "nut2x", "music")
MUSIC_DIRS = [STAR_MUSIC_DIR, NUT2X_MUSIC_DIR]
SFX_DIRS = [os.path.join(IGD_ANIM, "nut2x", "sfx"), os.path.join(IGD_ANIM, "micro", "sfx")]
RENDER_DIR = os.path.join(HERE, "render")
os.makedirs(RENDER_DIR, exist_ok=True)

TL = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))
SR = 48000
DUR = float(TL["duration"])
N = int(round(DUR * SR))

_cache = {}


def load_audio(path):
    if path not in _cache:
        raw = subprocess.run([
            "ffmpeg", "-v", "error", "-i", path,
            "-ac", "2", "-ar", str(SR), "-f", "s16le", "-",
        ], capture_output=True, check=True).stdout
        _cache[path] = np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32768.0
    return _cache[path].copy()


def sfx(name):
    for d in SFX_DIRS:
        p = os.path.join(d, name + ".mp3")
        if os.path.exists(p):
            return load_audio(p)
    raise FileNotFoundError(f"SFX not found: {name}")


def music(name):
    for d in MUSIC_DIRS:
        p = os.path.join(d, name + ".mp3")
        if os.path.exists(p):
            return load_audio(p)
    raise FileNotFoundError(f"Music not found: {name}")


def lp(x, fc):
    return sosfilt(butter(2, fc, "lowpass", fs=SR, output="sos"), x, axis=0)


def hp(x, fc):
    return sosfilt(butter(2, fc, "highpass", fs=SR, output="sos"), x, axis=0)


def db(v):
    return 10.0 ** (v / 20.0)


def fit(x, dur, fi=0.20, fo=0.35):
    n = int(round(dur * SR))
    xf = int(0.3 * SR)
    out = np.zeros((n, 2), dtype=np.float64)
    pos = 0
    while pos < n:
        seg = x[:min(len(x), n - pos)].copy()
        if pos > 0:
            k = min(xf, len(seg))
            r = np.linspace(0.0, 1.0, k)[:, None]
            seg[:k] *= r
            out[pos:pos + k] *= (1.0 - r)
        out[pos:pos + len(seg)] += seg
        pos += max(len(seg) - xf, 1)
    e = np.ones(n, dtype=np.float64)
    a, b = int(fi * SR), int(fo * SR)
    if a > 0:
        e[:min(a, n)] = np.linspace(0.0, 1.0, min(a, n))
    if b > 0:
        e[-min(b, n):] = np.minimum(e[-min(b, n):], np.linspace(1.0, 0.0, min(b, n)))
    return out * e[:, None]


def peak_time(x):
    return int(np.argmax(np.abs(x).max(axis=1))) / SR


def place(out, x, start, gain=1.0, pan=0.0):
    i = int(round(start * SR))
    if i < 0:
        x = x[-i:]
        i = 0
    n = min(len(x), N - i)
    if n <= 0:
        return
    gl = np.cos((pan + 1.0) * np.pi / 4.0) * np.sqrt(2.0)
    gr = np.sin((pan + 1.0) * np.pi / 4.0) * np.sqrt(2.0)
    out[i:i + n, 0] += x[:n, 0] * gain * gl
    out[i:i + n, 1] += x[:n, 1] * gain * gr


def at_peak(out, x, at, gain=1.0, pan=0.0):
    place(out, x, at - peak_time(x), gain, pan)


def voice_envelope(voice):
    mono = np.abs(voice).max(axis=1)
    win = int(0.04 * SR)
    env = np.convolve(mono, np.ones(win) / win, mode="same")
    active = (env > 0.015).astype(np.float64)
    out = np.zeros(N, dtype=np.float64)
    atk = np.exp(-1.0 / (0.035 * SR))
    rel = np.exp(-1.0 / (0.26 * SR))
    cur = 0.0
    step = 64
    for i in range(0, N, step):
        v = float(active[i:i + step].max())
        coef = atk if v > cur else rel
        cur = coef ** step * cur + (1.0 - coef ** step) * v
        out[i:i + step] = cur
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sr_v, v_raw = wavfile.read(os.path.join(HERE, "audio", "voice_track.wav"))
    assert sr_v == SR
    voice = v_raw.astype(np.float64) / 32768.0
    if len(voice) < N:
        voice = np.vstack([voice, np.zeros((N - len(voice), 2))])
    else:
        voice = voice[:N]

    mus = np.zeros((N, 2), dtype=np.float64)
    m_hook = music("epical_drums05_680")
    m_main = music("infinity_440")
    m_hope = music("digital_clouds_175")

    # 3-stage musical arc: tense percussive hook (0.00-7.65s) -> silence break (7.65-7.92s)
    # -> bright tech main score (8.00-43.80s) -> warm uplifting finale (43.40-52.00s)
    place(mus, fit(m_hook[:int(7.65 * SR)], 7.65, fi=0.05, fo=0.08), 0.0, gain=db(-11.0))
    place(mus, fit(m_main[int(4.0 * SR):], 43.80 - 8.00, fi=0.08, fo=0.60), 8.00, gain=db(-12.0))
    place(mus, fit(m_hope[int(6.0 * SR):], DUR - 43.40, fi=0.35, fo=0.55), 43.40, gain=db(-11.0))

    fx = np.zeros((N, 2), dtype=np.float64)
    hum = hp(sfx("hum_2504"), 55)
    grind = sfx("grinder_823")
    sparks = sfx("welding_sparks_824")
    hard_hit = sfx("metal_hard_hit_2980")
    metal_hit = sfx("metalhit_2609")
    epic_impact = sfx("epic_impact_2908")
    trailer_riser = sfx("trailer_riser_790")
    synth_riser = sfx("synth_riser_645")
    deep_drum = sfx("deep_drum_552")
    whoosh = sfx("whoosh_1492")
    alarm = lp(sfx("breach_alarm_994"), 2600)
    glitch = sfx("glitch_1021")
    hammer = sfx("hammer_hit_833")
    light_energy = sfx("light_energy_2589")
    ping = sfx("ping_2544")
    click = sfx("click_900")
    laser = sfx("laser_1467")
    zoom = sfx("zoom_890")
    gear_lock = sfx("gear_lock_2858")
    logo_impact = sfx("logo_impact_2900")

    place(fx, fit(hum, 7.65, fi=0.10, fo=0.08), 0.0, gain=db(-27))
    place(fx, fit(hum, DUR - 7.95, fi=0.08, fo=0.45), 7.95, gain=db(-27))

    # Act 1 (0.0 - 7.65s): Immediate clash hook -> reveal -> tension riser into silence break
    at_peak(fx, hard_hit, 0.15, gain=db(-2.5))
    place(fx, fit(alarm, 2.0, fi=0.05, fo=0.40), 0.30, gain=db(-17.5))
    at_peak(fx, whoosh, 3.20, gain=db(-8.5))
    at_peak(fx, metal_hit, 3.25, gain=db(-5.0))
    place(fx, trailer_riser[:int(2.00 * SR)], 5.65, gain=db(-9.5))

    # Act 2 (7.98 - 16.0s): Impact launch into bright main score + axial chamfer & datum trap
    at_peak(fx, epic_impact, 7.98, gain=db(-3.0))
    at_peak(fx, whoosh, 8.02, gain=db(-9.0))
    at_peak(fx, laser, 8.65, gain=db(-12.0))
    for i in range(3):
        place(fx, click, 9.8 + i * 0.70, gain=db(-12.5), pan=-0.2 + i * 0.2)
    at_peak(fx, ping, 12.60, gain=db(-10.5))

    # Act 3 (16.0 - 25.0s): b20 red clash vs b38 green corridor
    at_peak(fx, whoosh, 16.02, gain=db(-9.0))
    at_peak(fx, glitch, 16.95, gain=db(-8.5))
    place(fx, fit(alarm, 1.8, fi=0.05, fo=0.35), 17.15, gain=db(-18.5))
    at_peak(fx, hammer, 20.50, gain=db(-4.5))
    at_peak(fx, gear_lock, 20.55, gain=db(-8.5))
    at_peak(fx, ping, 21.80, gain=db(-10.0))

    # Act 4 (25.0 - 36.0s): Standalone 3D 3-arc G1 tangent cutter showcase
    at_peak(fx, whoosh, 25.02, gain=db(-8.5))
    at_peak(fx, deep_drum, 25.25, gain=db(-5.5))
    place(fx, synth_riser[:int(2.8 * SR)], 27.6, gain=db(-10.5))
    at_peak(fx, epic_impact, 30.50, gain=db(-3.5))
    place(fx, fit(light_energy, 3.0, fi=0.15, fo=0.45), 30.55, gain=db(-13.0))
    at_peak(fx, ping, 33.40, gain=db(-9.5))

    # Act 5 (36.0 - 43.5s): Progressive cutting + sparks -> 8-ball seating metrology
    at_peak(fx, whoosh, 36.02, gain=db(-9.0))
    at_peak(fx, deep_drum, 36.20, gain=db(-5.0))
    place(fx, fit(grind, 3.8, fi=0.10, fo=0.25), 36.15, gain=db(-15.5))
    place(fx, fit(sparks, 3.8, fi=0.10, fo=0.25), 36.15, gain=db(-14.5))
    at_peak(fx, zoom, 40.00, gain=db(-10.0))
    at_peak(fx, laser, 40.25, gain=db(-13.0))
    at_peak(fx, gear_lock, 41.80, gain=db(-9.0))

    # Act 6 (43.5 - 52.0s): Dual-hero finale + CTA
    at_peak(fx, whoosh, 43.52, gain=db(-9.0))
    at_peak(fx, logo_impact, 48.00, gain=db(-5.0))
    at_peak(fx, ping, 50.20, gain=db(-11.0))

    # Enforce strict silence break 7.65 - 7.92s (25ms micro-fade into silence)
    s0, s1 = int(7.65 * SR), int(7.92 * SR)
    fade_n = int(0.025 * SR)
    mus[s0 - fade_n:s0] *= np.linspace(1.0, 0.0, fade_n)[:, None]
    mus[s0:s1] = 0.0
    fx[s0 - fade_n:s0] *= np.linspace(1.0, 0.0, fade_n)[:, None]
    fx[s0:s1] = 0.0

    # Sidechain ducking against voice (-9 dB music, -5 dB sfx)
    env = voice_envelope(voice)[:, None]
    mus_duck = 1.0 - env * (1.0 - db(-9.0))
    fx_duck = 1.0 - env * (1.0 - db(-5.0))
    mix = voice * db(1.5) + mus * mus_duck + fx * fx_duck

    # Crisp 0.20 s tail fade before 52.00 s
    tail_n = int(0.20 * SR)
    mix[-tail_n:] *= np.linspace(1.0, 0.0, tail_n)[:, None]

    pk = float(np.max(np.abs(mix)))
    if pk > 0.98:
        mix *= 0.98 / pk

    raw_wav = os.path.join(RENDER_DIR, "mix_raw.wav")
    final_wav = os.path.join(RENDER_DIR, "mix.wav")
    wavfile.write(raw_wav, SR, (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16))

    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", raw_wav,
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", final_wav,
    ], check=True)
    os.remove(raw_wav)
    print(f"OK Mixed audio saved to {final_wav} ({DUR:.2f}s, -14 LUFS)")


if __name__ == "__main__":
    main()

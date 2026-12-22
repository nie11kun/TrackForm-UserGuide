"""Synthesize Chinese voiceover (edge-tts), bright precision-tech D-major BGM,
synced SFX, sidechain ducking, LUFS normalization, and exact timeline.json for Ep 02.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import wave
import edge_tts
import numpy as np
from scipy.signal import butter, filtfilt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(ROOT, "data")
TMP_AUDIO = os.path.join(DATA_DIR, "_audio_tmp")
os.makedirs(TMP_AUDIO, exist_ok=True)

SR = 48000


def read_wav_mono(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR
        n_ch = w.getnchannels()
        raw = w.readframes(w.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch > 1:
        arr = arr.reshape(-1, n_ch).mean(axis=1)
    return arr


def trim_silence(x: np.ndarray, thresh: float = 0.006, pad_lead_s: float = 0.05, pad_tail_s: float = 0.07) -> np.ndarray:
    idx = np.nonzero(np.abs(x) > thresh)[0]
    if len(idx) == 0:
        return x
    a = max(0, int(idx[0] - pad_lead_s * SR))
    b = min(len(x), int(idx[-1] + pad_tail_s * SR))
    y = x[a:b].copy()
    fade = min(int(0.015 * SR), len(y) // 4)
    if fade > 0:
        y[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return y


def write_wav_stereo(path: str, stereo: np.ndarray):
    clipped = np.clip(stereo, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


async def synth_all_tts(script: dict) -> dict[str, np.ndarray]:
    voice = script["voice"]
    rate = script["rate"]
    clips = {}
    for act in script["acts"]:
        for sent in act["sentences"]:
            sid = sent["id"]
            mp3_path = os.path.join(TMP_AUDIO, f"{sid}.mp3")
            wav_path = os.path.join(TMP_AUDIO, f"{sid}.wav")
            comm = edge_tts.Communicate(sent["text"], voice=voice, rate=rate)
            await comm.save(mp3_path)
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3_path, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", wav_path],
                check=True,
            )
            clips[sid] = trim_silence(read_wav_mono(wav_path))
            print(f"  TTS {sid}: {len(clips[sid])/SR:.2f}s | {sent['text']}")
    return clips


def chunk_weights(chunks: list[str]) -> list[float]:
    weights = []
    for c in chunks:
        core = len(re.sub(r"[，。！？、—：·\s]", "", c))
        punct = len(c) - core
        weights.append(max(1.0, core + 0.45 * punct))
    total = sum(weights)
    return [w / total for w in weights]


def build_bgm(total_dur: float, acts: list[dict]) -> np.ndarray:
    """Synthesize bright, modern precision-tech 116 BPM D-major electronic score (stereo 48kHz).
    Progression: Dmaj7 -> Bm7 -> Gmaj7 -> A6 (luminous, engineering-forward tone matching studio visuals).
    """
    n = int(np.ceil(total_dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    bpm = 116.0
    beat = 60.0 / bpm
    step16 = beat / 4.0

    # D major roots: D2, B1, G1, A1
    roots = [73.416, 61.735, 48.999, 55.000]
    pad_chords = [
        [146.83, 185.00, 220.00, 277.18],  # Dmaj7
        [123.47, 146.83, 185.00, 220.00],  # Bm7
        [98.00,  146.83, 185.00, 246.94],  # Gmaj7
        [110.00, 164.81, 185.00, 220.00],  # A6
    ]

    bar_len = beat * 4.0
    bar_idx = (t / bar_len).astype(int) % 4
    root_f = np.array([roots[i] for i in bar_idx])

    # 1. Warm analog 16th-note pulse bass
    step_phase = (t % step16) / step16
    step_num = (t / step16).astype(int) % 16
    bass_pattern = np.array([0.95, 0.20, 0.65, 0.35, 0.85, 0.20, 0.70, 0.30, 0.95, 0.25, 0.65, 0.40, 0.85, 0.30, 0.75, 0.45])
    bass_env = np.exp(-step_phase * 5.6) * bass_pattern[step_num]
    phi_bass = np.cumsum(2.0 * np.pi * root_f / SR)
    bass = (0.58 * np.sin(phi_bass) + 0.20 * np.tanh(1.5 * np.sin(phi_bass * 2.0))) * bass_env

    # 2. Clean tight kick on quarter beats
    beat_phase = (t % beat) / beat
    kick_freq = 50.0 + 92.0 * np.exp(-beat_phase * 30.0)
    kick_phi = np.cumsum(2.0 * np.pi * kick_freq / SR)
    kick_env = np.exp(-beat_phase * 10.0) * (t < total_dur - 3.0)
    kick = 0.56 * np.sin(kick_phi) * kick_env

    # 3. Crisp clockwork hi-hat ticks
    rng = np.random.default_rng(77)
    noise = rng.standard_normal(n)
    b_hp, a_hp = butter(3, 6800.0 / (0.5 * SR), btype="high")
    hp_noise = filtfilt(b_hp, a_hp, noise)
    hat_vel = np.array([0.18, 0.08, 0.52, 0.10, 0.24, 0.08, 0.56, 0.14, 0.18, 0.08, 0.52, 0.10, 0.24, 0.08, 0.68, 0.16])[step_num]
    hat_env = np.exp(-step_phase * 24.0) * hat_vel * (t > 0.08) * (t < total_dur - 3.2)
    hats = 0.15 * hp_noise * hat_env

    # 4. Luminous wide stereo pad (gentle bright shimmer)
    pad_l = np.zeros(n, dtype=np.float64)
    pad_r = np.zeros(n, dtype=np.float64)
    for ci in range(4):
        freqs = np.array([pad_chords[b][ci] for b in bar_idx])
        p_l = np.cumsum(2.0 * np.pi * (freqs * (1.0 - 0.0022 * (ci + 1))) / SR)
        p_r = np.cumsum(2.0 * np.pi * (freqs * (1.0 + 0.0022 * (ci + 1))) / SR)
        pad_l += 0.115 * np.sin(p_l) + 0.032 * np.sin(2.0 * p_l)
        pad_r += 0.115 * np.sin(p_r) + 0.032 * np.sin(2.0 * p_r)
    swell = 0.68 + 0.32 * np.sin(2.0 * np.pi * t / (bar_len * 2.0))
    pad_l *= swell
    pad_r *= swell

    # 5. Crystalline precision arpeggio (luminous plucks during Acts 3..6)
    arp_on = np.clip((t - acts[2]["start"]) / 1.4, 0.0, 1.0) * np.clip((acts[6]["start"] + 1.8 - t) / 1.4, 0.0, 1.0)
    arp_order = [0, 1, 2, 3, 2, 1, 3, 2]
    arp_notes = np.array([pad_chords[b][arp_order[step_num[i] % 8]] * 2.0 for i, b in enumerate(bar_idx)])
    arp_phi = np.cumsum(2.0 * np.pi * arp_notes / SR)
    arp_env = np.exp(-step_phase * 9.0) * arp_on
    arp_l = 0.145 * (np.sin(arp_phi) + 0.18 * np.sin(2.0 * arp_phi)) * arp_env * (0.72 + 0.28 * np.sin(t * 1.5))
    arp_r = 0.145 * (np.sin(arp_phi + 0.25) + 0.18 * np.sin(2.0 * arp_phi + 0.5)) * arp_env * (0.72 - 0.28 * np.sin(t * 1.5))

    energy = np.ones(n, dtype=np.float64)
    energy *= np.clip(t / 0.12, 0.0, 1.0)
    energy *= np.clip((total_dur - t) / 2.2, 0.0, 1.0)

    drive = 0.88 + 0.18 * np.clip((t - acts[2]["start"]) / 2.0, 0.0, 1.0) * np.clip((total_dur - 2.0 - t) / 2.0, 0.0, 1.0)
    left = (0.68 * bass + 0.74 * kick + 0.82 * hats + pad_l + arp_l) * energy * drive
    right = (0.68 * bass + 0.74 * kick + 0.82 * hats + pad_r + arp_r) * energy * drive

    b_lp, a_lp = butter(2, 11800.0 / (0.5 * SR), btype="low")
    left = filtfilt(b_lp, a_lp, left)
    right = filtfilt(b_lp, a_lp, right)
    return np.column_stack([left, right]).astype(np.float32)


def add_sfx_burst(buf: np.ndarray, t_start: float, sig_stereo: np.ndarray):
    i0 = int(round(t_start * SR))
    if i0 >= len(buf) or i0 + len(sig_stereo) <= 0:
        return
    src_a = max(0, -i0)
    dst_a = max(0, i0)
    count = min(len(sig_stereo) - src_a, len(buf) - dst_a)
    if count > 0:
        buf[dst_a:dst_a + count] += sig_stereo[src_a:src_a + count]


def synth_sfx(total_dur: float, acts: list[dict]) -> np.ndarray:
    n = int(np.ceil(total_dur * SR))
    sfx = np.zeros((n, 2), dtype=np.float32)
    rng = np.random.default_rng(2026)

    def make_sub_drop(dur=0.85, f0=125.0, f1=38.0, amp=0.45):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        freq = f1 + (f0 - f1) * np.exp(-tt * 6.5)
        phi = np.cumsum(2.0 * np.pi * freq / SR)
        env = np.sin(np.minimum(tt / 0.015, 1.0) * np.pi / 2) * np.exp(-tt * 3.8)
        w = (amp * np.sin(phi) * env).astype(np.float32)
        return np.column_stack([w, w])

    def make_sweep(dur=0.75, f0=280.0, f1=2400.0, amp=0.20):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        freq = f0 * (f1 / f0) ** (tt / dur)
        phi = np.cumsum(2.0 * np.pi * freq / SR)
        env = np.sin(np.pi * tt / dur) ** 1.3
        nz = rng.standard_normal(m)
        b, a = butter(2, [450.0 / (0.5 * SR), 5400.0 / (0.5 * SR)], btype="band")
        nz = filtfilt(b, a, nz)
        w = (amp * (0.45 * np.sin(phi) + 0.55 * nz) * env).astype(np.float32)
        pan = np.linspace(0.32, 0.68, m, dtype=np.float32)
        return np.column_stack([w * (1 - pan), w * pan])

    def make_chime(freqs, dur=0.75, amp=0.22):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        out = np.zeros(m, dtype=np.float64)
        for i, f in enumerate(freqs):
            delay = i * 0.065
            mask = tt >= delay
            tau = np.maximum(tt - delay, 0.0)
            env = np.where(mask, np.exp(-tau * 6.8) * np.minimum(tau / 0.008, 1.0), 0.0)
            out += amp * (0.76 * np.sin(2.0 * np.pi * f * tau) + 0.24 * np.sin(4.0 * np.pi * f * tau)) * env
        return np.column_stack([out * 0.96, out * 1.04]).astype(np.float32)

    def make_warn_pulse(dur=0.65, amp=0.24):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        sig = np.sin(2.0 * np.pi * 195.0 * tt) * 0.65 + np.sin(2.0 * np.pi * 233.08 * tt) * 0.35
        env = np.sin(np.pi * np.clip(tt / 0.22, 0, 1)) ** 1.2 * (tt < 0.22) + \
              np.sin(np.pi * np.clip((tt - 0.30) / 0.24, 0, 1)) ** 1.2 * ((tt >= 0.30) & (tt < 0.54))
        w = (amp * sig * env).astype(np.float32)
        return np.column_stack([w, w])

    def make_cutting_bed(dur: float, amp=0.14):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        spindle = 0.35 * np.sin(2.0 * np.pi * 360.0 * tt) + 0.20 * np.sin(2.0 * np.pi * 720.0 * tt)
        spindle *= (1.0 + 0.12 * np.sin(2.0 * np.pi * 3.8 * tt))
        crackle = rng.standard_normal(m)
        b, a = butter(2, [3000.0 / (0.5 * SR), 9800.0 / (0.5 * SR)], btype="band")
        crackle = filtfilt(b, a, crackle)
        gate = (np.abs(rng.standard_normal(m)) > 2.3).astype(np.float32)
        env = np.sin(np.pi * np.clip(tt / dur, 0.0, 1.0)) ** 0.5
        l = amp * (spindle * 0.6 + crackle * (0.25 + 1.35 * gate)) * env
        r = amp * (spindle * 0.55 + np.roll(crackle, 90) * (0.25 + 1.35 * np.roll(gate, 90))) * env
        return np.column_stack([l, r]).astype(np.float32)

    # Act 1 cold-open deep cavity cutting bed -> dissolve sweep
    add_sfx_burst(sfx, 0.0, make_sub_drop(0.65, 138.0, 40.0, 0.44))
    add_sfx_burst(sfx, 0.02, make_cutting_bed(3.15, 0.14))
    add_sfx_burst(sfx, 3.15, make_sweep(0.60, 300.0, 2100.0, 0.18))

    # Act 2 datum decoding sweep + chime
    add_sfx_burst(sfx, acts[1]["start"] - 0.12, make_sweep(0.55, 380.0, 1950.0, 0.15))
    add_sfx_burst(sfx, acts[1]["start"] + 1.2, make_chime([587.33, 880.0], 0.55, 0.15))

    # Act 3: beta=20 warning pulse -> beta=36 bright resolve chord
    add_sfx_burst(sfx, acts[2]["start"] - 0.1, make_sweep(0.5, 460.0, 1600.0, 0.14))
    add_sfx_burst(sfx, acts[2]["start"] + 1.2, make_warn_pulse(0.65, 0.22))
    act3_mid = 0.5 * (acts[2]["start"] + acts[3]["start"])
    add_sfx_burst(sfx, act3_mid, make_chime([587.33, 739.99, 880.0, 1174.66], 0.95, 0.21))

    # Act 4: full-stroke internal cutting bed
    add_sfx_burst(sfx, acts[3]["start"] - 0.1, make_sub_drop(0.7, 108.0, 40.0, 0.38))
    act4_cut_dur = (acts[4]["start"] - acts[3]["start"]) * 0.52
    add_sfx_burst(sfx, acts[3]["start"] + 0.3, make_cutting_bed(max(2.0, act4_cut_dur), 0.14))

    # Act 5: 10x sub-micron accuracy chime
    add_sfx_burst(sfx, acts[4]["start"] - 0.1, make_sweep(0.55, 440.0, 1900.0, 0.14))
    act5_mid = 0.5 * (acts[4]["start"] + acts[5]["start"])
    add_sfx_burst(sfx, act5_mid + 0.2, make_chime([587.33, 880.0, 1174.66, 1479.98], 0.95, 0.21))

    # Act 6: 3-arc CAD export lock chime
    add_sfx_burst(sfx, acts[5]["start"] - 0.1, make_sweep(0.55, 340.0, 2200.0, 0.15))
    add_sfx_burst(sfx, acts[5]["start"] + 1.1, make_chime([1174.66, 1479.98], 0.55, 0.16))

    # Act 7: bright D-major heroic resolve
    add_sfx_burst(sfx, acts[6]["start"] - 0.15, make_sub_drop(1.0, 112.0, 38.0, 0.40))
    add_sfx_burst(sfx, acts[6]["start"] + 0.25, make_chime([587.33, 739.99, 880.0, 1108.73, 1479.98], 1.9, 0.18))
    return sfx


def main():
    with open(os.path.join(DATA_DIR, "script_zh.json"), encoding="utf-8") as f:
        script = json.load(f)

    print("=== 1. Synthesizing TTS sentences ===")
    clips = asyncio.run(synth_all_tts(script))

    fps = int(script.get("fps", 60))
    t = 0.15
    acts_out = []
    sentences_out = []
    subtitles_out = []

    for ai, act in enumerate(script["acts"]):
        act_start = 0.0 if ai == 0 else t - 0.25
        for si, sent in enumerate(act["sentences"]):
            sid = sent["id"]
            clip = clips[sid]
            dur = len(clip) / SR
            s_start = t
            s_end = t + dur
            sentences_out.append({
                "id": sid,
                "act": act["id"],
                "start": round(s_start, 4),
                "end": round(s_end, 4),
                "duration": round(dur, 4),
                "text": sent["text"],
            })
            weights = chunk_weights(sent["chunks"])
            cur = s_start
            for ci, (chunk, w) in enumerate(zip(sent["chunks"], weights)):
                cdur = dur * w
                c_end = s_end if ci == len(sent["chunks"]) - 1 else cur + cdur
                subtitles_out.append({
                    "id": f"{sid}_{ci}",
                    "act": act["id"],
                    "start": round(cur, 4),
                    "end": round(c_end, 4),
                    "text": chunk,
                })
                cur = c_end
            gap = 0.28 if si < len(act["sentences"]) - 1 else 0.56
            t = s_end + gap
        acts_out.append({
            "id": act["id"],
            "label": act["label"],
            "title": act["title"],
            "start": round(act_start, 4),
            "end": round(t - 0.25, 4),
        })

    total_dur = t + 2.35
    acts_out[-1]["end"] = round(total_dur, 4)
    total_frames = int(np.ceil(total_dur * fps))
    total_dur = total_frames / fps

    timeline = {
        "fps": fps,
        "totalDuration": round(total_dur, 4),
        "totalFrames": total_frames,
        "acts": acts_out,
        "sentences": sentences_out,
        "subtitles": subtitles_out,
    }
    with open(os.path.join(DATA_DIR, "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"=== 2. Timeline ready: {total_dur:.2f}s ({total_frames} frames @ {fps}fps) ===")

    n_samples = int(np.ceil(total_dur * SR))
    vo = np.zeros(n_samples, dtype=np.float32)
    for s in sentences_out:
        clip = clips[s["id"]]
        i0 = int(round(s["start"] * SR))
        count = min(len(clip), n_samples - i0)
        if count > 0:
            vo[i0:i0 + count] += clip[:count]

    abs_vo = np.abs(vo)
    win = int(0.22 * SR)
    kernel = np.ones(win, dtype=np.float32) / win
    env_vo = np.convolve(abs_vo, kernel, mode="same")
    duck = 1.0 - 0.60 * np.clip(env_vo / 0.045, 0.0, 1.0)
    duck_stereo = np.column_stack([duck, duck])

    print("=== 3. Synthesizing bright D-major BGM & SFX ===")
    bgm = build_bgm(total_dur, acts_out)[:n_samples]
    sfx = synth_sfx(total_dur, acts_out)[:n_samples]

    vo_stereo = np.column_stack([vo, vo]) * 1.15
    mix = vo_stereo + bgm * duck_stereo * 0.42 + sfx * 0.70
    raw_mix_path = os.path.join(TMP_AUDIO, "raw_mix.wav")
    master_path = os.path.join(DATA_DIR, "master_audio.wav")
    write_wav_stereo(raw_mix_path, mix)

    print("=== 4. Mastering to -14 LUFS via ffmpeg ===")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-i", raw_mix_path,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            master_path,
        ],
        check=True,
    )
    print(f"=== Master audio exported: {master_path} ===")


if __name__ == "__main__":
    main()

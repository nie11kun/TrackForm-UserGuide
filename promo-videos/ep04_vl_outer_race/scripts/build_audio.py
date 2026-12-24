"""Synthesize brisk female-voice audio (zh-CN-XiaoxiaoNeural +14%, cached with retry),
bright 122 BPM D-major BGM, custom EVL outer-race SFX, -14 LUFS master, and timeline.json.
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


def trim_silence(x: np.ndarray, thresh: float = 0.007, pad_lead_s: float = 0.035, pad_tail_s: float = 0.05) -> np.ndarray:
    idx = np.nonzero(np.abs(x) > thresh)[0]
    if len(idx) == 0:
        return x
    a = max(0, int(idx[0] - pad_lead_s * SR))
    b = min(len(x), int(idx[-1] + pad_tail_s * SR))
    y = x[a:b].copy()
    fade = min(int(0.012 * SR), len(y) // 4)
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
            if not (os.path.exists(wav_path) and os.path.getsize(wav_path) > 4096):
                for attempt in range(1, 5):
                    try:
                        comm = edge_tts.Communicate(sent["text"], voice=voice, rate=rate)
                        await comm.save(mp3_path)
                        subprocess.run(
                            ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3_path, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", wav_path],
                            check=True,
                        )
                        break
                    except Exception as exc:
                        if attempt == 4:
                            raise
                        print(f"  [retry {attempt}/4] {sid}: {exc}", flush=True)
                        await asyncio.sleep(1.5 * attempt)
            clips[sid] = trim_silence(read_wav_mono(wav_path))
            print(f"  TTS {sid}: {len(clips[sid])/SR:.2f}s | {sent['text']}")
    return clips


def chunk_weights(chunks: list[str]) -> list[float]:
    weights = []
    for c in chunks:
        core = len(re.sub(r"[，。！？、—：·\s；]", "", c))
        punct = len(c) - core
        weights.append(max(1.0, core + 0.40 * punct))
    total = sum(weights)
    return [w / total for w in weights]


def build_bgm(total_dur: float, acts: list[dict]) -> np.ndarray:
    """Brisk 122 BPM bright D-major precision-tech electronic score (stereo 48kHz)."""
    n = int(np.ceil(total_dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    bpm = 122.0
    beat = 60.0 / bpm
    step16 = beat / 4.0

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

    step_phase = (t % step16) / step16
    step_num = (t / step16).astype(int) % 16
    bass_pattern = np.array([1.0, 0.22, 0.72, 0.40, 0.90, 0.22, 0.76, 0.35, 1.0, 0.28, 0.72, 0.45, 0.90, 0.35, 0.80, 0.50])
    bass_env = np.exp(-step_phase * 5.8) * bass_pattern[step_num]
    bass_phase = 2.0 * np.pi * np.cumsum(root_f) / SR
    bass = (np.sin(bass_phase) + 0.36 * np.sin(2.0 * bass_phase)) * bass_env * 0.22

    # Crisp punchy kick
    beat_phase = t % beat
    kick_f = 132.0 * np.exp(-beat_phase * 26.0) + 46.0
    kick_env = np.exp(-beat_phase * 11.5)
    kick = np.sin(2.0 * np.pi * np.cumsum(kick_f) / SR) * kick_env * 0.26

    # Light bright hi-hat on off-beats
    rng = np.random.default_rng(2026)
    noise = rng.standard_normal(n)
    b_hp, a_hp = butter(2, 6800.0 / (SR / 2.0), btype="highpass")
    hat_src = filtfilt(b_hp, a_hp, noise)
    hat_phase = ((t + beat * 0.5) % beat)
    hat = hat_src * np.exp(-hat_phase * 48.0) * 0.045

    # Warm airy pad
    pad_l = np.zeros(n, dtype=np.float64)
    pad_r = np.zeros(n, dtype=np.float64)
    for b in range(4):
        mask = (bar_idx == b)
        if not mask.any():
            continue
        tm = t[mask]
        chord = pad_chords[b]
        for k, freq in enumerate(chord):
            det = 1.0 + (0.0020 if k % 2 == 0 else -0.0020)
            sig = np.sin(2.0 * np.pi * freq * tm) + 0.25 * np.sin(4.0 * np.pi * freq * tm)
            sig_r = np.sin(2.0 * np.pi * freq * det * tm + 0.3)
            pad_l[mask] += sig * 0.042
            pad_r[mask] += sig_r * 0.042

    # Sparkling arpeggio pluck
    arp_notes = [
        [293.66, 369.99, 440.00, 554.37],
        [246.94, 293.66, 369.99, 440.00],
        [196.00, 293.66, 369.99, 493.88],
        [220.00, 329.63, 369.99, 440.00],
    ]
    step8 = beat / 2.0
    s8_idx = (t / step8).astype(int) % 4
    s8_phase = (t % step8) / step8
    arp_f = np.array([arp_notes[bi][si] for bi, si in zip(bar_idx, s8_idx)])
    arp_env = np.exp(-s8_phase * 6.5) * 0.065
    arp_p = 2.0 * np.pi * np.cumsum(arp_f) / SR
    arp_l = np.sin(arp_p) * arp_env * (0.7 + 0.3 * np.sin(2 * np.pi * 0.23 * t))
    arp_r = np.sin(arp_p + 0.15) * arp_env * (0.7 - 0.3 * np.sin(2 * np.pi * 0.23 * t))

    b_lp, a_lp = butter(2, 2200.0 / (SR / 2.0), btype="lowpass")
    pad_l = filtfilt(b_lp, a_lp, pad_l)
    pad_r = filtfilt(b_lp, a_lp, pad_r)

    energy = np.ones(n, dtype=np.float64) * 0.78
    for act in acts:
        s0 = max(0, int(act["start"] * SR))
        s1 = min(n, int(act["end"] * SR))
        if act["id"] == "act1":
            energy[s0:s1] = 0.88
        elif act["id"] == "act2":
            energy[s0:s1] = 0.66
        elif act["id"] == "act3":
            energy[s0:s1] = 0.78
        elif act["id"] == "act4":
            energy[s0:s1] = 0.82
        elif act["id"] == "act5":
            energy[s0:s1] = 0.90
        elif act["id"] == "act6":
            energy[s0:s1] = 0.76

    fade_in = min(int(0.20 * SR), n // 4)
    fade_out = min(int(0.45 * SR), n // 4)
    env = np.ones(n, dtype=np.float64)
    env[:fade_in] = np.linspace(0.25, 1.0, fade_in)
    env[-fade_out:] = np.linspace(1.0, 0.0, fade_out)
    b_sm, a_sm = butter(1, 2.0 / (SR / 2.0), btype="lowpass")
    energy = filtfilt(b_sm, a_sm, energy) * env

    left = (bass + kick + hat + pad_l + arp_l) * energy
    right = (bass + kick + hat + pad_r + arp_r) * energy
    return np.stack([left, right], axis=1).astype(np.float32)


def add_sfx(mix: np.ndarray, acts: list[dict]):
    n = mix.shape[0]
    rng = np.random.default_rng(704)

    def place(mono: np.ndarray, t0_s: float, pan: float = 0.0, gain: float = 1.0):
        idx0 = int(t0_s * SR)
        if idx0 >= n or idx0 + len(mono) <= 0:
            return
        a = max(0, -idx0)
        b = min(len(mono), n - idx0)
        gl = np.cos((pan + 1.0) * np.pi / 4.0) * gain
        gr = np.sin((pan + 1.0) * np.pi / 4.0) * gain
        mix[idx0 + a : idx0 + b, 0] += mono[a:b] * gl
        mix[idx0 + a : idx0 + b, 1] += mono[a:b] * gr

    def alarm_pulse(f0: float = 520.0, f1: float = 280.0, dur: float = 0.22):
        m = int(dur * SR)
        u = np.linspace(0.0, 1.0, m)
        freq = f0 * (1 - u) + f1 * u
        ph = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.sin(u * np.pi) ** 0.55 * np.exp(-u * 2.2)
        return (np.sin(ph) + 0.42 * np.sin(2.0 * ph) + 0.16 * np.sign(np.sin(ph))) * env * 0.16

    def chime(freq: float, dur: float = 0.55):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        env = np.exp(-tt * 6.0) * (1.0 - np.exp(-tt * 150.0))
        return (np.sin(2 * np.pi * freq * tt) + 0.28 * np.sin(4 * np.pi * freq * tt)) * env * 0.14

    def whoosh(dur: float = 0.42):
        m = int(dur * SR)
        u = np.linspace(0.0, 1.0, m)
        noise = rng.standard_normal(m)
        b, a = butter(2, [340.0 / (SR / 2.0), 2100.0 / (SR / 2.0)], btype="bandpass")
        return filtfilt(b, a, noise) * (np.sin(u * np.pi) ** 1.4) * 0.18

    def cut_hiss(dur: float):
        m = int(dur * SR)
        u = np.linspace(0.0, 1.0, m)
        noise = rng.standard_normal(m)
        b, a = butter(2, [1900.0 / (SR / 2.0), 5800.0 / (SR / 2.0)], btype="bandpass")
        tt = np.arange(m) / SR
        whir = 0.032 * np.sin(2 * np.pi * (420 + 180 * u) * tt)
        return (filtfilt(b, a, noise) * 0.068 + whir) * np.sin(u * np.pi) ** 0.45

    act_map = {a["id"]: a for a in acts}

    # Act 1: bottoming collision double alert + exterior-to-cutaway whoosh
    a1 = act_map["act1"]
    place(alarm_pulse(580, 290, 0.22), a1["start"] + 0.04, 0.0, 0.95)
    place(alarm_pulse(540, 260, 0.24), a1["start"] + 0.34, 0.0, 0.85)
    place(whoosh(0.55), a1["start"] + 3.02, 0.0, 0.72)

    # Act 2: skewed slot meshing ray scan sparkles
    a2 = act_map["act2"]
    for i, fr in enumerate([587.33, 659.25, 783.99, 880.0]):
        place(chime(fr, 0.45), a2["start"] + 0.35 + i * 0.36, -0.3 + i * 0.2, 0.50)

    # Act 3: beta=36° red alert pulse -> crisp green unlock chord on beta=20° snap-cut
    a3 = act_map["act3"]
    d3 = a3["end"] - a3["start"]
    place(alarm_pulse(460, 240, 0.26), a3["start"] + 0.14, -0.1, 0.82)
    t_snap = a3["start"] + 0.48 * d3
    place(whoosh(0.32), t_snap - 0.12, 0.0, 0.75)
    for k, fr in enumerate([587.33, 739.99, 880.0, 1174.66]):
        place(chime(fr, 0.70), t_snap + k * 0.04, -0.25 + k * 0.16, 0.65)

    # Act 4: standalone single-arc cutter crystal shimmer & 115x reveal chord
    a4 = act_map["act4"]
    d4 = a4["end"] - a4["start"]
    place(whoosh(0.38), a4["start"] - 0.10, 0.0, 0.68)
    place(chime(880.0, 0.55), a4["start"] + 0.28, -0.22, 0.58)
    place(chime(1174.66, 0.65), a4["start"] + d4 * 0.50, 0.12, 0.68)
    place(chime(1479.98, 0.72), a4["start"] + d4 * 0.56, 0.25, 0.56)

    # Act 5: 11° oblique slot cutting pass + 4-item seating pass chime
    a5 = act_map["act5"]
    d5 = a5["end"] - a5["start"]
    place(cut_hiss(d5 * 0.48), a5["start"] + 0.15, 0.0, 0.78)
    for k, fr in enumerate([587.33, 880.0, 1174.66]):
        place(chime(fr, 0.55), a5["start"] + d5 * 0.56 + k * 0.10, 0.0, 0.62)

    # Act 6: export confirmation + bright closing D-major chord
    a6 = act_map["act6"]
    place(chime(739.99, 0.50), a6["start"] + 0.12, -0.2, 0.52)
    for k, fr in enumerate([293.66, 369.99, 440.0, 587.33]):
        place(chime(fr, 1.3), a6["end"] - 0.85, -0.3 + k * 0.2, 0.48)


def main():
    with open(os.path.join(DATA_DIR, "script_zh.json"), encoding="utf-8") as f:
        script = json.load(f)

    print("=== 1. Synthesizing EP04 EVL12508M TTS (zh-CN-XiaoxiaoNeural +14%) ===")
    clips = asyncio.run(synth_all_tts(script))

    fps = int(script["fps"])
    cursor = 0.08
    gap_sent = 0.15
    gap_act = 0.26
    tail_pad = 0.45

    acts_out, subs_out, placements = [], [], []
    for ai, act in enumerate(script["acts"]):
        act_start = 0.0 if ai == 0 else cursor - 0.08
        for si, sent in enumerate(act["sentences"]):
            wav = clips[sent["id"]]
            dur = len(wav) / SR
            s_start = cursor
            s_end = cursor + dur
            placements.append((s_start, wav))
            ws = chunk_weights(sent["chunks"])
            cc = s_start
            for ch, w in zip(sent["chunks"], ws):
                cd = dur * w
                subs_out.append({
                    "id": sent["id"],
                    "text": ch,
                    "start": round(cc, 3),
                    "end": round(cc + cd, 3),
                })
                cc += cd
            cursor = s_end + (gap_sent if si < len(act["sentences"]) - 1 else 0.0)
        act_end = cursor + (gap_act if ai < len(script["acts"]) - 1 else tail_pad)
        acts_out.append({
            "id": act["id"],
            "label": act["label"],
            "title": act["title"],
            "start": round(act_start, 3),
            "end": round(act_end, 3),
        })
        cursor = act_end

    total_dur = cursor
    total_frames = int(round(total_dur * fps))
    acts_out[-1]["end"] = round(total_dur, 3)

    n = int(np.ceil(total_dur * SR))
    voice_mono = np.zeros(n, dtype=np.float32)
    for t0_s, wav in placements:
        i0 = int(round(t0_s * SR))
        i1 = min(n, i0 + len(wav))
        voice_mono[i0:i1] += wav[: i1 - i0]

    b_s, a_s = butter(2, 6.0 / (SR / 2.0), btype="lowpass")
    v_env = filtfilt(b_s, a_s, np.abs(voice_mono))
    duck = 1.0 - np.clip(v_env * 8.5, 0.0, 0.60)

    print(f"=== 2. Building D-major 122 BPM BGM & EVL SFX ({total_dur:.2f}s / {total_frames} frames) ===")
    bgm = build_bgm(total_dur, acts_out)
    mix = bgm * duck[:, None]
    mix[:, 0] += voice_mono * 1.10
    mix[:, 1] += voice_mono * 1.10
    add_sfx(mix, acts_out)

    raw_wav = os.path.join(TMP_AUDIO, "raw_mix.wav")
    master_wav = os.path.join(DATA_DIR, "master_audio.wav")
    write_wav_stereo(raw_wav, mix / max(1.0, float(np.max(np.abs(mix))) * 1.05))
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", raw_wav,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=9",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", master_wav,
        ],
        check=True,
    )

    tl = {
        "fps": fps,
        "totalDuration": round(total_dur, 3),
        "totalFrames": total_frames,
        "acts": acts_out,
        "subtitles": subs_out,
    }
    with open(os.path.join(DATA_DIR, "timeline.json"), "w", encoding="utf-8") as fp:
        json.dump(tl, fp, ensure_ascii=False, indent=2)

    print("=== EP04 Timeline ===")
    for a in acts_out:
        print(f"  {a['id']:4s} | {a['start']:5.2f}s -> {a['end']:5.2f}s ({a['end']-a['start']:4.2f}s) | {a['label']}")
    print(f"=== TOTAL: {total_dur:.2f}s ({total_frames} frames @ {fps}fps) -> {master_wav} ===")


if __name__ == "__main__":
    main()

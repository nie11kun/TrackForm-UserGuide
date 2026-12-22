"""Synthesize brisk female-voice audio (zh-CN-XiaoxiaoNeural +14%, cached with retry),
bright 122 BPM D-major BGM, custom VL chopped-blade SFX, -14 LUFS master, and timeline.json.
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
    phi_bass = np.cumsum(2.0 * np.pi * root_f / SR)
    bass = (0.56 * np.sin(phi_bass) + 0.22 * np.tanh(1.6 * np.sin(phi_bass * 2.0))) * bass_env

    beat_phase = (t % beat) / beat
    kick_freq = 52.0 + 96.0 * np.exp(-beat_phase * 30.0)
    kick_phi = np.cumsum(2.0 * np.pi * kick_freq / SR)
    kick_env = np.exp(-beat_phase * 10.5) * (t < total_dur - 0.65)
    kick = 0.60 * np.sin(kick_phi) * kick_env

    rng = np.random.default_rng(303)
    noise = rng.standard_normal(n)
    b_hp, a_hp = butter(3, 6800.0 / (0.5 * SR), btype="high")
    hp_noise = filtfilt(b_hp, a_hp, noise)
    hat_vel = np.array([0.22, 0.08, 0.56, 0.12, 0.28, 0.08, 0.60, 0.15, 0.22, 0.08, 0.56, 0.12, 0.28, 0.10, 0.72, 0.18])[step_num]
    hat_env = np.exp(-step_phase * 25.0) * hat_vel * (t > 0.05) * (t < total_dur - 0.75)
    hats = 0.16 * hp_noise * hat_env

    pad_l = np.zeros(n, dtype=np.float64)
    pad_r = np.zeros(n, dtype=np.float64)
    for ci in range(4):
        freqs = np.array([pad_chords[b][ci] for b in bar_idx])
        p_l = np.cumsum(2.0 * np.pi * (freqs * (1.0 - 0.0022 * (ci + 1))) / SR)
        p_r = np.cumsum(2.0 * np.pi * (freqs * (1.0 + 0.0022 * (ci + 1))) / SR)
        pad_l += 0.105 * np.sin(p_l) + 0.030 * np.sin(2.0 * p_l)
        pad_r += 0.105 * np.sin(p_r) + 0.030 * np.sin(2.0 * p_r)
    swell = 0.72 + 0.28 * np.sin(2.0 * np.pi * t / (bar_len * 2.0))
    pad_l *= swell
    pad_r *= swell

    arp_on = np.clip((t - acts[2]["start"]) / 0.8, 0.0, 1.0) * np.clip((total_dur - 0.6 - t) / 0.6, 0.0, 1.0)
    arp_order = [0, 1, 2, 3, 2, 1, 3, 2]
    arp_notes = np.array([pad_chords[b][arp_order[step_num[i] % 8]] * 2.0 for i, b in enumerate(bar_idx)])
    arp_phi = np.cumsum(2.0 * np.pi * arp_notes / SR)
    arp_env = np.exp(-step_phase * 9.5) * arp_on
    arp_l = 0.14 * (np.sin(arp_phi) + 0.18 * np.sin(2.0 * arp_phi)) * arp_env
    arp_r = 0.14 * (np.sin(arp_phi + 0.28) + 0.18 * np.sin(2.0 * arp_phi + 0.56)) * arp_env

    energy = np.clip(t / 0.06, 0.0, 1.0) * np.clip((total_dur - t) / 0.55, 0.0, 1.0)
    left = (0.70 * bass + 0.76 * kick + 0.84 * hats + pad_l + arp_l) * energy
    right = (0.70 * bass + 0.76 * kick + 0.84 * hats + pad_r + arp_r) * energy

    b_lp, a_lp = butter(2, 11800.0 / (0.5 * SR), btype="low")
    return np.column_stack([filtfilt(b_lp, a_lp, left), filtfilt(b_lp, a_lp, right)]).astype(np.float32)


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
    rng = np.random.default_rng(2028)

    def make_sub_drop(dur=0.60, f0=150.0, f1=42.0, amp=0.45):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        freq = f1 + (f0 - f1) * np.exp(-tt * 7.8)
        phi = np.cumsum(2.0 * np.pi * freq / SR)
        env = np.sin(np.minimum(tt / 0.012, 1.0) * np.pi / 2) * np.exp(-tt * 4.4)
        w = (amp * np.sin(phi) * env).astype(np.float32)
        return np.column_stack([w, w])

    def make_laser_slice(dur=0.55, amp=0.28):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        freq = 3600.0 * (220.0 / 3600.0) ** (tt / dur)
        phi = np.cumsum(2.0 * np.pi * freq / SR)
        env = np.sin(np.pi * tt / dur) ** 0.9
        w = (amp * np.sin(phi) * env).astype(np.float32)
        pan = np.linspace(0.20, 0.80, m, dtype=np.float32)
        return np.column_stack([w * (1 - pan), w * pan])

    def make_warn_pulse(dur=0.58, amp=0.24):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        sig = np.sin(2.0 * np.pi * 205.0 * tt) * 0.65 + np.sin(2.0 * np.pi * 246.94 * tt) * 0.35
        env = np.sin(np.pi * np.clip(tt / 0.19, 0, 1)) ** 1.2 * (tt < 0.19) + \
              np.sin(np.pi * np.clip((tt - 0.25) / 0.21, 0, 1)) ** 1.2 * ((tt >= 0.25) & (tt < 0.46))
        w = (amp * sig * env).astype(np.float32)
        return np.column_stack([w, w])

    def make_sweep(dur=0.46, f0=320.0, f1=2600.0, amp=0.19):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        freq = f0 * (f1 / f0) ** (tt / dur)
        phi = np.cumsum(2.0 * np.pi * freq / SR)
        env = np.sin(np.pi * tt / dur) ** 1.2
        nz = rng.standard_normal(m)
        b, a = butter(2, [500.0 / (0.5 * SR), 5600.0 / (0.5 * SR)], btype="band")
        nz = filtfilt(b, a, nz)
        w = (amp * (0.45 * np.sin(phi) + 0.55 * nz) * env).astype(np.float32)
        pan = np.linspace(0.30, 0.70, m, dtype=np.float32)
        return np.column_stack([w * (1 - pan), w * pan])

    def make_chime(freqs, dur=0.72, amp=0.21):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        out = np.zeros(m, dtype=np.float64)
        for i, f in enumerate(freqs):
            delay = i * 0.055
            mask = tt >= delay
            tau = np.maximum(tt - delay, 0.0)
            env = np.where(mask, np.exp(-tau * 7.2) * np.minimum(tau / 0.007, 1.0), 0.0)
            out += amp * (0.76 * np.sin(2.0 * np.pi * f * tau) + 0.24 * np.sin(4.0 * np.pi * f * tau)) * env
        return np.column_stack([out * 0.96, out * 1.04]).astype(np.float32)

    def make_cutting_bed(dur: float, amp=0.14):
        m = int(dur * SR)
        tt = np.arange(m) / SR
        spindle = 0.35 * np.sin(2.0 * np.pi * 370.0 * tt) + 0.20 * np.sin(2.0 * np.pi * 740.0 * tt)
        spindle *= (1.0 + 0.12 * np.sin(2.0 * np.pi * 4.0 * tt))
        crackle = rng.standard_normal(m)
        b, a = butter(2, [3000.0 / (0.5 * SR), 9800.0 / (0.5 * SR)], btype="band")
        crackle = filtfilt(b, a, crackle)
        gate = (np.abs(rng.standard_normal(m)) > 2.25).astype(np.float32)
        env = np.sin(np.pi * np.clip(tt / dur, 0.0, 1.0)) ** 0.45
        l = amp * (spindle * 0.6 + crackle * (0.25 + 1.35 * gate)) * env
        r = amp * (spindle * 0.55 + np.roll(crackle, 90) * (0.25 + 1.35 * np.roll(gate, 90))) * env
        return np.column_stack([l, r]).astype(np.float32)

    # Act 1: laser slice off 20mm spear tip -> mystery impact -> star race reveal sweep
    add_sfx_burst(sfx, 0.0, make_sub_drop(0.55, 150.0, 42.0, 0.46))
    add_sfx_burst(sfx, 0.72, make_laser_slice(0.52, 0.27))
    add_sfx_burst(sfx, 3.28, make_sweep(0.45, 340.0, 2400.0, 0.20))

    # Act 2: skewed groove sweep
    add_sfx_burst(sfx, acts[1]["start"] - 0.08, make_sweep(0.42, 400.0, 2100.0, 0.15))

    # Act 3: 387um error pulse -> 7um / 0.077 OK bright chord
    add_sfx_burst(sfx, acts[2]["start"] + 0.15, make_warn_pulse(0.58, 0.24))
    act3_mid = acts[2]["start"] + 0.48 * (acts[2]["end"] - acts[2]["start"])
    add_sfx_burst(sfx, act3_mid, make_chime([587.33, 739.99, 880.0, 1174.66], 0.80, 0.22))

    # Act 4: sparkling standalone 3D computed cutter reveal
    add_sfx_burst(sfx, acts[3]["start"] - 0.08, make_sweep(0.42, 360.0, 2800.0, 0.18))
    add_sfx_burst(sfx, acts[3]["start"] + 0.18, make_chime([880.0, 1174.66, 1479.98], 0.85, 0.20))
    act4_mid = acts[3]["start"] + 0.50 * (acts[3]["end"] - acts[3]["start"])
    add_sfx_burst(sfx, act4_mid, make_chime([587.33, 1174.66, 1760.0], 0.72, 0.18))

    # Act 5: 16° linear cutting bed -> 6-ball anti-collision chime
    act5_dur = acts[4]["end"] - acts[4]["start"]
    add_sfx_burst(sfx, acts[4]["start"] + 0.08, make_cutting_bed(max(1.5, act5_dur * 0.48), 0.14))
    add_sfx_burst(sfx, acts[4]["start"] + act5_dur * 0.52, make_chime([739.99, 987.77, 1479.98], 0.65, 0.17))

    # Act 6: CAD lock chime
    add_sfx_burst(sfx, acts[5]["start"] - 0.08, make_sweep(0.38, 380.0, 2300.0, 0.15))
    add_sfx_burst(sfx, acts[5]["start"] + 0.28, make_chime([1174.66, 1479.98], 0.50, 0.16))
    return sfx


def main():
    with open(os.path.join(DATA_DIR, "script_zh.json"), encoding="utf-8") as f:
        script = json.load(f)

    print("=== 1. Synthesizing Ep 03 VL female-voice TTS ===")
    clips = asyncio.run(synth_all_tts(script))

    fps = int(script.get("fps", 60))
    t = 0.08
    acts_out = []
    sentences_out = []
    subtitles_out = []

    for ai, act in enumerate(script["acts"]):
        act_start = 0.0 if ai == 0 else t - 0.12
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
            gap = 0.15 if si < len(act["sentences"]) - 1 else 0.26
            t = s_end + gap
        acts_out.append({
            "id": act["id"],
            "label": act["label"],
            "title": act["title"],
            "start": round(act_start, 4),
            "end": round(t - 0.12, 4),
        })

    # Crisp end tail: 0.45s
    total_dur = sentences_out[-1]["end"] + 0.45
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
    for a in acts_out:
        print(f"   {a['id']} ({a['label']}): {a['start']:.2f}s -> {a['end']:.2f}s ({a['end']-a['start']:.2f}s)")

    n_samples = int(np.ceil(total_dur * SR))
    vo = np.zeros(n_samples, dtype=np.float32)
    for s in sentences_out:
        clip = clips[s["id"]]
        i0 = int(round(s["start"] * SR))
        count = min(len(clip), n_samples - i0)
        if count > 0:
            vo[i0:i0 + count] += clip[:count]

    abs_vo = np.abs(vo)
    win = int(0.18 * SR)
    kernel = np.ones(win, dtype=np.float32) / win
    env_vo = np.convolve(abs_vo, kernel, mode="same")
    duck = 1.0 - 0.60 * np.clip(env_vo / 0.045, 0.0, 1.0)
    duck_stereo = np.column_stack([duck, duck])

    print("=== 3. Synthesizing brisk 122 BPM D-major BGM & SFX ===")
    bgm = build_bgm(total_dur, acts_out)[:n_samples]
    sfx = synth_sfx(total_dur, acts_out)[:n_samples]

    vo_stereo = np.column_stack([vo, vo]) * 1.18
    mix = vo_stereo + bgm * duck_stereo * 0.42 + sfx * 0.72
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

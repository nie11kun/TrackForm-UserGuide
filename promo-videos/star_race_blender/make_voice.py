"""Synthesize Mandarin voiceover (edge-tts zh-CN-XiaoxiaoNeural) with retry + broadcast EQ/compression.

Run with system python:
    python promo-videos\\star_race_blender\\make_voice.py
"""
import asyncio
import json
import os
import subprocess
import sys
import wave
import edge_tts
import numpy as np
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(HERE, "audio")
os.makedirs(AUDIO_DIR, exist_ok=True)
sys.path.insert(0, HERE)
from narration import FPS, TOTAL_DURATION, TTS_PITCH, TTS_RATE, TTS_VOICE, build, load_facts

SR = 48000
FILTER = (
    "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,"
    "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse,"
    "highpass=f=75,"
    "equalizer=f=180:t=q:w=1.2:g=1.5,"
    "equalizer=f=3200:t=q:w=1.0:g=2.0,"
    "acompressor=threshold=-18dB:ratio=3:attack=6:release=80:makeup=2,"
    "alimiter=limit=0.92"
)


def wav_duration(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def process_audio(raw_mp3, out_wav):
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", raw_mp3,
        "-af", FILTER, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", out_wav,
    ], check=True)


async def synth_one(text, out_mp3, rate_pct):
    rate_str = f"{rate_pct:+d}%"
    last_err = None
    for attempt in range(1, 5):
        try:
            comm = edge_tts.Communicate(text, TTS_VOICE, rate=rate_str, pitch=TTS_PITCH)
            await comm.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 512:
                return
            raise RuntimeError("Empty mp3 output")
        except Exception as e:
            last_err = e
            print(f"    ! edge-tts retry {attempt}/4: {e}", flush=True)
            await asyncio.sleep(1.5 * attempt)
    raise last_err


async def main():
    sys.stdout.reconfigure(encoding="utf-8")
    facts = load_facts()
    segs = build(facts)
    timeline = []

    for sid, t0, t1, sub_lines, spoken in segs:
        slot = t1 - t0
        raw_mp3 = os.path.join(AUDIO_DIR, f"{sid}_raw.mp3")
        out_wav = os.path.join(AUDIO_DIR, f"{sid}.wav")
        await synth_one(spoken, raw_mp3, TTS_RATE)
        process_audio(raw_mp3, out_wav)
        dur = wav_duration(out_wav)
        chosen_rate = TTS_RATE
        if dur > slot + 0.05:
            needed = int(round((dur / max(0.5, slot) - 1.0) * 100.0)) + 4
            chosen_rate = max(TTS_RATE + 2, min(26, needed))
            await synth_one(spoken, raw_mp3, chosen_rate)
            process_audio(raw_mp3, out_wav)
            dur = wav_duration(out_wav)
        if os.path.exists(raw_mp3):
            os.remove(raw_mp3)
        actual_end = round(t0 + dur, 3)
        status = "OK" if actual_end <= t1 + 0.25 else "OVER"
        print(f"  [{sid}] {t0:5.2f} -> {actual_end:5.2f}s (limit {t1:5.2f}s, dur={dur:4.2f}s, rate={chosen_rate:+d}%) [{status}]  {' / '.join(sub_lines)}", flush=True)
        timeline.append({
            "id": sid,
            "start": round(t0, 3),
            "deadline": round(t1, 3),
            "end": actual_end,
            "duration": round(dur, 3),
            "rate": chosen_rate,
            "subtitle": sub_lines,
            "spoken": spoken,
            "wav": f"audio/{sid}.wav",
        })

    for i in range(1, len(timeline)):
        prev_e = timeline[i - 1]["end"]
        if timeline[i]["start"] < prev_e + 0.06:
            shift = (prev_e + 0.08) - timeline[i]["start"]
            if timeline[i]["start"] < 7.20 < timeline[i]["start"] + shift:
                continue
            print(f"  ! Nudging {timeline[i]['id']} by +{shift:.2f}s to avoid overlap")
            timeline[i]["start"] = round(timeline[i]["start"] + shift, 3)
            timeline[i]["end"] = round(timeline[i]["start"] + timeline[i]["duration"], 3)

    total_n = int(round(TOTAL_DURATION * SR))
    master = np.zeros((total_n, 2), dtype=np.float64)
    for item in timeline:
        sr_i, data = wavfile.read(os.path.join(HERE, item["wav"]))
        assert sr_i == SR
        arr = data.astype(np.float64) / 32768.0
        i0 = int(round(item["start"] * SR))
        n = min(len(arr), total_n - i0)
        if n > 0:
            master[i0:i0 + n] += arr[:n]

    pk = float(np.max(np.abs(master)))
    if pk > 0.96:
        master *= 0.96 / pk
    out_wav = os.path.join(AUDIO_DIR, "voice_track.wav")
    wavfile.write(out_wav, SR, (np.clip(master, -1.0, 1.0) * 32767.0).astype(np.int16))

    tl_path = os.path.join(HERE, "timeline.json")
    with open(tl_path, "w", encoding="utf-8") as f:
        json.dump({
            "duration": TOTAL_DURATION,
            "fps": FPS,
            "voice": TTS_VOICE,
            "segments": timeline,
        }, f, ensure_ascii=False, indent=2)
    print(f"OK Saved {out_wav} and {tl_path} (total voice={sum(x['duration'] for x in timeline):.1f}s)")


if __name__ == "__main__":
    asyncio.run(main())

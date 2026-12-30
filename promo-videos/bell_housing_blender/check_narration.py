"""Compliance, pacing, subtitle-length & engineering facts audit for bell_housing_blender."""
import sys
from narration import TOTAL_DURATION, build, load_facts

BANNED = [
    # Client / drawing / example codes / internal brand confidentiality
    "AC3300", "ac3300", "AC10000", "AC0706", "AC2600", "VL10000", "EVL12508",
    "TrackForm", "IGD", "Nexteer", "34205673", "Damodar", "J.K.A", "En 353",
    "EMAG", "Hainbuch", "华盛昌", "5030", "3969-2020",
    # Core algorithm / math leaks
    "接触线", "包络", "迭代", "牛顿", "投影", "拟合", "法线", "KD",
    "干涉算法", "求解公式", "坐标变换",
    # Douyin ad-law / off-platform traffic violations
    "第一", "唯一", "百分百", "最精准", "私信", "加V", "微信", "报价", "接单",
]

MAX_LINE_LEN = 13


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    facts = load_facts()
    segs = build(facts)
    errors = []
    prev_end = -1.0

    for sid, act_id, t0, t1, lines, spoken in segs:
        if t0 < prev_end:
            errors.append(f"[{sid}] overlaps previous segment ({t0} < {prev_end})")
        prev_end = t1
        if t1 <= t0:
            errors.append(f"[{sid}] invalid window {t0}-{t1}")
        for ln in lines:
            clean = ln.strip()
            if len(clean) > MAX_LINE_LEN:
                errors.append(f"[{sid}] subtitle line > {MAX_LINE_LEN} chars ({len(clean)}): '{clean}'")
            for b in BANNED:
                if b in clean or b in spoken:
                    errors.append(f"[{sid}] BANNED word '{b}' found in '{clean}' / '{spoken}'")
        if not spoken.strip():
            errors.append(f"[{sid}] empty spoken text")

    last_end = segs[-1][3]
    if not (TOTAL_DURATION - 0.60 <= last_end <= TOTAL_DURATION - 0.40):
        errors.append(f"Final deadline {last_end:.2f}s violates ~0.45s tail target (duration={TOTAL_DURATION:.2f}s)")

    assert facts["n_tracks"] == 8
    assert abs(facts["ball_d"] - 17.462) < 1e-4
    assert abs(facts["pcd"] - 68.5) < 1e-4
    assert facts["setting_int"] == 38
    assert facts["arc3_ok"] is True
    assert facts["arc3_dev_um"] < 6.0
    assert facts["arc1_dev_um"] > 100.0
    assert facts["cl20_min_d"] < 11.0
    assert facts["cl38_min_d"] >= 17.0
    assert facts["overcut_min_mm"] >= -1e-5

    if errors:
        print("AUDIT FAILED:")
        for e in errors:
            print("  X", e)
        sys.exit(1)

    print(f"OK Narration audit PASSED ({len(segs)} segments, 0 banned words, all chunks <= {MAX_LINE_LEN} chars, end={last_end:.2f}s / {TOTAL_DURATION:.2f}s)")


if __name__ == "__main__":
    main()

"""Compliance & accuracy audit for star_race_blender narration script."""
import sys
from narration import build, load_facts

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

MAX_LINE_LEN = 15


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    facts = load_facts()
    segs = build(facts)
    errors = []
    prev_end = -1.0

    for sid, t0, t1, lines, spoken in segs:
        if t0 < prev_end:
            errors.append(f"[{sid}] overlaps previous segment ({t0} < {prev_end})")
        if t0 < 7.20 < t1 or t0 < 7.50 < t1:
            errors.append(f"[{sid}] bleeds across 7.20-7.50s silence break ({t0}-{t1})")
        prev_end = t1
        if t1 <= t0:
            errors.append(f"[{sid}] invalid window {t0}-{t1}")
        for ln in lines:
            if len(ln) > MAX_LINE_LEN:
                errors.append(f"[{sid}] subtitle line > {MAX_LINE_LEN} chars ({len(ln)}): '{ln}'")
            for b in BANNED:
                if b in ln or b in spoken:
                    errors.append(f"[{sid}] BANNED word '{b}' found in '{ln}' / '{spoken}'")
        if not spoken.strip():
            errors.append(f"[{sid}] empty spoken text")

    assert facts["n_tracks"] == 6
    assert facts["ball_d"] == 22.225
    assert facts["pcd"] == 70.0
    assert facts["setting_angle"] == 38.0
    assert facts["opt_R"] > 13.0
    assert facts["opt_dev_um"] < 5.0
    assert facts["naive_ball_dev_um"] > 130.0
    assert facts["naive_grv_dev_um"] > 160.0
    assert facts["overcut_min_mm"] >= -1e-5
    assert facts["contact_max_step_mm"] < 0.12

    if errors:
        print("AUDIT FAILED:")
        for e in errors:
            print("  X", e)
        sys.exit(1)

    print(f"OK Narration audit PASSED ({len(segs)} segments, 0 banned words, all lines <= {MAX_LINE_LEN} chars)")


if __name__ == "__main__":
    main()

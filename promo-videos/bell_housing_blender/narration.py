"""Brand-New 8-Ball Compact EV Gothic-Arch Bell Housing
(Phi74.4 inner sphere, width 35.0, ball Phi17.462, PCD Phi68.500, 38 deg 3-arc G1 tangent cutter)
Douyin 52.00s @ 60fps narration & subtitle script.

All numeric values are injected dynamically from facts.json.
Subtitles use Arabic numerals (every chunk <= 13 chars); TTS spoken text uses natural Chinese numerals.
'|' marks subtitle line breaks (removed for TTS).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FACTS_FILE = os.path.join(HERE, "facts.json")

TTS_VOICE = "zh-CN-XiaoxiaoNeural"
TTS_RATE = 14
TTS_PITCH = "+0Hz"

TOTAL_DURATION = 52.0
FPS = 60
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))  # 3120 frames
END_TAIL_S = 0.45

ACTS = [
    {"id": "act1", "start": 0.0,  "end": 8.0,  "title": "痛点钩子 · 盲端撞断"},
    {"id": "act2", "start": 8.0,  "end": 16.0, "title": "基准避坑 · 哥特截面"},
    {"id": "act3", "start": 16.0, "end": 25.0, "title": "切角对比 · 刀颈防撞"},
    {"id": "act4", "start": 25.0, "end": 36.0, "title": "独立刀型 · 三段圆弧"},
    {"id": "act5", "start": 36.0, "end": 43.5, "title": "全腔精铣 · 落座复核"},
    {"id": "act6", "start": 43.5, "end": 52.0, "title": "直出互动 · 扣1或扣3"},
]

# (id, act_id, start_s, deadline_s, template)
# Final line targets ending around 51.55 s -> exact 0.45 s crisp tail.
TEMPLATE = [
    # Act 1: Immediate 0-3s conflict hook
    ("s01", "act1", 0.08,  3.80, "切八球钟形壳，|角度小{angle_diff_int}度直接撞断！"),
    ("s02", "act1", 3.95,  7.75, "{width_int}毫米深腔盲端，|刀颈压到{cl20_min_1d}毫米！"),
    # Act 2: Datum offset trap + Gothic-arch section
    ("s03", "act2", 8.12,  11.85, "内球{sphere_1d}配八颗球，|偏心基准差{pcd_datum_diff_2d}！"),
    ("s04", "act2", 12.02, 15.72, "哥特式双圆弧尖底，|{pressure_int}度接触留油隙。"),
    # Act 3: beta=20 clash vs beta=38 safe corridor
    ("s05", "act3", 16.12, 20.25, "{clash_angle_int}度切入到盲端，|刀颈只剩{cl20_min_1d}毫米！"),
    ("s06", "act3", 20.48, 24.72, "抬到{setting_int}度避开腔口，|刀颈稳守{cl38_min_1d}毫米！"),
    # Act 4: Standalone 3D 3-arc G1 tangent cutter showcase
    ("s07", "act4", 25.12, 28.60, "单圆弧硬切深槽，|超差{arc1_dev_1d}微米！"),
    ("s08", "act4", 28.78, 32.45, "改用三段相切圆弧，|圆弧平滑接刀。"),
    ("s09", "act4", 32.62, 35.72, "误差骤降{err_ratio_int}倍，|压到{arc3_dev_2d}微米！"),
    # Act 5: Progressive CNC cutting + 8-ball seating metrology
    ("s10", "act5", 36.12, 39.65, "{setting_int}度全行程精铣，|八条深槽一次成形。"),
    ("s11", "act5", 39.82, 43.22, "钢球落座{arc3_alpha_1d}度，|油隙{arc3_clr_um}微米达标！"),
    # Act 6: Dual-hero turntable + concrete two-choice comment CTA
    ("s12", "act6", 43.65, 47.45, "双主体直出刀型，|节圆稳落{arc3_pcd}。"),
    ("s13", "act6", 47.65, 51.55, "你切钟形壳单弧扣1，|上三段圆弧扣3！"),
]

_DIG = "零一二三四五六七八九"


def cn_int(n):
    n = int(round(n))
    if n < 0:
        return "负" + cn_int(-n)
    if n < 10:
        return _DIG[n]
    if n < 20:
        return "十" + (_DIG[n % 10] if n % 10 else "")
    if n < 100:
        return _DIG[n // 10] + "十" + (_DIG[n % 10] if n % 10 else "")
    if n < 1000:
        h = n // 100
        rem = n % 100
        if rem == 0:
            return _DIG[h] + "百"
        if rem < 10:
            return _DIG[h] + "百零" + _DIG[rem]
        if rem < 20:
            return _DIG[h] + "百一十" + (_DIG[rem % 10] if rem % 10 else "")
        return _DIG[h] + "百" + cn_int(rem)
    raise ValueError(f"Unsupported integer: {n}")


def cn_num(x):
    if isinstance(x, float):
        if abs(x - round(x)) < 1e-6:
            return cn_int(int(round(x)))
        s = f"{x:.3f}".rstrip("0").rstrip(".")
        ip, fp = s.split(".")
        return cn_int(int(ip)) + "点" + "".join(_DIG[int(c)] for c in fp)
    return cn_int(x)


def values(facts):
    return {
        "angle_diff_int": int(facts["angle_diff_int"]),
        "width_int": int(round(facts["width"])),
        "cl20_min_1d": float(facts["cl20_min_1d"]),
        "cl38_min_1d": float(facts["cl38_min_1d"]),
        "sphere_1d": float(facts["sphere_1d"]),
        "pcd_datum_diff_2d": float(facts["pcd_datum_diff_2d"]),
        "pressure_int": int(round(facts["pressure_angle"])),
        "clash_angle_int": int(facts["clash_angle_int"]),
        "setting_int": int(facts["setting_int"]),
        "arc1_dev_1d": float(facts["arc1_dev_1d"]),
        "arc3_dev_2d": float(facts["arc3_dev_um"]),
        "err_ratio_int": int(facts["err_ratio_int"]),
        "arc3_alpha_1d": float(facts["arc3_alpha_1d"]),
        "arc3_clr_um": int(facts["arc3_clr_um"]),
        "arc3_pcd": round(float(facts["arc3_pcd"]), 3),
    }


def load_facts():
    with open(FACTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def build(facts=None):
    v = values(facts or load_facts())
    out = []
    for sid, act_id, t0, t1, tpl in TEMPLATE:
        sub = tpl.format(**v)
        spoken = tpl.format(**{k: cn_num(x) for k, x in v.items()}).replace("|", "")
        out.append((sid, act_id, t0, t1, sub.split("|"), spoken))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for sid, act_id, t0, t1, sub, spoken in build():
        lens = [len(ln) for ln in sub]
        print(f"[{sid}|{act_id}] {t0:5.2f}-{t1:5.2f}s  SUB({lens}): {' / '.join(sub)}")
        print(f"{'':26s}TTS: {spoken}")

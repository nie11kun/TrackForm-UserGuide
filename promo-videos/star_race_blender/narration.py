"""Brand-New High-Torque EV Fixed-Joint Elliptical-Track Star Race
(Phi68.4 x 26.6, bore Phi30.6, ball Phi22.225, PCD Phi70.0, 38 deg oblique cutter)
narration & subtitle script.

All numeric values come dynamically from facts.json.
Subtitles use Arabic numerals; TTS spoken text uses natural Chinese numerals.
'|' marks subtitle line breaks (removed for TTS).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FACTS_FILE = os.path.join(HERE, "facts.json")

TTS_VOICE = "zh-CN-XiaoxiaoNeural"
TTS_RATE = -2
TTS_RATE_MAX = 8
TTS_PITCH = "+0Hz"

# Total video duration: 66.5 s @ 30fps = 1,995 frames
TOTAL_DURATION = 66.5
FPS = 30

# (id, start_s, deadline_s, template)
# Hook: "铣球笼星形套，刀做大到13.08不废了？"
TEMPLATE = [
    ("s01", 0.15, 3.35, "铣球笼星形套，|刀做大到{opt_R_2d}不废了？"),
    ("s02", 3.45, 7.10, "照抄球径槽底，|超差{naive_grv_int}微米卡死！"),
    # 7.20 - 7.50 s strict dead-silence break -> 7.50 s title slam "38° 成型刀设计 / 做大 1.97 mm 反而准"
    ("s03", 7.60, 9.40, "38度刀咋反推？"),
    ("s04", 9.55, 12.20, "星形套外球{sphere_1d}，|六条弧槽。"),
    ("s05", 12.30, 15.55, "配{ball_2d}钢球，|节圆{pcd_1d}。"),
    ("s06", 15.70, 19.20, "先垂直剖开弧槽，|提取标准椭圆截面。"),
    ("s07", 19.50, 24.00, "钢球44度斜压接触，|槽底留{opt_clr_um}微米油隙。"),
    ("s08", 24.80, 29.20, "第二步，铣刀倾斜38度，|沿弧槽切入星形套。"),
    ("s09", 29.50, 34.20, "空间贴合区拉成弯弧，|在刀盘上跨宽{contact_span_1d}毫米！"),
    ("s10", 34.70, 38.05, "拿球刀硬切？|飙到{naive_ball_int}微米！"),
    ("s11", 38.20, 41.60, "照抄槽底半径？|超差{naive_grv_int}微米！"),
    ("s12", 41.80, 45.70, "反推38度大圆弧，|半径{opt_R_2d}，圆心内偏！"),
    ("s13", 46.30, 50.20, "第三步，六刃大圆弧刀，|刀身{opt_cyl_1d}配刚性柄。"),
    ("s14", 50.60, 54.80, "38度自下而上精铣，|一刀切出镜面槽。"),
    # 55.0 - 57.0 s dramatic slow-motion macro cutting teeth
    ("s15", 57.20, 60.60, "装球模拟复检，|误差仅{opt_dev_1d}微米！"),
    ("s16", 60.75, 62.95, "做大{r_diff_2d}毫米反而准。"),
    ("s17", 63.00, 66.30, "专注球道刀型，|扣1钟形壳，扣2斜球道！"),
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
        "rb_2d": float(facts["rb_2d"]),
        "opt_R_2d": float(facts["opt_R_2d"]),
        "naive_ball_int": int(facts["naive_ball_int"]),
        "naive_grv_int": int(facts["naive_grv_int"]),
        "sphere_1d": float(facts["sphere_1d"]),
        "ball_2d": float(facts["ball_2d"]),
        "pcd_1d": float(facts["pcd_1d"]),
        "opt_clr_um": int(facts["opt_clr_um"]),
        "contact_span_1d": float(facts["contact_span_1d"]),
        "opt_cyl_1d": float(facts["opt_cyl_1d"]),
        "opt_dev_1d": float(facts["opt_dev_1d"]),
        "r_diff_2d": float(facts["r_diff_2d"]),
    }


def load_facts():
    with open(FACTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def build(facts=None):
    v = values(facts or load_facts())
    out = []
    for sid, t0, t1, tpl in TEMPLATE:
        sub = tpl.format(**v)
        spoken = tpl.format(**{k: cn_num(x) for k, x in v.items()}).replace("|", "")
        out.append((sid, t0, t1, sub.split("|"), spoken))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for sid, t0, t1, sub, spoken in build():
        print(f"[{sid}] {t0:5.2f}-{t1:5.2f}s  SUB: {' / '.join(sub)}")
        print(f"{'':22s}TTS: {spoken}")

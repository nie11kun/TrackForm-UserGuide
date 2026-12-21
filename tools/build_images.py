"""自动生成 TrackForm 用户手册全套高清配图（面向终端用户）。

包含：
1. 封面图 cover.jpg / cover_small.jpg
2. 全部 37 张参数定义与红色高亮示意图（直接调用 trackform.tipfig）
3. 8 组关键参数调整前后对比图（Before vs After）
4. 右侧 6 大图形页签高清标准图与局部放大/工具栏操作图
5. 真实导出 DXF 文件（tool_profile.dxf, arc_tool.dxf, part_section.dxf）的 CAD 预览渲染图
6. 界面布局导览图、悬停提示卡片实景图、截面模式切换图、状态栏与结果面板正常/报警对比图、菜单与案例汇总图
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# 引入 TrackForm 项目源码路径
TRACKFORM_ROOT = r"C:\Users\Marco Nie\Development\WorkProgram\TrackForm"
GUIDE_ROOT = r"C:\Users\Marco Nie\Development\WorkProgram\TrackForm-UserGuide"
sys.path.insert(0, TRACKFORM_ROOT)

from trackform import __version__, gl3d, tipfig
from trackform.arc_tool import (
    evaluate_arc, fit_arc, fit_arc_chain, fit_arcs, optimize_arc,
    round_arc, seat_ball, table1_check, table1_constants, table2_from_equation,
)
from trackform.dxf_export import export_arc_dxf, export_dxf, export_part_dxf
from trackform.envelope import arc_r, compute_profile, phi_range, tool_frame, verify_groove
from trackform.geometry import (
    ARC_FIT, AUDIT_GOALS, BASIC_END, PCD_PLANES, Params, SECTION_TYPES, SOLVE_MODES, TABLE_BASIS, TILT_SIDES,
)
from trackform.plots import PlotsMixin
from trackform.scene3d import REF_TRACK, TRACK, build_scene
from trackform.styles import S
from trackform.track import WORKPIECE, WORKPIECES
from trackform.view3d import AZIM0, ELEV0, KIND_COLORS, base_colors, tool_matrix
from trackform.workshape import part_view, pose_view, workshape

_REV_MAP = {
    "workpiece": {v: k for k, v in WORKPIECES.items()},
    "pcd_plane": {v: k for k, v in PCD_PLANES.items()},
    "section_type": {v: k for k, v in SECTION_TYPES.items()},
    "solve_mode": {v: k for k, v in SOLVE_MODES.items()},
    "tilt_side": {v: k for k, v in TILT_SIDES.items()},
    "arc_fit": {v: k for k, v in ARC_FIT.items()},
    "audit_goal": {v: k for k, v in AUDIT_GOALS.items()},
    "basic_end": {v: k for k, v in BASIC_END.items()},
    "table_basis": {v: k for k, v in TABLE_BASIS.items()},
}


def load_example_params(json_name: str, **overrides) -> Params:
    path = os.path.join(TRACKFORM_ROOT, "examples", json_name)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    raw = data["params"] if "params" in data and isinstance(data["params"], dict) else data
    p_def = Params()
    kw = {}
    for k, v in raw.items():
        if not hasattr(p_def, k):
            continue
        if k in _REV_MAP and v in _REV_MAP[k]:
            kw[k] = _REV_MAP[k][v]
        elif k == "arc_decimals" and v == "不取整":
            kw[k] = -1
        else:
            ref = getattr(p_def, k)
            if isinstance(ref, int):
                kw[k] = int(float(v))
            elif isinstance(ref, float):
                kw[k] = float(v)
            else:
                kw[k] = str(v)
    if kw.get("points_file") and not os.path.isabs(kw["points_file"]):
        kw["points_file"] = os.path.join(TRACKFORM_ROOT, "examples", kw["points_file"])
    kw.update(overrides)
    return Params(**kw)

matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "Segoe UI Symbol", "SimHei", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False

DPI = 160
HL = "#d62728"
BLUE = "#1f6fd1"
NAVY = "#2f5d8c"
GREEN = "#2e7d32"
ORANGE = "#d97706"
GRAY = "#64748b"


def ensure_dir(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def optimize_png(path: str, smooth_3d: bool = False):
    im = Image.open(path).convert("RGB")
    if smooth_3d:
        im.save(path, "PNG", optimize=True)
    else:
        im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(
            path, "PNG", optimize=True
        )


def save_fig(fig: Figure, path: str, dpi: int = DPI, pad: float = 0.08, smooth_3d: bool = False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    FigureCanvasAgg(fig)
    fig.savefig(path, dpi=dpi, facecolor="white", bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    optimize_png(path, smooth_3d=smooth_3d)
    print(f"  [OK] {os.path.relpath(path, GUIDE_ROOT)}")


class DummyHost(PlotsMixin):
    """复用 TrackForm 的 PlotsMixin 渲染 6 大二维图形页签（与 app.py 最新计算流水线同步）。"""

    def __init__(self, params: Params):
        self.params = params
        self.prof = compute_profile(params)
        ver = verify_groove(self.prof, n_s=101, n_phi=1201, n_t_oc=401, n_phi_oc=601)
        self._ver = ver
        self._gap = ver.gap
        self._ub = ver.bottom_max_under
        sim_y, ug, ud, dev = ver.sim_full
        yn, un = ver.normal_full
        self._sim_y, self._ug, self._ud, self._dev = sim_y, ug, ud, dev
        self._seat = self._sim_seat = seat_ball(yn, un, params.rb, params.allowance)

        dec = params.arc_decimals if params.arc_decimals >= 0 else None
        n_arc = max(1, int(params.arc_count))
        audit = n_arc == 1 and params.arc_fit == "audit"
        chain = fit_arc_chain(self.prof, n_arc) if n_arc > 1 else None
        opt_raw = optimize_arc(self.prof) if audit else None
        tool = (fit_arcs(self.prof, n_arc, dec, chain) if n_arc > 1 else
                round_arc(self.prof, opt_raw, dec) if audit else fit_arc(self.prof, dec))
        self.arc_eval = evaluate_arc(self.prof, tool, params.profile_tol,
                                     params.n_basic, n_y=201, n_phi=1601, flank_only=audit)
        wp = WORKPIECE[params.workpiece]
        if n_arc == 1 and wp.ready:
            raw_tool = opt_raw if audit else fit_arc(self.prof, None)
            ev_t = (evaluate_arc(self.prof, raw_tool, params.profile_tol,
                                 params.n_basic, n_y=201, n_phi=1601, flank_only=audit)
                    if params.table_basis == "fit" and dec is not None else self.arc_eval)
            C = table1_constants(params, ev_t.tool, ev_t.ball_height)
            basic = table2_from_equation(C, params.n_basic) if params.basic_end == "c9" else ev_t.basic
            self.table = dict(C=C, check=table1_check(C, ev_t.basic), basis=TABLE_BASIS[params.table_basis],
                              ev=ev_t, basic=basic, end=BASIC_END[params.basic_end])
        else:
            self.table = dict(C=None, check=float("nan"), basis=TABLE_BASIS[params.table_basis],
                              ev=self.arc_eval, basic=self.arc_eval.basic, end=BASIC_END["edge"])
        self._ws = None
        if not wp.ready:
            shape = workshape(self.prof)
            self._ws = dict(ws=shape, clear=shape.clearance(), part=part_view(shape), pose=pose_view(shape))

        self.figs = {}
        for k in ("tool", "section", "part", "pose", "sim", "arc"):
            if k == "arc":
                figsize = (13.6, 8.8)
            elif k == "sim":
                figsize = (12.2, 7.8)
            elif k == "tool":
                figsize = (10.2, 7.6)
            else:
                figsize = (9.8, 7.2)
            f = Figure(figsize=figsize, dpi=DPI)
            c = FigureCanvasAgg(f)
            self.figs[k] = (f, c)

    @staticmethod
    def _draw(canvas):
        canvas.draw()

    def render_all(self):
        self._plot_tool()
        self._plot_section()
        self._plot_part()
        self._plot_pose()
        self._plot_sim(self._sim_y, self._ug, self._ud, self._dev)
        self._plot_arc()


# =============================================================================
# 1. 生成封面图 cover.jpg & cover_small.jpg
# =============================================================================
def build_covers():
    print("=== 1. 生成封面图 ===")
    W, H = 1200, 1600
    img = Image.new("RGB", (W, H), (14, 34, 64))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        r = int(18 + (8 - 18) * t)
        g = int(46 + (22 - 46) * t)
        b = int(88 + (48 - 88) * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    grid_col = (28, 64, 112)
    for x in range(0, W, 60):
        draw.line([(x, 0), (x, H)], fill=grid_col, width=1)
    for y in range(0, H, 60):
        draw.line([(0, y), (W, y)], fill=grid_col, width=1)

    draw.rectangle([0, 0, W, 18], fill=(46, 134, 222))

    icon_path = os.path.join(TRACKFORM_ROOT, "trackform", "resources", "icons", "default", "icon.png")
    icon = Image.open(icon_path).convert("RGBA").resize((460, 460), Image.LANCZOS)
    img.paste(icon, ((W - 460) // 2, 200), icon)

    font_path = r"C:\Windows\Fonts\msyhbd.ttc"
    font_reg = r"C:\Windows\Fonts\msyh.ttc"
    f_title = ImageFont.truetype(font_path, 88)
    f_sub = ImageFont.truetype(font_path, 42)
    f_desc = ImageFont.truetype(font_reg, 30)
    f_foot = ImageFont.truetype(font_reg, 26)

    draw.text((W // 2, 740), "TrackForm", font=f_title, fill=(255, 255, 255), anchor="mm")
    draw.text((W // 2, 835), "等速万向节球道成型刀具设计软件", font=f_sub, fill=(130, 204, 255), anchor="mm")
    draw.line([(W // 2 - 260, 900), (W // 2 + 260, 900)], fill=(68, 138, 208), width=3)
    draw.text((W // 2, 955), "用户操作指南  User Guide", font=f_desc, fill=(220, 235, 250), anchor="mm")

    p = Params()
    prof = compute_profile(p)
    fig = Figure(figsize=(8.0, 3.2), dpi=150)
    FigureCanvasAgg(fig)
    fig.patch.set_alpha(0.0)
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    for ax in (ax1, ax2):
        ax.set_facecolor((0.08, 0.18, 0.34, 0.75))
        for sp in ax.spines.values():
            sp.set_color("#4a7ab5")
        ax.tick_params(colors="#a5c4e8", labelsize=8)
        ax.grid(color="#2c5282", alpha=0.5, ls="--")
    ax1.plot(prof.tip_r, prof.tip_z, "--", color="#cbd5e1", lw=1.6, label="刀尖段最大外形")
    ax1.plot(-prof.tip_r, prof.tip_z, "--", color="#cbd5e1", lw=1.6)
    inner = prof.t <= prof.t_edge + 1e-12
    ax1.plot(prof.r[inner], prof.z[inner], color="#f87171", lw=2.5, label="精确接触段")
    ax1.plot(-prof.r[inner], prof.z[inner], color="#f87171", lw=2.5)
    ext = prof.t > prof.t_edge + 1e-12
    if ext.any():
        re_, ze_ = float(np.interp(prof.t_edge, prof.t, prof.r)), float(np.interp(prof.t_edge, prof.t, prof.z))
        er, ez = np.r_[re_, prof.r[ext]], np.r_[ze_, prof.z[ext]]
        ax1.plot(er, ez, color="#22d3ee", lw=3.0, label="边缘延伸")
        ax1.plot(-er, ez, color="#22d3ee", lw=3.0)
    th = np.linspace(0, 2 * np.pi, 200)
    ax1.plot(p.rb * np.cos(th), p.rb * np.sin(th), "--", color="#94a3b8", lw=0.9)
    ax1.set_aspect("equal")
    ax1.set_title("成型刀具轴截面廓形", color="white", fontsize=11)

    tt = np.linspace(-prof.t_edge, prof.t_edge, 300)
    y, u = prof.section.point(tt)
    ax2.plot(y, u, color="#38bdf8", lw=2.2)
    ax2.plot(p.rb * np.cos(th), p.rb * np.sin(th), "--", color="#fbbf24", lw=1.0)
    ax2.set_aspect("equal")
    ax2.set_ylim(-p.rb - 1.2, 3.0)
    ax2.set_title("球道法向截面与钢球接触", color="white", fontsize=11)
    fig.tight_layout()

    buf_path = os.path.join(tempfile.gettempdir(), "cover_sub.png")
    fig.savefig(buf_path, dpi=150, transparent=True)
    plt.close(fig)
    sub_im = Image.open(buf_path).resize((960, 384), Image.LANCZOS)
    img.paste(sub_im, ((W - 960) // 2, 1030), sub_im)

    draw.text((W // 2, 1490), f"版本 v{__version__}  |  https://trackform-manual.niekun.net",
              font=f_foot, fill=(160, 190, 225), anchor="mm")
    draw.text((W // 2, 1535), "XinCore Studio", font=f_foot, fill=(120, 155, 195), anchor="mm")

    cover_path = os.path.join(GUIDE_ROOT, "cover.jpg")
    cover_sm_path = os.path.join(GUIDE_ROOT, "cover_small.jpg")
    img.save(cover_path, "JPEG", quality=92)
    img.resize((240, 320), Image.LANCZOS).save(cover_sm_path, "JPEG", quality=90)
    print("  [OK] cover.jpg & cover_small.jpg")


# =============================================================================
# 2. 生成全部参数定义示意图（调用 tipfig.render_png，覆盖全部 46 项参数）
# =============================================================================
def build_tipfig_images():
    print("=== 2. 生成全部参数定义示意图 (tipfig) ===")
    ch2_dir = ensure_dir(os.path.join(GUIDE_ROOT, "2_basic_params", "resources"))
    ch3_dir = ensure_dir(os.path.join(GUIDE_ROOT, "3_advanced_params", "resources"))

    basic_keys = [
        "workpiece", "ball_d", "pcd_plane", "pcd", "track_offset", "skew_angle",
        "section_type", "solve_mode", "pressure_angle", "conformity", "clearance",
        "ellipse_a", "ellipse_b", "ellipse_uc", "gothic_r",
        "points_file", "points_tol", "allowance",
        "setting_angle",
        "sphere_d", "width", "sphere_center_h", "mouth_chamfer", "mouth_angle",
    ]
    adv_keys = [
        ("tip_z", "tip_tip_z.png"),
        ("tip_relief", "tip_tip_relief.png"),
        ("tip_relief_len", "tip_tip_relief_len.png"),
        ("extra_extend", "tip_extra_extend.png"),
        ("profile_step", "tip_profile_step.png"),
        ("gauge_length", "tip_gauge_length.png"),
        ("tilt_side", "tip_tilt_side.png"),
        ("bore_d", "tip_bore_d.png"),
        ("n_tracks", "tip_n_tracks.png"),
        ("clearance_min", "tip_clearance_limits.png"),
        ("span_min", "tip_span_limits.png"),
        ("alpha_tol_lo", "tip_alpha_limits.png"),
        ("pcd_tol_lo", "tip_pcd_tol.png"),
        ("profile_tol", "tip_profile_tol.png"),
        ("arc_count", "tip_arc_count.png"),
        ("arc_fit", "tip_arc_fit.png"),
        ("audit_goal", "tip_audit_goal.png"),
        ("arc_decimals", "tip_arc_decimals.png"),
        ("arc_tip_ext", "tip_arc_tip_ext.png"),
        ("n_basic", "tip_n_basic.png"),
        ("basic_end", "tip_basic_end.png"),
        ("table_basis", "tip_table_basis.png"),
    ]

    for k in basic_keys:
        png = tipfig.render_png(k, dpi=180)
        out = os.path.join(ch2_dir, f"tip_{k}.png")
        with open(out, "wb") as f:
            f.write(png)
        optimize_png(out)
        print(f"  [OK] 2_basic_params/resources/tip_{k}.png")

    for k, name in adv_keys:
        png = tipfig.render_png(k, dpi=180)
        out = os.path.join(ch3_dir, name)
        with open(out, "wb") as f:
            f.write(png)
        optimize_png(out)
        print(f"  [OK] 3_advanced_params/resources/{name}")


# =============================================================================
# 3. 生成第 1 章：界面布局解剖图、悬停提示实景图、截面模式切换图、状态栏与快速上手图
# =============================================================================
def build_ch1_images():
    print("=== 3. 生成第 1 章界面导览与交互配图 ===")
    res = ensure_dir(os.path.join(GUIDE_ROOT, "1_getting_started", "resources"))

    # 3.1 主界面六大分区解剖图 (ui_main_annotated.png)
    p = Params()
    host = DummyHost(p)
    host.render_all()
    tab1_fig = host.figs["tool"][0]
    tmp_tab = os.path.join(tempfile.gettempdir(), "tab1_tmp.png")
    tab1_fig.savefig(tmp_tab, dpi=130, facecolor="white")
    tab_im = Image.open(tmp_tab)

    fig = Figure(figsize=(14.5, 9.2), dpi=150)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1450)
    ax.set_ylim(920, 0)
    ax.axis("off")

    ax.add_patch(Rectangle((10, 10), 1430, 900, fc="#f0f2f5", ec="#2f5d8c", lw=2))
    ax.add_patch(Rectangle((10, 10), 1430, 34, fc="#1e293b", ec="none"))
    ax.text(24, 28, f"TrackForm  等速万向节球道成型刀具设计  v{__version__}", color="white", fontsize=11, fontweight="bold", va="center")
    ax.text(1420, 28, "—   □   ×", color="white", fontsize=11, ha="right", va="center")

    # ① 菜单栏
    ax.add_patch(Rectangle((12, 44), 1426, 28, fc="white", ec="#cbd5e1", lw=1))
    ax.text(26, 59, "文件(F)      计算(C)      导出(E)      视图(V)      帮助(H)", color="#1e293b", fontsize=10, va="center")

    # ② 输入参数卡片
    ax.add_patch(Rectangle((18, 78), 345, 418, fc="white", ec="#9fb0c4", lw=1.2))
    ax.add_patch(Rectangle((18, 78), 345, 26, fc="#2f5d8c", ec="none"))
    ax.text(28, 92, "输入参数", color="white", fontsize=10, fontweight="bold", va="center")
    ax.text(190, 114, "基本参数", color="#0f172a", fontsize=9, fontweight="bold", ha="center", va="center")

    groups_preview = [
        ("① 钢球与球道轨迹", [("工件类型", "星形套（固定节）  [v]", ""), ("钢球直径 Dw", "19.844", "mm"), ("PCD 基准面", "球面中心 O  [v]", ""), ("节圆直径 PCD", "62.464", "mm"), ("球道偏移 e", "4.27", "mm")]),
        ("② 球道法向截面", [("截面类型", "椭圆  [v]", ""), ("定义方式", "给定相似度  [v]", ""), ("接触角 α", "42.0", "°"), ("相似度 k", "1.04", ""), ("法向余量", "0.0", "mm")]),
        ("③ 刀具安装", [("切入角 β", "36.0", "°")]),
        ("④ 工件外形", [("外球面直径", "61.113", "mm"), ("工件宽度 W", "23.1", "mm"), ("球心至端面 H", "13.31", "mm")]),
    ]
    yy = 123
    for gtitle, rows in groups_preview:
        h_box = 16 + len(rows) * 18
        ax.add_patch(Rectangle((24, yy), 332, h_box, fc="#f8fafc", ec="#cbd5e1", lw=0.8))
        ax.text(32, yy + 9, gtitle, color="#1f5fa8", fontsize=8.3, fontweight="bold", va="center")
        for idx, (lbl, val, unit) in enumerate(rows):
            ry = yy + 22 + idx * 18
            ax.text(32, ry, lbl, color="#334155", fontsize=8.1, va="center")
            ax.add_patch(Rectangle((146, ry - 7.0), 169, 14, fc="white", ec="#94a3b8", lw=0.7))
            ax.text(152, ry, val, color="#0f172a", fontsize=8.0, va="center")
            ax.text(322, ry, unit, color="#64748b", fontsize=7.8, va="center")
        yy += h_box + 4

    ax.add_patch(Rectangle((24, yy + 2), 332, 23, fc="#e2e8f0", ec="#94a3b8", lw=0.8))
    ax.add_patch(Polygon([(42, yy + 9.5), (42, yy + 17.5), (49, yy + 13.5)], fc="#0f172a", ec="none"))
    ax.text(196, yy + 13.5, "高级参数（刀尖、刀柄、校验范围、圆弧近似、导出）", color="#0f172a", fontsize=8.2, fontweight="bold", ha="center", va="center")

    # ③ 计算与导出卡片
    ax.add_patch(Rectangle((18, 504), 345, 152, fc="white", ec="#9fb0c4", lw=1.2))
    ax.add_patch(Rectangle((18, 504), 345, 26, fc="#2f5d8c", ec="none"))
    ax.text(28, 518, "计算与导出", color="white", fontsize=10, fontweight="bold", va="center")
    ax.add_patch(Rectangle((26, 536), 329, 32, fc="#2e7d32", ec="none"))
    ax.add_patch(Polygon([(142, 546), (142, 558), (152, 552)], fc="white", ec="none"))
    ax.text(198, 552, "   计 算   (F5)", color="white", fontsize=11, fontweight="bold", ha="center", va="center")
    exp_btns = ["刀具 DXF", "刀具点表 CSV", "圆弧刀具 DXF", "星形套截面 DXF", "方程常数（Table 1）", "基本轮廓（Table 2）"]
    for i, btxt in enumerate(exp_btns):
        bx = 26 + (i % 2) * 166
        by = 577 + (i // 2) * 24
        ax.add_patch(Rectangle((bx, by), 161, 21, fc="#f1f5f9", ec="#94a3b8", lw=0.8))
        ax.text(bx + 80, by + 10.5, btxt, color="#1e293b", fontsize=8, ha="center", va="center")

    # ④ 计算结果卡片
    ax.add_patch(Rectangle((18, 664), 345, 238, fc="white", ec="#9fb0c4", lw=1.2))
    ax.add_patch(Rectangle((18, 664), 345, 26, fc="#2f5d8c", ec="none"))
    ax.text(28, 678, "计算结果", color="white", fontsize=10, fontweight="bold", va="center")
    ax.add_patch(Rectangle((306, 667), 53, 20, fc="#3f74ab", ec="none"))
    ax.text(332.5, 677, "展开", color="white", fontsize=8.3, ha="center", va="center")
    res_lines = [
        ("■ 校验结论", "#1f4e79"),
        ("  全部校验通过", "#15803d"),
        ("■ 一、球道截面设计【理论值】", "#1f4e79"),
        ("  工件：星形套（固定节）  截面：椭圆  Rp：31.5225", "#0f172a"),
        ("  接触角 α：42.000°（-2/+2°）  顶隙：0.0287 OK", "#15803d"),
        ("■ 二、精确刀具廓形【理论值】", "#1f4e79"),
        ("  刀头最大直径：20.2768   单调/过切校验 OK", "#15803d"),
        ("■ 三、精确刀具切出的球道【实际值·仿真】", "#1f4e79"),
        ("  全区域覆盖 100.0% 完整   实际接触角：41.996° OK", "#15803d"),
        ("■ 四、圆弧近似刀具：单圆弧，拟合精确廓形", "#1f4e79"),
        ("  R：12.3600  截面偏差：3.75 μm 合格  边缘：2.03 μm", "#15803d"),
        ("  实际顶隙：0.0347 OK  实际接触角：41.893° OK  实际 PCD OK", "#15803d"),
    ]
    for i, (ltxt, col) in enumerate(res_lines):
        ax.text(26, 701 + i * 16.5, ltxt, color=col, fontsize=7.5,
                fontweight="bold" if ltxt.startswith("■") or "全部校验通过" in ltxt else "normal", va="center")

    # ⑤ 右侧图形页签区（7 大页签）
    ax.add_patch(Rectangle((372, 78), 1060, 824, fc="white", ec="#9fb0c4", lw=1.2))
    tab_names = [
        ("精确刀具", 96),
        ("圆弧刀具", 96),
        ("球道截面", 96),
        ("工件剖面", 96),
        ("反向仿真", 96),
        ("加工姿态", 96),
        ("三维演示", 96),
    ]
    tx = 374
    for idx, (tname, tw) in enumerate(tab_names):
        fc = "#1f6fd1" if idx == 0 else "#e4e7eb"
        tc = "white" if idx == 0 else "#334155"
        ax.add_patch(Rectangle((tx, 80), tw, 30, fc=fc, ec="#cbd5e1", lw=0.8))
        ax.text(tx + tw / 2, 95, tname, color=tc, fontsize=8.6, fontweight="bold" if idx == 0 else "normal",
                ha="center", va="center")
        tx += tw + 2

    ax_img = fig.add_axes([0.265, 0.06, 0.71, 0.78])
    ax_img.imshow(tab_im)
    ax_img.axis("off")

    # ⑥ 底部工具栏
    ax.add_patch(Rectangle((374, 868), 1056, 32, fc="#f8fafc", ec="#cbd5e1", lw=0.8))
    ax.text(390, 884, "[主页复位]   [← 后退]   [→ 前进]   [拖拽平移]   [框选放大]   [边距调整]   [保存图片]",
            color="#334155", fontsize=9, va="center")
    ax.text(1415, 884, "x=7.52, y=3.14", color="#64748b", fontsize=8.5, ha="right", va="center")

    badges = [
        ("① 顶部菜单栏", 430, 58, "left"),
        ("② 输入参数区（50 项，含悬停示意图）", 105, 91, "left"),
        ("③ 计算与导出按钮区", 120, 517, "left"),
        ("④ 计算结果区（置顶结论+5分块）", 92, 677, "left"),
        ("⑤ 七大图形页签（Ctrl+1~7，含三维演示）", 1425, 95, "right"),
        ("⑥ 图表缩放/平移/保存工具栏", 1060, 884, "left"),
    ]
    for btxt, bx, by, ha_ in badges:
        ax.text(bx, by, btxt, color="white", fontsize=8.6, fontweight="bold", ha=ha_, va="center",
                bbox=dict(boxstyle="round,pad=0.32", fc=HL, ec="white", lw=1.5))

    save_fig(fig, os.path.join(res, "ui_main_annotated.png"), dpi=150, pad=0.02)

    # 3.2 鼠标悬停图文提示卡片实景图 (ui_hover_tip_demo.png)
    fig = Figure(figsize=(10.5, 5.2), dpi=160)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1050)
    ax.set_ylim(520, 0)
    ax.axis("off")
    ax.add_patch(Rectangle((15, 20), 340, 260, fc="#f8fafc", ec="#2f5d8c", lw=1.5))
    ax.add_patch(Rectangle((15, 20), 340, 28, fc="#2f5d8c", ec="none"))
    ax.text(26, 34, "② 球道法向截面（鼠标悬停参数演示）", color="white", fontsize=10, fontweight="bold", va="center")
    demo_rows = [
        ("截面类型", "椭圆  [v]", "", False),
        ("定义方式", "给定相似度  [v]", "", False),
        ("接触角 α", "42.0", "°", True),
        ("相似度 k", "1.04", "", False),
        ("法向余量", "0.0", "mm", False),
    ]
    for i, (lbl, val, u, active) in enumerate(demo_rows):
        ry = 72 + i * 38
        if active:
            ax.add_patch(Rectangle((20, ry - 15), 330, 30, fc="#fee2e2", ec=HL, lw=1.5))
        ax.text(30, ry, lbl, color=HL if active else "#1e293b", fontsize=10,
                fontweight="bold" if active else "normal", va="center")
        ax.add_patch(Rectangle((145, ry - 11), 165, 22, fc="white", ec=HL if active else "#94a3b8", lw=1.2 if active else 0.8))
        ax.text(154, ry, val, color="#0f172a", fontsize=9.5, va="center")
        ax.text(320, ry, u, color="#64748b", fontsize=9, va="center")
    ax.annotate("鼠标悬停在参数名或输入框上 0.4 秒\n右侧自动弹出图文提示（不遮挡输入）",
                xy=(180, 148), xytext=(35, 340),
                color=HL, fontsize=10, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=HL, lw=2))

    ax.add_patch(Rectangle((370, 15), 660, 490, fc="#ffffe0", ec="#334155", lw=1.2))
    tip_png = os.path.join(GUIDE_ROOT, "2_basic_params", "resources", "tip_pressure_angle.png")
    tip_im = Image.open(tip_png)
    ax_tip = fig.add_axes([0.365, 0.30, 0.60, 0.64])
    ax_tip.imshow(tip_im)
    ax_tip.axis("off")
    tip_text = (
        "【含义】钢球与球道接触点处的法线，与截面对称轴（球道深度方向）的夹角，也叫压力角，单位度。\n"
        "        截面在这一点与钢球相切。\n"
        "【设置】按零件图填写，常见 30°~45°（例如 AC3300-G 为 42°，Nexteer 为 33°）。\n"
        "【影响】接触角越大，接触点越靠近球道边缘，刀具齿形变化越明显。"
    )
    ax.text(385, 380, tip_text, color="#0f172a", fontsize=9.5, va="top", linespacing=1.55)
    save_fig(fig, os.path.join(res, "ui_hover_tip_demo.png"), dpi=160, pad=0.02)

    # 3.3 截面类型与定义方式动态显隐四联对比图 (ui_section_modes_compare.png)
    fig = Figure(figsize=(13.0, 4.2), dpi=160)
    FigureCanvasAgg(fig)
    modes_cfg = [
        ("模式 A：椭圆 / 双圆弧 + 相似度 / 顶隙", "#1f6fd1", [
            ("截面类型", "椭圆 / 双圆弧 [v]", ""),
            ("定义方式", "给定相似度/顶隙 [v]", ""),
            ("接触角 α", "42.0", "°"),
            ("相似度 k / 顶隙 c", "1.04 / 0.0287", ""),
            ("法向余量", "0.0", "mm"),
        ], "适用：图纸给出接触角 α，以及\n相似度 k 或顶隙 c 之一"),
        ("模式 B：双圆弧 + 给定半径 R", "#2e7d32", [
            ("截面类型", "双圆弧  [v]", ""),
            ("定义方式", "给定半径 R  [v]", ""),
            ("接触角 α", "42.0", "°"),
            ("圆弧半径 R", "10.24", "mm"),
            ("法向余量", "0.0", "mm"),
        ], "适用：双圆弧图纸直接给出接触角 α\n和两段圆弧半径 R（如 AC10000）"),
        ("模式 C：椭圆 + 给定半轴", "#9333ea", [
            ("截面类型", "椭圆  [v]", ""),
            ("定义方式", "给定半轴  [v]", ""),
            ("半轴 a（横向）", "10.18", "mm"),
            ("半轴 b（径向）", "10.64", "mm"),
            ("中心高 uc", "0.69", "mm"),
        ], "适用：椭圆图纸直接标出长短半轴 a、b\n与椭圆中心位置 uc"),
        ("模式 D：点表(CSV) 截面", "#d97706", [
            ("截面类型", "点表(CSV)  [v]", ""),
            ("顶隙 c", "0.0101", "mm"),
            ("点表文件", "Nexteer_...csv", "…"),
            ("点表精度", "1e-05", "mm"),
            ("法向余量", "0.0", "mm"),
        ], "适用：图纸给出截面坐标点表（Table 2），\n导入 CSV 并自动检查曲率质量"),
    ]
    for idx, (mtitle, col, rows, note) in enumerate(modes_cfg):
        ax = fig.add_axes([0.01 + idx * 0.248, 0.03, 0.238, 0.92])
        ax.set_xlim(0, 240)
        ax.set_ylim(320, 0)
        ax.axis("off")
        ax.add_patch(Rectangle((2, 2), 236, 314, fc="#f8fafc", ec=col, lw=1.5))
        ax.add_patch(Rectangle((2, 2), 236, 30, fc=col, ec="none"))
        ax.text(120, 17, mtitle, color="white", fontsize=8.4, fontweight="bold", ha="center", va="center")
        for r_i, (lbl, val, u) in enumerate(rows):
            ry = 52 + r_i * 34
            ax.text(10, ry, lbl, color="#1e293b", fontsize=8.2, va="center")
            ax.add_patch(Rectangle((102, ry - 11), 104, 22, fc="white", ec="#94a3b8", lw=0.8))
            ax.text(107, ry, val, color="#0f172a", fontsize=8.0, va="center")
            if u == "…":
                ax.add_patch(Rectangle((210, ry - 11), 22, 22, fc="#e2e8f0", ec="#64748b", lw=0.8))
                ax.text(221, ry, "…", color="#0f172a", fontsize=9, ha="center", va="center")
            else:
                ax.text(210, ry, u, color="#64748b", fontsize=8, va="center")
        ax.text(120, 275, note, color=col, fontsize=8, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=col, lw=0.8))
    save_fig(fig, os.path.join(res, "ui_section_modes_compare.png"), dpi=160, pad=0.02)

    # 3.4 计算交互与状态反馈四种典型状态对比图 (ui_status_states.png)
    fig = Figure(figsize=(10.5, 3.0), dpi=160)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1050)
    ax.set_ylim(300, 0)
    ax.axis("off")
    states = [
        ("① 启动就绪 / 载入参数后（待计算提示）",
         "已载入参数：AC10000_星形套_参数.json  →  请点击“计算”（F5）重新计算", "#1f4e79", "#f0f9ff",
         "启动或载入参数/示例后不自动计算：清空旧图并提示点击【计算 (F5)】，防止误导出旧结果"),
        ("② 后台计算进行中（图形区暗色遮罩 + 旋转进度环）",
         "[计算中]  正在按审核优化单圆弧（贴合设计截面，约 20~60 秒）…已试算 40 次", "#ffffff", "#334155",
         "计算在后台线程执行，右侧图形区自动盖上半透明暗色遮罩与蓝色旋转圆弧，实时显示当前阶段"),
        ("③ 计算完成且全部合格（结果栏顶部【校验结论】绿字）",
         "■ 校验结论：全部校验通过", "#15803d", "#f0fdf4",
         "所有几何校验、轮廓度偏差及钢球实际落座（顶隙/接触角/跨距/PCD）均合格，可放心导出"),
        ("④ 存在超差或异常项（结果栏顶部【校验结论】红字汇总）",
         "■ 校验结论：共 2 项需要注意（下方各小节中同样标红）", "#c42b1c", "#fef2f2",
         "所有不合格项自动汇总到结果栏最顶部；若未重算或有红字时点击导出，均会弹窗提醒确认"),
    ]
    for i, (stitle, stxt, scol, sbg, desc) in enumerate(states):
        y0 = 12 + i * 70
        ax.add_patch(Rectangle((15, y0), 1020, 60, fc="#f8fafc", ec="#cbd5e1", lw=1))
        ax.text(28, y0 + 19, stitle, color="#1e293b", fontsize=9.3, fontweight="bold", va="center")
        ax.text(28, y0 + 42, desc, color="#64748b", fontsize=8.3, va="center")
        ax.add_patch(Rectangle((575, y0 + 12), 445, 36, fc=sbg, ec="#94a3b8", lw=1))
        ax.text(588, y0 + 30, stxt, color=scol, fontsize=8.3, fontweight="bold", va="center")
    save_fig(fig, os.path.join(res, "ui_status_states.png"), dpi=160, pad=0.02)

    # 3.5 三分钟快速上手四步流程图 (quickstart_flow.png)
    fig = Figure(figsize=(11.0, 2.3), dpi=160)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1100)
    ax.set_ylim(230, 0)
    ax.axis("off")
    steps = [
        ("第一步：输入或载入参数", "在左侧按图纸填写基本参数\n或【文件 → 载入示例参数】", "#1f6fd1"),
        ("第二步：点击计算 (F5)", "点击绿色【计算 (F5)】按钮\n完成廓形、落座仿真与三维模型", "#2e7d32"),
        ("第三步：核对结果与图形", "查看左下结果栏绿色 OK / 合格\n切换右侧 7 个页签审阅图文与 3D", "#9333ea"),
        ("第四步：导出 DXF / CSV", "点击导出按钮输出刀具 DXF、\n圆弧刀具 DXF 或点表 CSV", "#d97706"),
    ]
    for i, (st, sd, col) in enumerate(steps):
        x0 = 20 + i * 272
        ax.add_patch(FancyBboxPatch((x0, 25), 235, 175, boxstyle="round,pad=8", fc="white", ec=col, lw=2))
        ax.add_patch(Rectangle((x0, 25), 235, 42, fc=col, ec="none"))
        ax.text(x0 + 117.5, 46, st, color="white", fontsize=10, fontweight="bold", ha="center", va="center")
        ax.text(x0 + 117.5, 128, sd, color="#1e293b", fontsize=9.2, ha="center", va="center", linespacing=1.6)
        if i < 3:
            ax.annotate("", xy=(x0 + 268, 112), xytext=(x0 + 240, 112),
                        arrowprops=dict(arrowstyle="-|>", color="#64748b", lw=2.2, mutation_scale=16))
    save_fig(fig, os.path.join(res, "quickstart_flow.png"), dpi=160, pad=0.02)


# =============================================================================
# 4. 生成第 2、3 章：8 组关键参数调整前后对比图 (Before vs After)
# =============================================================================
def build_comparison_images():
    print("=== 4. 生成 8 组关键参数调整前后对比图 ===")
    ch2_dir = ensure_dir(os.path.join(GUIDE_ROOT, "2_basic_params", "resources"))
    ch3_dir = ensure_dir(os.path.join(GUIDE_ROOT, "3_advanced_params", "resources"))

    # 4.1 切入角 β 对比 (30° vs 36° vs 42°) -> ch2_dir/cmp_setting_angle.png
    fig = Figure(figsize=(10.5, 4.5), dpi=160)
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    colors = ["#2563eb", "#d62728", "#16a34a"]
    for ang, col in zip((30.0, 36.0, 42.0), colors):
        pr = compute_profile(Params(setting_angle=ang, profile_step=0.03))
        ev = evaluate_arc(pr, fit_arc(pr, 3), n_y=81, n_phi=401)
        lbl = f"β = {ang:g}°（单圆弧 R={ev.tool.R:.3f}, Ø{2*ev.tool.cyl_r:.3f}）"
        ax1.plot(pr.r, pr.z, color=col, lw=2.0, label=lbl)
        ax1.plot(-pr.r, pr.z, color=col, lw=2.0)
        tf = tool_frame(pr.params, 0.0)
        P = tf.P
        shank = P - 38 * tf.d_tip
        ax2.annotate("", (shank[2], shank[0]), (P[2], P[0]),
                     arrowprops=dict(arrowstyle="-|>", color=col, lw=2.0))
        ax2.text(shank[2], shank[0] + 2.5, f"β={ang:g}°", color=col, fontsize=9, fontweight="bold", ha="center")
    p0 = Params()
    th = np.linspace(0, 2 * np.pi, 200)
    ax1.plot(p0.rb * np.cos(th), p0.rb * np.sin(th), "--", color="gray", lw=0.8, label="虚拟钢球")
    ax1.axvline(0, color="gray", ls="-.", lw=0.6)
    ax1.set_aspect("equal")
    ax1.set_title("不同切入角 β 下的精确刀具接触段廓形", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("r 半径 (mm)")
    ax1.set_ylabel("z 沿刀轴 (mm)")
    ax1.legend(fontsize=8, loc="lower center")
    ax1.grid(alpha=0.3)

    ph = np.linspace(-0.4, 0.4, 80)
    ax2.plot(p0.rp * np.sin(ph), p0.rp * np.cos(ph), "k-.", lw=1.0, label="钢球中心轨迹")
    ax2.add_patch(Circle((0, p0.rp), p0.rb, fill=False, ls="--", color="gray"))
    ax2.set_aspect("equal")
    ax2.set_xlim(-18, 42)
    ax2.set_ylim(15, 72)
    ax2.set_title("子午面内刀轴倾角对比（必须与机床实际安装角一致）", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("Z 工件轴线 (mm)")
    ax2.set_ylabel("X 径向 (mm)")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch2_dir, "cmp_setting_angle.png"))

    # 4.2 相似度 k 对比 (1.02 vs 1.04 vs 1.08) -> ch2_dir/cmp_conformity.png
    fig = Figure(figsize=(10.5, 4.3), dpi=160)
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    for k_val, col in zip((1.02, 1.04, 1.08), colors):
        pr = compute_profile(Params(conformity=k_val, profile_step=0.03))
        sec = pr.section
        tt = np.linspace(-0.35, 0.35, 200)
        y, u = sec.point(tt)
        ax1.plot(y, u, color=col, lw=1.8, label=f"k = {k_val:g}（算出顶隙 c = {sec.clearance:.4f} mm）")
        ax2.plot(pr.r, pr.z - p0.rb, color=col, lw=1.8, label=f"k = {k_val:g} 刀具接触段")
    yb = np.linspace(-2.5, 2.5, 200)
    ax1.plot(yb, -np.sqrt(p0.rb**2 - yb**2), "k--", lw=1.0, label="钢球底部")
    ax1.set_xlim(-2.5, 2.5)
    ax1.set_ylim(-p0.rb - 0.08, -p0.rb + 0.15)
    ax1.set_title("球道底局部放大：相似度 k 越大，顶隙 c 越大", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("y 横向 (mm)")
    ax1.set_ylabel("u 深度 (mm)")
    ax1.legend(fontsize=8, loc="upper center")
    ax1.grid(alpha=0.3)

    ax2.set_title("对刀具接触段廓形的影响（k 越大越偏离钢球）", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("r 刀具半径 (mm)")
    ax2.set_ylabel("z - rb (mm)")
    ax2.legend(fontsize=8.5)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch2_dir, "cmp_conformity.png"))

    # 4.3 法向余量 allowance 对比 (0.0 精加工 vs 0.15 留料) -> ch2_dir/cmp_allowance.png
    fig = Figure(figsize=(10.5, 4.3), dpi=160)
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    for alw, col, ls, title_tag in [(0.0, "#1f6fd1", "-", "法向余量 = 0 mm（精加工到位）"),
                                    (0.15, "#d62728", "--", "法向余量 = 0.15 mm（半精加工单边留料）")]:
        pr = compute_profile(Params(allowance=alw, profile_step=0.03))
        tt = np.linspace(-pr.t_edge, pr.t_edge, 300)
        y, u = pr.section.point(tt)
        ax1.plot(y, u, color=col, ls=ls, lw=1.8, label=title_tag)
        ax2.plot(pr.r, pr.z, color=col, ls=ls, lw=1.8, label=f"{title_tag}\n最大直径 Ø{2*pr.r.max():.3f} mm")
    ax1.set_aspect("equal")
    ax1.set_ylim(-p0.rb - 1.0, 2.5)
    ax1.set_title("球道截面对比（余量 > 0 时球道切小、留出磨削量）", fontsize=10, fontweight="bold")
    ax1.set_xlabel("y 横向 (mm)")
    ax1.set_ylabel("u (mm)")
    ax1.legend(fontsize=8, loc="upper center")
    ax1.grid(alpha=0.3)

    ax2.set_aspect("equal")
    ax2.set_title("刀具接触段对比（余量 > 0 时刀具整体内缩变小）", fontsize=10, fontweight="bold")
    ax2.set_xlabel("r 刀具半径 (mm)")
    ax2.set_ylabel("z 沿刀轴 (mm)")
    ax2.legend(fontsize=8, loc="lower left")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch2_dir, "cmp_allowance.png"))

    # 4.4 点表精度 points_tol 对比 (1e-5 正常光顺 vs 0 硬插值) -> ch2_dir/cmp_points_tol.png
    fig = Figure(figsize=(10.5, 4.2), dpi=160)
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    pts_path = os.path.join(TRACKFORM_ROOT, "examples", "Nexteer_34205673_截面点表.csv")
    pr_smooth = compute_profile(Params(ball_d=17.4625, pcd=55.9414, track_offset=0.0, section_type="points",
                                       points_file=pts_path, points_tol=1e-5, clearance=0.0101,
                                       setting_angle=36.0, sphere_d=58.843, width=24.0, sphere_center_h=12.0,
                                       tip_z=5.2378, extra_extend=0.0, profile_step=0.02))
    pr_raw = compute_profile(Params(ball_d=17.4625, pcd=55.9414, track_offset=0.0, section_type="points",
                                    points_file=pts_path, points_tol=0.0, clearance=0.0101,
                                    setting_angle=36.0, sphere_d=58.843, width=24.0, sphere_center_h=12.0,
                                    tip_z=5.2378, extra_extend=0.0, profile_step=0.02))
    ts = np.linspace(0.2, pr_smooth.t_edge * 0.9, 300)
    ax1.plot(ts, pr_raw.section.curvature_radius(ts), color="#94a3b8", lw=1.0, label="点表精度 = 0（不光顺，曲率高频抖动）")
    ax1.plot(ts, pr_smooth.section.curvature_radius(ts), color="#1f6fd1", lw=2.0, label="点表精度 = 1e-5（按 5 位小数光顺，曲率平滑）")
    ax1.set_title("点表截面的曲率半径分布对比", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("截面弧长参数 t (mm)")
    ax1.set_ylabel("截面曲率半径 (mm)")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.3)

    tl = fit_arc(pr_smooth, None)
    ax2.plot(pr_raw.z, (pr_raw.r - tl.radius(pr_raw.z)) * 1000, color="#94a3b8", lw=1.0, label="点表精度 = 0（舍入误差放大为刀形波动）")
    ax2.plot(pr_smooth.z, (pr_smooth.r - tl.radius(pr_smooth.z)) * 1000, color="#d62728", lw=1.8, label="点表精度 = 1e-5（刀形光滑，偏差 < 0.05 μm）")
    ax2.set_title("对计算出的刀具半径精度的影响", fontsize=10.5, fontweight="bold")
    ax2.set_xlabel("z 沿刀轴 (mm)")
    ax2.set_ylabel("刀具半径残差 (μm)")
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch2_dir, "cmp_points_tol.png"))

    # 4.5 刀尖高度三态对比 (9.922 默认 vs 6.200 优化短刀尖 vs 5.500 过低截断) -> ch3_dir/cmp_tip_z_three_states.png
    fig = Figure(figsize=(12.0, 4.2), dpi=160)
    cases_tip = [
        (9.922, "① 默认值：刀尖高度 = 9.922 mm（钢球半径）", "#1f6fd1", "深灰虚线刀尖段较长，切削刃完整 [OK]"),
        (6.200, "② 推荐优化：刀尖高度 = 6.200 mm（高于 6.0205）", "#16a34a", "深灰虚线刀尖段大幅缩短，刀头刚性更好 [OK]"),
        (5.500, "③ 低于接触段最高点：刀尖高度 = 5.500 mm", "#d62728", "截去刀尖侧接触刃 0.52 mm，球道底欠切，软件自动校核实际顶隙"),
    ]
    for i, (tz, ctitle, col, note) in enumerate(cases_tip):
        ax = fig.add_subplot(1, 3, i + 1)
        pr = compute_profile(Params(tip_z=tz, profile_step=0.03))
        ax.plot(pr.tip_r, pr.tip_z, **S["tip_max"], label="刀尖段最大外形（不切削）")
        ax.plot(-pr.tip_r, pr.tip_z, **S["tip_max"])
        ax.fill(np.r_[pr.tip_r, -pr.tip_r[::-1]], np.r_[pr.tip_z, pr.tip_z[::-1]], color=S["tip_max"]["color"], alpha=0.08, lw=0)
        ax.plot(pr.r, pr.z, **S["contact"], label="接触段（切削刃）")
        ax.plot(-pr.r, pr.z, **S["contact"])
        ax.axhline(pr.contact_z_top, color="#d62728", ls=":", lw=1.1, label=f"接触段最高点 z={pr.contact_z_top:.4f}")
        ax.axhline(tz, color=col, ls="--", lw=1.2, label=f"设定刀尖高度 z={tz:g}")
        ax.set_aspect("equal")
        ax.set_xlim(-11, 11)
        ax.set_ylim(-3.2, 11)
        ax.set_title(ctitle, fontsize=9.2, fontweight="bold", color=col)
        ax.text(0, -2.2, note, color=col, fontsize=8, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=0.8))
        ax.legend(fontsize=7.2, loc="center")
        ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch3_dir, "cmp_tip_z_three_states.png"))

    # 4.6 让刀过渡长度对比 -> ch3_dir/cmp_tip_relief_len.png
    fig = Figure(figsize=(10.0, 4.0), dpi=160)
    for i, (rlen, ctitle, col, desc) in enumerate([
        (1.0, "让刀过渡 = 1.0 mm（默认推荐：平滑过渡）", "#16a34a", "让刀量在 1 mm 长度内从 0 平滑增加到 0.05 mm，无台阶、好磨制"),
        (0.0, "让刀过渡 = 0.0 mm（不推荐：突变台阶）", "#d62728", "在接触段最高点处直接向内缩进 0.05 mm，形成尖角台阶，易崩刃"),
    ]):
        ax = fig.add_subplot(1, 2, i + 1)
        pr = compute_profile(Params(tip_relief=0.15, tip_relief_len=rlen, profile_step=0.02))
        zz = np.linspace(pr.z[0] - 0.5, pr.tip_z[-1], 100)
        ax.plot(arc_r(pr.section, pr.params, zz), zz, **S["bottom_limit"], label="球道底约束（蓝点线）")
        ax.plot(pr.r, pr.z, **S["contact"], label="接触段（红实线，切削）")
        ax.plot(pr.tip_r, pr.tip_z, **S["tip_max"], label="刀尖段最大外形（深灰虚线，让刀）")
        ax.plot(pr.r[0], pr.z[0], "o", color=col, ms=6)
        r0, z0 = float(pr.r[0]), float(pr.z[0])
        ax.set_xlim(r0 - 1.5, r0 + 0.9)
        ax.set_ylim(z0 - 0.8, z0 + 2.0)
        ax.set_title(ctitle, fontsize=10, fontweight="bold", color=col)
        ax.text(r0 - 0.3, z0 - 0.55, desc, color=col, fontsize=8, ha="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=0.8))
        ax.set_xlabel("r 半径 (mm) —— 交界处局部放大")
        ax.set_ylabel("z 沿刀轴 (mm)")
        ax.legend(fontsize=8, loc="upper right")
        ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch3_dir, "cmp_tip_relief_len.png"))

    # 4.7 刀柄方向对比 (朝 +Z vs 朝 -Z) -> ch3_dir/cmp_tilt_side_pose.png
    fig = Figure(figsize=(11.0, 4.6), dpi=160)
    for i, (side, stitle) in enumerate([(1, "刀柄方向：朝 +Z（伸向外球面中心偏移侧）"),
                                        (-1, "刀柄方向：朝 -Z（伸向另一端面侧，齿形完全相同）")]):
        ax = fig.add_subplot(1, 2, i + 1)
        h = DummyHost(Params(tilt_side=side, profile_step=0.04))
        p = h.params
        prof = h.prof
        h._draw_workpiece(ax, half=True)
        ph0, ph1 = phi_range(p)
        r, z = prof.full()
        for j, phi in enumerate(np.linspace(ph0, ph1, 3)):
            tf = tool_frame(p, phi)
            d = tf.d_tip
            n = np.array([d[2], 0, -d[0]])
            pts_r = tf.P[None, :] + z[:, None] * d[None, :] + r[:, None] * n[None, :]
            pts_l = tf.P[None, :] + z[:, None] * d[None, :] - r[:, None] * n[None, :]
            col = ["#17becf", "#bcbd22", "#e377c2"][j]
            head = np.vstack([pts_r, pts_l[::-1]])
            ax.fill(head[:, 2], head[:, 0], color=col, alpha=0.35, lw=1, ec=col,
                    label=f"摆角 φ={np.degrees(phi):.1f}°")
            g = tf.P - p.gauge_length * d
            ax.plot([g[2] - 15 * n[2], g[2] + 15 * n[2]], [g[0] - 15 * n[0], g[0] + 15 * n[0]], color=col, lw=2.2)
            ax.plot([tf.P[2], g[2]], [tf.P[0], g[0]], color=col, ls="-.", lw=0.7)
        ax.set_aspect("equal")
        ax.set_title(stitle, fontsize=10, fontweight="bold", color="#1f6fd1" if side == 1 else "#d62728")
        ax.set_xlabel("Z 工件轴线 (mm)")
        ax.set_ylabel("X 径向 (mm)")
        ax.legend(fontsize=8, loc="lower left")
        ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch3_dir, "cmp_tilt_side_pose.png"))

    # 4.8 单圆弧取整位数对比 (3 位小数 vs 1 位小数) -> ch3_dir/cmp_arc_decimals.png
    fig = Figure(figsize=(10.5, 4.2), dpi=160)
    pr = compute_profile(Params())
    for i, (dec, dtitle) in enumerate([(3, "取整位数 = 3（保留到 0.001 mm，默认推荐）"),
                                       (1, "取整位数 = 1（只保留到 0.1 mm，取整误差过大超差）")]):
        ax = fig.add_subplot(1, 2, i + 1)
        ev = evaluate_arc(pr, fit_arc(pr, dec), 0.02, 117, n_y=161, n_phi=1001)
        tl = ev.tool
        ax.plot(ev.ys, ev.dev * 1000, **S["dev"], label="单圆弧刀具切出球道 − 设计截面")
        lim = ev.profile_tol / 2 * 1000
        ax.axhline(lim, color="r", ls="--", lw=1.0, label=f"轮廓度公差带 ±{lim:g} μm")
        ax.axhline(-lim, color="r", ls="--", lw=1.0)
        ax.fill_between(ev.ys, -lim, lim, color="g" if ev.ok else "r", alpha=0.07)
        status = f"最大偏差 {ev.max_dev*1000:.2f} μm  [{'合格' if ev.ok else '超差!'}]"
        ax.set_title(f"{dtitle}\nR={tl.R:g}, 圆心 {tl.rc:+g}/{-tl.zc:+g} → {status}",
                     fontsize=9.5, fontweight="bold", color="#16a34a" if ev.ok else "#d62728")
        ax.set_ylim(-55 if dec == 1 else -15, 55 if dec == 1 else 15)
        ax.set_xlabel("截面横向 y (mm)")
        ax.set_ylabel("法向偏差 (μm)")
        ax.legend(fontsize=8, loc="lower left")
        ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(ch3_dir, "cmp_arc_decimals.png"))


# =============================================================================
# 5. 生成第 4 章：计算结果面板正常/报警解读图 & Table 1 几何对应图
# =============================================================================
def build_ch4_images():
    print("=== 5. 生成第 4 章计算结果面板与 Table 1 图解 ===")
    res = ensure_dir(os.path.join(GUIDE_ROOT, "4_result_panel", "resources"))

    # 5.1 正常计算结果展开窗口带 6 大分区批注图 (result_panel_normal.png)
    fig = Figure(figsize=(12.4, 9.0), dpi=160)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1240)
    ax.set_ylim(900, 0)
    ax.axis("off")

    ax.add_patch(Rectangle((15, 15), 685, 870, fc="white", ec="#2f5d8c", lw=1.8))
    ax.add_patch(Rectangle((15, 15), 685, 30, fc="#1e293b", ec="none"))
    ax.text(28, 30, "计算结果 - TrackForm（独立展开宽窗口：四列对齐表格 + 斑马纹 + 查找 + 复制全部到 Excel）",
            color="white", fontsize=9.5, fontweight="bold", va="center")
    # 顶部查找与复制工具栏
    ax.add_patch(Rectangle((17, 45), 681, 28, fc="#f1f5f9", ec="#cbd5e1", lw=0.8))
    ax.text(26, 59, "查找", color="#1e293b", fontsize=8.2, va="center")
    ax.add_patch(Rectangle((54, 49), 115, 20, fc="white", ec="#94a3b8", lw=0.8))
    ax.text(60, 59, "PCD", color="#334155", fontsize=8.0, va="center")
    ax.add_patch(Rectangle((174, 49), 44, 20, fc="white", ec="#94a3b8", lw=0.8))
    ax.text(196, 59, "下一个", color="#1e293b", fontsize=7.8, ha="center", va="center")
    ax.add_patch(Rectangle((221, 49), 44, 20, fc="white", ec="#94a3b8", lw=0.8))
    ax.text(243, 59, "上一个", color="#1e293b", fontsize=7.8, ha="center", va="center")
    ax.text(274, 59, "2 处", color="#64748b", fontsize=7.8, va="center")
    ax.text(310, 59, "自动刷新；复制全部可直接粘贴到 Excel", color="#64748b", fontsize=7.5, va="center")
    ax.add_patch(Rectangle((628, 49), 64, 20, fc="white", ec="#64748b", lw=0.8))
    ax.text(660, 59, "复制全部", color="#0f172a", fontsize=8.0, ha="center", va="center")

    # 模拟 report.py 的结构化宽窗口表格渲染
    rows_normal = [
        ("head", "■ 校验结论", "", "", ""),
        ("good", "全部校验通过", "", "", ""),
        ("note", "理论值 = 按图纸参数算出的设计值；实际值 = 反向仿真：刀具沿球道运动后实际切出的球道", "", "", ""),
        ("head", "■ 一、球道截面设计【理论值】", "", "", ""),
        ("row", "截面 / 工件类型", "椭圆（给定相似度）", "", "星形套（固定节）"),
        ("row", "钢球中心轨迹半径 Rp", "31.5225", "", "O面 Ø62.464；O'面 Ø63.0450"),
        ("row", "椭圆半轴 a / b / uc", "10.1762 / 10.6436 / +0.6929", "", "距球道底 10.6436"),
        ("row", "接触角 α / 相似度", "42.000° / 1.0400", "", "公差 -2/+2°（40.000~44.000）"),
        ("row", "顶隙 / 接触角跨距", "0.0287 / 13.2782", "OK", "图纸 0.019 ~ 0.04 / 未给范围"),
        ("head", "■ 二、精确刀具廓形【理论值】", "", "", ""),
        ("row", "接触段 r / z（到球道边缘）", "r: 7.9269 ~ 10.1209", "", "z: 0.0310 ~ 6.0205"),
        ("row", "边缘延伸", "0.3 mm", "", "在 z = 0.0310 外继续到 z = -0.1747"),
        ("row", "刀头最大直径 / 刀尖高度", "20.2768 / 9.922", "", "接触段最高点（不截断）6.0205"),
        ("row", "廓形单调 / 过切校验", "是 / 最小间隙 2.37e-07", "OK", "< 0 为过切"),
        ("head", "■ 三、精确刀具切出的球道【实际值·仿真】", "", "", ""),
        ("row", "全区域覆盖（底→工作面）", "100.0%", "完整", "共 201 点（未切到 0 点）"),
        ("row", "最大过切 / 球道底欠切", "0.00e+00 / 0.0000", "OK", "未截断，顶隙区"),
        ("row", "侧面偏差 / 边缘区偏差", "2.40e-05 / 2.74e-05", "OK", "底→侧面→工作面全覆盖"),
        ("sub", "● 钢球放进切出的球道（实际落座）", "", "", ""),
        ("row", "实际顶隙 / 实际接触角", "0.0287 / 41.996°", "OK", "图纸 0.019~0.04 / 40~44°"),
        ("row", "实际 PCD", "62.4640", "OK", "偏差 +0.0 μm；图纸 62.454 ~ 62.474"),
        ("head", "■ 四、圆弧近似刀具：单圆弧，拟合精确廓形（取整到 3 位，磨刀尺寸）", "", "", ""),
        ("row", "圆弧半径 R / 圆心", "R = 12.3600", "", "圆心 径向 -2.1920 / 轴向 +1.0710"),
        ("row", "圆柱直径 / 刀尖直径", "Ø20.3360 / Ø15.7952", "", "刀尖端面 z = 6.0683"),
        ("sub", "● 刃口分段（z 沿刀轴）与刀尖延伸", "", "", ""),
        ("row", "圆弧过渡 / 边缘延伸 / 接触段", "-1.071 ~ -0.175 ~ 0.031 ~ 6.068", "", "刀尖延伸 0.000（最多至 z=11.093）"),
        ("sub", "● 该刀具切出的球道【实际值·仿真】", "", "", ""),
        ("row", "与设计截面 / 边缘区偏差", "3.75 μm / 2.03 μm", "合格", "轮廓度 ±10"),
        ("row", "三维过切校验 最小间隙", "-3.78 μm", "OK", "允许 ≥ -10 μm"),
        ("row", "实际顶隙 / 实际接触角", "0.0347 / 41.893°", "OK", "图纸 0.019~0.04 / 40~44°"),
        ("row", "实际 PCD", "62.4685", "OK", "偏差 +4.5 μm；图纸 62.454 ~ 62.474"),
        ("head", "■ 五、轮廓方程常数 Table 1（拟合值）", "", "", ""),
        ("row", "C1 ~ C5", "2.19160 / -25.50227 / -18.52849", "", "C4 = -19.59946, C5 = 1.07098"),
        ("row", "C6 ~ C10 / 常数自检", "-21.56794 ... 152.76417", "OK", "常数自检 0.10 μm（< 1 μm）"),
    ]
    zebra = 0
    for idx, (kind, c1, c2, c3, c4) in enumerate(rows_normal):
        yy = 86 + idx * 23.2
        if kind == "head":
            zebra = 0
            ax.add_patch(Rectangle((20, yy - 9), 674, 20, fc="#e8eef7", ec="none"))
            ax.text(26, yy + 1, c1, color="#1f4e79", fontsize=8.0, fontweight="bold", va="center")
        elif kind == "sub":
            zebra = 0
            ax.text(26, yy + 1, c1, color="#1f4e79", fontsize=7.8, fontweight="bold", va="center")
        elif kind == "good":
            ax.text(32, yy + 1, c1, color="#15803d", fontsize=8.2, fontweight="bold", va="center")
        elif kind == "note":
            ax.text(28, yy + 1, c1, color="#64748b", fontsize=7.4, va="center")
        else:
            zebra += 1
            if zebra % 2 == 0:
                ax.add_patch(Rectangle((20, yy - 9), 674, 20, fc="#f2f6fb", ec="none"))
            ax.text(28, yy + 1, c1, color="#0f172a", fontsize=7.5, va="center")
            ax.text(225, yy + 1, c2, color="#0f172a", fontsize=7.5, va="center")
            if c3:
                ax.text(392, yy + 1, c3, color="#15803d", fontsize=7.8, fontweight="bold", va="center")
            ax.text(432, yy + 1, c4, color="#555555", fontsize=7.3, va="center")

    brackets = [
        (78, 140, "■ 顶部：校验结论汇总", "自动汇总整份报告的合格状态；若有超差或异常项，\n在此处集中标红列出，一眼看清是否全部通过", "#15803d"),
        (148, 286, "■ 一、球道截面设计【理论值】", "工件类型、理论截面尺寸与 Rp（同时列 O/O' 平面 Ø），\n给出接触角公差带并校验理论顶隙、接触角跨距", "#1f6fd1"),
        (294, 400, "■ 二、精确刀具廓形【理论值】", "含接触段最高点（不截断时），截断但顶隙合格给橙色提醒，\n检验廓形无自交、无过切", "#9333ea"),
        (408, 560, "■ 三、精确刀具切出的球道【实际值·仿真】", "全区域覆盖（底→工作面）、侧面与边缘区偏差，\n校验实际顶隙、实际接触角、跨距、实际 PCD 与刀颈干涉", "#0284c7"),
        (568, 800, "■ 四、圆弧近似刀具与刃口分段/落座审核", "给出圆弧磨刀尺寸、刃口四分段与刀尖延伸量，\n含边缘区偏差、三维过切校验与钢球落座审核", "#d97706"),
        (808, 878, "■ 五、轮廓方程常数 Table 1", "单圆弧刀具对应的客户图纸 Table 1 常数 C1~C10\n及参数方程还原自检（多段圆弧时提示不适用）", "#2f5d8c"),
    ]
    for y1, y2, btitle, bdesc, col in brackets:
        ym = (y1 + y2) / 2
        ax.plot([705, 718, 718, 705], [y1, y1, y2, y2], color=col, lw=1.8)
        ax.add_patch(FancyBboxPatch((728, ym - 30), 495, 60, boxstyle="round,pad=5", fc="#f8fafc", ec=col, lw=1.4))
        ax.text(740, ym - 10, btitle, color=col, fontsize=9.0, fontweight="bold", va="center")
        ax.text(740, ym + 12, bdesc, color="#334155", fontsize=7.9, va="center", linespacing=1.35)

    save_fig(fig, os.path.join(res, "result_panel_normal.png"), dpi=160, pad=0.02)

    # 5.2 异常与红色报警结果面板示例图 (result_panel_warnings.png)
    fig = Figure(figsize=(10.8, 5.8), dpi=160)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1080)
    ax.set_ylim(580, 0)
    ax.axis("off")
    ax.add_patch(Rectangle((15, 15), 1050, 550, fc="white", ec=HL, lw=1.8))
    ax.add_patch(Rectangle((15, 15), 1050, 32, fc=HL, ec="none"))
    ax.text(28, 31, "计算结果面板 —— 顶部【校验结论】红字汇总与常见报警解决办法（有红字时导出会弹窗提醒）",
            color="white", fontsize=9.8, fontweight="bold", va="center")

    warns_demo = [
        ("顶部汇总：■ 校验结论（自动收集下方所有标红项，置顶提示；橙色提醒不计入报错）",
         "共 2 项需要注意（下方各小节中同样标红）\n"
         "  · 四、圆弧近似刀具：与设计截面偏差 292.62 μm  超差!（轮廓度 ±50）\n"
         "  · 四、圆弧近似刀具：三维过切校验 最小间隙 -124.5 μm  过切!（允许 ≥ -50 μm）",
         "作用：无需向下翻找，计算完成后第一眼就能在顶部看到所有超差或异常项及所在分块。", "#fff5f5", "#fca5a5", HL),
        ("橙色提醒（合格但需留意，不计入顶部报错汇总）：刀尖截断但实际顶隙仍合格",
         "提醒：刀尖高度 10.5 低于接触段最高点 30.818，切削刃 z = 10.5 ~ 30.818 一段被截掉（只切球道底窄条）。\n"
         "球道底欠切 0.0070，实际顶隙 0.0769（下限 0.02，余量 0.0569）；钢球接触的侧面不受影响。",
         "说明：如 VL10000A / AC10000 双圆弧截面常见此橙色提醒，实际顶隙合格即可放心使用。", "#fffbeb", "#fcd34d", "#b0560f"),
        ("红色报警 A：全区域覆盖不完整 / 边缘漏切 / 三维过切",
         "有 N 个截面点未切到或偏差超 ±2 mm（底 / 侧面 / 近球面边缘）！\n"
         "近球面/工作面边缘区偏差：偏大! / 超差!   三维过切校验 最小间隙：过切!",
         "解决办法：核对刀尖高度、边缘延伸、切入角与圆弧段数；确认球道边缘是否被完整覆盖。", "#fff5f5", "#fca5a5", HL),
        ("红色报警 B：实际落座超限 / 单圆弧双圆弧不适用 / 刀尖延伸受限",
         "实际接触角 / 实际 PCD 超出范围!   刀尖延伸：未全部做到（受刀尖高度限制）\n"
         "双圆弧截面的刀具有凸转凹的拐点，单圆弧精确拟合做不出：请改用 2~3 段圆弧或“按审核优化”！",
         "解决办法：核对校验范围；单圆弧按审核优化可切“审核范围硬约束/中值”；刀尖延伸受限时调大刀尖高度。", "#fff5f5", "#fca5a5", HL),
    ]
    for i, (wtitle, wred, wfix, bgc, ec_c, tcol) in enumerate(warns_demo):
        y0 = 56 + i * 124
        ax.add_patch(Rectangle((28, y0), 1024, 114, fc=bgc, ec=ec_c, lw=1.1))
        ax.text(40, y0 + 18, wtitle, color="#1e293b", fontsize=9.1, fontweight="bold", va="center")
        ax.text(40, y0 + 54, wred, color=tcol, fontsize=8.0, fontweight="bold", va="center", linespacing=1.35)
        ax.text(40, y0 + 96, wfix, color="#15803d", fontsize=8.3, va="center")
    save_fig(fig, os.path.join(res, "result_panel_warnings.png"), dpi=160, pad=0.02)

    # 5.3 单圆弧近似刀具尺寸标注与 Table 1/2 工程用途对应图 (table1_geometry_map.png)
    fig = Figure(figsize=(11.0, 4.8), dpi=160)
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    p = Params()
    prof = compute_profile(p)
    tool = fit_arc(prof, 3)
    r, z = tool.profile()
    for sg in (1, -1):
        ax1.plot(sg * r, z, **S["arc_tool"], label="单圆弧刀具（圆弧 + 圆柱）" if sg == 1 else None)
    ax1.plot([-tool.tip_r, tool.tip_r], [tool.z_tip] * 2, **S["arc_tool"])
    ax1.axvline(0, color="gray", ls="-.", lw=0.8)
    ax1.axhline(0, color="gray", ls="-.", lw=0.8)
    ax1.plot(0, 0, "k+", ms=9, label="原点（虚拟钢球中心）")
    ax1.plot(tool.rc, tool.zc, "ko", ms=6)
    ax1.annotate(f"圆弧圆心\n径向：{tool.rc:+.4f} mm（负号=交叉到刀轴另一侧）\n轴向：{-tool.zc:+.4f} mm（朝刀柄方向为正）",
                 (tool.rc, tool.zc), (-12.2, tool.zc - 4.2), color=HL, fontsize=8.3, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.25", fc="#fff5f5", ec=HL, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=HL, lw=1.2))
    ax1.annotate(f"圆弧半径 R = {tool.R:.4f} mm",
                 (tool.rc + tool.R * 0.85, tool.zc + tool.R * 0.52), (1.8, 8.2), color="#1f6fd1", fontsize=8.8, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.25", fc="#eff6ff", ec="#1f6fd1", lw=0.8),
                 arrowprops=dict(arrowstyle="->", color="#1f6fd1", lw=1.2))
    ax1.annotate(f"圆柱段直径 Ø = {2*tool.cyl_r:.4f} mm",
                 (tool.cyl_r, tool.zc - 2.0), (1.5, -5.2), color="#16a34a", fontsize=8.8, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.25", fc="#f0fdf4", ec="#16a34a", lw=0.8),
                 arrowprops=dict(arrowstyle="->", color="#16a34a", lw=1.2))
    ax1.set_aspect("equal")
    ax1.set_xlim(-13, 13)
    ax1.set_ylim(-6.5, 10.5)
    ax1.set_title("结果栏“单圆弧近似”各项尺寸在刀具上的位置", fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("r 刀具半径 (mm)")
    ax1.set_ylabel("z 沿刀轴 (mm)，刀尖方向为正")
    ax1.grid(alpha=0.3)

    ax2.axis("off")
    ax2.set_xlim(0, 100)
    ax2.set_ylim(0, 100)
    ax2.add_patch(FancyBboxPatch((3, 4), 94, 90, boxstyle="round,pad=3", fc="#f8fafc", ec="#2f5d8c", lw=1.5))
    ax2.text(50, 90, "第 四、五 分块结果数据的工程应用指南", color="#1f4e79", fontsize=10.8, fontweight="bold", ha="center", va="center")
    cards_info = [
        (63, "#1f6fd1", "① 圆弧近似刀具尺寸（单圆弧 或 2~5 段相切圆弧）",
         "· 直接用于数控工具磨床磨制圆弧成型刀\n"
         "· 点击【圆弧刀具 DXF】可一键导出带真实 ARC 圆弧的加工图"),
        (36, "#16a34a", "② 切出的球道偏差与钢球实际落座审核",
         "· 自动检验圆弧刀切出的球道轮廓偏差，并仿真钢球实际落座\n"
         "· 实际顶隙、实际接触角、实际跨距、实际 PCD 均显示绿色 OK 即可投产"),
        (9, "#9333ea", "③ 轮廓方程常数 Table 1（C1 ~ C10，仅单圆弧）",
         "· 对应客户产品开发图纸上的 Table 1 常数表\n"
         "· 点击【方程常数（Table 1）】与【基本轮廓（Table 2）】直接导出填图"),
    ]
    for y0, col, ctitle, cbody in cards_info:
        ax2.add_patch(FancyBboxPatch((8, y0), 84, 20, boxstyle="round,pad=2", fc="white", ec=col, lw=1.3))
        ax2.text(12, y0 + 15.0, ctitle, color=col, fontsize=9.2, fontweight="bold", va="center")
        ax2.text(12, y0 + 6.2, cbody, color="#334155", fontsize=8.3, va="center", linespacing=1.45)
    fig.tight_layout()
    save_fig(fig, os.path.join(res, "table1_geometry_map.png"))


# =============================================================================
# 6. 生成第 5 章：右侧 7 大图形页签高清图（含三维演示 GPU 截图、外圈示意外形与工具栏）
# =============================================================================
def _render_scene_gl(r_ctx, sc, mode="cut", u=0.55, elev=ELEV0, azim=AZIM0, zoom=1.0,
                     follow=False, spin=0.8, w=1200, h=760) -> Image.Image:
    """用 TrackForm 的 OpenGL 3.3 离屏渲染器生成平滑着色的三维场景图像。"""
    from trackform.scene3d import ball_centers, tool_pose

    w_mesh = sc.work
    gid4 = w_mesh.gid.reshape(-1, 4)
    m = int(w_mesh.gid.max()) + 1
    dyn = w_mesh.dyn
    stat = np.setdiff1d(np.arange(len(w_mesh.cut)), dyn)
    stat_sums = gl3d.normal_sums(w_mesh.cut[stat], gid4[stat], m)
    sums = stat_sums + gl3d.normal_sums(w_mesh.cut[dyn], gid4[dyn], m)
    r_ctx.set_mesh(
        "work_static",
        gl3d.interleave(w_mesh.cut[stat], gl3d.corner_normals(w_mesh.cut[stat], gid4[stat], sums),
                        base_colors(w_mesh.kind[stat], w_mesh.mix[stat])),
    )
    r_ctx.set_mesh(
        "tool",
        gl3d.interleave(sc.tool.quads, gl3d.smooth_normals(sc.tool.quads, sc.tool.gid), KIND_COLORS[sc.tool.kind]),
    )
    r_ctx.set_mesh(
        "ball",
        gl3d.interleave(sc.ball.quads, gl3d.smooth_normals(sc.ball.quads, sc.ball.gid), KIND_COLORS[sc.ball.kind]),
    )

    c, half_ext = sc.extent_work if (mode == "ball" and sc.extent_work) else sc.extent
    target = np.asarray(c, float)
    draws = [("work_static", None), ("work_dyn", None)]

    if mode == "cut":
        s = sc.s_cut[0] + u * (sc.s_cut[1] - sc.s_cut[0])
        V = w_mesh.at(s, dyn)
        g4 = gid4[dyn]
        dsums = stat_sums + gl3d.normal_sums(V, g4, m)
        mix = w_mesh.mix[dyn] * np.where(w_mesh.kind[dyn] == REF_TRACK, w_mesh.face_frac(s, dyn), 1.0)
        r_ctx.set_mesh(
            "work_dyn",
            gl3d.interleave(V, gl3d.corner_normals(V, g4, dsums), base_colors(w_mesh.kind[dyn], mix)),
        )
        draws.append(("tool", tool_matrix(sc, s, spin)))
        if follow:
            target = tool_pose(sc.path, sc.p, s)[0]
            if sc.ws.wp.inner:
                en, el, et, _ = sc.path.axes(np.asarray(0.5 * (sc.ws.s0 + sc.ws.s1)))
                opening = sc.ws.wp.side * en
                ahead = -float(np.sign(sc.p.tilt_side or 1))
                up = np.array([0.0, 1.0, 0.0])
                lat = -el if float(el @ up) >= 0 else el
                eye = opening + 0.45 * ahead * et + 0.6 * lat + 0.3 * up
                eye /= np.linalg.norm(eye)
                pp = np.roll(eye, 1)
                elev = float(np.degrees(np.arcsin(np.clip(pp[2], -1, 1))))
                azim = float(np.degrees(np.arctan2(pp[1], pp[0])))
    else:
        sk = sc.ball_s_at(u, 1)
        V = w_mesh.cut[dyn]
        g4 = gid4[dyn]
        dsums = stat_sums + gl3d.normal_sums(V, g4, m)
        kind = np.where(w_mesh.kind[dyn] == REF_TRACK, TRACK, w_mesh.kind[dyn])
        r_ctx.set_mesh(
            "work_dyn",
            gl3d.interleave(V, gl3d.corner_normals(V, g4, dsums), base_colors(kind, w_mesh.mix[dyn])),
        )
        for center in sc.visible_balls(sk):
            T = np.eye(4)
            T[:3, 3] = center
            draws.append(("ball", T))
        if follow:
            target = ball_centers(sc.path, sk, sc.n_tracks, sc.alternate)[0]

    r_ctx.draw(w, h, target, float(half_ext) / zoom, elev, azim, draws)
    return Image.frombuffer("RGBA", (w, h), r_ctx.read(), "raw", "RGBA", 0, -1).convert("RGB")


def build_ch5_images():
    print("=== 6. 生成第 5 章 7 大图形页签高清图（含三维演示） ===")
    res = ensure_dir(os.path.join(GUIDE_ROOT, "5_tabs_charts", "resources"))
    host = DummyHost(Params())
    host.render_all()
    save_fig(host.figs["tool"][0], os.path.join(res, "tab1_tool.png"))
    save_fig(host.figs["section"][0], os.path.join(res, "tab2_section_ellipse.png"))
    save_fig(host.figs["part"][0], os.path.join(res, "tab3_part.png"))
    save_fig(host.figs["pose"][0], os.path.join(res, "tab4_pose.png"))
    save_fig(host.figs["sim"][0], os.path.join(res, "tab5_sim.png"))
    save_fig(host.figs["arc"][0], os.path.join(res, "tab6_arc.png"))

    # 双圆弧（给定半径 R，以 AC10000 参数为例）截面页签图 (tab2_section_gothic.png)
    host_goth = DummyHost(load_example_params("AC10000_星形套_参数.json", arc_count=1, arc_fit="fit"))
    host_goth._plot_section()
    save_fig(host_goth.figs["section"][0], os.path.join(res, "tab2_section_gothic.png"))

    # 外圈示意外形工件剖面与加工姿态+刀颈干涉双联图 (tab3_4_workshape_outer.png)
    host_evl = DummyHost(load_example_params("EVL12508M.0F2-1_斜筒形壳_参数.json"))
    host_evl._plot_part()
    host_evl._plot_pose()
    tmp_p = os.path.join(tempfile.gettempdir(), "evl_part_tmp.png")
    tmp_q = os.path.join(tempfile.gettempdir(), "evl_pose_tmp.png")
    host_evl.figs["part"][0].savefig(tmp_p, dpi=150, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    host_evl.figs["pose"][0].savefig(tmp_q, dpi=150, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    im_p, im_q = Image.open(tmp_p), Image.open(tmp_q)
    fig = Figure(figsize=(13.5, 5.4), dpi=160)
    ax_p = fig.add_axes([0.01, 0.02, 0.48, 0.90])
    ax_q = fig.add_axes([0.51, 0.02, 0.48, 0.90])
    ax_p.imshow(im_p); ax_p.axis("off")
    ax_p.set_title("① 外圈轴向剖面示例（斜筒形壳：含盲端刀具收尾与示意杆部）", fontsize=10, fontweight="bold", color="#1f4e79")
    ax_q.imshow(im_q); ax_q.axis("off")
    ax_q.set_title("② 外圈加工姿态与下方“刀颈允许最大直径”干涉校验曲线", fontsize=10, fontweight="bold", color="#1f4e79")
    save_fig(fig, os.path.join(res, "tab3_4_workshape_outer.png"), dpi=150, pad=0.04)

    # Tab 7：三维演示全功能交互解剖图 & 三种演示模式对比图
    print("  [..] 正在用 OpenGL 3.3 渲染三维演示 (Tab 7) 高清截图...")
    ctx = gl3d._standalone_ctx()
    try:
        r_ctx = gl3d.GLRenderer(ctx, samples=4)
        sc_inner_half = build_scene(workshape(host.prof, tool=host.arc_eval.tool), half=True, quality="standard")
        sc_inner_full = build_scene(workshape(host.prof, tool=host.arc_eval.tool), half=False, quality="standard")
        sc_evl_half = build_scene(workshape(host_evl.prof, tool=host_evl.arc_eval.tool), half=True, quality="standard")

        im_main3d = _render_scene_gl(r_ctx, sc_inner_half, mode="cut", u=0.55, elev=22.0, azim=-122.0, zoom=1.15, w=1200, h=700)
        im_follow = _render_scene_gl(r_ctx, sc_inner_full, mode="cut", u=0.52, follow=True, zoom=3.0, w=680, h=520)
        im_balls = _render_scene_gl(r_ctx, sc_inner_full, mode="ball", u=0.35, elev=20.0, azim=-125.0, zoom=1.15, w=680, h=520)
        im_evl3d = _render_scene_gl(r_ctx, sc_evl_half, mode="cut", u=0.72, elev=16.0, azim=-128.0, zoom=1.22, w=680, h=520)
    finally:
        ctx.release()

    # tab7_3d_annotated.png
    fig = Figure(figsize=(12.6, 8.2), dpi=150)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1260)
    ax.set_ylim(820, 0)
    ax.axis("off")
    ax.add_patch(Rectangle((12, 12), 1236, 796, fc="#f8fafc", ec="#2f5d8c", lw=1.8))

    # 上行视图控制栏
    ax.add_patch(Rectangle((14, 14), 1232, 78, fc="#f1f5f9", ec="#cbd5e1", lw=1))
    ax.text(28, 34, "钢球中心在球道有效范围外时此处提示越程", color="#b06000", fontsize=8.4, va="center")
    # 右侧控件：视图 | 视角跟随 | 半剖 | 精度 [标准] | 复位视角
    ax.text(725, 34, "视图", color="#64748b", fontsize=9, va="center")
    ax.add_patch(Rectangle((765, 24), 14, 14, fc="white", ec="#64748b", lw=1))
    ax.text(786, 32, "视角跟随", color="#0f172a", fontsize=9, va="center")
    ax.add_patch(Rectangle((868, 24), 14, 14, fc="#1f6fd1", ec="#1f6fd1", lw=1))
    ax.plot([871, 874, 879], [31, 35, 27], color="white", lw=1.8)
    ax.text(889, 32, "半剖", color="#0f172a", fontsize=9, va="center")
    ax.text(945, 32, "精度", color="#0f172a", fontsize=9, va="center")
    ax.add_patch(Rectangle((982, 21), 76, 22, fc="white", ec="#94a3b8", lw=1))
    ax.text(1020, 32, "标准  [v]", color="#0f172a", fontsize=8.8, ha="center", va="center")
    ax.add_patch(Rectangle((1076, 20), 92, 24, fc="white", ec="#64748b", lw=1))
    ax.text(1122, 32, "复位视角", color="#0f172a", fontsize=9, ha="center", va="center")

    # 下行播放控制栏
    ax.add_patch(Rectangle((24, 54), 92, 28, fc="#1f6fd1", ec="none"))
    ax.add_patch(Polygon([(42, 63), (42, 73), (51, 68)], fc="white", ec="none"))
    ax.text(78, 68, "播放", color="white", fontsize=9.8, fontweight="bold", ha="center", va="center")
    ax.add_patch(Rectangle((124, 55), 32, 26, fc="white", ec="#64748b", lw=1))
    ax.add_patch(Polygon([(144, 63), (144, 73), (135, 68)], fc="#0f172a", ec="none"))
    ax.add_patch(Rectangle((158, 55), 32, 26, fc="white", ec="#64748b", lw=1))
    ax.add_patch(Polygon([(170, 63), (170, 73), (179, 68)], fc="#0f172a", ec="none"))
    # 进度条（含浅绿球道有效长度区间 + 绿色刻度）
    ax.add_patch(Rectangle((204, 63), 680, 10, fc="#d5dae1", ec="none"))
    ax.add_patch(Rectangle((232, 63), 624, 10, fc="#b7e0c0", ec="none"))
    for tkx in (232, 856):
        ax.plot([tkx, tkx], [57, 79], color="#3a9a52", lw=2)
    ax.add_patch(Rectangle((204, 65), 374, 6, fc="#1f6fd1", ec="none"))
    ax.add_patch(Circle((578, 68), 9, fc="white", ec="#1f6fd1", lw=2.2))
    ax.text(900, 68, "刀具  摆角 φ = +4.90°", color="#334155", fontsize=9.0, va="center")
    ax.text(1110, 68, "速度", color="#334155", fontsize=9.0, va="center")
    ax.add_patch(Rectangle((1150, 56), 72, 24, fc="white", ec="#94a3b8", lw=1))
    ax.text(1186, 68, "1×  [v]", color="#0f172a", fontsize=8.8, ha="center", va="center")

    # 3D 渲染画面（同一 Axes 内分层绘制，避免遮挡浮动栏和红色批注）
    ax.imshow(im_main3d, extent=[16, 1244, 754, 94], aspect="auto", zorder=1)

    # 顶部浮空演示内容切换条
    ax.add_patch(Rectangle((490, 106), 140, 34, fc="#1d4f91", ec="#9aa6b4", lw=1.2, zorder=3))
    ax.text(560, 123, "加工过程", color="white", fontsize=10.5, fontweight="bold", ha="center", va="center", zorder=4)
    ax.add_patch(Rectangle((631, 106), 140, 34, fc="#dfe4ea", ec="#9aa6b4", lw=1.2, zorder=3))
    ax.text(701, 123, "钢球运动", color="#2b3440", fontsize=10.5, fontweight="bold", ha="center", va="center", zorder=4)

    # 底部提示文字
    ax.add_patch(Rectangle((14, 756), 1232, 50, fc="#f8fafc", ec="#cbd5e1", lw=0.8, zorder=3))
    ax.text(28, 773, "星形套（固定节）：6 条球道；深蓝为正在加工的参考球道，刀具按圆弧近似刀具（实际磨制的刀具）建模并按其外形逐步切除；刀头红白色带随主轴转动。",
            color="#64748b", fontsize=8.3, va="center", zorder=4)
    ax.text(28, 793, "进度条浅绿段为球道有效长度。左键拖动旋转，右键拖动平移，滚轮缩放，双击复位；GPU 渲染。",
            color="#64748b", fontsize=8.3, va="center", zorder=4)

    # 红色批注说明卡片
    notes3d = [
        ("① 演示模式切换", (560, 140), (95, 165), "在“加工过程”与“钢球运动”\n两种动画模式间一键切换"),
        ("② 视角跟随 / 半剖 / 精度", (880, 44), (885, 145), "视角跟随：放大 3× 紧盯切削前沿\n半剖：剖开工件观察内部球道\n精度：标准（秒出）/ 精细（更光顺）"),
        ("③ 浅绿区间 = 球道有效长度", (578, 77), (95, 290), "蓝色进度条中的浅绿段与两道\n绿刻度标出球道有效行程范围"),
        ("④ 圆弧近似刀具扫掠切除", (690, 410), (885, 555), "刀头红白色带随主轴高速转动，\n参考球道随切深渐变深蓝\n（左键旋转 / 右键平移 / 滚轮缩放）"),
    ]
    for title_n, xy_p, xy_t, body_n in notes3d:
        ax.annotate(f"{title_n}\n{body_n}", xy=xy_p, xytext=xy_t, color="white", fontsize=8.3, zorder=5,
                    bbox=dict(boxstyle="round,pad=0.35", fc="#c42b1c", ec="white", lw=1.2),
                    arrowprops=dict(arrowstyle="->", color="#c42b1c", lw=1.8))

    save_fig(fig, os.path.join(res, "tab7_3d_annotated.png"), dpi=150, pad=0.02, smooth_3d=True)

    # tab7_3d_modes.png
    fig = Figure(figsize=(13.5, 4.4), dpi=150)
    panels3d = [
        (im_follow, "① 加工过程 + 视角跟随（3× 放大切削前沿）"),
        (im_balls, "② 钢球运动演示（6 条球道钢球往复）"),
        (im_evl3d, "③ 外圈半剖演示（斜筒形壳 8 条交替斜球道+盲端）"),
    ]
    for i, (im_p3d, t_3d) in enumerate(panels3d):
        ax_p = fig.add_axes([0.015 + i * 0.33, 0.04, 0.31, 0.84])
        ax_p.imshow(im_p3d)
        ax_p.axis("off")
        ax_p.set_title(t_3d, fontsize=9.8, fontweight="bold", color="#1f4e79", pad=6)
    save_fig(fig, os.path.join(res, "tab7_3d_modes.png"), dpi=150, pad=0.04, smooth_3d=True)

    # 底部工具栏 + 鼠标滚轮缩放/拖拽平移 + 子图右上角单图放大查看示意 (toolbar_annotated.png)
    fig = Figure(figsize=(11.2, 4.6), dpi=160)
    ax1 = fig.add_axes([0.02, 0.56, 0.96, 0.41])
    ax1.set_xlim(0, 1100)
    ax1.set_ylim(165, 0)
    ax1.axis("off")
    ax1.add_patch(Rectangle((10, 12), 1080, 50, fc="#f8fafc", ec="#2f5d8c", lw=1.5))
    tools_info = [
        (25, "[主页复位 Home]", "恢复初始全图视野\n（或左键双击子图）"),
        (185, "[← / → 前后视图]", "回退/重做缩放位置\n（含内嵌放大小窗）"),
        (365, "[拖拽平移 Pan]", "工具栏平移；未选中时\n可直接左键/中键拖动平移"),
        (565, "[框选放大 Zoom]", "拉框局部放大；日常\n可直接用鼠标滚轮缩放"),
        (775, "[边距设置]", "调整图形四周\n留白比例"),
        (935, "[保存图片 Save]", "将当前页签另存为\n高清 PNG / PDF / SVG"),
    ]
    for tx, tname, tdesc in tools_info:
        ax1.add_patch(Rectangle((tx, 20), 140, 34, fc="white", ec="#64748b", lw=1))
        ax1.text(tx + 70, 37, tname, color="#1f4e79", fontsize=8.6, fontweight="bold", ha="center", va="center")
        ax1.annotate(tdesc, xy=(tx + 70, 56), xytext=(tx + 70, 125),
                     color="#0f172a", fontsize=7.9, ha="center", va="center",
                     bbox=dict(boxstyle="round,pad=0.25", fc="#ffffe0", ec="#cbd5e1"),
                     arrowprops=dict(arrowstyle="->", color=HL, lw=1.2))

    ax_l = fig.add_axes([0.06, 0.06, 0.40, 0.44])
    ax_r = fig.add_axes([0.55, 0.06, 0.40, 0.44])
    pr = host.prof
    for a in (ax_l, ax_r):
        a.plot(pr.tip_r, pr.tip_z, **S["tip_max"], label="刀尖段最大外形")
        a.plot(pr.r, pr.z, **S["contact"], label="接触段（切削）")
        zz = np.linspace(pr.z[0] - 0.5, pr.tip_z[-1] + 0.5, 100)
        a.plot(arc_r(pr.section, pr.params, zz), zz, **S["bottom_limit"], label="球道底约束")
        a.grid(alpha=0.3)
    r0, z0 = float(pr.r[0]), float(pr.z[0])
    # 左图模拟子图右上角悬停展开按钮
    ax_l.text(0.97, 0.94, "展开", transform=ax_l.transAxes, color="#1f6fd1", fontsize=8.2, fontweight="bold",
              ha="right", va="top", bbox=dict(boxstyle="round,pad=0.25", fc="#dbe9ff", ec="#1f6fd1", lw=1.2))
    ax_l.annotate("鼠标移到任意子图上，右上角浮现展开按钮\n点击可将该子图单独铺满放大查看（Esc 关闭）",
                  xy=(0.91, 0.90), xycoords="axes fraction", xytext=(-1.2, 8.2), textcoords="data",
                  color="#1f6fd1", fontsize=7.8, fontweight="bold",
                  bbox=dict(boxstyle="round,pad=0.22", fc="#eff6ff", ec="#1f6fd1", lw=0.8),
                  arrowprops=dict(arrowstyle="->", color="#1f6fd1", lw=1.2))
    ax_l.add_patch(Rectangle((r0 - 1.3, z0 - 0.8), 2.2, 2.2, fill=False, ec=HL, lw=1.8, ls="--"))
    ax_l.text(r0 - 4.5, z0 - 2.3, "滚轮以光标为中心缩放 / 左键拖动平移 / 双击复原", color=HL, fontsize=7.8, ha="center", fontweight="bold")
    ax_l.set_xlim(-2, 11)
    ax_l.set_ylim(-3, 11)
    ax_l.set_title("直接滚轮缩放/拖拽平移 & 右上角单图展开按钮", fontsize=9.2, fontweight="bold")

    ax_r.set_xlim(r0 - 1.3, r0 + 0.9)
    ax_r.set_ylim(z0 - 0.8, z0 + 1.4)
    ax_r.plot(r0, z0, "ro", ms=5)
    ax_r.annotate("接触段终点与让刀段平滑相接\n（让刀量 0.05 mm 清晰可见）",
                  (r0, z0), (r0 - 1.15, z0 - 0.55), color=HL, fontsize=8.2,
                  arrowprops=dict(arrowstyle="->", color=HL, lw=1))
    ax_r.set_title("放大后效果：清晰检查接触段与刀尖段交界微米级细节", fontsize=9.2, fontweight="bold", color=HL)
    ax_r.legend(fontsize=7.5, loc="upper right")
    save_fig(fig, os.path.join(res, "toolbar_annotated.png"))


# =============================================================================
# 7. 生成第 6 章：真实 DXF 图纸 CAD 预览图 & CSV 编程基准对比图
# =============================================================================
def render_dxf_to_png(dxf_path: str, png_path: str, title: str):
    doc = ezdxf.readfile(dxf_path)
    if "TIP_MAX" in doc.layers:
        doc.layers.get("TIP_MAX").color = 253
    msp = doc.modelspace()
    fig = plt.figure(figsize=(11.5, 7.2), dpi=160)
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.91])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    Frontend(ctx, out).draw_layout(msp, finalize=True)
    ax.set_facecolor("#181c24")
    fig.patch.set_facecolor("#181c24")
    ax.set_title(title, color="white", fontsize=12, fontweight="bold", pad=10)
    fig.savefig(png_path, dpi=160, facecolor="#181c24", bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    optimize_png(png_path)
    print(f"  [OK] {os.path.relpath(png_path, GUIDE_ROOT)}")


def build_ch6_images():
    print("=== 7. 生成第 6 章 DXF CAD 预览图与 CSV 编程基准图 ===")
    res = ensure_dir(os.path.join(GUIDE_ROOT, "6_exports_data", "resources"))
    host = DummyHost(Params())
    tmp_dir = tempfile.gettempdir()

    dxf1 = os.path.join(tmp_dir, "tool_profile.dxf")
    dxf2 = os.path.join(tmp_dir, "arc_tool.dxf")
    dxf3 = os.path.join(tmp_dir, "part_section.dxf")
    export_dxf(host.prof, dxf1, detail=False, seat=host._sim_seat)
    export_arc_dxf(host.arc_eval, host.prof, dxf2, host.table, detail=False)
    export_part_dxf(host.prof, dxf3, detail=False)

    render_dxf_to_png(dxf1, os.path.join(res, "dxf_tool_preview.png"),
                      "tool_profile.dxf（刀具 DXF）—— 左：精确刀具廓形 + 右半刃口分段色带与引线标注  右：球道截面与参数表")
    render_dxf_to_png(dxf2, os.path.join(res, "dxf_arc_preview.png"),
                      "arc_tool.dxf（圆弧刀具 DXF）—— 视图 ① 完整刀具外形（ARC 圆弧） + 视图 ② 右半刃口四分段色带与延伸范围")
    render_dxf_to_png(dxf3, os.path.join(res, "dxf_part_preview.png"),
                      "part_section.dxf（星形套截面 DXF）—— 过球道轴向剖面 + 剖面线 + 右侧各轮廓引线说明与参数表")

    # CSV 编程坐标基准对比图 (csv_coordinate_bases.png)
    fig = Figure(figsize=(10.5, 4.2), dpi=160)
    ax = fig.add_subplot(111)
    p, prof = host.params, host.prof
    L = p.gauge_length
    ax.plot(prof.tip_z, prof.tip_r, **S["tip_max"], label="刀尖段（不切削，深灰虚线最大允许外形）")
    ax.plot(prof.tip_z, -prof.tip_r, **S["tip_max"])
    ax.plot(prof.z, prof.r, **S["contact"], label="接触段（切削刃，红线必须精确）")
    ax.plot(prof.z, -prof.r, **S["contact"])
    ax.plot([-L, -L], [-14, 14], "k-", lw=3.0, label="HSK 刀柄端面")
    ax.plot([-L, 0], [8, 8], color="#64748b", lw=1.0)
    ax.plot([-L, 0], [-8, -8], color="#64748b", lw=1.0)
    ax.add_patch(Circle((0, 0), p.rb, fill=False, ls="--", color="gray", lw=0.9))
    ax.axvline(0, color="#1f6fd1", ls="-.", lw=1.2)
    ax.axhline(0, color="gray", ls="-.", lw=0.7)

    idx_pt = len(prof.z) // 2
    zp, rp = float(prof.z[idx_pt]), float(prof.r[idx_pt])
    ax.plot(zp, rp, "ro", ms=6)
    ax.annotate("", (zp, 11.5), (0, 11.5), arrowprops=dict(arrowstyle="<|-|>", color="#1f6fd1", lw=1.5))
    ax.text(zp / 2, 12.2, f"z_球心 = {zp:+.3f}", color="#1f6fd1", fontsize=9.5, fontweight="bold", ha="center")

    ax.annotate("", (zp, -11.5), (-L, -11.5), arrowprops=dict(arrowstyle="<|-|>", color=HL, lw=1.5))
    ax.text((zp - L) / 2, -13.5, f"z_端面 = z_球心 + L = {zp + L:.3f} mm（以刀柄端面为编程零点）",
            color=HL, fontsize=9.5, fontweight="bold", ha="center")

    ax.annotate("", (0, -6.0), (-L, -6.0), arrowprops=dict(arrowstyle="<|-|>", color="#334155", lw=1.2))
    ax.text(-L / 2, -5.2, f"球心距 L = {L:g} mm", color="#334155", fontsize=9, ha="center")

    ax.set_aspect("equal")
    ax.set_xlim(-L - 6, 14)
    ax.set_ylim(-16.5, 16.5)
    ax.set_title("刀具点表 CSV 中两个轴向坐标列（z_球心 vs z_端面）的对刀基准关系", fontsize=11, fontweight="bold")
    ax.set_xlabel("沿刀轴方向 z (mm)，刀尖朝右")
    ax.set_ylabel("刀具半径 r (mm)")
    ax.legend(loc="upper left", fontsize=8.5)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(res, "csv_coordinate_bases.png"))


# =============================================================================
# 8. 生成第 7、8、9 章：菜单全景图、四大实战案例汇总图、常见故障排错图
# =============================================================================
def build_ch7_8_9_images():
    print("=== 8. 生成第 7、8、9 章菜单、案例与排错配图 ===")
    res7 = ensure_dir(os.path.join(GUIDE_ROOT, "7_menus_session", "resources"))
    res8 = ensure_dir(os.path.join(GUIDE_ROOT, "8_workflows_cases", "resources"))
    res9 = ensure_dir(os.path.join(GUIDE_ROOT, "9_troubleshooting", "resources"))

    # 8.1 五大下拉菜单全景图 (menus_overview.png)
    fig = Figure(figsize=(12.5, 4.2), dpi=160)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1250)
    ax.set_ylim(420, 0)
    ax.axis("off")
    menus_data = [
        ("文件(F)", [
            ("载入参数…", "Ctrl+O"),
            ("保存参数…", "Ctrl+S"),
            ("载入示例参数", "按工件类型 >"),
            ("恢复默认设置", ""),
            ("---", ""),
            ("退出", "Alt+F4"),
        ]),
        ("计算(C)", [
            ("计算", "F5"),
        ]),
        ("导出(E)", [
            ("刀具 DXF…", ""),
            ("刀具点表 CSV…", ""),
            ("圆弧刀具 DXF…", ""),
            ("星形套截面 DXF…", ""),
            ("---", ""),
            ("轮廓方程常数 CSV（Table 1）…", ""),
            ("基本轮廓 CSV（Table 2）…", ""),
        ]),
        ("视图(V)", [
            ("展开计算结果窗口", ""),
            ("展开 / 折叠高级参数", ""),
            ("---", ""),
            ("精确刀具", "Ctrl+1"),
            ("圆弧刀具", "Ctrl+2"),
            ("球道截面", "Ctrl+3"),
            ("工件剖面", "Ctrl+4"),
            ("反向仿真", "Ctrl+5"),
            ("加工姿态", "Ctrl+6"),
            ("三维演示", "Ctrl+7"),
        ]),
        ("帮助(H)", [
            ("用户操作手册（在线）", ""),
            ("---", ""),
            ("打开示例目录", ""),
            ("打开数据文件夹（上次设置、参数、导出）", ""),
            ("---", ""),
            ("关于 TrackForm", ""),
        ]),
    ]
    xs = [15, 235, 385, 675, 935]
    ws = [208, 138, 275, 245, 300]
    for (mtitle, mitems), x0, w in zip(menus_data, xs, ws):
        ax.add_patch(Rectangle((x0, 15), w, 30, fc="#2f5d8c", ec="#1e293b", lw=1))
        ax.text(x0 + 14, 30, mtitle, color="white", fontsize=10, fontweight="bold", va="center")
        h_menu = 14 + len(mitems) * 32
        ax.add_patch(Rectangle((x0, 45), w, h_menu, fc="white", ec="#94a3b8", lw=1.2))
        for idx, (ilbl, iacc) in enumerate(mitems):
            iy = 65 + idx * 32
            if ilbl == "---":
                ax.plot([x0 + 8, x0 + w - 8], [iy, iy], color="#cbd5e1", lw=1)
            else:
                ax.text(x0 + 12, iy, ilbl, color="#0f172a", fontsize=8.5, va="center")
                if iacc:
                    ax.text(x0 + w - 10, iy, iacc, color="#1f6fd1", fontsize=8.0, fontweight="bold", ha="right", va="center")
    save_fig(fig, os.path.join(res7, "menus_overview.png"), dpi=160, pad=0.02)

    # 8.2 案例二：Nexteer 34205673 点表导入与单圆弧拟合验证图
    h_nex = DummyHost(load_example_params("Nexteer_34205673_星形套_参数.json"))
    h_nex.render_all()
    save_fig(h_nex.figs["section"][0], os.path.join(res8, "case2_nexteer_section.png"))
    save_fig(h_nex.figs["arc"][0], os.path.join(res8, "case2_nexteer_arc.png"))

    # 8.3 案例三：AC10000 双圆弧（给定半径 R = 10.24 mm）——
    #   (a) 精确刀具廓形 (case3_gothic_tool.png) & 反向仿真落座 (case3_gothic_sim.png)
    #   (b) 3 段相切圆弧刀具合格图 (case3_gothic_multi_arc.png)
    #   (c) 单圆弧“拟合精确廓形”超差报警图 (case3_gothic_arc_fail.png)
    #   (d) 单圆弧“按审核优化”合格图 (case3_gothic_audit_arc.png)
    h_ac_multi = DummyHost(load_example_params("AC10000_星形套_参数.json", arc_count=3))
    h_ac_multi.render_all()
    save_fig(h_ac_multi.figs["tool"][0], os.path.join(res8, "case3_gothic_tool.png"))
    save_fig(h_ac_multi.figs["sim"][0], os.path.join(res8, "case3_gothic_sim.png"))
    save_fig(h_ac_multi.figs["arc"][0], os.path.join(res8, "case3_gothic_multi_arc.png"))

    # 单圆弧 + 拟合精确廓形（超差对比）
    h_ac_fail = DummyHost(load_example_params("AC10000_星形套_参数.json", arc_count=1, arc_fit="fit"))
    h_ac_fail._plot_arc()
    save_fig(h_ac_fail.figs["arc"][0], os.path.join(res8, "case3_gothic_arc_fail.png"))

    # 单圆弧 + 按审核优化（球道底适应、侧面与落座全部合格）
    print("  [..] 正在生成案例三 AC10000 按审核优化单圆弧对比图...")
    h_ac_audit = DummyHost(load_example_params("AC10000_星形套_参数.json", arc_count=1, arc_fit="audit"))
    h_ac_audit._plot_arc()
    save_fig(h_ac_audit.figs["arc"][0], os.path.join(res8, "case3_gothic_audit_arc.png"))
    ev_aud = h_ac_audit.arc_eval
    tl_aud = ev_aud.tool
    C_aud = h_ac_audit.table["C"]
    print(f"  [AUDIT METRICS] R={tl_aud.R:.4f}, rc={tl_aud.rc:+.4f}, -zc={-tl_aud.zc:+.4f}, "
          f"cylD={2*tl_aud.cyl_r:.4f}, tipD={2*tl_aud.tip_r:.4f}, z_tip={tl_aud.z_tip:.4f}, z_max={tl_aud.z_tip_max:.4f}, "
          f"y_flank={ev_aud.y_flank:.2f}, max_dev={ev_aud.max_dev*1000:.2f}um, "
          f"c={ev_aud.seat.clearance:.4f}, alpha={ev_aud.seat.alpha:.3f}, span={ev_aud.seat.span:.4f}, "
          f"shift={ev_aud.seat.shift*1000:+.1f}um, pcd={h_ac_audit.params.pcd_actual(ev_aud.seat.shift):.4f}, "
          f"C1..10={[f'{C_aud[i]:.5f}' for i in range(1, 11)]}, chk={h_ac_audit.table['check']*1000:.2f}um")

    # 8.3.5 案例五：AC2600i 钟形壳（开口倒角 + O' 基准面）与 VL10000A 斜球道双圆弧
    print("  [..] 正在生成案例五 AC2600i 与 VL10000A 实战配图...")
    h_ac26 = DummyHost(load_example_params("AC2600i_钟形壳_参数.json"))
    h_ac26._plot_part()
    h_ac26._plot_pose()
    tmp_26p = os.path.join(tempfile.gettempdir(), "ac26_part_tmp.png")
    tmp_26q = os.path.join(tempfile.gettempdir(), "ac26_pose_tmp.png")
    h_ac26.figs["part"][0].savefig(tmp_26p, dpi=150, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    h_ac26.figs["pose"][0].savefig(tmp_26q, dpi=150, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    im_26p, im_26q = Image.open(tmp_26p), Image.open(tmp_26q)
    fig = Figure(figsize=(13.6, 5.5), dpi=150)
    ax_p = fig.add_axes([0.01, 0.02, 0.48, 0.90])
    ax_q = fig.add_axes([0.51, 0.02, 0.48, 0.90])
    ax_p.imshow(im_26p); ax_p.axis("off")
    ax_p.set_title("① AC2600i 钟形壳轴向剖面（O' 基准面 B-B Ø57.557 + 7.4×47° 开口倒角）", fontsize=9.6, fontweight="bold", color="#1f4e79")
    ax_q.imshow(im_26q); ax_q.axis("off")
    ax_q.set_title("② AC2600i 加工姿态与刀颈允许直径（β=36°，最窄 Ø19.0 ≥ 刀头 Ø18.78）", fontsize=9.6, fontweight="bold", color="#1f4e79")
    save_fig(fig, os.path.join(res8, "case5_ac2600i_part_pose.png"), dpi=150, pad=0.04)

    h_vl = DummyHost(load_example_params("VL10000A_星型套_参数.json"))
    h_vl._plot_tool()
    h_vl._plot_arc()
    tmp_vlt = os.path.join(tempfile.gettempdir(), "vl_tool_tmp.png")
    tmp_vla = os.path.join(tempfile.gettempdir(), "vl_arc_tmp.png")
    h_vl.figs["tool"][0].savefig(tmp_vlt, dpi=140, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    h_vl.figs["arc"][0].savefig(tmp_vla, dpi=140, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    im_vlt, im_vla = Image.open(tmp_vlt), Image.open(tmp_vla)
    fig = Figure(figsize=(14.0, 5.4), dpi=150)
    ax_t = fig.add_axes([0.01, 0.02, 0.42, 0.90])
    ax_a = fig.add_axes([0.44, 0.02, 0.55, 0.90])
    ax_t.imshow(im_vlt); ax_t.axis("off")
    ax_t.set_title("① VL10000A 精确刀具（tip_z=10.5 截断红点线 + × 标记，顶隙仍合格）", fontsize=9.3, fontweight="bold", color="#1f4e79")
    ax_a.imshow(im_vla); ax_a.axis("off")
    ax_a.set_title("② VL10000A 3 段相切圆弧刀具（偏差 7.08 μm，接触角 41.074° OK）", fontsize=9.3, fontweight="bold", color="#1f4e79")
    save_fig(fig, os.path.join(res8, "case5_vl10000a_tool_arc.png"), dpi=150, pad=0.04)

    # 8.4 第 9 章故障排除：钢球未与截面贴合 vs 干涉 vs 正常贴合三联图 (err_ball_gap_mismatch.png)
    fig = Figure(figsize=(11.5, 3.8), dpi=160)
    p0, sec0, *_ = tipfig._base()
    tt = np.linspace(-1.3, 1.3, 300)
    y0, u0 = sec0.point(tt)
    th = np.linspace(-np.pi, 0, 200)
    configs = [
        (0.0, "① 正常状态：钢球与球道侧面相切贴合", "#16a34a", "最小间隙 ≈ 0，接触角处准确相切 [OK]"),
        (-0.45, "② 报错：钢球未与截面贴合！", "#d62728", "顶隙填得过大或椭圆中心高 uc 偏小，钢球悬空"),
        (0.45, "③ 报错：钢球与截面干涉（截面过窄）！", "#d62728", "顶隙填得过小或椭圆中心高 uc 偏大，钢球卡入壁面"),
    ]
    for i, (du, title_t, col, desc_t) in enumerate(configs):
        ax = fig.add_subplot(1, 3, i + 1)
        ax.plot(y0, u0 + du, "b-", lw=2.0, label="球道截面")
        ax.plot(p0.rb * np.cos(th), p0.rb * np.sin(th), "k--", lw=1.2, label="钢球")
        al = sec0.alpha
        for s in (1, -1):
            ax.plot(s * p0.rb * np.sin(al), -p0.rb * np.cos(al), "o", color=col, ms=6)
        ax.set_aspect("equal")
        ax.set_xlim(-11.5, 11.5)
        ax.set_ylim(-11.8, -1.5)
        ax.set_title(title_t, fontsize=9.5, fontweight="bold", color=col)
        ax.text(0, -2.5, desc_t, color=col, fontsize=8, ha="center",
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=0.8))
        ax.grid(alpha=0.3)
    fig.tight_layout()
    save_fig(fig, os.path.join(res9, "err_ball_gap_mismatch.png"))


def main():
    build_covers()
    build_tipfig_images()
    build_ch1_images()
    build_comparison_images()
    build_ch4_images()
    build_ch5_images()
    build_ch6_images()
    build_ch7_8_9_images()
    print("\n=== 全部配图生成完成！===")


if __name__ == "__main__":
    main()

"""Export single-source real engineering data for a BRAND-NEW ORIGINAL high-torque EV
fixed-joint elliptical-track star race (ZERO overlap with TrackForm/examples/).

Specs (7/8 inch steel ball):
    ball_d=22.225, PCD=70.000, sphere_d=68.400, width=26.6, bore_d=30.600,
    track_offset=4.85, pressure_angle=44.0, conformity=1.035, setting_angle=38.0

World coordinate convention (right-handed, 1 BU = 1 mm):
    M_rot = RotZ(-90 deg) = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]
    p_world = p_tf @ M_rot.T + [0, 0, -ws.z0]
Reference Track #0 faces straight toward -Y (toward the front studio camera).

Run with system python:
    python promo-videos\\star_race_blender\\generate_data_star_race.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import replace

import numpy as np
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__))
TRACKFORM_DIR = r"C:\Users\Marco Nie\Development\WorkProgram\TrackForm"
sys.path.insert(0, TRACKFORM_DIR)

from trackform.geometry import Params
from trackform.envelope import compute_profile, overcut_check, simulate_section, track_point
from trackform.arc_tool import evaluate_arc, fit_arc
from trackform.workshape import workshape
from trackform.scene3d import build_scene, tool_pose, sweep_rays

PARAMS_DICT = {
    "workpiece": "星形套（固定节）",
    "ball_d": "22.225",
    "pcd_plane": "球面中心 O",
    "pcd": "70.000",
    "track_offset": "4.85",
    "skew_angle": "0.0",
    "section_type": "椭圆",
    "solve_mode": "给定相似度",
    "pressure_angle": "44.0",
    "conformity": "1.035",
    "clearance": "0.032",
    "ellipse_a": "11.40",
    "ellipse_b": "11.90",
    "ellipse_uc": "0.75",
    "gothic_r": "11.50",
    "points_file": "",
    "points_tol": "1e-05",
    "allowance": "0.0",
    "setting_angle": "38.0",
    "sphere_d": "68.400",
    "width": "26.6",
    "sphere_center_h": "15.20",
    "mouth_chamfer": "0.0",
    "mouth_angle": "45.0",
    "tip_z": "11.112",
    "tip_relief": "0.05",
    "tip_relief_len": "1.0",
    "extra_extend": "0.3",
    "profile_step": "0.01",
    "gauge_length": "55.0",
    "tilt_side": "朝 +Z",
    "bore_d": "30.600",
    "n_tracks": "6",
    "clearance_min": "0.020",
    "clearance_max": "0.045",
    "span_min": "0.0",
    "span_max": "0.0",
    "alpha_tol_lo": "-2.0",
    "alpha_tol_hi": "2.0",
    "pcd_tol_lo": "-0.012",
    "pcd_tol_hi": "0.012",
    "profile_tol": "0.020",
    "arc_count": "1",
    "arc_fit": "拟合精确廓形",
    "audit_goal": "贴合设计截面",
    "arc_decimals": "3",
    "arc_tip_ext": "0.0",
    "n_basic": "117",
    "basic_end": "球道边缘",
    "table_basis": "拟合值",
}

M_ROT = np.array([
    [0.0, 1.0, 0.0],
    [-1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0],
], dtype=float)


def fit_fixed_on_axis(prof, p, R_try: float, zc_init: float):
    """Fit a naive on-axis (rc = 0) circular cutter of fixed radius R_try to prof."""
    rr, zz = np.asarray(prof.r, float), np.asarray(prof.z, float)
    res = minimize(
        lambda x: float(np.mean((np.hypot(rr, zz - x[0]) - R_try) ** 2)),
        [float(zc_init)],
        method="Nelder-Mead",
    )
    arc_base = fit_arc(prof, 3)
    t_naive = replace(arc_base, R=float(R_try), rc=0.0, zc=float(res.x[0]))
    ev_naive = evaluate_arc(prof, t_naive, p.profile_tol, p.n_basic, n_y=201, n_phi=1401)
    return t_naive, ev_naive


def pack_symmetric_curve(ev, n_half=90):
    ys = np.asarray(ev.ys, float)
    ud = np.asarray(ev.u_des, float)
    ug = np.asarray(ev.u_gen, float)
    dv = np.asarray(ev.dev, float)
    mask = np.isfinite(ys) & np.isfinite(ud) & np.isfinite(ug) & np.isfinite(dv)
    ys, ud, ug, dv = ys[mask], ud[mask], ug[mask], dv[mask]
    idx = np.linspace(0, len(ys) - 1, n_half).astype(int)
    yp, udp, ugp, dvp = ys[idx], ud[idx], ug[idx], dv[idx]
    y_full = np.concatenate([-yp[::-1][:-1], yp])
    ud_full = np.concatenate([udp[::-1][:-1], udp])
    ug_full = np.concatenate([ugp[::-1][:-1], ugp])
    dv_full = np.concatenate([dvp[::-1][:-1], dvp])
    return (
        np.column_stack([y_full, ud_full]),
        np.column_stack([y_full, ug_full]),
        np.column_stack([y_full, dv_full * 1000.0]),
    )


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = Params.from_texts(PARAMS_DICT)
    prof = compute_profile(p)
    _, gap = overcut_check(prof, n_t=401, n_phi=601)
    _, _, _, dev_e, _ = simulate_section(prof, n_y=201, n_phi=1601, normal_points=True)

    # Optimal reversed 38-deg single-arc form cutter
    arc1 = fit_arc(prof, 3)
    ev1 = evaluate_arc(prof, arc1, p.profile_tol, p.n_basic, n_y=201, n_phi=1601)

    # Naive failure #1: on-axis ball-nose cutter R = rb (11.113 mm, rc = 0)
    t_nb, ev_nb = fit_fixed_on_axis(prof, p, p.rb, arc1.zc)
    # Naive failure #2: on-axis groove-conformity radius R = rb * 1.035 (11.501 mm, rc = 0)
    R_grv = round(p.rb * p.conformity, 3)
    t_ng, ev_ng = fit_fixed_on_axis(prof, p, R_grv, arc1.zc)

    # Build full 3D fine scene in TrackForm coords
    ws = workshape(prof, tool=ev1.tool)
    sc = build_scene(ws, half=False, quality="fine")
    work = sc.work

    z_shift = -float(ws.z0)

    def tf_to_world(pts):
        arr = np.asarray(pts, dtype=float)
        out = arr @ M_ROT.T
        out[..., 2] += z_shift
        return out

    # Ordered dense 3D spatial contact curve at s = 0 (Track #0)
    valid = np.isfinite(prof.phi) & (prof.t <= prof.t_edge + 1e-9)
    t_v, phi_v = np.asarray(prof.t[valid], float), np.asarray(prof.phi[valid], float)
    t_dense = np.linspace(0.0, float(t_v[-1]), 200)
    phi_dense = np.interp(t_dense, t_v, phi_v)
    S_pos = np.array([track_point(prof.section, p, float(tv), float(pv))[0] for tv, pv in zip(t_dense, phi_dense)])
    S_neg = np.array([track_point(prof.section, p, float(-tv), float(pv))[0] for tv, pv in zip(t_dense, phi_dense)])
    S_full_tf = np.vstack([S_neg[::-1], S_pos[1:]])
    contact_3d_world = tf_to_world(S_full_tf)
    steps_c = np.linalg.norm(np.diff(contact_3d_world, axis=0), axis=1)
    contact_max_step = float(steps_c.max())
    contact_arc_len = float(steps_c.sum())

    # Contact curve in tool local coordinates at s = 0
    P0_tf, R0_tf = tool_pose(sc.path, sc.p, 0.0)
    contact_3d_local = (S_full_tf - P0_tf) @ R0_tf
    contact_span_y = float(contact_3d_local[:, 1].max() - contact_3d_local[:, 1].min())

    # 3D normal elliptical cross-section curve on Track #0 at s = 0
    t_sec = np.linspace(-float(prof.t_edge), float(prof.t_edge), 181)
    norm_sec_tf = np.array([track_point(prof.section, p, float(tv), 0.0)[0] for tv in t_sec])
    normal_section_3d = tf_to_world(norm_sec_tf)

    # Exact two 44-deg steel-ball contact points at s = 0 on Track #0
    t_arr_h = np.linspace(0.0, float(prof.t_edge), 401)
    pts_half = np.array([prof.section.point(float(tv))[:2] for tv in t_arr_h], dtype=float)
    yy_h, uu_h = pts_half[:, 0], pts_half[:, 1]
    u_bot_sec = float(np.nanmin(ev1.u_gen))
    uc_ball = u_bot_sec + float(ev1.seat.clearance) + p.rb
    ang_h = np.degrees(np.arctan2(np.abs(yy_h), np.maximum(1e-9, uc_ball - uu_h)))
    idx_44 = int(np.argmin(np.abs(ang_h - float(ev1.seat.alpha))))
    t_44 = float(t_arr_h[idx_44])
    bead_pos_tf = track_point(prof.section, p, +t_44, 0.0)[0]
    bead_neg_tf = track_point(prof.section, p, -t_44, 0.0)[0]
    contact_beads_44_world = tf_to_world(np.vstack([bead_neg_tf, bead_pos_tf]))
    ball_center_s0_world = tf_to_world(P0_tf)

    # Tool poses along sc.s_cut (201 samples) in world coordinates
    n_poses = 201
    s0, s1 = float(sc.s_cut[0]), float(sc.s_cut[1])
    s_samples = np.linspace(s0, s1, n_poses)
    tool_P_world = np.zeros((n_poses, 3), dtype=np.float32)
    tool_R_world = np.zeros((n_poses, 3, 3), dtype=np.float32)
    for i, sv in enumerate(s_samples):
        P_t, R_t = tool_pose(sc.path, sc.p, float(sv))
        tool_P_world[i] = tf_to_world(P_t)
        tool_R_world[i] = M_ROT @ R_t

    # Ball centers along phased cycle (201 samples) in world coordinates
    n_bframes = 201
    ball_frames_world = np.zeros((n_bframes, int(sc.n_tracks), 3), dtype=np.float32)
    for i, uv in enumerate(np.linspace(0.0, 1.0, n_bframes)):
        C_t = sc.visible_balls(sc.ball_s_at(float(uv)))
        ball_frames_world[i] = tf_to_world(C_t)

    # Exact 2D profile curves for HUD
    opt_r, opt_z = arc1.profile(241)
    nb_r, nb_z = t_nb.profile(241)
    ng_r, ng_z = t_ng.profile(241)
    std_groove, sim_opt, dev_opt_um = pack_symmetric_curve(ev1)
    _, sim_nb, _ = pack_symmetric_curve(ev_nb)
    _, sim_ng, _ = pack_symmetric_curve(ev_ng)

    # Ball center & 20x loupe target in 2D HUD plot coords (y, u)
    hud_ball_u = float(u_bot_sec + ev1.seat.clearance + p.rb)
    ang_opt = math.radians(float(ev1.seat.alpha))
    loupe_y = float(p.rb * math.sin(ang_opt))
    loupe_u = float(hud_ball_u - p.rb * math.cos(ang_opt))

    work_cut = tf_to_world(work.cut).astype(np.float32)
    work_uncut = tf_to_world(work.uncut).astype(np.float32)
    work_surf = np.asarray(work.surf, dtype=np.int32)
    work_mix = np.asarray(work.mix, dtype=np.float32)
    work_kind = np.asarray(work.kind, dtype=np.int32)
    work_ray = np.asarray(work.ray, dtype=np.int32)
    work_s_key = np.asarray(work.s_key, dtype=np.float32)
    work_frac = np.asarray(work.frac, dtype=np.float32)

    # Reversed progressive sweep (bottom-to-top in EMAG suspended-mandrel orientation)
    work_s_key_rev = np.asarray(work.s_key[::-1].copy(), dtype=np.float32)
    on_dyn = np.nonzero(work.ray >= 0)
    ray_ids = work.ray[on_dyn]
    n_rays = int(work.frac.shape[0])
    vu_ray = np.zeros((n_rays, 3), dtype=float)
    vc_ray = np.zeros((n_rays, 3), dtype=float)
    vu_ray[ray_ids] = work.uncut[on_dyn]
    vc_ray[ray_ids] = work.cut[on_dyn]
    work_frac_rev = np.asarray(
        sweep_rays(ws, vu_ray, vc_ray, work_s_key_rev.astype(float), 64),
        dtype=np.float32,
    )
    assert work_frac_rev.shape == work_frac.shape, f"frac_rev shape mismatch: {work_frac_rev.shape}"
    work_frac_rev[:, -1] = 1.0

    overcut_min = float(np.min(gap))
    exact_sim_um = float(np.nanmax(np.abs(dev_e)) * 1000.0)
    opt_dev_um = float(ev1.max_dev * 1000.0)
    nb_dev_um = float(ev_nb.max_dev * 1000.0)
    ng_dev_um = float(ev_ng.max_dev * 1000.0)
    r_diff = float(arc1.R - p.rb)

    facts = {
        "part_name": "固定节椭圆球道星形套",
        "n_tracks": int(sc.n_tracks),
        "ball_d": round(float(p.ball_d), 3),
        "ball_2d": round(float(p.ball_d), 2),
        "rb": round(float(p.rb), 4),
        "rb_2d": round(float(p.rb), 2),
        "pcd": round(float(p.pcd), 3),
        "pcd_1d": round(float(p.pcd), 1),
        "pcd_2d": round(float(p.pcd), 2),
        "pcd_tol": round(float(p.pcd_tol_hi), 3),
        "pcd_opt": round(float(p.pcd_actual(ev1.seat.shift)), 4),
        "pcd_nb": round(float(p.pcd_actual(ev_nb.seat.shift)), 4),
        "pcd_ng": round(float(p.pcd_actual(ev_ng.seat.shift)), 4),
        "sphere_d": round(float(p.sphere_d), 3),
        "sphere_1d": round(float(p.sphere_d), 1),
        "width": round(float(p.width), 2),
        "bore_d": round(float(p.bore_d), 3),
        "bore_1d": round(float(p.bore_d), 1),
        "setting_angle": round(float(p.setting_angle), 1),
        "setting_int": int(round(p.setting_angle)),
        "pressure_angle": round(float(p.pressure_angle), 1),
        "conformity": round(float(p.conformity), 3),
        "groove_r_equiv": round(float(R_grv), 3),
        "groove_r_2d": round(float(R_grv), 2),
        "opt_R": round(float(arc1.R), 3),
        "opt_R_2d": round(float(arc1.R), 2),
        "opt_rc": round(float(arc1.rc), 3),
        "opt_zc": round(float(arc1.zc), 3),
        "opt_cyl_d": round(float(2.0 * arc1.cyl_r), 3),
        "opt_cyl_1d": round(float(2.0 * arc1.cyl_r), 1),
        "opt_tip_d": round(float(2.0 * arc1.tip_r), 3),
        "opt_tip_z": round(float(p.tip_z), 3),
        "r_diff": round(r_diff, 3),
        "r_diff_2d": round(r_diff, 2),
        "opt_dev_um": round(opt_dev_um, 2),
        "opt_dev_1d": round(opt_dev_um, 1),
        "exact_sim_um": round(exact_sim_um, 3),
        "opt_alpha_deg": round(float(ev1.seat.alpha), 2),
        "opt_clr_mm": round(float(ev1.seat.clearance), 4),
        "opt_clr_um": int(round(ev1.seat.clearance * 1000.0)),
        "naive_ball_R": round(float(p.rb), 3),
        "naive_ball_dev_um": round(nb_dev_um, 2),
        "naive_ball_int": int(round(nb_dev_um)),
        "naive_ball_clr_mm": round(float(ev_nb.seat.clearance), 4),
        "naive_grv_R": round(float(R_grv), 3),
        "naive_grv_dev_um": round(ng_dev_um, 2),
        "naive_grv_int": int(round(ng_dev_um)),
        "naive_grv_clr_mm": round(float(ev_ng.seat.clearance), 4),
        "overcut_min_mm": round(overcut_min, 6),
        "contact_span_mm": round(contact_span_y, 2),
        "contact_span_1d": round(contact_span_y, 1),
        "contact_arc_len_mm": round(contact_arc_len, 2),
        "contact_max_step_mm": round(contact_max_step, 4),
        "ws_z0": round(float(ws.z0), 4),
        "ws_z1": round(float(ws.z1), 4),
        "z_shift": round(z_shift, 4),
        "z_equator": round(z_shift, 4),
        "s_cut_0": round(s0, 6),
        "s_cut_1": round(s1, 6),
        "hud_ball_u": round(hud_ball_u, 4),
        "loupe_y": round(loupe_y, 4),
        "loupe_u": round(loupe_u, 4),
    }

    assert overcut_min >= -1e-5, f"Overcut interference detected: {overcut_min}"
    assert contact_max_step < 0.12, f"Contact curve has jump: {contact_max_step} mm"
    assert ev1.ok and opt_dev_um < 5.0, f"Optimal cutter failed: ok={ev1.ok}, dev={opt_dev_um}"
    assert nb_dev_um > 130.0, f"Naive ball error unexpectedly small: {nb_dev_um}"
    assert ng_dev_um > 160.0, f"Naive groove error unexpectedly small: {ng_dev_um}"
    assert work_cut.shape == work_uncut.shape, "Cut/uncut mesh topology mismatch!"

    with open(os.path.join(HERE, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=2)

    np.savez_compressed(
        os.path.join(HERE, "data.npz"),
        work_cut=work_cut,
        work_uncut=work_uncut,
        work_surf=work_surf,
        work_mix=work_mix,
        work_kind=work_kind,
        work_ray=work_ray,
        work_s_key=work_s_key,
        work_frac=work_frac,
        work_s_key_rev=work_s_key_rev,
        work_frac_rev=work_frac_rev,
        s_samples=s_samples.astype(np.float32),
        tool_P_world=tool_P_world,
        tool_R_world=tool_R_world,
        ball_frames_world=ball_frames_world,
        ball_center_s0_world=ball_center_s0_world.astype(np.float32),
        contact_3d_world=contact_3d_world.astype(np.float32),
        contact_3d_local=contact_3d_local.astype(np.float32),
        normal_section_3d=normal_section_3d.astype(np.float32),
        contact_beads_44_world=contact_beads_44_world.astype(np.float32),
        cutter_opt_r=np.asarray(opt_r, dtype=np.float32),
        cutter_opt_z=np.asarray(opt_z, dtype=np.float32),
        cutter_nb_r=np.asarray(nb_r, dtype=np.float32),
        cutter_nb_z=np.asarray(nb_z, dtype=np.float32),
        cutter_ng_r=np.asarray(ng_r, dtype=np.float32),
        cutter_ng_z=np.asarray(ng_z, dtype=np.float32),
        std_groove=std_groove.astype(np.float32),
        sim_opt=sim_opt.astype(np.float32),
        sim_naive_ball=sim_nb.astype(np.float32),
        sim_naive_groove=sim_ng.astype(np.float32),
        dev_opt_um=dev_opt_um.astype(np.float32),
    )

    print("OK Saved BRAND-NEW facts.json & data.npz")
    print(f"  -> Quads: {len(work_cut)}, contact N={len(contact_3d_world)}, max_step={contact_max_step:.4f} mm, span={contact_span_y:.2f} mm, len={contact_arc_len:.2f} mm")
    print(f"  -> Reversed sweep: shape={work_frac_rev.shape}, start_max={float(work_frac_rev[:,0].max()):.4f}, end_min={float(work_frac_rev[:,-1].min()):.4f}")
    print(f"  -> OPT R={facts['opt_R']} (+{facts['r_diff_2d']} vs rb), rc={facts['opt_rc']}, cyl_d={facts['opt_cyl_d']}, tip_d={facts['opt_tip_d']}, dev={facts['opt_dev_um']} um, alpha={facts['opt_alpha_deg']}°, clr={facts['opt_clr_um']} um, pcd={facts['pcd_opt']}")
    print(f"  -> NAIVE BALL R={facts['naive_ball_R']}: dev={facts['naive_ball_dev_um']} um, clr={facts['naive_ball_clr_mm']}, pcd={facts['pcd_nb']}")
    print(f"  -> NAIVE GRV  R={facts['naive_grv_R']}: dev={facts['naive_grv_dev_um']} um, clr={facts['naive_grv_clr_mm']}, pcd={facts['pcd_ng']}")
    print(f"  -> Beads 44° world:\n{np.round(contact_beads_44_world, 3)}")


if __name__ == "__main__":
    main()

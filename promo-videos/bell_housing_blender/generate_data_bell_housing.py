"""Export single-source real engineering data for a BRAND-NEW ORIGINAL
8-Ball Compact EV Gothic-Arch Fixed CV-Joint Bell Housing
(ball_d=17.462, PCD=68.500, sphere_d=74.400, width=35.0, track_offset=4.10,
Gothic-arch dual-arc pressure_angle=45.0, conformity=1.025, 3-arc G1 tangent cutter,
beta=38 deg vs beta=20 deg blind-end neck-clearance clash).

World coordinate convention (right-handed, det(M_UP)=+1, 1 BU = 1 mm):
    M_UP = [[0, 1, 0], [1, 0, 0], [0, 0, -1]]
    p_world = p_tf @ M_UP.T + [0.0, 0.0, ws.z_right]
- Bell stem base rests cleanly at z_w = 0.0
- Bell mouth opens upward at z_w ≈ 108.53 mm
- half=True cut plane lies on y_w = 0 facing the front -Y camera
- Reference Track #0 runs vertically down the back wall at x_w = 0, y_w ≈ +rp

Run with:
    "C:\\Users\\Marco Nie\\AppData\\Local\\Programs\\Python\\Python314\\python.exe" promo-videos\\bell_housing_blender\\generate_data_bell_housing.py
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TRACKFORM_DIR = r"C:\Users\Marco Nie\Development\WorkProgram\TrackForm"
sys.path.insert(0, TRACKFORM_DIR)

from trackform.geometry import Params
from trackform.envelope import compute_profile, overcut_check, simulate_section, tool_frame, track_point
from trackform.arc_tool import evaluate_arc, fit_arc, fit_arc_chain, fit_arcs
from trackform.workshape import workshape
from trackform.scene3d import build_scene, tool_local, tool_pose, vertex_groups

PARAMS_DICT = {
    "workpiece": "钟形壳（固定节）",
    "ball_d": "17.462",         # 11/16" standard precision ball (rb = 8.731 mm)
    "pcd_plane": "球面中心 O",
    "pcd": "68.500",
    "track_offset": "4.10",
    "skew_angle": "0.0",
    "section_type": "双圆弧",   # Gothic-arch dual-arc sharp cusp
    "solve_mode": "给定相似度",
    "pressure_angle": "45.0",
    "conformity": "1.025",
    "clearance": "0.055",
    "setting_angle": "38.0",
    "sphere_d": "74.400",
    "width": "35.0",
    "sphere_center_h": "20.5",
    "mouth_chamfer": "7.5",
    "mouth_angle": "46.0",
    "tip_z": "8.731",
    "tip_relief": "0.05",
    "tip_relief_len": "1.0",
    "extra_extend": "0.3",
    "profile_step": "0.01",
    "gauge_length": "54.0",
    "tilt_side": "朝 -Z",
    "bore_d": "28.0",
    "n_tracks": "8",
    "clearance_min": "0.030",
    "clearance_max": "0.095",
    "span_min": "0.0",
    "span_max": "0.0",
    "alpha_tol_lo": "-2.5",
    "alpha_tol_hi": "2.5",
    "pcd_tol_lo": "-0.020",
    "pcd_tol_hi": "0.020",
    "profile_tol": "0.020",
    "arc_count": "3",
    "arc_fit": "拟合精确廓形",
    "audit_goal": "贴合设计截面",
    "arc_decimals": "3",
    "arc_tip_ext": "0.0",
    "n_basic": "117",
    "basic_end": "球道边缘",
    "table_basis": "拟合值",
}

M_UP = np.array([
    [0.0, 1.0, 0.0],
    [1.0, 0.0, 0.0],
    [0.0, 0.0, -1.0],
], dtype=float)
assert abs(np.linalg.det(M_UP) - 1.0) < 1e-12, "M_UP must be proper right-handed rotation!"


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
    _, _, _, dev_e, _ = simulate_section(prof, n_y=201, n_phi=1401, normal_points=True)

    # 1-arc naive cutter vs 3-arc G1 tangent cutter (beta=38 deg)
    t1 = fit_arc(prof, 3)
    ev1 = evaluate_arc(prof, t1, p.profile_tol, p.n_basic, n_y=201, n_phi=1401)

    chain3 = fit_arc_chain(prof, 3)
    t3 = fit_arcs(prof, 3, 3, chain3)
    ev3 = evaluate_arc(prof, t3, p.profile_tol, p.n_basic, n_y=201, n_phi=1401)

    # PCD datum trap: O vs O'
    p_op_dict = dict(PARAMS_DICT)
    p_op_dict["pcd_plane"] = "球道中心 O'"
    p_op = Params.from_texts(p_op_dict)
    pcd_datum_diff_mm = float(2.0 * (p.rp - p_op.rp))

    # Workshape & clearance for beta=38 deg
    ws38 = workshape(prof, tool=ev3.tool)
    cl38 = ws38.clearance()

    # Build 3D meshes: half=True (fine) & half=False (standard)
    print("Building 3D half-sectioned fine mesh (beta=38 deg)...")
    sc_half = build_scene(ws38, half=True, quality="fine")
    print("Building 3D full exterior standard mesh...")
    sc_full = build_scene(ws38, half=False, quality="standard")

    z_right = float(ws38.z_right)

    def tf_to_world(pts):
        arr = np.asarray(pts, dtype=float)
        out = arr @ M_UP.T
        out[..., 2] += z_right
        return out

    # Clearance & tool poses for beta=20 deg clash comparison
    print("Computing beta=20 deg blind-end clearance clash...")
    p20_dict = dict(PARAMS_DICT)
    p20_dict["setting_angle"] = "20.0"
    p20 = Params.from_texts(p20_dict)
    prof20 = compute_profile(p20)
    chain20 = fit_arc_chain(prof20, 3)
    t20 = fit_arcs(prof20, 3, 3, chain20)
    ev20 = evaluate_arc(prof20, t20, p20.profile_tol, p20.n_basic, n_y=121, n_phi=801)
    ws20 = workshape(prof20, tool=ev20.tool)
    cl20 = ws20.clearance()

    # Tool poses along sc_half.s_cut (201 samples)
    n_poses = 201
    s0, s1 = float(sc_half.s_cut[0]), float(sc_half.s_cut[1])
    s_samples = np.linspace(s0, s1, n_poses)

    tool_P_world = np.zeros((n_poses, 3), dtype=np.float32)
    tool_R_world = np.zeros((n_poses, 3, 3), dtype=np.float32)
    tool20_P_world = np.zeros((n_poses, 3), dtype=np.float32)
    tool20_R_world = np.zeros((n_poses, 3, 3), dtype=np.float32)

    for i, sv in enumerate(s_samples):
        P_t, R_t = tool_pose(sc_half.path, sc_half.p, float(sv))
        tool_P_world[i] = tf_to_world(P_t)
        tool_R_world[i] = M_UP @ R_t

        P20_t, R20_t = tool_pose(ws20.path, p20, float(sv))
        tool20_P_world[i] = tf_to_world(P20_t)
        tool20_R_world[i] = M_UP @ R20_t

    # Exact 3D pinch point for beta=20 deg at s_crit (blind end)
    k_min20 = int(cl20.i_min)
    w_min20 = float(cl20.w[k_min20])
    s_crit20 = float(cl20.s_crit[k_min20])
    P20_crit, d20_crit = ws20.path.frame(p20.setting_angle, p20.tilt_side, s_crit20)
    pinch_pt_20_world = tf_to_world(P20_crit - w_min20 * d20_crit)

    # Also compute P20 pose at s_crit20
    P20_end_tf, R20_end_tf = tool_pose(ws20.path, p20, s_crit20)
    tool20_crit_P = tf_to_world(P20_end_tf)
    tool20_crit_R = M_UP @ R20_end_tf

    # Also compute P38 pose at s_crit20 (for side-by-side Act 3 comparison)
    P38_end_tf, R38_end_tf = tool_pose(sc_half.path, sc_half.p, float(ws38.s1))
    tool38_crit_P = tf_to_world(P38_end_tf)
    tool38_crit_R = M_UP @ R38_end_tf

    # Ball centers along phased cycle (201 frames: 8 balls from sc_full + 5 visible balls from sc_half)
    n_bframes = 201
    n_balls_full = len(sc_full.visible_balls(sc_full.ball_s_at(0.0)))
    n_balls_half = len(sc_half.visible_balls(sc_half.ball_s_at(0.0)))
    ball_frames_full_world = np.zeros((n_bframes, n_balls_full, 3), dtype=np.float32)
    ball_frames_half_world = np.zeros((n_bframes, n_balls_half, 3), dtype=np.float32)
    for i, uv in enumerate(np.linspace(0.0, 1.0, n_bframes)):
        ball_frames_full_world[i] = tf_to_world(sc_full.visible_balls(sc_full.ball_s_at(float(uv))))
        ball_frames_half_world[i] = tf_to_world(sc_half.visible_balls(sc_half.ball_s_at(float(uv))))

    # Reference Track #0 contact curve at s = 0
    valid = np.isfinite(prof.phi) & (prof.t <= prof.t_edge + 1e-9)
    t_v, phi_v = np.asarray(prof.t[valid], float), np.asarray(prof.phi[valid], float)
    t_dense = np.linspace(0.0, float(t_v[-1]), 180)
    phi_dense = np.interp(t_dense, t_v, phi_v)
    S_pos = np.array([track_point(prof.section, p, float(tv), float(pv))[0] for tv, pv in zip(t_dense, phi_dense)])
    S_neg = np.array([track_point(prof.section, p, float(-tv), float(pv))[0] for tv, pv in zip(t_dense, phi_dense)])
    S_full_tf = np.vstack([S_neg[::-1], S_pos[1:]])
    contact_3d_world = tf_to_world(S_full_tf)
    P0_tf, R0_tf = tool_pose(sc_half.path, sc_half.p, 0.0)
    contact_3d_local = (S_full_tf - P0_tf) @ R0_tf
    contact_span_mm = float(contact_3d_local[:, 1].max() - contact_3d_local[:, 1].min())
    contact_arc_len_mm = float(np.linalg.norm(np.diff(contact_3d_world, axis=0), axis=1).sum())

    # Normal Gothic-arch cross-section curve at s = 0
    t_sec = np.linspace(-float(prof.t_edge), float(prof.t_edge), 181)
    norm_sec_tf = np.array([track_point(prof.section, p, float(tv), 0.0)[0] for tv in t_sec])
    normal_section_3d = tf_to_world(norm_sec_tf)

    # Exact two 45-deg contact points on Track #0 at s = 0
    t_arr_h = np.linspace(0.0, float(prof.t_edge), 401)
    pts_half = np.array([prof.section.point(float(tv))[:2] for tv in t_arr_h], dtype=float)
    yy_h, uu_h = pts_half[:, 0], pts_half[:, 1]
    u_bot_sec = float(np.nanmin(ev3.u_gen))
    uc_ball = u_bot_sec + float(ev3.seat.clearance) + p.rb
    ang_h = np.degrees(np.arctan2(np.abs(yy_h), np.maximum(1e-9, uc_ball - uu_h)))
    idx_45 = int(np.argmin(np.abs(ang_h - float(ev3.seat.alpha))))
    t_45 = float(t_arr_h[idx_45])
    bead_pos_tf = track_point(prof.section, p, +t_45, 0.0)[0]
    bead_neg_tf = track_point(prof.section, p, -t_45, 0.0)[0]
    contact_beads_45_world = tf_to_world(np.vstack([bead_neg_tf, bead_pos_tf]))
    ball_center_s0_world = tf_to_world(P0_tf)

    # Datum centers O (sphere center) & O' (track center) in world coords
    O_world = tf_to_world([0.0, 0.0, float(p.track_offset)])
    Op_world = tf_to_world([0.0, 0.0, 0.0])

    # Exact 2D profile curves for HUD
    a3_r, a3_z = t3.profile(301)
    a1_r, a1_z = t1.profile(241)
    a20_r, a20_z = t20.profile(241)
    std_groove, sim_arc3, dev_arc3_um = pack_symmetric_curve(ev3)
    _, sim_arc1, dev_arc1_um = pack_symmetric_curve(ev1)

    # Extract 3 individual arc segment profiles for colored 3D ribs & 2D CAD blueprint
    z_joints = [float(a.z0) for a in t3.arcs] + [float(t3.arcs[-1].z1)]
    seg_arrays = {}
    for k in range(3):
        z_lo = min(z_joints[k], z_joints[k + 1]) - 1e-4
        z_hi = max(z_joints[k], z_joints[k + 1]) + 1e-4
        m = (a3_z >= z_lo) & (a3_z <= z_hi)
        sr, sz = a3_r[m], a3_z[m]
        # Ensure endpoints match exact joints for clean G1 continuity
        r_lo = float(t3.radius(z_joints[k]))
        r_hi = float(t3.radius(z_joints[k + 1]))
        sr_full = np.concatenate([[r_lo], sr, [r_hi]])
        sz_full = np.concatenate([[z_joints[k]], sz, [z_joints[k + 1]]])
        order = np.argsort(sz_full)
        seg_arrays[f"arc3_seg{k}_rz"] = np.column_stack([sr_full[order], sz_full[order]]).astype(np.float32)

    # Loupe target on 45-deg contact point in 2D HUD plot coords
    hud_ball_u = float(u_bot_sec + ev3.seat.clearance + p.rb)
    ang_opt = math.radians(float(ev3.seat.alpha))
    loupe_y = float(p.rb * math.sin(ang_opt))
    loupe_u = float(hud_ball_u - p.rb * math.cos(ang_opt))

    # Pack work meshes in world coordinates
    wh = sc_half.work
    wf = sc_full.work
    work_half_cut = tf_to_world(wh.cut).astype(np.float32)
    work_half_uncut = tf_to_world(wh.uncut).astype(np.float32)
    work_full_cut = tf_to_world(wf.cut).astype(np.float32)

    # Metrics
    overcut_min = float(np.min(gap))
    arc1_dev_um = float(ev1.max_dev * 1000.0)
    arc3_dev_um = float(ev3.max_dev * 1000.0)
    exact_sim_um = float(np.nanmax(np.abs(dev_e)) * 1000.0)
    cl38_min_d = float(2.0 * cl38.rho[cl38.i_min])
    cl20_min_d = float(2.0 * cl20.rho[cl20.i_min])
    err_ratio = float(arc1_dev_um / max(arc3_dev_um, 1e-6))

    facts = {
        "part_name": "八球哥特式双圆弧深腔钟形壳",
        "n_tracks": int(sc_half.n_tracks),
        "ball_d": round(float(p.ball_d), 3),
        "ball_2d": round(float(p.ball_d), 2),
        "rb": round(float(p.rb), 4),
        "pcd": round(float(p.pcd), 3),
        "pcd_1d": round(float(p.pcd), 1),
        "pcd_datum_diff_mm": round(pcd_datum_diff_mm, 3),
        "pcd_datum_diff_2d": round(pcd_datum_diff_mm, 2),
        "track_offset": round(float(p.track_offset), 2),
        "sphere_d": round(float(p.sphere_d), 3),
        "sphere_1d": round(float(p.sphere_d), 1),
        "width": round(float(p.width), 1),
        "mouth_chamfer": round(float(p.mouth_chamfer), 1),
        "mouth_angle": round(float(p.mouth_angle), 1),
        "pressure_angle": round(float(p.pressure_angle), 1),
        "conformity": round(float(p.conformity), 3),
        "sec_clr_um": int(round(float(prof.section.clearance) * 1000.0)),
        "sec_R": round(float(prof.section.R), 3),
        "setting_angle": round(float(p.setting_angle), 1),
        "setting_int": int(round(p.setting_angle)),
        "clash_angle_int": 20,
        "angle_diff_int": int(round(p.setting_angle - 20.0)),
        "gauge_length": round(float(p.gauge_length), 1),
        # 1-arc naive
        "arc1_R": round(float(t1.R), 3),
        "arc1_R_2d": round(float(t1.R), 2),
        "arc1_rc": round(float(t1.rc), 3),
        "arc1_dev_um": round(arc1_dev_um, 2),
        "arc1_dev_1d": round(arc1_dev_um, 1),
        "arc1_alpha_deg": round(float(ev1.seat.alpha), 2),
        "arc1_alpha_1d": round(float(ev1.seat.alpha), 1),
        "arc1_clr_um": int(round(float(ev1.seat.clearance) * 1000.0)),
        "arc1_pcd": round(float(p.pcd_actual(ev1.seat.shift)), 3),
        "arc1_ok": bool(ev1.ok),
        # 3-arc G1 tangent
        "arc3_Rs": [round(float(a.R), 3) for a in t3.arcs],
        "arc3_Rs_2d": [round(float(a.R), 2) for a in t3.arcs],
        "arc3_arcs": [
            {
                "R": round(float(a.R), 3),
                "rc": round(float(a.rc), 3),
                "zc": round(float(a.zc), 3),
                "z0": round(float(a.z0), 3),
                "z1": round(float(a.z1), 3),
            }
            for a in t3.arcs
        ],
        "arc3_z_joints": [round(z, 4) for z in z_joints],
        "arc3_cyl_d": round(float(2.0 * t3.cyl_r), 3),
        "arc3_cyl_1d": round(float(2.0 * t3.cyl_r), 1),
        "arc3_tip_d": round(float(2.0 * t3.tip_r), 3),
        "arc3_tip_2d": round(float(2.0 * t3.tip_r), 2),
        "arc3_tip_z": round(float(p.tip_z), 3),
        "arc3_dev_um": round(arc3_dev_um, 2),
        "arc3_dev_1d": round(arc3_dev_um, 1),
        "exact_sim_um": round(exact_sim_um, 3),
        "err_ratio_int": int(round(err_ratio)),
        "arc3_alpha_deg": round(float(ev3.seat.alpha), 2),
        "arc3_alpha_1d": round(float(ev3.seat.alpha), 1),
        "arc3_clr_mm": round(float(ev3.seat.clearance), 4),
        "arc3_clr_um": int(round(float(ev3.seat.clearance) * 1000.0)),
        "arc3_pcd": round(float(p.pcd_actual(ev3.seat.shift)), 3),
        "arc3_pcd_4d": round(float(p.pcd_actual(ev3.seat.shift)), 4),
        "arc3_ok": bool(ev3.ok),
        # Clearances
        "cl38_min_d": round(cl38_min_d, 2),
        "cl38_min_1d": round(cl38_min_d, 1),
        "cl38_head_d": round(float(2.0 * cl38.r_head), 2),
        "cl38_head_ok": bool(cl38.head_ok),
        "cl38_w_min": round(float(cl38.w[cl38.i_min]), 2),
        "cl38_gauge_dz": round(float(cl38.gauge_dz), 2),
        "cl20_min_d": round(cl20_min_d, 2),
        "cl20_min_1d": round(cl20_min_d, 1),
        "cl20_head_d": round(float(2.0 * cl20.r_head), 2),
        "cl20_w_min": round(w_min20, 2),
        "cl20_s_crit": round(s_crit20, 5),
        "cl20_gauge_dz": round(float(cl20.gauge_dz), 2),
        # Bounds & geometry stats
        "overcut_min_mm": round(overcut_min, 6),
        "contact_span_mm": round(contact_span_mm, 2),
        "contact_arc_len_mm": round(contact_arc_len_mm, 2),
        "ws_z0": round(float(ws38.z0), 3),
        "ws_z1": round(float(ws38.z1), 3),
        "ws_z_cav": round(float(ws38.z_cav), 3),
        "ws_z_bottom": round(float(ws38.z_bottom), 3),
        "ws_z_right": round(z_right, 3),
        "ws_r_out": round(float(ws38.r_out), 3),
        "ws_r_stem": round(float(ws38.r_stem), 3),
        "world_mouth_z": round(float(z_right - ws38.z0), 2),
        "world_cav_bot_z": round(float(z_right - ws38.z_cav), 2),
        "world_O_z": round(float(O_world[2]), 3),
        "world_Op_z": round(float(Op_world[2]), 3),
        "rp_O": round(float(p.rp), 4),
        "rp_Op": round(float(p_op.rp), 4),
        "s_cut_0": round(s0, 6),
        "s_cut_1": round(s1, 6),
        "hud_ball_u": round(hud_ball_u, 4),
        "loupe_y": round(loupe_y, 4),
        "loupe_u": round(loupe_u, 4),
        "pinch_pt_20_world": [round(float(x), 3) for x in pinch_pt_20_world],
    }

    # Assertions from plan
    assert overcut_min >= -1e-5, f"Overcut interference detected: {overcut_min}"
    assert ev3.ok and arc3_dev_um < 6.0, f"3-arc cutter failed: ok={ev3.ok}, dev={arc3_dev_um}"
    assert arc1_dev_um > 100.0, f"1-arc error unexpectedly small: {arc1_dev_um}"
    assert cl20_min_d < 11.0, f"beta=20 clearance unexpectedly large: {cl20_min_d}"
    assert cl38_min_d >= 17.0, f"beta=38 clearance unexpectedly small: {cl38_min_d}"
    assert work_half_cut.shape == work_half_uncut.shape, "Half mesh cut/uncut mismatch!"

    with open(os.path.join(HERE, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=2)

    np.savez_compressed(
        os.path.join(HERE, "data.npz"),
        work_half_cut=work_half_cut,
        work_half_uncut=work_half_uncut,
        work_half_surf=np.asarray(wh.surf, dtype=np.int32),
        work_half_mix=np.asarray(wh.mix, dtype=np.float32),
        work_half_kind=np.asarray(wh.kind, dtype=np.int32),
        work_half_ray=np.asarray(wh.ray, dtype=np.int32),
        work_half_s_key=np.asarray(wh.s_key, dtype=np.float32),
        work_half_frac=np.asarray(wh.frac, dtype=np.float32),
        work_full_cut=work_full_cut,
        work_full_surf=np.asarray(wf.surf, dtype=np.int32),
        work_full_mix=np.asarray(wf.mix, dtype=np.float32),
        s_samples=s_samples.astype(np.float32),
        tool_P_world=tool_P_world,
        tool_R_world=tool_R_world,
        tool20_P_world=tool20_P_world,
        tool20_R_world=tool20_R_world,
        tool20_crit_P=tool20_crit_P.astype(np.float32),
        tool20_crit_R=tool20_crit_R.astype(np.float32),
        tool38_crit_P=tool38_crit_P.astype(np.float32),
        tool38_crit_R=tool38_crit_R.astype(np.float32),
        pinch_pt_20_world=pinch_pt_20_world.astype(np.float32),
        ball_frames_world=ball_frames_full_world,
        ball_frames_half_world=ball_frames_half_world,
        ball_center_s0_world=ball_center_s0_world.astype(np.float32),
        O_world=O_world.astype(np.float32),
        Op_world=Op_world.astype(np.float32),
        contact_3d_world=contact_3d_world.astype(np.float32),
        contact_3d_local=contact_3d_local.astype(np.float32),
        normal_section_3d=normal_section_3d.astype(np.float32),
        contact_beads_45_world=contact_beads_45_world.astype(np.float32),
        cutter_arc3_r=np.asarray(a3_r, dtype=np.float32),
        cutter_arc3_z=np.asarray(a3_z, dtype=np.float32),
        cutter_arc1_r=np.asarray(a1_r, dtype=np.float32),
        cutter_arc1_z=np.asarray(a1_z, dtype=np.float32),
        cutter_b20_r=np.asarray(a20_r, dtype=np.float32),
        cutter_b20_z=np.asarray(a20_z, dtype=np.float32),
        cl38_w=np.asarray(cl38.w, dtype=np.float32),
        cl38_rho=np.asarray(cl38.rho, dtype=np.float32),
        cl20_w=np.asarray(cl20.w, dtype=np.float32),
        cl20_rho=np.asarray(cl20.rho, dtype=np.float32),
        std_groove=std_groove.astype(np.float32),
        sim_arc1=sim_arc1.astype(np.float32),
        sim_arc3=sim_arc3.astype(np.float32),
        dev_arc1_um=dev_arc1_um.astype(np.float32),
        dev_arc3_um=dev_arc3_um.astype(np.float32),
        **seg_arrays,
    )

    print("OK Saved BRAND-NEW 8-ball bell housing facts.json & data.npz")
    print(f"  -> Half mesh: {len(work_half_cut)} quads (surfs {np.unique(wh.surf).tolist()}), Full mesh: {len(work_full_cut)} quads")
    print(f"  -> World height: stem z=0.0, mouth z={facts['world_mouth_z']} mm, O z={facts['world_O_z']}, O' z={facts['world_Op_z']}, datum diff={facts['pcd_datum_diff_mm']} mm")
    print(f"  -> 1-arc FAIL: R={facts['arc1_R']} mm, dev={facts['arc1_dev_um']} um, alpha={facts['arc1_alpha_deg']}°, clr={facts['arc1_clr_um']} um, pcd={facts['arc1_pcd']}")
    print(f"  -> 3-arc PASS: Rs={facts['arc3_Rs']} mm, cyl_d={facts['arc3_cyl_d']}, tip_d={facts['arc3_tip_d']}, dev={facts['arc3_dev_um']} um ({facts['err_ratio_int']}x better!), alpha={facts['arc3_alpha_deg']}°, clr={facts['arc3_clr_um']} um, pcd={facts['arc3_pcd_4d']}")
    print(f"  -> Clearance: b20 min_d={facts['cl20_min_d']} mm @ w={facts['cl20_w_min']} mm (pinch={facts['pinch_pt_20_world']}) | b38 min_d={facts['cl38_min_d']} mm @ w={facts['cl38_w_min']} mm")


if __name__ == "__main__":
    main()

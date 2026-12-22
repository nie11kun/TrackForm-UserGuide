"""Export real 3D meshes, cutting sweeps, spatial meshing rays, and engineering curves
from TrackForm's Python kernel for the 9:16 Three.js promotional video.
"""
from __future__ import annotations

import json
import os
import sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TRACKFORM_DIR = os.path.abspath(os.path.join(ROOT, "..", "..", "..", "TrackForm"))
sys.path.insert(0, TRACKFORM_DIR)

from trackform.geometry import Params
from trackform.envelope import compute_profile, overcut_check, simulate_section, tool_frame, track_point, to_tool
from trackform.arc_tool import (
    evaluate_arc, fit_arc, fit_arc_chain, fit_arcs, optimize_arc, round_arc,
    seat_ball, table1_constants, table1_check
)
from trackform.workshape import workshape
from trackform.scene3d import build_scene, tool_pose, REF_TRACK
from trackform.gl3d import smooth_normals, TRI

OUT_DIR = os.path.join(ROOT, "data")
os.makedirs(OUT_DIR, exist_ok=True)


def load_params(json_name: str) -> Params:
    path = os.path.join(TRACKFORM_DIR, "examples", json_name)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return Params.from_texts(data["params"])


def pack_buffers(bin_path: str, arrays: list[tuple[str, np.ndarray]]) -> dict:
    """Pack named numpy arrays into a 4-byte-aligned binary file and return offset/length metadata."""
    meta = {}
    offset = 0
    with open(bin_path, "wb") as fp:
        for name, arr in arrays:
            a = np.ascontiguousarray(arr)
            raw = a.tobytes()
            pad = (-len(raw)) % 4
            fp.write(raw)
            if pad:
                fp.write(b"\x00" * pad)
            meta[name] = {
                "offset": offset,
                "length": int(a.size),
                "shape": list(a.shape),
                "dtype": str(a.dtype),
            }
            offset += len(raw) + pad
    return meta


def export_hero_model(prefix: str, json_name: str, half: bool | None = None,
                      include_contact_rays: bool = False, include_clearance: bool = False):
    print(f"=== Exporting {prefix} from {json_name} ===")
    p = load_params(json_name)
    prof = compute_profile(p)
    dec = p.arc_decimals if p.arc_decimals >= 0 else None
    audit = p.arc_count == 1 and p.arc_fit == "audit"
    if audit:
        opt = optimize_arc(prof)
        arc_tool_obj = round_arc(prof, opt, dec)
    elif p.arc_count > 1:
        chain = fit_arc_chain(prof, p.arc_count)
        arc_tool_obj = fit_arcs(prof, p.arc_count, dec, chain)
    else:
        arc_tool_obj = fit_arc(prof, dec)

    ev = evaluate_arc(prof, arc_tool_obj, p.profile_tol, p.n_basic, n_y=201, n_phi=1601, flank_only=audit)
    ws = workshape(prof, tool=ev.tool)
    sc = build_scene(ws, half=half, quality="fine")
    work = sc.work

    # Compute smooth normals matching gl3d.py (crease 38 deg)
    nrm_cut = smooth_normals(work.cut, work.gid)
    nrm_uncut = smooth_normals(work.uncut, work.gid)

    n_faces = len(work.cut)
    dyn_idx = work.dyn
    dyn_mask = np.zeros(n_faces, dtype=bool)
    dyn_mask[dyn_idx] = True
    stat_idx = np.nonzero(~dyn_mask)[0]

    # 1. Static workpiece faces
    s_pos = work.cut[stat_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    s_nrm = nrm_cut[stat_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    s_mix = np.repeat(work.mix[stat_idx], 6).astype(np.float32)
    s_kind = np.repeat(work.kind[stat_idx], 6).astype(np.uint8)
    stat_meta = pack_buffers(
        os.path.join(OUT_DIR, f"{prefix}_work_static.bin"),
        [("pos", s_pos), ("nrm", s_nrm), ("mix", s_mix), ("kind", s_kind)]
    )

    # 2. Dynamic reference-track faces
    d_cut_pos = work.cut[dyn_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    d_uncut_pos = work.uncut[dyn_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    d_cut_nrm = nrm_cut[dyn_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    d_uncut_nrm = nrm_uncut[dyn_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    d_mix = np.repeat(work.mix[dyn_idx], 6).astype(np.float32)
    d_is_ref = np.repeat((work.kind[dyn_idx] == REF_TRACK).astype(np.uint8), 6)
    d_ray = work.ray[dyn_idx][:, TRI].reshape(-1).astype(np.int32)
    s_key = work.s_key.astype(np.float32)
    frac = work.frac.astype(np.float32)
    dyn_meta = pack_buffers(
        os.path.join(OUT_DIR, f"{prefix}_work_dyn.bin"),
        [
            ("cutPos", d_cut_pos), ("uncutPos", d_uncut_pos),
            ("cutNrm", d_cut_nrm), ("uncutNrm", d_uncut_nrm),
            ("mix", d_mix), ("isRef", d_is_ref), ("rayIdx", d_ray),
            ("sKey", s_key), ("frac", frac),
        ]
    )

    # 3. Form cutter mesh
    tool_nrm = smooth_normals(sc.tool.quads, sc.tool.gid)
    t_pos = sc.tool.quads[:, TRI].reshape(-1, 3).astype(np.float32)
    t_nrm = tool_nrm[:, TRI].reshape(-1, 3).astype(np.float32)
    t_kind = np.repeat(sc.tool.kind, 6).astype(np.uint8)
    tool_meta = pack_buffers(
        os.path.join(OUT_DIR, f"{prefix}_tool.bin"),
        [("pos", t_pos), ("nrm", t_nrm), ("kind", t_kind)]
    )

    # 4. Pre-sample cutter poses along sc.s_cut & ball frames
    n_samples = 201
    s0, s1 = float(sc.s_cut[0]), float(sc.s_cut[1])
    poses = []
    for s in np.linspace(s0, s1, n_samples):
        P, R = tool_pose(sc.path, sc.p, float(s))
        poses.append({
            "s": round(float(s), 6),
            "P": [round(float(v), 5) for v in P],
            "R": [round(float(v), 6) for v in R.reshape(-1)],
        })

    ball_frames = []
    for u in np.linspace(0.0, 1.0, n_samples):
        C = sc.visible_balls(sc.ball_s_at(float(u)))
        ball_frames.append([[round(float(v), 4) for v in row] for row in C])

    meta = {
        "prefix": prefix,
        "workpiece": p.workpiece,
        "n_tracks": int(sc.n_tracks),
        "half": bool(sc.half),
        "ball_r": float(p.rb),
        "pcd": float(p.pcd),
        "rp": float(p.rp),
        "setting_angle": float(p.setting_angle),
        "gauge_length": float(p.gauge_length),
        "s_cut": [s0, s1],
        "extent_center": [float(v) for v in sc.extent[0]],
        "extent_half": float(sc.extent[1]),
        "work_static": stat_meta,
        "work_dyn": dyn_meta,
        "tool": tool_meta,
        "tool_poses": poses,
        "ball_frames": ball_frames,
    }

    if include_contact_rays:
        # Real spatial meshing rays: (S - P) . (N x d_tip) = 0
        tf = tool_frame(p, 0.0)
        ts = np.linspace(0.05, float(prof.t_edge) * 0.98, 18)
        # Filter prof points that lie in contact region
        valid = np.isfinite(prof.phi) & (prof.t <= prof.t_edge + 1e-9)
        t_src = prof.t[valid]
        phi_src = prof.phi[valid]
        rays = []
        for tv in ts:
            idx_best = int(np.argmin(np.abs(t_src - tv)))
            t_val = float(t_src[idx_best])
            phi_val = float(phi_src[idx_best])
            S, N = track_point(prof.section, p, t_val, phi_val)
            # Intersection of S + mu*N and P + lam*d_tip
            A = np.column_stack([N, -tf.d_tip])
            sol, *_ = np.linalg.lstsq(A, tf.P - S, rcond=None)
            mu, lam = float(sol[0]), float(sol[1])
            Q = tf.P + lam * tf.d_tip
            rays.append({
                "S": [round(float(v), 4) for v in S],
                "Q": [round(float(v), 4) for v in Q],
                "N": [round(float(v), 5) for v in N],
                "lam": round(lam, 4),
                "mu": round(mu, 4),
            })
        # Also sample the exact cutter profile meridian in tool local frame -> world at s=0
        P0, R0 = tool_pose(sc.path, sc.p, 0.0)
        p_idx = np.linspace(0, len(prof.r) - 1, 48).astype(int)
        # In tool local coords, axis is +z; meridian in XZ plane (r, 0, z)
        prof_world = []
        for idx_p in p_idx:
            local_pt = np.array([float(prof.r[idx_p]), 0.0, float(prof.z[idx_p])])
            w_pt = R0 @ local_pt + P0
            prof_world.append([round(float(v), 4) for v in w_pt])
        meta["contact_rays"] = {
            "P": [round(float(v), 4) for v in tf.P],
            "d_tip": [round(float(v), 5) for v in tf.d_tip],
            "axis_start": [round(float(v), 4) for v in (tf.P - 22.0 * tf.d_tip)],
            "axis_end": [round(float(v), 4) for v in (tf.P + 16.0 * tf.d_tip)],
            "rays": rays,
            "profile_world": prof_world,
        }

    if include_clearance:
        cl = ws.clearance()
        k_min = cl.i_min
        # Sample ~28 rings along tool neck (w from w_head to w_head + 36)
        mask = (cl.w >= cl.w_head - 0.5) & (cl.w <= cl.w_head + 38.0)
        ws_sample = np.linspace(float(cl.w[mask][0]), float(cl.w[mask][-1]), 28)
        rhos_sample = np.interp(ws_sample, cl.w, cl.rho)
        # Note: in tool local coordinates (scene3d.tool_local), z points toward tip (+d_tip),
        # while w in Workshape.clearance() is distance toward shank (-d_tip), so z_tool = -w
        meta["clearance"] = {
            "min_diam": round(float(2.0 * cl.rho[k_min]), 2),
            "w_min": round(float(cl.w[k_min]), 2),
            "w_head": round(float(cl.w_head), 2),
            "r_head": round(float(cl.r_head), 3),
            "gauge_dz": round(float(cl.gauge_dz), 2),
            "head_ok": bool(cl.head_ok),
            "rings": [[round(float(-wv), 3), round(float(rv), 3)] for wv, rv in zip(ws_sample, rhos_sample)],
        }

    with open(os.path.join(OUT_DIR, f"{prefix}_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)
    print(f"  -> static tris: {len(s_pos)//3}, dyn tris: {len(d_cut_pos)//3}, tool tris: {len(t_pos)//3}, balls/frame: {len(ball_frames[0])}")
    if include_clearance:
        print(f"  -> VL clearance min_diam = {meta['clearance']['min_diam']} mm, head_ok = {meta['clearance']['head_ok']}")


def export_curves():
    print("=== Exporting engineering curves_data.json ===")
    # 1. AC3300-G
    p1 = load_params("AC3300-G_星形套_参数.json")
    prof1 = compute_profile(p1)
    _, gap1 = overcut_check(prof1, n_t=401, n_phi=601)
    ys1, ug1, ud1, dev1, (yn1, un1) = simulate_section(prof1, n_y=121, n_phi=1201, normal_points=True)
    seat1_exact = seat_ball(yn1, un1, p1.rb, p1.allowance)
    arc1 = fit_arc(prof1, 3)
    ev1 = evaluate_arc(prof1, arc1, p1.profile_tol, p1.n_basic, n_y=201, n_phi=1601, flank_only=False)
    ev1_fit = evaluate_arc(prof1, fit_arc(prof1, None), p1.profile_tol, p1.n_basic, n_y=201, n_phi=1601)
    C1 = table1_constants(p1, ev1_fit.tool, ev1_fit.ball_height)
    t1_err_um = float(table1_check(C1, ev1_fit.basic) * 1000.0)

    # Sample symmetric section curves for AC3300-G
    # Center of seated ball in (y, u): u_center = -seat1_exact.shift ... wait let's check ball center!
    # In geometry/arc_tool, seated ball center is at y=0, u = ev1.ball_height? Let's compute directly:
    # Lowest point of ball is u_ball_min = u_gen_at_0 + clearance => ball center u_c = u_bottom + clearance + rb
    u_bot_ac33 = float(np.nanmin(ev1.u_gen))
    uc_ac33 = u_bot_ac33 + float(ev1.seat.clearance) + p1.rb

    # 2. AC10000 (Gothic double-arc challenge)
    p2 = load_params("AC10000_星形套_参数.json")
    prof2 = compute_profile(p2)
    # 2a. Naive single-arc fit
    t2_naive = fit_arc(prof2, 3)
    ev2_naive = evaluate_arc(prof2, t2_naive, p2.profile_tol, p2.n_basic, n_y=201, n_phi=1401, flank_only=False)
    # 2b. Audit-optimized single-arc
    t2_opt_raw = optimize_arc(prof2)
    t2_audit = round_arc(prof2, t2_opt_raw, 3)
    ev2_audit = evaluate_arc(prof2, t2_audit, p2.profile_tol, p2.n_basic, n_y=201, n_phi=1401, flank_only=True)
    # 2c. 3-segment G1 tangent arcs
    chain3 = fit_arc_chain(prof2, 3)
    t2_multi3 = fit_arcs(prof2, 3, 3, chain3)
    ev2_multi3 = evaluate_arc(prof2, t2_multi3, p2.profile_tol, p2.n_basic, n_y=201, n_phi=1401, flank_only=False)

    def pack_ev(ev, p):
        # Symmetric (-y to +y) for full groove display
        ys = np.asarray(ev.ys, float)
        ud = np.asarray(ev.u_des, float)
        ug = np.asarray(ev.u_gen, float)
        dv = np.asarray(ev.dev, float)
        mask = np.isfinite(ys) & np.isfinite(ud) & np.isfinite(ug) & np.isfinite(dv)
        ys, ud, ug, dv = ys[mask], ud[mask], ug[mask], dv[mask]
        idx = np.linspace(0, len(ys) - 1, 70).astype(int)
        y_pos, ud_pos, ug_pos, dv_pos = ys[idx], ud[idx], ug[idx], dv[idx]
        # Mirror to get full U-shape
        y_full = np.concatenate([-y_pos[::-1][:-1], y_pos])
        ud_full = np.concatenate([ud_pos[::-1][:-1], ud_pos])
        ug_full = np.concatenate([ug_pos[::-1][:-1], ug_pos])
        u_bot = float(np.nanmin(ug_pos))
        return {
            "y": [round(float(v), 4) for v in y_full],
            "u_des": [round(float(v), 4) for v in ud_full],
            "u_gen": [round(float(v), 4) for v in ug_full],
            "y_half": [round(float(v), 4) for v in y_pos],
            "dev_um": [round(float(v * 1000.0), 2) for v in dv_pos],
            "max_dev_um": round(float(ev.max_dev * 1000.0), 2),
            "alpha_deg": round(float(ev.seat.alpha), 2),
            "span": round(float(ev.seat.span), 3),
            "clearance": round(float(ev.seat.clearance), 4),
            "pcd_actual": round(float(p.pcd_actual(ev.seat.shift)), 4),
            "ball_center_u": round(float(u_bot + ev.seat.clearance + p.rb), 4),
            "ball_r": float(p.rb),
            "ok": bool(ev.ok),
        }

    # Exact profile curve (AC3300-G & AC10000)
    def pack_prof(prof):
        idx = np.linspace(0, len(prof.r) - 1, 90).astype(int)
        # Tip max envelope
        tip_r = np.asarray(prof.tip_r, float)
        tip_z = np.asarray(prof.tip_z, float)
        t_idx = np.linspace(0, len(tip_r) - 1, 40).astype(int)
        return {
            "r": [round(float(v), 4) for v in prof.r[idx]],
            "z": [round(float(v), 4) for v in prof.z[idx]],
            "t_edge_z": round(float(np.interp(prof.t_edge, prof.t, prof.z)), 4),
            "t_edge_r": round(float(np.interp(prof.t_edge, prof.t, prof.r)), 4),
            "tip_r": [round(float(v), 4) for v in tip_r[t_idx]],
            "tip_z": [round(float(v), 4) for v in tip_z[t_idx]],
            "max_diam": round(float(2.0 * np.nanmax(prof.r)), 4),
            "tip_height": round(float(prof.params.tip_z), 3),
        }

    # Multi-arc profile points
    m3_r, m3_z = t2_multi3.profile()
    m3_idx = np.linspace(0, len(m3_r) - 1, 90).astype(int)

    # Naive single-arc profile points (AC10000)
    n_r, n_z = t2_naive.profile()
    n_idx = np.linspace(0, len(n_r) - 1, 90).astype(int)

    data = {
        "ac3300": {
            "ball_d": float(p1.ball_d),
            "pcd": float(p1.pcd),
            "alpha_design": float(p1.pressure_angle),
            "conformity": float(p1.conformity),
            "clearance_range": [float(p1.clearance_min), float(p1.clearance_max)],
            "alpha_range": [round(float(v), 2) for v in p1.alpha_range(prof1.section)],
            "pcd_range": [round(float(p1.pcd + p1.pcd_tol_lo), 3), round(float(p1.pcd + p1.pcd_tol_hi), 3)],
            "exact_sim_max_um": round(float(np.nanmax(np.abs(dev1)) * 1000.0), 3),
            "overcut_min": round(float(np.min(gap1)), 6),
            "profile": pack_prof(prof1),
            "arc1": {
                "R": round(float(arc1.R), 3),
                "rc": round(float(arc1.rc), 3),
                "zc": round(float(-arc1.zc), 3),
                "cyl_d": round(float(2.0 * arc1.cyl_r), 3),
                "tip_d": round(float(2.0 * arc1.tip_r), 3),
                **pack_ev(ev1, p1),
            },
            "table1": {f"C{i}": round(float(C1[i]), 5) for i in range(1, 11)},
            "table1_check_um": round(t1_err_um, 3),
            "table2_sample": [
                {"i": int(k + 1), "Z": round(float(ev1_fit.basic[k, 0]), 5), "Y": round(float(ev1_fit.basic[k, 1]), 5)}
                for k in [0, 14, 28, 42, 56, 70, 84, 98, 116]
            ],
            "table2_total": int(len(ev1_fit.basic)),
        },
        "ac10000": {
            "ball_d": float(p2.ball_d),
            "gothic_r": float(p2.gothic_r),
            "alpha_design": float(p2.pressure_angle),
            "clearance_range": [float(p2.clearance_min), float(p2.clearance_max)],
            "alpha_range": [round(float(v), 2) for v in p2.alpha_range(prof2.section)],
            "span_range": [float(p2.span_min), float(p2.span_max)],
            "profile": pack_prof(prof2),
            "arc1_naive": {
                "R": round(float(t2_naive.R), 3),
                "prof_r": [round(float(v), 4) for v in n_r[n_idx]],
                "prof_z": [round(float(v), 4) for v in n_z[n_idx]],
                **pack_ev(ev2_naive, p2),
            },
            "arc1_audit": {
                "R": round(float(t2_audit.R), 3),
                **pack_ev(ev2_audit, p2),
            },
            "arc3_multi": {
                "arcs": [
                    {
                        "R": round(float(a.R), 3),
                        "sgn": int(a.sgn),
                        "z0": round(float(a.z0), 3),
                        "z1": round(float(a.z1), 3),
                    }
                    for a in t2_multi3.arcs
                ],
                "prof_r": [round(float(v), 4) for v in m3_r[m3_idx]],
                "prof_z": [round(float(v), 4) for v in m3_z[m3_idx]],
                "joint_step_um": round(float(t2_multi3.joint_step * 1000.0), 2),
                **pack_ev(ev2_multi3, p2),
            },
        },
    }

    with open(os.path.join(OUT_DIR, "curves_data.json"), "w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False)

    print(f"  -> AC3300-G: exact_sim={data['ac3300']['exact_sim_max_um']} um, arc1_dev={data['ac3300']['arc1']['max_dev_um']} um, C1={data['ac3300']['table1']['C1']}, check={data['ac3300']['table1_check_um']} um")
    print(f"  -> AC10000: naive={data['ac10000']['arc1_naive']['max_dev_um']} um (alpha={data['ac10000']['arc1_naive']['alpha_deg']}°), "
          f"audit={data['ac10000']['arc1_audit']['max_dev_um']} um (alpha={data['ac10000']['arc1_audit']['alpha_deg']}°), "
          f"multi3={data['ac10000']['arc3_multi']['max_dev_um']} um (alpha={data['ac10000']['arc3_multi']['alpha_deg']}°)")


if __name__ == "__main__":
    if "--curves-only" not in sys.argv:
        export_hero_model("ac3300", "AC3300-G_星形套_参数.json", half=False, include_contact_rays=True)
        export_hero_model("evl", "EVL12508M.0F2-1_斜筒形壳_参数.json", half=True, include_clearance=True)
    if "--meshes-only" not in sys.argv:
        export_curves()
    print("=== All TrackForm data exported successfully ===")

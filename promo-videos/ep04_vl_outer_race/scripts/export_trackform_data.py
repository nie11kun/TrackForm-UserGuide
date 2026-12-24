"""Export real 3D meshes, cutting sweeps, spatial meshing rays, 74mm neck-clearance envelopes,
and engineering curves for TrackForm Ep 04: EVL12508M.0F2-1 Skewed Outer Race (VL).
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
from trackform.envelope import compute_profile, overcut_check, simulate_section, tool_frame, track_point
from trackform.arc_tool import evaluate_arc, fit_arc
from trackform.workshape import workshape
from trackform.scene3d import build_scene, tool_local, tool_pose, REF_TRACK, vertex_groups
from trackform.gl3d import smooth_normals, TRI

OUT_DIR = os.path.join(ROOT, "data")
os.makedirs(OUT_DIR, exist_ok=True)


def load_raw_params(json_name: str) -> dict:
    path = os.path.join(TRACKFORM_DIR, "examples", json_name)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def pack_buffers(bin_path: str, arrays: list[tuple[str, np.ndarray]]) -> dict:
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


def sample_clearance_dict(cl, max_w: float = 62.0, n_rings: int = 32) -> dict:
    k_min = int(cl.i_min)
    w_arr = np.asarray(cl.w, float)
    rho_arr = np.asarray(cl.rho, float)
    w_lo = float(cl.w_head)
    w_hi = min(float(w_arr.max()), float(cl.w_head) + max_w)
    ws_sample = np.linspace(w_lo, w_hi, n_rings)
    rhos_sample = np.interp(ws_sample, w_arr, rho_arr)

    w_curve = np.linspace(w_lo, min(float(w_arr.max()), 74.0), 64)
    d_curve = 2.0 * np.interp(w_curve, w_arr, rho_arr)

    return {
        "min_diam": round(float(2.0 * rho_arr[k_min]), 2),
        "head_diam": round(float(2.0 * cl.r_head), 2),
        "w_min": round(float(w_arr[k_min]), 2),
        "w_head": round(float(cl.w_head), 2),
        "r_head": round(float(cl.r_head), 3),
        "gauge_dz": round(float(cl.gauge_dz), 2),
        "head_ok": bool(cl.head_ok),
        # tool_local has +Z toward tip; w runs toward shank (-Z)
        "rings": [[round(float(-wv), 3), round(float(rv), 3)] for wv, rv in zip(ws_sample, rhos_sample)],
        "curve_w": [round(float(wv), 2) for wv in w_curve],
        "curve_diam": [round(float(dv), 2) for dv in d_curve],
    }


def pack_ev(ev, p: Params) -> dict:
    ys = np.asarray(ev.ys, float)
    ud = np.asarray(ev.u_des, float)
    ug = np.asarray(ev.u_gen, float)
    dv = np.asarray(ev.dev, float)
    mask = np.isfinite(ys) & np.isfinite(ud) & np.isfinite(ug) & np.isfinite(dv)
    ys, ud, ug, dv = ys[mask], ud[mask], ug[mask], dv[mask]
    idx = np.linspace(0, len(ys) - 1, 70).astype(int)
    y_pos, ud_pos, ug_pos, dv_pos = ys[idx], ud[idx], ug[idx], dv[idx]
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
        "shift_um": round(float(ev.seat.shift * 1000.0), 1),
        "pcd_actual": round(float(p.pcd_actual(ev.seat.shift)), 4),
        "ball_center_u": round(float(u_bot + ev.seat.clearance + p.rb), 4),
        "ball_r": float(p.rb),
        "ok": bool(ev.ok),
    }


def export_half_and_curves(raw_data: dict) -> tuple[tuple[float, float], dict]:
    print("=== 1. Exporting evl12508m_half (fine, beta=20° 1-arc) ===")
    p = Params.from_texts(raw_data["params"])
    prof = compute_profile(p)
    _, gap = overcut_check(prof, n_t=401, n_phi=601)
    _, _, _, dev_exact, _ = simulate_section(prof, n_y=121, n_phi=1201, normal_points=True)

    t1 = fit_arc(prof, 3)
    ev1 = evaluate_arc(prof, t1, p.profile_tol, p.n_basic, n_y=201, n_phi=1601)

    ws = workshape(prof, tool=ev1.tool)
    cl = ws.clearance()
    sc = build_scene(ws, half=True, quality="fine")
    work = sc.work

    nrm_cut = smooth_normals(work.cut, work.gid)
    nrm_uncut = smooth_normals(work.uncut, work.gid)

    n_faces = len(work.cut)
    dyn_idx = work.dyn
    dyn_mask = np.zeros(n_faces, dtype=bool)
    dyn_mask[dyn_idx] = True
    stat_idx = np.nonzero(~dyn_mask)[0]

    s_pos = work.cut[stat_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    s_nrm = nrm_cut[stat_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    s_mix = np.repeat(work.mix[stat_idx], 6).astype(np.float32)
    s_kind = np.repeat(work.kind[stat_idx], 6).astype(np.uint8)
    s_surf = np.repeat(work.surf[stat_idx], 6).astype(np.uint8)
    stat_meta = pack_buffers(
        os.path.join(OUT_DIR, "evl12508m_half_work_static.bin"),
        [("pos", s_pos), ("nrm", s_nrm), ("mix", s_mix), ("kind", s_kind), ("surf", s_surf)],
    )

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
        os.path.join(OUT_DIR, "evl12508m_half_work_dyn.bin"),
        [
            ("cutPos", d_cut_pos), ("uncutPos", d_uncut_pos),
            ("cutNrm", d_cut_nrm), ("uncutNrm", d_uncut_nrm),
            ("mix", d_mix), ("isRef", d_is_ref), ("rayIdx", d_ray),
            ("sKey", s_key), ("frac", frac),
        ],
    )

    tool_nrm = smooth_normals(sc.tool.quads, sc.tool.gid)
    t_pos = sc.tool.quads[:, TRI].reshape(-1, 3).astype(np.float32)
    t_nrm = tool_nrm[:, TRI].reshape(-1, 3).astype(np.float32)
    t_kind = np.repeat(sc.tool.kind, 6).astype(np.uint8)
    tool_meta = pack_buffers(
        os.path.join(OUT_DIR, "evl12508m_half_tool.bin"),
        [("pos", t_pos), ("nrm", t_nrm), ("kind", t_kind)],
    )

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

    # Spatial meshing rays on skewed Track #0 at s=0
    tf = tool_frame(p, 0.0)
    valid = np.isfinite(prof.phi) & (prof.t <= prof.t_edge + 1e-9)
    t_src, phi_src = prof.t[valid], prof.phi[valid]
    rays = []
    for tv in np.linspace(0.04, float(prof.t_edge) * 0.96, 18):
        idx_best = int(np.argmin(np.abs(t_src - tv)))
        S, N = track_point(prof.section, p, float(t_src[idx_best]), float(phi_src[idx_best]))
        A = np.column_stack([N, -tf.d_tip])
        sol, *_ = np.linalg.lstsq(A, tf.P - S, rcond=None)
        mu, lam = float(sol[0]), float(sol[1])
        Q = tf.P + lam * tf.d_tip
        if np.all(np.isfinite(S)) and np.all(np.isfinite(Q)):
            rays.append({
                "S": [round(float(v), 4) for v in S],
                "Q": [round(float(v), 4) for v in Q],
                "N": [round(float(v), 5) for v in N],
                "lam": round(lam, 4),
                "mu": round(mu, 4),
            })

    P0, R0 = tool_pose(sc.path, sc.p, 0.0)
    p_idx = np.linspace(0, len(prof.r) - 1, 48).astype(int)
    prof_world = []
    for idx_p in p_idx:
        local_pt = np.array([float(prof.r[idx_p]), 0.0, float(prof.z[idx_p])])
        w_pt = R0 @ local_pt + P0
        prof_world.append([round(float(v), 4) for v in w_pt])

    cl_b20 = sample_clearance_dict(cl, max_w=62.0, n_rings=32)

    meta = {
        "prefix": "evl12508m_half",
        "workpiece": p.workpiece,
        "n_tracks": int(sc.n_tracks),
        "alternate": bool(sc.alternate),
        "half": True,
        "ball_r": float(p.rb),
        "pcd": float(p.pcd),
        "rp": float(p.rp),
        "skew_angle": float(p.skew_angle),
        "setting_angle": float(p.setting_angle),
        "gauge_length": float(p.gauge_length),
        "s_cut": [s0, s1],
        "bounds": {
            "z0": round(float(ws.z0), 3),
            "z1": round(float(ws.z1), 3),
            "z_cav": round(float(ws.z_cav), 3),
            "z_bottom": round(float(ws.z_bottom), 3),
            "z_right": round(float(ws.z_right), 3),
            "r_out": round(float(ws.r_out), 3),
            "r_stem": round(float(ws.r_stem), 3),
        },
        "work_static": stat_meta,
        "work_dyn": dyn_meta,
        "tool": tool_meta,
        "tool_poses": poses,
        "ball_frames": ball_frames,
        "contact_rays": {
            "P": [round(float(v), 4) for v in tf.P],
            "d_tip": [round(float(v), 5) for v in tf.d_tip],
            "rays": rays,
            "profile_world": prof_world,
        },
        "clearance": cl_b20,
    }
    with open(os.path.join(OUT_DIR, "evl12508m_half_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)

    # Sample exact 1-arc profile curve (z from shank tangent to flat tip)
    m1_r, m1_z = t1.profile(201)
    m1_idx = np.linspace(0, len(m1_r) - 1, 100).astype(int)

    sec = prof.section
    curves_part = {
        "ball_d": float(p.ball_d),
        "pcd": float(p.pcd),
        "pcd_tol": [float(p.pcd_tol_lo), float(p.pcd_tol_hi)],
        "skew_angle": float(p.skew_angle),
        "setting_angle": float(p.setting_angle),
        "gauge_length": float(p.gauge_length),
        "n_tracks": int(p.n_tracks),
        "tip_z_limit": float(p.tip_z),
        "alpha_design": float(p.pressure_angle),
        "ellipse_a": round(float(sec.a), 3),
        "ellipse_b": round(float(sec.b), 3),
        "conformity": round(float(sec.conformity), 4),
        "clearance_nom": round(float(sec.clearance), 4),
        "clearance_range": [float(p.clearance_min), float(p.clearance_max)],
        "span_range": [float(p.span_min), float(p.span_max)],
        "t_edge_deg": round(float(np.degrees(prof.t_edge)), 2),
        "exact_sim_um": round(float(np.nanmax(np.abs(dev_exact)) * 1000.0), 3),
        "overcut_min_um": round(float(np.min(gap) * 1000.0), 3),
        "beta20_arc1": {
            "R": round(float(t1.R), 3),
            "rc": round(float(t1.rc), 3),
            "zc": round(float(t1.zc), 3),
            "cyl_d": round(float(2.0 * t1.cyl_r), 3),
            "tip_d": round(float(2.0 * t1.tip_r), 3),
            "z_tip": round(float(t1.z_tip), 3),
            "z_shank": round(float(t1.z_shank), 3),
            "truncated": bool(prof.truncated),
            "prof_r": [round(float(v), 4) for v in m1_r[m1_idx]],
            "prof_z": [round(float(v), 4) for v in m1_z[m1_idx]],
            **pack_ev(ev1, p),
        },
        "clearance_b20": cl_b20,
    }

    print(f"  -> static tris: {len(s_pos)//3}, dyn tris: {len(d_cut_pos)//3}, tool tris: {len(t_pos)//3}")
    print(f"  -> s_cut: [{s0:.2f}, {s1:.2f}] mm, rays: {len(rays)}, balls: {len(ball_frames[0])}")
    print(f"  -> beta20 1-arc: R={curves_part['beta20_arc1']['R']}, cyl_d={curves_part['beta20_arc1']['cyl_d']}, tip_d={curves_part['beta20_arc1']['tip_d']}, z_tip={curves_part['beta20_arc1']['z_tip']}, trunc={curves_part['beta20_arc1']['truncated']}")
    print(f"  -> beta20 seat: dev={curves_part['beta20_arc1']['max_dev_um']} um, alpha={curves_part['beta20_arc1']['alpha_deg']}°, span={curves_part['beta20_arc1']['span']}, clr={curves_part['beta20_arc1']['clearance']}, pcd={curves_part['beta20_arc1']['pcd_actual']}, ok={curves_part['beta20_arc1']['ok']}")
    print(f"  -> clearance b20: head_d={cl_b20['head_diam']}, min_d={cl_b20['min_diam']} @ w={cl_b20['w_min']}, head_ok={cl_b20['head_ok']}")
    return (s0, s1), curves_part


def export_full_exterior(raw_data: dict):
    print("=== 2. Exporting evl12508m_full (standard static exterior shell) ===")
    p = Params.from_texts(raw_data["params"])
    prof = compute_profile(p)
    t1 = fit_arc(prof, 3)
    ev1 = evaluate_arc(prof, t1, p.profile_tol, p.n_basic, n_y=201, n_phi=1001)
    ws = workshape(prof, tool=ev1.tool)
    sc = build_scene(ws, half=False, quality="fine")
    work = sc.work
    nrm_cut = smooth_normals(work.cut, work.gid)

    s_pos = work.cut[:, TRI].reshape(-1, 3).astype(np.float32)
    s_nrm = nrm_cut[:, TRI].reshape(-1, 3).astype(np.float32)
    s_mix = np.repeat(work.mix, 6).astype(np.float32)
    s_kind = np.repeat(work.kind, 6).astype(np.uint8)
    s_surf = np.repeat(work.surf, 6).astype(np.uint8)

    stat_meta = pack_buffers(
        os.path.join(OUT_DIR, "evl12508m_full_work_static.bin"),
        [("pos", s_pos), ("nrm", s_nrm), ("mix", s_mix), ("kind", s_kind), ("surf", s_surf)],
    )
    meta = {
        "prefix": "evl12508m_full",
        "workpiece": p.workpiece,
        "half": False,
        "work_static": stat_meta,
    }
    with open(os.path.join(OUT_DIR, "evl12508m_full_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)
    print(f"  -> full exterior tris: {len(s_pos)//3}")


def export_b36_tool(raw_data: dict, s_cut: tuple[float, float]) -> dict:
    print("=== 3. Exporting evl12508m_b36 (beta=36° truncated-tip bottoming failure) ===")
    raw36 = json.loads(json.dumps(raw_data))
    raw36["params"]["setting_angle"] = "36.0"
    raw36["params"]["tip_z"] = "4.0"
    p36 = Params.from_texts(raw36["params"])
    prof36 = compute_profile(p36)
    t36 = fit_arc(prof36, 3)
    ev36 = evaluate_arc(prof36, t36, p36.profile_tol, p36.n_basic, n_y=201, n_phi=1601)
    ws36 = workshape(prof36, tool=ev36.tool)
    cl36 = ws36.clearance()

    # Theoretical untruncated tip height at beta=36°
    raw36_un = json.loads(json.dumps(raw36))
    raw36_un["params"]["tip_z"] = "20.0"
    pr36_un = compute_profile(Params.from_texts(raw36_un["params"]))
    z_theo_max = round(float(pr36_un.z.max()), 2)

    tl_mesh = tool_local(ws36.prof, ws36.tool)
    tl_mesh.gid = vertex_groups(tl_mesh.quads)
    tl_nrm = smooth_normals(tl_mesh.quads, tl_mesh.gid)

    t_pos = tl_mesh.quads[:, TRI].reshape(-1, 3).astype(np.float32)
    t_nrm = tl_nrm[:, TRI].reshape(-1, 3).astype(np.float32)
    t_kind = np.repeat(tl_mesh.kind, 6).astype(np.uint8)
    tool_meta = pack_buffers(
        os.path.join(OUT_DIR, "evl12508m_b36_tool.bin"),
        [("pos", t_pos), ("nrm", t_nrm), ("kind", t_kind)],
    )

    n_samples = 201
    s0, s1 = s_cut
    poses = []
    for s in np.linspace(s0, s1, n_samples):
        P, R = tool_pose(ws36.path, p36, float(s))
        poses.append({
            "s": round(float(s), 6),
            "P": [round(float(v), 5) for v in P],
            "R": [round(float(v), 6) for v in R.reshape(-1)],
        })

    cl_b36 = sample_clearance_dict(cl36, max_w=54.0, n_rings=28)
    meta = {
        "prefix": "evl12508m_b36",
        "setting_angle": 36.0,
        "tool": tool_meta,
        "tool_poses": poses,
        "clearance": cl_b36,
    }
    with open(os.path.join(OUT_DIR, "evl12508m_b36_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)

    bad_dict = {
        "R": round(float(t36.R), 3),
        "z_theo_max": z_theo_max,
        "z_cut": 4.0,
        "truncated": bool(prof36.truncated),
        **pack_ev(ev36, p36),
    }
    print(f"  -> b36 tool tris: {len(t_pos)//3}, z_theo={z_theo_max}mm trunc={bad_dict['truncated']}")
    print(f"  -> b36 bad seat: R={bad_dict['R']}, dev={bad_dict['max_dev_um']} um, alpha={bad_dict['alpha_deg']}°, span={bad_dict['span']}, clr={bad_dict['clearance']}, pcd={bad_dict['pcd_actual']}, shift={bad_dict['shift_um']} um, ok={bad_dict['ok']}")
    return bad_dict


def main():
    raw_data = load_raw_params("EVL12508M.0F2-1_斜筒形壳_参数.json")
    s_cut, curves_part = export_half_and_curves(raw_data)
    export_full_exterior(raw_data)
    bad_dict = export_b36_tool(raw_data, s_cut)
    curves_part["beta36_bad"] = bad_dict
    ratio = round(bad_dict["max_dev_um"] / max(0.01, curves_part["beta20_arc1"]["max_dev_um"]))
    curves_part["improvement_ratio"] = int(ratio)

    curves_out = {"evl12508m": curves_part}
    with open(os.path.join(OUT_DIR, "curves_data.json"), "w", encoding="utf-8") as fp:
        json.dump(curves_out, fp, ensure_ascii=False)
    print(f"=== All EVL12508M TrackForm data exported (improvement ratio: {ratio}x) ===")


if __name__ == "__main__":
    main()

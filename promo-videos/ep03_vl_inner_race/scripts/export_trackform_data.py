"""Export real 3D meshes, cutting sweeps, spatial meshing rays, untruncated theoretical
spear-tip geometry, and engineering curves for TrackForm Ep 03: VL10000A Skewed Star Race.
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
from trackform.arc_tool import evaluate_arc, fit_arc, fit_arc_chain, fit_arcs, optimize_arc, round_arc
from trackform.workshape import workshape
from trackform.scene3d import build_scene, tool_pose, REF_TRACK
from trackform.gl3d import smooth_normals, TRI

OUT_DIR = os.path.join(ROOT, "data")
os.makedirs(OUT_DIR, exist_ok=True)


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


def main():
    path = os.path.join(TRACKFORM_DIR, "examples", "VL10000A_星型套_参数.json")
    with open(path, encoding="utf-8") as f:
        raw_data = json.load(f)

    print("=== 1. Exporting VL10000A (fine, full 6 alternating ±16° tracks) ===")
    p = Params.from_texts(raw_data["params"])
    prof = compute_profile(p)
    _, gap = overcut_check(prof, n_t=401, n_phi=601)
    _, _, _, dev_exact, _ = simulate_section(prof, n_y=121, n_phi=1201, normal_points=True)

    # Naive 1-arc vs audit 1-arc vs 3-arc G1 tangent
    t1 = fit_arc(prof, 3)
    ev1 = evaluate_arc(prof, t1, p.profile_tol, p.n_basic, n_y=201, n_phi=1601)
    t_opt = round_arc(prof, optimize_arc(prof), 3)
    ev_aud = evaluate_arc(prof, t_opt, p.profile_tol, p.n_basic, n_y=201, n_phi=1601, flank_only=True)
    chain3 = fit_arc_chain(prof, 3)
    t3 = fit_arcs(prof, 3, 3, chain3)
    ev3 = evaluate_arc(prof, t3, p.profile_tol, p.n_basic, n_y=201, n_phi=1601)

    # Untruncated theoretical profile (for exact 3D crimson spear-tip slice-off animation!)
    raw_full = json.loads(json.dumps(raw_data))
    raw_full["params"]["tip_z"] = "35.0"
    prof_full = compute_profile(Params.from_texts(raw_full["params"]))
    tail_mask = prof_full.z >= (p.tip_z - 0.02)
    tail_r = np.asarray(prof_full.r[tail_mask], float)
    tail_z = np.asarray(prof_full.z[tail_mask], float)
    # Sort ascending by z
    order = np.argsort(tail_z)
    tail_r, tail_z = tail_r[order], tail_z[order]
    t_idx = np.linspace(0, len(tail_z) - 1, 56).astype(int)
    trunc_tail = {
        "r": [round(float(v), 4) for v in tail_r[t_idx]],
        "z": [round(float(v), 4) for v in tail_z[t_idx]],
        "z_cut": float(p.tip_z),
        "z_max": round(float(tail_z[-1]), 3),
        "removed_mm": round(float(tail_z[-1] - p.tip_z), 2),
    }

    ws = workshape(prof, tool=ev3.tool)
    sc = build_scene(ws, half=False, quality="fine")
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
        os.path.join(OUT_DIR, "vl10000a_work_static.bin"),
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
        os.path.join(OUT_DIR, "vl10000a_work_dyn.bin"),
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
        os.path.join(OUT_DIR, "vl10000a_tool.bin"),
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

    meta = {
        "prefix": "vl10000a",
        "workpiece": p.workpiece,
        "n_tracks": int(sc.n_tracks),
        "alternate": bool(sc.alternate),
        "half": False,
        "ball_r": float(p.rb),
        "pcd": float(p.pcd),
        "rp": float(p.rp),
        "skew_angle": float(p.skew_angle),
        "setting_angle": float(p.setting_angle),
        "tip_z": float(p.tip_z),
        "s_cut": [s0, s1],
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
    }
    with open(os.path.join(OUT_DIR, "vl10000a_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)

    def pack_ev(ev):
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
            "pcd_actual": round(float(p.pcd_actual(ev.seat.shift)), 4),
            "ball_center_u": round(float(u_bot + ev.seat.clearance + p.rb), 4),
            "ball_r": float(p.rb),
            "ok": bool(ev.ok),
        }

    m3_r, m3_z = t3.profile(201)
    m3_idx = np.linspace(0, len(m3_r) - 1, 100).astype(int)

    curves = {
        "vl10000a": {
            "ball_d": float(p.ball_d),
            "pcd": float(p.pcd),
            "gothic_r": float(p.gothic_r),
            "skew_angle": float(p.skew_angle),
            "setting_angle": float(p.setting_angle),
            "tip_z": float(p.tip_z),
            "clearance_range": [float(p.clearance_min), float(p.clearance_max)],
            "span_range": [float(p.span_min), float(p.span_max)],
            "t_edge_deg": round(float(np.degrees(prof.t_edge)), 2),
            "exact_sim_um": round(float(np.nanmax(np.abs(dev_exact)) * 1000.0), 3),
            "overcut_min_um": round(float(np.min(gap) * 1000.0), 3),
            "trunc_tail": trunc_tail,
            "arc1_naive": {
                "R": round(float(t1.R), 3),
                **pack_ev(ev1),
            },
            "arc1_audit": {
                "R": round(float(t_opt.R), 3),
                **pack_ev(ev_aud),
            },
            "arc3_multi": {
                "arcs": [
                    {"R": round(float(a.R), 3), "sgn": int(a.sgn), "z0": round(float(a.z0), 3), "z1": round(float(a.z1), 3)}
                    for a in t3.arcs
                ],
                "cyl_d": round(float(2.0 * t3.cyl_r), 3),
                "tip_d": round(float(2.0 * t3.tip_r), 3),
                "prof_r": [round(float(v), 4) for v in m3_r[m3_idx]],
                "prof_z": [round(float(v), 4) for v in m3_z[m3_idx]],
                **pack_ev(ev3),
            },
        }
    }
    with open(os.path.join(OUT_DIR, "curves_data.json"), "w", encoding="utf-8") as fp:
        json.dump(curves, fp, ensure_ascii=False)

    print(f"  -> static tris: {len(s_pos)//3}, dyn tris: {len(d_cut_pos)//3}, tool tris: {len(t_pos)//3}")
    print(f"  -> s_cut: [{s0:.2f}, {s1:.2f}] mm, rays: {len(rays)}")
    print(f"  -> trunc_tail: z={trunc_tail['z_cut']} -> {trunc_tail['z_max']} mm (removed {trunc_tail['removed_mm']} mm)")
    print(f"  -> 1-arc naive: R={t1.R:.3f}, dev={curves['vl10000a']['arc1_naive']['max_dev_um']} um, clr={curves['vl10000a']['arc1_naive']['clearance']}, pcd={curves['vl10000a']['arc1_naive']['pcd_actual']}")
    print(f"  -> 3-arc multi: arcs={[a['R'] for a in curves['vl10000a']['arc3_multi']['arcs']]}, dev={curves['vl10000a']['arc3_multi']['max_dev_um']} um, alpha={curves['vl10000a']['arc3_multi']['alpha_deg']}°, span={curves['vl10000a']['arc3_multi']['span']}, clr={curves['vl10000a']['arc3_multi']['clearance']}")
    print("=== All VL10000A TrackForm data exported successfully ===")


if __name__ == "__main__":
    main()

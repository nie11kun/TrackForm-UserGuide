"""Export real 3D meshes, cutting sweeps, spatial meshing rays, clearance envelopes,
and engineering curves for TrackForm Ep 02: AC2600i Fixed CV-Joint Bell Housing.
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
from trackform.arc_tool import evaluate_arc, fit_arc, fit_arc_chain, fit_arcs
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


def sample_clearance_dict(cl, max_w: float = 38.0, n_rings: int = 28) -> dict:
    k_min = int(cl.i_min)
    w_arr = np.asarray(cl.w, float)
    rho_arr = np.asarray(cl.rho, float)
    w_lo = float(cl.w_head)
    w_hi = min(float(w_arr.max()), float(cl.w_head) + max_w)
    ws_sample = np.linspace(w_lo, w_hi, n_rings)
    rhos_sample = np.interp(ws_sample, w_arr, rho_arr)

    # Dense curve for 2D mini-chart in Act 3
    w_curve = np.linspace(w_lo, min(float(w_arr.max()), 50.0), 60)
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


def export_half_and_curves(raw_data: dict) -> tuple[tuple[float, float], dict]:
    print("=== 1. Exporting ac2600i_half (fine) & computing exact curves ===")
    p = Params.from_texts(raw_data["params"])
    prof = compute_profile(p)
    _, gap = overcut_check(prof, n_t=401, n_phi=601)
    _, _, _, dev_exact, _ = simulate_section(prof, n_y=121, n_phi=1201, normal_points=True)

    # 1-arc naive vs 3-arc G1 tangent
    t1 = fit_arc(prof, 3)
    ev1 = evaluate_arc(prof, t1, p.profile_tol, p.n_basic, n_y=201, n_phi=1601)
    chain3 = fit_arc_chain(prof, 3)
    t3 = fit_arcs(prof, 3, 3, chain3)
    ev3 = evaluate_arc(prof, t3, p.profile_tol, p.n_basic, n_y=201, n_phi=1601)

    ws = workshape(prof, tool=ev3.tool)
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

    # 1. Static workpiece faces (include surf as uint8 so shaders separate chamfer & cutplane!)
    s_pos = work.cut[stat_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    s_nrm = nrm_cut[stat_idx][:, TRI].reshape(-1, 3).astype(np.float32)
    s_mix = np.repeat(work.mix[stat_idx], 6).astype(np.float32)
    s_kind = np.repeat(work.kind[stat_idx], 6).astype(np.uint8)
    s_surf = np.repeat(work.surf[stat_idx], 6).astype(np.uint8)
    stat_meta = pack_buffers(
        os.path.join(OUT_DIR, "ac2600i_half_work_static.bin"),
        [("pos", s_pos), ("nrm", s_nrm), ("mix", s_mix), ("kind", s_kind), ("surf", s_surf)],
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
        os.path.join(OUT_DIR, "ac2600i_half_work_dyn.bin"),
        [
            ("cutPos", d_cut_pos), ("uncutPos", d_uncut_pos),
            ("cutNrm", d_cut_nrm), ("uncutNrm", d_uncut_nrm),
            ("mix", d_mix), ("isRef", d_is_ref), ("rayIdx", d_ray),
            ("sKey", s_key), ("frac", frac),
        ],
    )

    # 3. 3-Arc form cutter mesh (beta=36)
    tool_nrm = smooth_normals(sc.tool.quads, sc.tool.gid)
    t_pos = sc.tool.quads[:, TRI].reshape(-1, 3).astype(np.float32)
    t_nrm = tool_nrm[:, TRI].reshape(-1, 3).astype(np.float32)
    t_kind = np.repeat(sc.tool.kind, 6).astype(np.uint8)
    tool_meta = pack_buffers(
        os.path.join(OUT_DIR, "ac2600i_half_tool.bin"),
        [("pos", t_pos), ("nrm", t_nrm), ("kind", t_kind)],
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

    # 5. Spatial meshing contact rays at s=0
    tf = tool_frame(p, 0.0)
    valid = np.isfinite(prof.phi) & (prof.t <= prof.t_edge + 1e-9)
    t_src = prof.t[valid]
    phi_src = prof.phi[valid]
    rays = []
    for tv in np.linspace(0.05, float(prof.t_edge) * 0.96, 18):
        idx_best = int(np.argmin(np.abs(t_src - tv)))
        S, N = track_point(prof.section, p, float(t_src[idx_best]), float(phi_src[idx_best]))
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

    P0, R0 = tool_pose(sc.path, sc.p, 0.0)
    p_idx = np.linspace(0, len(prof.r) - 1, 48).astype(int)
    prof_world = []
    for idx_p in p_idx:
        local_pt = np.array([float(prof.r[idx_p]), 0.0, float(prof.z[idx_p])])
        w_pt = R0 @ local_pt + P0
        prof_world.append([round(float(v), 4) for v in w_pt])

    cl_b36 = sample_clearance_dict(cl, max_w=38.0, n_rings=28)

    meta = {
        "prefix": "ac2600i_half",
        "workpiece": p.workpiece,
        "n_tracks": int(sc.n_tracks),
        "half": True,
        "ball_r": float(p.rb),
        "pcd": float(p.pcd),
        "rp": float(p.rp),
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
        "clearance": cl_b36,
    }
    with open(os.path.join(OUT_DIR, "ac2600i_half_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)

    print(f"  -> static tris: {len(s_pos)//3}, dyn tris: {len(d_cut_pos)//3}, tool tris: {len(t_pos)//3}")
    print(f"  -> s_cut deg: [{np.degrees(s0):.2f}, {np.degrees(s1):.2f}], rays: {len(rays)}")
    print(f"  -> clearance b36: min_diam={cl_b36['min_diam']} mm, head_diam={cl_b36['head_diam']} mm, head_ok={cl_b36['head_ok']}")

    # Pack curves info
    raw_o = json.loads(json.dumps(raw_data))
    raw_o["params"]["pcd_plane"] = "球面中心 O"
    p_o = Params.from_texts(raw_o["params"])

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
            "clearance": round(float(ev.seat.clearance), 4),
            "pcd_actual": round(float(p.pcd_actual(ev.seat.shift)), 4),
            "ball_center_u": round(float(u_bot + ev.seat.clearance + p.rb), 4),
            "ball_r": float(p.rb),
            "ok": bool(ev.ok),
        }

    m3_r, m3_z = t3.profile(201)
    m3_idx = np.linspace(0, len(m3_r) - 1, 100).astype(int)
    prof_idx = np.linspace(0, len(prof.r) - 1, 90).astype(int)
    tip_idx = np.linspace(0, len(prof.tip_r) - 1, 40).astype(int)

    curves_part = {
        "ball_d": float(p.ball_d),
        "pcd": float(p.pcd),
        "pcd_o_plane": round(float(2.0 * p_o.rp), 3),
        "rp_o_prime": round(float(p.rp), 4),
        "rp_o": round(float(p_o.rp), 4),
        "diff_2rp": round(float(2.0 * (p_o.rp - p.rp)), 3),
        "track_offset": float(p.track_offset),
        "sphere_d": float(p.sphere_d),
        "sphere_center_h": float(p.sphere_center_h),
        "width": float(p.width),
        "mouth_chamfer": float(p.mouth_chamfer),
        "mouth_angle": float(p.mouth_angle),
        "alpha_design": float(p.pressure_angle),
        "conformity": float(p.conformity),
        "clearance_range": [float(p.clearance_min), float(p.clearance_max)],
        "t_edge_deg": round(float(np.degrees(prof.t_edge)), 2),
        "exact_sim_max_um": round(float(np.nanmax(np.abs(dev_exact)) * 1000.0), 3),
        "overcut_min_um": round(float(np.min(gap) * 1000.0), 3),
        "profile": {
            "r": [round(float(v), 4) for v in prof.r[prof_idx]],
            "z": [round(float(v), 4) for v in prof.z[prof_idx]],
            "tip_r": [round(float(v), 4) for v in np.asarray(prof.tip_r, float)[tip_idx]],
            "tip_z": [round(float(v), 4) for v in np.asarray(prof.tip_z, float)[tip_idx]],
        },
        "arc1_naive": {
            "R": round(float(t1.R), 3),
            **pack_ev(ev1),
        },
        "arc3_multi": {
            "arcs": [
                {"R": round(float(a.R), 3), "sgn": int(a.sgn), "z0": round(float(a.z0), 3), "z1": round(float(a.z1), 3)}
                for a in t3.arcs
            ],
            "cyl_d": round(float(2.0 * t3.cyl_r), 3),
            "tip_d": round(float(2.0 * t3.tip_r), 3),
            "z_cyl": round(float(t3.arcs[0].z0), 3),
            "z_tip": round(float(m3_z[-1]), 3),
            "prof_r": [round(float(v), 4) for v in m3_r[m3_idx]],
            "prof_z": [round(float(v), 4) for v in m3_z[m3_idx]],
            **pack_ev(ev3),
        },
        "clearance_b36": cl_b36,
    }
    print(f"  -> 1-arc: R={curves_part['arc1_naive']['R']}, dev={curves_part['arc1_naive']['max_dev_um']} um, alpha={curves_part['arc1_naive']['alpha_deg']}°")
    print(f"  -> 3-arc: arcs={[a['R'] for a in curves_part['arc3_multi']['arcs']]}, dev={curves_part['arc3_multi']['max_dev_um']} um, alpha={curves_part['arc3_multi']['alpha_deg']}°, clr={curves_part['arc3_multi']['clearance']}")
    return (s0, s1), curves_part


def export_full_exterior(raw_data: dict):
    print("=== 2. Exporting ac2600i_full (standard static exterior shell) ===")
    p = Params.from_texts(raw_data["params"])
    prof = compute_profile(p)
    chain3 = fit_arc_chain(prof, 3)
    t3 = fit_arcs(prof, 3, 3, chain3)
    ev3 = evaluate_arc(prof, t3, p.profile_tol, p.n_basic, n_y=201, n_phi=1001)
    ws = workshape(prof, tool=ev3.tool)
    sc = build_scene(ws, half=False, quality="standard")
    work = sc.work
    nrm_cut = smooth_normals(work.cut, work.gid)

    s_pos = work.cut[:, TRI].reshape(-1, 3).astype(np.float32)
    s_nrm = nrm_cut[:, TRI].reshape(-1, 3).astype(np.float32)
    s_mix = np.repeat(work.mix, 6).astype(np.float32)
    s_kind = np.repeat(work.kind, 6).astype(np.uint8)
    s_surf = np.repeat(work.surf, 6).astype(np.uint8)

    stat_meta = pack_buffers(
        os.path.join(OUT_DIR, "ac2600i_full_work_static.bin"),
        [("pos", s_pos), ("nrm", s_nrm), ("mix", s_mix), ("kind", s_kind), ("surf", s_surf)],
    )
    meta = {
        "prefix": "ac2600i_full",
        "workpiece": p.workpiece,
        "half": False,
        "work_static": stat_meta,
    }
    with open(os.path.join(OUT_DIR, "ac2600i_full_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)
    print(f"  -> full exterior tris: {len(s_pos)//3}")


def export_b20_tool(raw_data: dict, s_cut: tuple[float, float]) -> dict:
    print("=== 3. Exporting ac2600i_b20 (beta=20° collision comparison tool) ===")
    raw20 = json.loads(json.dumps(raw_data))
    raw20["params"]["setting_angle"] = "20.0"
    p20 = Params.from_texts(raw20["params"])
    prof20 = compute_profile(p20)
    chain20 = fit_arc_chain(prof20, 3)
    t20 = fit_arcs(prof20, 3, 3, chain20)
    ev20 = evaluate_arc(prof20, t20, p20.profile_tol, p20.n_basic, n_y=201, n_phi=1001)
    ws20 = workshape(prof20, tool=ev20.tool)
    cl20 = ws20.clearance()

    tl_mesh = tool_local(ws20.prof, ws20.tool)
    tl_mesh.gid = vertex_groups(tl_mesh.quads)
    tl_nrm = smooth_normals(tl_mesh.quads, tl_mesh.gid)

    t_pos = tl_mesh.quads[:, TRI].reshape(-1, 3).astype(np.float32)
    t_nrm = tl_nrm[:, TRI].reshape(-1, 3).astype(np.float32)
    t_kind = np.repeat(tl_mesh.kind, 6).astype(np.uint8)
    tool_meta = pack_buffers(
        os.path.join(OUT_DIR, "ac2600i_b20_tool.bin"),
        [("pos", t_pos), ("nrm", t_nrm), ("kind", t_kind)],
    )

    n_samples = 201
    s0, s1 = s_cut
    poses = []
    for s in np.linspace(s0, s1, n_samples):
        P, R = tool_pose(ws20.path, p20, float(s))
        poses.append({
            "s": round(float(s), 6),
            "P": [round(float(v), 5) for v in P],
            "R": [round(float(v), 6) for v in R.reshape(-1)],
        })

    cl_b20 = sample_clearance_dict(cl20, max_w=42.0, n_rings=28)
    meta = {
        "prefix": "ac2600i_b20",
        "setting_angle": 20.0,
        "tool": tool_meta,
        "tool_poses": poses,
        "clearance": cl_b20,
    }
    with open(os.path.join(OUT_DIR, "ac2600i_b20_meta.json"), "w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False)
    print(f"  -> b20 tool tris: {len(t_pos)//3}, min_diam={cl_b20['min_diam']} mm, head_diam={cl_b20['head_diam']} mm, w_min={cl_b20['w_min']} mm")
    return cl_b20


def main():
    raw_data = load_raw_params("AC2600i_钟形壳_参数.json")
    s_cut, curves_part = export_half_and_curves(raw_data)
    export_full_exterior(raw_data)
    cl_b20 = export_b20_tool(raw_data, s_cut)
    curves_part["clearance_b20"] = cl_b20

    curves_out = {"ac2600i": curves_part}
    with open(os.path.join(OUT_DIR, "curves_data.json"), "w", encoding="utf-8") as fp:
        json.dump(curves_out, fp, ensure_ascii=False)
    print("=== All AC2600i TrackForm data exported successfully ===")


if __name__ == "__main__":
    main()

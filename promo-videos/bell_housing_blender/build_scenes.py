"""Build all 7 scenes (act1..act6 + cover) inside live Blender 5.3 MCP
for the brand-new 8-Ball Compact EV Gothic-Arch Fixed CV-Joint Bell Housing
(Phi74.4 inner sphere, width 35.0, ball Phi17.462, PCD Phi68.500, 38 deg 3-arc G1 tangent cutter).
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import importlib
import bell_housing_blib as B
importlib.reload(B)

DATA = B.DATA
FACTS = B.FACTS
BALL_R = B.BALL_R
PCD_R = B.PCD_R
WORLD_MOUTH_Z = B.WORLD_MOUTH_Z
WORLD_CAV_BOT_Z = B.WORLD_CAV_BOT_Z
WORLD_O_Z = B.WORLD_O_Z
WORLD_OP_Z = B.WORLD_OP_Z
S0 = float(FACTS["s_cut_0"])
S1 = float(FACTS["s_cut_1"])

_CAM_PREV_Q = {}


def _key_cam(cam, fr, loc, tgt, lens=None, fstop=None, interp="BEZIER"):
    """Keyframe camera with quaternion hemisphere continuity (ZERO Euler wraparound)."""
    loc_v = Vector(loc)
    tgt_v = Vector(tgt)
    cam.rotation_mode = "QUATERNION"
    cam.location = loc_v
    d = (tgt_v - loc_v).normalized()
    q = d.to_track_quat("-Z", "Y")
    prev_q = _CAM_PREV_Q.get(cam.name)
    if prev_q is not None and prev_q.dot(q) < 0.0:
        q = -q
    _CAM_PREV_Q[cam.name] = q.copy()
    cam.rotation_quaternion = q
    B.key_vec(cam, "location", fr, tuple(loc_v), interp)
    B.key_vec(cam, "rotation_quaternion", fr, tuple(q), interp)
    if lens is not None:
        B.key_prop(cam.data, "lens", fr, float(lens), interp)
    cam.data.dof.use_dof = True
    fdist = max(1.0, (tgt_v - loc_v).length)
    B.key_prop(cam.data, "dof.focus_distance", fr, float(fdist), interp)
    if fstop is not None:
        B.key_prop(cam.data, "dof.aperture_fstop", fr, float(fstop), interp)
    if interp == "CONSTANT":
        _CAM_PREV_Q.pop(cam.name, None)


def _key_hide(ob, frame, hidden, recursive=True):
    ob.hide_render = hidden
    ob.hide_viewport = hidden
    ob.keyframe_insert("hide_render", frame=frame)
    ob.keyframe_insert("hide_viewport", frame=frame)
    if recursive:
        for ch in ob.children:
            _key_hide(ch, frame, hidden, recursive=True)


def _set_rig_pose(rig, s_val, frame=None, interp="LINEAR", use_b20=False):
    P_v, q_v = B.interp_tool_pose(s_val, use_b20=use_b20)
    rig.rotation_mode = "QUATERNION"
    rig.location = P_v
    rig.rotation_quaternion = q_v
    if frame is not None:
        B.key_vec(rig, "location", frame, tuple(P_v), interp)
        B.key_vec(rig, "rotation_quaternion", frame, tuple(q_v), interp)


def _set_rig_PR(rig, P_arr, R_arr):
    m = B.mat4_from_PR(P_arr, R_arr)
    rig.rotation_mode = "QUATERNION"
    rig.location = m.to_translation()
    rig.rotation_quaternion = m.to_quaternion()


def _animate_cutting_keys(ob, f_start, f_end):
    if not ob.data.shape_keys:
        return
    kbs = [kb for kb in ob.data.shape_keys.key_blocks if kb.name != "Basis"]
    n = len(kbs)
    if n == 0:
        return
    sample_frs = sorted(set(list(range(f_start, f_end + 1, 6)) + [f_start, f_end]))
    for fr in sample_frs:
        u = max(0.0, min(1.0, (fr - f_start) / max(1, f_end - f_start)))
        pos = u * n
        for idx, kb in enumerate(kbs):
            if idx == n - 1:
                w = max(0.0, min(1.0, pos - (n - 1)))
            else:
                if pos <= idx:
                    w = 0.0
                elif pos < idx + 1:
                    w = pos - idx
                elif pos < idx + 2:
                    w = (idx + 2) - pos
                else:
                    w = 0.0
            kb.value = w
            kb.keyframe_insert("value", frame=fr)


def _add_datum_ring(name, z_val, radius, color, strength=4.5, tube_r=0.35):
    ang = np.linspace(0.0, 2.0 * math.pi, 65)
    pts = np.column_stack([radius * np.cos(ang), radius * np.sin(ang), np.full(len(ang), z_val)])
    return B.build_curve_tube(name, pts, radius=tube_r, mat=B.mat_emission(name + "_Mat", color, strength))


def build_act1():
    """Act 1 (f 0..479, 0.00-8.00 s):
    Beat 1 (f 0..191): Tight macro push-in on half-sectioned upright bell housing with ruby-ghost
        beta=20 deg cutter plunging into blind end + pulsing crimson clash ring at Ø8.8 mm pinch point.
    Beat 2 (f 192..479): High 3/4 establishing shot revealing full exterior bell housing switching
        to half-sectioned 8-groove sapphire cavity + 5 visible champagne-gold balls.
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=22, exposure=-0.35)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 0, 479

    bell_half = B.build_bell_half("Bell_Half", cutting=False)
    bell_full = B.build_bell_full("Bell_Full")
    balls_half = B.build_steel_balls(count=5, use_half=True, frame_idx=100)
    # Remove ball #0 from Act 1 Beat 1 so the cutter path on Track #0 is unobstructed!
    balls_b2 = balls_half

    m_ghost = B.mat_glass_tint("Mat_RubyGhost_B20", (0.98, 0.10, 0.06), opacity=0.22, emit_strength=2.8)
    rig20, head20 = B.build_form_cutter(
        "Ghost_B20",
        profile_r=DATA["cutter_b20_r"], profile_z=DATA["cutter_b20_z"],
        shank_len=46.0, with_holder=True,
        mat_head=m_ghost, mat_shank=m_ghost,
    )
    rig20.visible_shadow = False
    for ch in rig20.children_recursive:
        ch.visible_shadow = False

    P20_end = DATA["tool20_crit_P"]
    R20_end = DATA["tool20_crit_R"]
    m_end = B.mat4_from_PR(P20_end, R20_end)
    P_end_v = m_end.to_translation()
    q_end_v = m_end.to_quaternion()
    P_start_v = P_end_v + Vector((0.0, -14.0, 22.0))
    rig20.rotation_mode = "QUATERNION"
    rig20.location = P_start_v
    rig20.rotation_quaternion = q_end_v
    B.key_vec(rig20, "location", 0, tuple(P_start_v), "BEZIER")
    B.key_vec(rig20, "location", 24, tuple(P_end_v), "BEZIER")
    B.key_vec(rig20, "location", 191, tuple(P_end_v), "CONSTANT")
    B.key_vec(head20, "rotation_euler", 0, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head20, "rotation_euler", 191, (0.0, 0.0, math.radians(-260.0)), "LINEAR")

    pinch = tuple(FACTS["pinch_pt_20_world"])
    clash_ring = B.build_clash_ring(
        "ClashRing_B20", pinch, radius=11.5,
        rot_euler=(math.radians(90.0), 0.0, 0.0),
        color=(1.0, 0.14, 0.05), strength=8.5, tube_r=0.58,
    )
    for fr_r, sc_r in [(0, 0.80), (24, 1.32), (62, 0.94), (102, 1.28), (144, 0.96), (191, 1.24)]:
        B.key_vec(clash_ring, "scale", fr_r, (sc_r, sc_r, sc_r), "BEZIER")

    # Visibility choreography: Beat 1 (0..191) half + ghost20 + clash_ring
    # Beat 2a (192..300) full exterior rotating -> Beat 2b (301..479) half + 5 champagne balls
    _key_hide(rig20, 0, False); _key_hide(rig20, 191, False); _key_hide(rig20, 192, True)
    _key_hide(clash_ring, 0, False, False); _key_hide(clash_ring, 191, False, False); _key_hide(clash_ring, 192, True, False)

    _key_hide(bell_full, 0, True, False); _key_hide(bell_full, 191, True, False)
    _key_hide(bell_full, 192, False, False); _key_hide(bell_full, 300, False, False); _key_hide(bell_full, 301, True, False)
    B.key_vec(bell_full, "rotation_euler", 192, (0.0, 0.0, math.radians(-20.0)), "LINEAR")
    B.key_vec(bell_full, "rotation_euler", 300, (0.0, 0.0, math.radians(52.0)), "LINEAR")

    _key_hide(bell_half, 0, False, False); _key_hide(bell_half, 191, False, False)
    _key_hide(bell_half, 192, True, False); _key_hide(bell_half, 300, True, False); _key_hide(bell_half, 301, False, False)
    for b in balls_b2:
        _key_hide(b, 0, True, False); _key_hide(b, 300, True, False); _key_hide(b, 301, False, False)

    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, 10.0, 74.0), cavity_fill=True, cavity_loc=(0.0, -18.0, 92.0), cavity_energy=22.0)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (64.0, -152.0, 134.0), (0.0, 18.0, 96.0), lens=48.0, fstop=6.3)
    # Beat 1: Urgent push-in on blind-end mouth lip clash
    _key_cam(cam, 0,   (64.0, -152.0, 134.0), (0.0, 18.0, 96.0), lens=48.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 191, (48.0, -120.0, 120.0), (0.0, 22.0, 94.0), lens=50.0, fstop=6.3, interp="CONSTANT")
    # Beat 2a: High 3/4 exterior bell housing reveal
    _key_cam(cam, 192, (112.0, -172.0, 148.0), (0.0, 0.0, 72.0), lens=44.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 300, (96.0, -162.0, 142.0),  (0.0, 0.0, 72.0), lens=44.0, fstop=6.3, interp="CONSTANT")
    # Beat 2b: Half-sectioned 8-groove cavity + 5 champagne balls
    _key_cam(cam, 301, (56.0, -170.0, 152.0), (0.0, 12.0, 82.0), lens=46.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 479, (28.0, -148.0, 140.0), (0.0, 14.0, 86.0), lens=48.0, fstop=6.3, interp="BEZIER")

    sc.frame_set(90)
    return B.save_blend("act1.blend")


def build_act2():
    """Act 2 (f 480..959, 8.00-16.00 s):
    Beat 1 (f 480..719): Unobstructed mouth-opening axial view looking down into the sky-silver
        46 deg chamfer & all 8 Gothic-arch grooves + glowing cyan laser section + 45 deg gold beads.
    Beat 2 (f 720..959): Side cutaway highlighting sphere center O vs track center O' (4.10 mm offset).
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=22, exposure=-0.35)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 480, 959

    B.build_bell_half("Bell_Half", cutting=False)
    B.build_stage_floor(z=-0.05)

    # Normal Gothic-arch section curve & 45 deg contact beads on Track #0
    sec_pts = np.asarray(DATA["normal_section_3d"], dtype=float).copy()
    sec_pts[:, 1] -= 0.15
    sec_ribbon = B.build_curve_tube(
        "GothicSection_Ribbon", sec_pts, radius=0.45,
        mat=B.mat_emission("Mat_GothicCyan", (0.08, 0.90, 1.0), 6.2),
    )
    beads = []
    m_bead = B.mat_emission("Mat_Bead45_Gold", (1.0, 0.68, 0.04), 7.2)
    for i_b, pt in enumerate(np.asarray(DATA["contact_beads_45_world"], dtype=float)):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=28, ring_count=18, radius=1.05,
            location=(float(pt[0]), float(pt[1]) - 0.25, float(pt[2])),
        )
        bd = bpy.context.active_object
        bd.name = f"ContactBead45_{i_b}"
        bd.data.materials.append(m_bead)
        bd.visible_shadow = False
        beads.append(bd)

    # Datum rings O (sphere center) vs O' (track center) in Beat 2
    ring_O = _add_datum_ring("Datum_O_Cyan", WORLD_O_Z, 34.0, (0.06, 0.88, 1.0), strength=5.0, tube_r=0.45)
    ring_Op = _add_datum_ring("Datum_Op_Orange", WORLD_OP_Z, 34.0, (1.0, 0.42, 0.04), strength=5.2, tube_r=0.45)
    for r in (ring_O, ring_Op):
        _key_hide(r, 480, True, False)
        _key_hide(r, 719, True, False)
        _key_hide(r, 720, False, False)

    # Semi-transparent laser plane cutting through O'
    m_las = B.mat_emission("Mat_LaserDatum", (0.08, 0.72, 1.0), 2.2, alpha=0.18)
    las_plane = B.build_plane_rect("LaserPlane_Op", (0.0, 14.0, WORLD_OP_Z), (82.0, 48.0),
                                   rot_euler=(0.0, 0.0, 0.0), mat=m_las)
    _key_hide(las_plane, 480, True, False)
    _key_hide(las_plane, 719, True, False)
    _key_hide(las_plane, 720, False, False)

    # Keep 4 balls visible on side grooves k != 0 so cavity looks rich without blocking Track #0
    balls = B.build_steel_balls(count=5, use_half=True, frame_idx=100)
    # Hide middle ball (closest to x=0, Track #0)
    mid_idx = int(np.argmin([abs(b.location.x) for b in balls]))
    for idx_b, b in enumerate(balls):
        if idx_b == mid_idx:
            _key_hide(b, 480, True, False)
        else:
            _key_hide(b, 480, False, False)

    B.setup_cinema_lights(target=(0.0, 14.0, 86.0), cavity_fill=True, cavity_loc=(0.0, -8.0, 112.0), cavity_energy=26.0)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (18.0, -96.0, 212.0), (0.0, 16.0, 86.0), lens=44.0, fstop=7.1)
    # Beat 1: High axial view down into open mouth chamfer & 8 grooves
    _key_cam(cam, 480, (18.0, -96.0, 212.0), (0.0, 16.0, 86.0), lens=44.0, fstop=7.1, interp="BEZIER")
    _key_cam(cam, 719, (-12.0, -88.0, 198.0), (0.0, 18.0, 86.0), lens=46.0, fstop=7.1, interp="CONSTANT")
    # Beat 2: Side-front cutaway showing O vs O' offset (4.10 mm)
    _key_cam(cam, 720, (74.0, -152.0, 108.0), (0.0, 10.0, 92.0), lens=50.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 959, (52.0, -138.0, 104.0), (0.0, 12.0, 92.0), lens=50.0, fstop=6.3, interp="BEZIER")

    sc.frame_set(600)
    return B.save_blend("act2.blend")


def build_act3():
    """Act 3 (f 960..1499, 16.00-25.00 s):
    Beat 1 (f 960..1229): Low side-cutaway beta=20 deg cutter plunging to blind end with RUBY
        clearance envelope pinching to Ø8.8 mm + red clash ring at mouth lip.
    Beat 2 (f 1230..1499): Hard cut to high angled cutaway beta=38 deg TiAlN cutter plunging smoothly
        to blind end with EMERALD clearance corridor (Ø17.6 mm, zero collision!).
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=22, exposure=-0.35)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 960, 1499

    B.build_bell_half("Bell_Half", cutting=False)
    B.build_stage_floor(z=-0.05)

    # Beat 1: beta=20 deg cutter + ruby clearance envelope + red clash ring
    m_ruby = B.mat_glass_tint("Mat_RubyCutter", (0.98, 0.10, 0.06), opacity=0.22, emit_strength=2.6)
    rig20, head20 = B.build_form_cutter(
        "Cutter_B20",
        profile_r=DATA["cutter_b20_r"], profile_z=DATA["cutter_b20_z"],
        shank_len=48.0, with_holder=True, mat_head=m_ruby, mat_shank=m_ruby,
    )
    rig20.visible_shadow = False
    for ch in rig20.children_recursive:
        ch.visible_shadow = False

    env20 = B.build_clearance_envelope("Env_B20_Ruby", DATA["cl20_w"], DATA["cl20_rho"],
                                       color=(1.0, 0.12, 0.08), opacity=0.18, emit_strength=2.0)
    env20.parent = rig20

    _set_rig_PR(rig20, DATA["tool20_crit_P"], DATA["tool20_crit_R"])
    B.key_vec(head20, "rotation_euler", 960, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head20, "rotation_euler", 1229, (0.0, 0.0, math.radians(-300.0)), "LINEAR")

    pinch = tuple(FACTS["pinch_pt_20_world"])
    clash_ring = B.build_clash_ring(
        "ClashRing_Act3", pinch, radius=11.0,
        rot_euler=(math.radians(90.0), 0.0, 0.0),
        color=(1.0, 0.12, 0.04), strength=8.5, tube_r=0.55,
    )
    for fr_r, sc_r in [(960, 0.85), (1010, 1.28), (1065, 0.92), (1120, 1.28), (1175, 0.92), (1229, 1.22)]:
        B.key_vec(clash_ring, "scale", fr_r, (sc_r, sc_r, sc_r), "BEZIER")

    # Beat 2: beta=38 deg TiAlN 3-arc cutter + emerald clearance corridor
    rig38, head38 = B.build_form_cutter(
        "Cutter_B38", shank_len=48.0, with_holder=True, show_3arc_ribs=False,
    )
    env38 = B.build_clearance_envelope("Env_B38_Emerald", DATA["cl38_w"], DATA["cl38_rho"],
                                       color=(0.08, 0.92, 0.45), opacity=0.15, emit_strength=1.6)
    env38.parent = rig38

    _set_rig_PR(rig38, DATA["tool38_crit_P"], DATA["tool38_crit_R"])
    B.key_vec(head38, "rotation_euler", 1230, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head38, "rotation_euler", 1499, (0.0, 0.0, math.radians(-300.0)), "LINEAR")

    safe_ring = B.build_clash_ring(
        "SafeRing_Act3", (0.0, 32.0, WORLD_MOUTH_Z - 1.5), radius=13.5,
        rot_euler=(math.radians(90.0), 0.0, 0.0),
        color=(0.08, 0.96, 0.46), strength=5.0, tube_r=0.40,
    )

    _key_hide(rig20, 960, False); _key_hide(rig20, 1229, False); _key_hide(rig20, 1230, True)
    _key_hide(clash_ring, 960, False, False); _key_hide(clash_ring, 1229, False, False); _key_hide(clash_ring, 1230, True, False)
    _key_hide(rig38, 960, True); _key_hide(rig38, 1229, True); _key_hide(rig38, 1230, False)
    _key_hide(safe_ring, 960, True, False); _key_hide(safe_ring, 1229, True, False); _key_hide(safe_ring, 1230, False, False)

    B.setup_cinema_lights(target=(0.0, 14.0, 92.0), cavity_fill=True, cavity_loc=(0.0, -22.0, 102.0), cavity_energy=24.0)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (118.0, -108.0, 98.0), (0.0, 20.0, 94.0), lens=46.0, fstop=6.3)
    # Beat 1: Low side-cutaway clash view
    _key_cam(cam, 960,  (118.0, -108.0, 98.0), (0.0, 20.0, 94.0), lens=46.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 1229, (98.0, -96.0, 94.0),   (0.0, 22.0, 94.0), lens=48.0, fstop=6.3, interp="CONSTANT")
    # Beat 2: Hard cut to high angled cutaway emerald safe corridor
    _key_cam(cam, 1230, (98.0, -124.0, 148.0), (0.0, 18.0, 94.0), lens=46.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 1499, (78.0, -112.0, 138.0), (0.0, 20.0, 94.0), lens=48.0, fstop=6.3, interp="BEZIER")

    sc.frame_set(1080)
    return B.save_blend("act3.blend")


def build_act4():
    """Act 4 (f 1500..2159, 25.00-36.00 s) — MANDATORY STANDALONE 3D 3-ARC FORM CUTTER SHOWCASE!
    Beat 1 (f 1500..1829): Macro 180 deg orbit around floating 6-flute rose-gold TiAlN 3-arc cutter
        with 3 glowing color-coded G1 tangent arc meridian ribs + glowing flat tip ring (Phi8.10).
    Beat 2 (f 1830..2159): Crisp telephoto 1:1 upright front profile matching the CAD blueprint above it!
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=24, exposure=-0.35)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 1500, 2159

    rig, head = B.build_form_cutter(
        "Cutter_3Arc_Showcase",
        shank_len=28.0, with_holder=True, show_3arc_ribs=True,
    )
    rig.rotation_mode = "XYZ"
    rig.location = Vector((0.0, 0.0, 4.0))
    rig.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")

    # Gentle spin on head flutes in Beat 1, freeze clean symmetric angle in Beat 2
    B.key_vec(head, "rotation_euler", 1500, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 1829, (0.0, 0.0, math.radians(-240.0)), "BEZIER")
    B.key_vec(head, "rotation_euler", 1830, (0.0, 0.0, math.radians(-240.0)), "LINEAR")
    B.key_vec(head, "rotation_euler", 2159, (0.0, 0.0, math.radians(-240.0)), "LINEAR")

    # Also build subtle floating horizontal datum lines marking z_cyl and tip_z in Beat 2
    B.setup_cinema_lights(target=(0.0, 0.0, 4.0), cavity_fill=True, cavity_loc=(0.0, -24.0, 10.0), cavity_energy=10.0, scale=0.85)

    _CAM_PREV_Q.clear()
    # Position target slightly HIGHER (z=+15..+18) so the floating cutter sits neatly in LOWER-CENTER half,
    # leaving the TOP 50% crisp steel-blue studio space for the 1:1 3-arc CAD blueprint card!
    cam = B.make_camera("Camera", (34.0, -54.0, 24.0), (0.0, 0.0, 10.0), lens=50.0, fstop=7.1)
    # Beat 1: Dynamic macro orbit showing 6 flutes + 3 color-coded tangent arc ribs
    _key_cam(cam, 1500, (34.0, -54.0, 24.0),  (0.0, 0.0, 10.0), lens=50.0, fstop=7.1, interp="BEZIER")
    _key_cam(cam, 1665, (-28.0, -58.0, 22.0), (0.0, 0.0, 10.0), lens=50.0, fstop=7.1, interp="BEZIER")
    _key_cam(cam, 1829, (18.0, -60.0, 18.0),  (0.0, 0.0, 11.0), lens=52.0, fstop=7.1, interp="BEZIER")
    # Beat 2: Upright 1:1 telephoto front profile matching the CAD blueprint directly above!
    _key_cam(cam, 1830, (0.0, -78.0, 14.0), (0.0, 0.0, 14.0), lens=72.0, fstop=8.0, interp="BEZIER")
    _key_cam(cam, 2159, (0.0, -72.0, 13.5), (0.0, 0.0, 13.5), lens=72.0, fstop=8.0, interp="BEZIER")

    sc.frame_set(1960)
    return B.save_blend("act4.blend")


def build_act5():
    """Act 5 (f 2160..2609, 36.00-43.50 s):
    Beat 1 (f 2160..2399): Full-stroke beta=38 deg progressive CNC cutting (24 shape keys)
        with orange sparks & rotating 6-flute TiAlN cutter on Track #0.
    Beat 2 (f 2400..2609): Close-up of champagne-gold steel balls reciprocating in phase inside
        sapphire grooves + cyan metrology laser sweep.
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=22, exposure=-0.35)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 2160, 2609

    bell_cut = B.build_bell_half("Bell_Half_Cutting", cutting=True, n_cut_keys=24)
    bell_done = B.build_bell_half("Bell_Half_Done", cutting=False)
    rig, head = B.build_form_cutter("Cutter_Cutting", shank_len=48.0, with_holder=True, show_3arc_ribs=False)
    sparks = B.build_cutting_sparks("Act5_Sparks", origin=(0.0, 1.5, 2.5), count=56, seed=38, strength=14.0)
    sparks.parent = rig

    # Animate progressive tool sweep along [S0, S1]
    n_k = 10
    for i in range(n_k):
        u = i / (n_k - 1)
        fr = int(round(2160 + u * (2399 - 2160)))
        sv = S0 + u * (S1 - S0)
        _set_rig_pose(rig, sv, frame=fr, interp="LINEAR", use_b20=False)
    _animate_cutting_keys(bell_cut, 2160, 2399)
    B.key_vec(head, "rotation_euler", 2160, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 2399, (0.0, 0.0, math.radians(-360.0 * 10)), "LINEAR")

    # Beat 2: 5 visible champagne-gold steel balls reciprocating smoothly in phase
    balls = B.build_steel_balls(count=5, use_half=True, frame_idx=0)
    bf = DATA["ball_frames_half_world"]
    n_bf = len(bf)
    for fr in range(2400, 2610, 6):
        u = ((fr - 2400) / 110.0) % 1.0
        idx = int(round(u * (n_bf - 1)))
        for k, b in enumerate(balls):
            pos = bf[idx, k]
            B.key_vec(b, "location", fr, (float(pos[0]), float(pos[1]), float(pos[2])), "LINEAR")

    m_las = B.mat_emission("Mat_MetrologyLaser", (0.06, 0.88, 1.0), 4.8, alpha=0.32)
    laser = B.build_plane_rect("MetrologyLaser", (0.0, 12.0, WORLD_CAV_BOT_Z + 12.0), (88.0, 1.2),
                               rot_euler=(0.0, 0.0, 0.0), mat=m_las)
    B.key_vec(laser, "location", 2400, (0.0, 12.0, WORLD_CAV_BOT_Z + 8.0), "BEZIER")
    B.key_vec(laser, "location", 2520, (0.0, 12.0, WORLD_MOUTH_Z - 4.0), "BEZIER")
    B.key_vec(laser, "location", 2609, (0.0, 12.0, WORLD_OP_Z), "BEZIER")

    _key_hide(bell_cut, 2160, False, False); _key_hide(bell_cut, 2399, False, False); _key_hide(bell_cut, 2400, True, False)
    _key_hide(bell_done, 2160, True, False); _key_hide(bell_done, 2399, True, False); _key_hide(bell_done, 2400, False, False)
    _key_hide(rig, 2160, False); _key_hide(rig, 2399, False); _key_hide(rig, 2400, True)
    _key_hide(sparks, 2160, False, False); _key_hide(sparks, 2399, False, False); _key_hide(sparks, 2400, True, False)
    for b in balls:
        _key_hide(b, 2160, True, False); _key_hide(b, 2399, True, False); _key_hide(b, 2400, False, False)
    _key_hide(laser, 2160, True, False); _key_hide(laser, 2399, True, False); _key_hide(laser, 2400, False, False)

    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, 14.0, 88.0), cavity_fill=True, cavity_loc=(0.0, -20.0, 96.0), cavity_energy=24.0)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (66.0, -142.0, 128.0), (0.0, 16.0, 88.0), lens=46.0, fstop=6.3)
    _key_cam(cam, 2160, (66.0, -142.0, 128.0), (0.0, 16.0, 88.0), lens=46.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 2399, (48.0, -124.0, 120.0), (0.0, 20.0, 86.0), lens=48.0, fstop=6.3, interp="CONSTANT")
    _key_cam(cam, 2400, (36.0, -128.0, 118.0), (0.0, 16.0, 88.0), lens=48.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 2609, (-20.0, -120.0, 116.0), (0.0, 16.0, 88.0), lens=48.0, fstop=6.3, interp="BEZIER")

    sc.frame_set(2280)
    return B.save_blend("act5.blend")


def build_act6():
    """Act 6 (f 2610..3119, 43.50-52.00 s):
    Dual-hero turntable: half-sectioned 8-ball bell housing (5 champagne-gold balls visible) +
    hovering 3-arc G1 tangent form cutter with 3 glowing ribs, framed cleanly so the Douyin safe-zone
    two-choice CTA card (x=48..884, y=880..1240) never clashes with hero geometry.
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=22, exposure=-0.35)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 2610, 3119

    hero_grp = B.link(bpy.data.objects.new("DualHero_Group", None))
    bell = B.build_bell_half("Bell_Finale", cutting=False)
    bell.parent = hero_grp
    balls = B.build_steel_balls(count=5, use_half=True, frame_idx=100)
    for b in balls:
        b.parent = hero_grp

    rig, head = B.build_form_cutter("Cutter_Finale", shank_len=34.0, with_holder=True, show_3arc_ribs=True)
    rig.parent = hero_grp
    rig.rotation_mode = "XYZ"
    rig.location = Vector((-44.0, -18.0, 118.0))
    rig.rotation_euler = Euler((math.radians(-26.0), math.radians(18.0), 0.0), "XYZ")
    B.key_vec(head, "rotation_euler", 2610, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 3119, (0.0, 0.0, math.radians(-240.0)), "LINEAR")

    B.key_vec(hero_grp, "rotation_euler", 2610, (0.0, 0.0, math.radians(-18.0)), "LINEAR")
    B.key_vec(hero_grp, "rotation_euler", 2879, (0.0, 0.0, math.radians(24.0)), "BEZIER")
    B.key_vec(hero_grp, "rotation_euler", 3119, (0.0, 0.0, math.radians(16.0)), "BEZIER")

    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, 0.0, 82.0), cavity_fill=True, cavity_loc=(-10.0, -24.0, 96.0), cavity_energy=24.0)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (68.0, -192.0, 134.0), (-6.0, 0.0, 80.0), lens=44.0, fstop=6.3)
    # Beat 1: Full dual-hero turntable
    _key_cam(cam, 2610, (68.0, -192.0, 134.0), (-6.0, 0.0, 80.0), lens=44.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 2879, (46.0, -184.0, 128.0), (-6.0, 0.0, 80.0), lens=44.0, fstop=6.3, interp="BEZIER")
    # Beat 2: Pulled slightly down/up target so hero gleams unobstructed BELOW the top-zone CTA card!
    _key_cam(cam, 2880, (54.0, -206.0, 136.0), (-8.0, 0.0, 118.0), lens=42.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 3119, (46.0, -198.0, 132.0), (-8.0, 0.0, 118.0), lens=42.0, fstop=6.3, interp="BEZIER")

    sc.frame_set(2760)
    return B.save_blend("act6.blend")


def build_cover():
    """Dedicated 4K portrait hero cover scene (lower 52% clean 3/4 view)."""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=2160, res_y=3840, samples=64, adaptive_threshold=0.015,
                        exposure=-0.32, motion_blur=False)
    B.setup_studio_world(sc)
    sc.frame_start, sc.frame_end = 0, 0

    B.build_bell_half("Bell_Cover", cutting=False)
    balls = B.build_steel_balls(count=5, use_half=True, frame_idx=100)
    # Remove ball closest to x=0 so the 3-arc cutter stands heroically inside Track #0
    mid_idx = int(np.argmin([abs(b.location.x) for b in balls]))
    bpy.data.objects.remove(balls[mid_idx], do_unlink=True)

    rig, head = B.build_form_cutter("Cutter_Cover", shank_len=38.0, with_holder=True, show_3arc_ribs=True)
    _set_rig_pose(rig, 0.0, use_b20=False)
    head.rotation_euler = Euler((0.0, 0.0, math.radians(-16.0)), "XYZ")

    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, 10.0, 82.0), cavity_fill=True, cavity_loc=(0.0, -24.0, 98.0), cavity_energy=26.0)

    # Target raised to z=120 so hero sits cleanly in the LOWER 52% of the 9:16 canvas!
    B.make_camera("Camera", (92.0, -184.0, 146.0), (0.0, 10.0, 118.0), lens=42.0, fstop=7.1, focus_dist=215.0)
    return B.save_blend("cover.blend")


_BUILDERS = {
    "act1": build_act1,
    "act2": build_act2,
    "act3": build_act3,
    "act4": build_act4,
    "act5": build_act5,
    "act6": build_act6,
    "cover": build_cover,
}


def build_one(name):
    if name not in _BUILDERS:
        raise ValueError(f"Unknown scene '{name}'. Choices: {list(_BUILDERS)}")
    return _BUILDERS[name]()


def build_all():
    return {name: fn() for name, fn in _BUILDERS.items()}


if __name__ == "__main__":
    print(build_all())

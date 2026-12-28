"""Build all 7 Act scenes + Title + Cover .blend files inside Blender 5.3 MCP
for the brand-new original high-torque EV Star Race (Phi68.4 x 26.6, ball Phi22.225, R13.080 cutter).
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

import star_race_blib as B

DATA = B.DATA
FACTS = B.FACTS
Z_EQ = B.Z_EQ
PCD_R = B.PCD_R
BALL_R = B.BALL_R
WIDTH = B.WIDTH

_CAM_PREV_Q = {}


def _key_cam(cam, fr, loc, tgt, lens=None, fstop=None, interp="BEZIER"):
    """Keyframe camera with QUATERNION hemisphere continuity — ZERO Euler wraparound spinouts!"""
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
    ob.keyframe_insert("hide_render", frame=frame)
    if recursive:
        for ch in ob.children:
            _key_hide(ch, frame, hidden, recursive=True)


def _set_rig_pose(rig, s_val, frame=None, interp="LINEAR"):
    P_v, q_v = B.interp_tool_pose(s_val)
    rig.rotation_mode = "QUATERNION"
    rig.location = P_v
    rig.rotation_quaternion = q_v
    if frame is not None:
        B.key_vec(rig, "location", frame, tuple(P_v), interp)
        B.key_vec(rig, "rotation_quaternion", frame, tuple(q_v), interp)


def _set_rig_pose_emag(rig, s_val, frame=None, interp="LINEAR"):
    P_v, q_v = B.interp_tool_pose_emag(s_val)
    rig.rotation_mode = "QUATERNION"
    rig.location = P_v
    rig.rotation_quaternion = q_v
    if frame is not None:
        B.key_vec(rig, "location", frame, tuple(P_v), interp)
        B.key_vec(rig, "rotation_quaternion", frame, tuple(q_v), interp)


def _animate_cutting_keys(ob, f_start, f_mid_slow, f_end, u_slow=0.84):
    if not ob.data.shape_keys:
        return
    kbs = [kb for kb in ob.data.shape_keys.key_blocks if kb.name != "Basis"]
    n = len(kbs)
    if n == 0:
        return

    def u_at_frame(fr):
        if fr <= f_start:
            return 0.0
        if fr <= f_mid_slow:
            return u_slow * (fr - f_start) / max(1, f_mid_slow - f_start)
        if fr >= f_end:
            return 1.0
        return u_slow + (1.0 - u_slow) * (fr - f_mid_slow) / max(1, f_end - f_mid_slow)

    sample_frs = sorted(set(list(range(f_start, f_end + 1, 4)) + [f_start, f_mid_slow, f_end]))
    for fr in sample_frs:
        pos = u_at_frame(fr) * n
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


def _contact_center_world():
    P0 = np.asarray(DATA["tool_P_world"][B.IDX_S0], dtype=float)
    R0 = np.asarray(DATA["tool_R_world"][B.IDX_S0], dtype=float)
    c_loc = np.asarray(DATA["contact_3d_local"], dtype=float)
    return Vector(tuple(np.mean(c_loc @ R0.T + P0, axis=0)))


def _contact_center_emag():
    c_w = _contact_center_world()
    p_e = B.to_emag_pts([c_w.x, c_w.y, c_w.z])
    return Vector((float(p_e[0]), float(p_e[1]), float(p_e[2])))


def _build_clash_ring(center, radius=12.0):
    cd = bpy.data.curves.new("ClashRing_Curve", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = 0.45
    cd.bevel_resolution = 5
    sp = cd.splines.new("POLY")
    n_p = 48
    sp.points.add(n_p)
    for i in range(n_p + 1):
        a = 2.0 * math.pi * i / n_p
        sp.points[i].co = (radius * math.cos(a), -2.4, radius * math.sin(a), 1.0)
    ring = B.link(bpy.data.objects.new("ClashRing", cd))
    ring.location = Vector(center)
    ring.data.materials.append(B.mat_emission("Mat_ClashRing", (1.0, 0.12, 0.06), 9.0))
    ring.visible_shadow = False
    return ring


def build_act1():
    """Act 1 (f 0..215, 0-7.2s):
    Beat 1 (f 0..105): Instant '汽车球笼星形套' recognition — upright 6-petal Star Race on slim
        inner-bore mandrel with 5 mirror-chrome Phi22.225 balls seated in grooves k=1..5, open front
        Track #0 pierced by ruby-crystal R11.11 ghost cutter + pulsing crimson clash ring.
    Beat 2 (f 106..215): Hard cut to EMAG suspended-mandrel 38-deg R13.08 CNC machining hero.
    """
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 0, 215

    # ---- Beat 1 Assets: Upright Hero Star Race + 5 chrome balls + slim inner-bore mandrel ----
    hero_race = B.build_star_race("StarRace_Hero", mode="full", emag=False)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=96, radius=12.5, depth=WIDTH + 24.0,
        location=(0.0, 0.0, (WIDTH - 24.0) * 0.5),
    )
    mandrel_col = bpy.context.active_object
    mandrel_col.name = "Hero_MandrelColumn"
    mandrel_col.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in mandrel_col.data.polygons])
    mandrel_col.data.materials.append(B.mat_holder_dark("Hero_MandrelMat"))

    hero_balls = []
    b0 = np.asarray(DATA["ball_center_s0_world"], dtype=float)
    m_chrome = B.mat_chrome_ball("Hero_ChromeBallMat")
    for k in range(1, 6):
        ang = math.radians(60.0 * k)
        ca, sa = math.cos(ang), math.sin(ang)
        bx = float(b0[0] * ca - b0[1] * sa)
        by = float(b0[0] * sa + b0[1] * ca)
        bz = float(b0[2])
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=48, ring_count=32, radius=BALL_R,
            location=(bx, by, bz),
        )
        b_ob = bpy.context.active_object
        b_ob.name = f"Hero_SteelBall_{k}"
        b_ob.data.polygons.foreach_set("use_smooth", [True] * len(b_ob.data.polygons))
        b_ob.data.materials.append(m_chrome)
        hero_balls.append(b_ob)

    m_ghost = B.mat_ghost_red("Mat_GhostBallCutter")
    rig_nb, head_nb = B.build_form_cutter(
        "Ghost_R1111",
        profile_r=DATA["cutter_nb_r"],
        profile_z=DATA["cutter_nb_z"],
        with_holder=False, shank_len=24.0,
        mat_head=m_ghost, mat_shank=m_ghost,
    )
    rig_nb.visible_shadow = False
    for ch in rig_nb.children_recursive:
        ch.visible_shadow = False

    c_w = _contact_center_world()
    ring = _build_clash_ring((c_w.x, c_w.y, c_w.z), radius=11.8)

    # ---- Beat 2 Assets: EMAG suspended Star Race + Upper Spindle + lower R13.08 cutter ----
    emag_race = B.build_star_race("StarRace_EMAG", mode="full", emag=True)
    upper_spindle = B.build_emag_upper_spindle(z_top=B.EMAG_Z_TOP, z_bot=B.EMAG_Z_BOT)

    rig_opt, head_opt = B.build_form_cutter("Cutter_R1308", with_holder=True, emag_collar=True, shank_len=28.0)
    _set_rig_pose_emag(rig_opt, 0.0)

    sparks = B.build_cutting_sparks("Act1_Sparks", origin=(0.0, 2.0, 2.0), count=50, seed=11, strength=16.0)
    sparks.parent = rig_opt

    floor = B.build_stage_floor(z=-24.0, size=2200.0)
    B.key_vec(floor, "location", 0, (0.0, 0.0, -24.0), "CONSTANT")
    B.key_vec(floor, "location", 105, (0.0, 0.0, -24.0), "CONSTANT")
    B.key_vec(floor, "location", 106, (0.0, 0.0, -98.0), "CONSTANT")

    B.setup_cinema_lights(target=(0.0, -10.0, 32.0), bore_boost=1.35, cutter_boost=1.50, scale=1.10)

    # Frame-0 explosive clash plunge: ruby R11.11 ghost slams into upright front Track #0 at f 5
    P_hit, q_hit = B.interp_tool_pose(0.0)
    P_start = P_hit + Vector((0.0, -10.0, 8.0))
    rig_nb.location = P_start
    rig_nb.rotation_quaternion = q_hit
    B.key_vec(rig_nb, "location", 0, tuple(P_start), "LINEAR")
    B.key_vec(rig_nb, "location", 5, tuple(P_hit), "BEZIER")
    B.key_vec(rig_nb, "location", 105, tuple(P_hit), "CONSTANT")

    # Visibility handoff at f 105 -> f 106
    for ob_b1 in [hero_race, mandrel_col, ring, rig_nb] + hero_balls:
        rec = (ob_b1 is rig_nb)
        _key_hide(ob_b1, 0, False, recursive=rec)
        _key_hide(ob_b1, 105, False, recursive=rec)
        _key_hide(ob_b1, 106, True, recursive=rec)

    for ob_b2 in [emag_race, upper_spindle, rig_opt, sparks]:
        rec = (ob_b2 in (upper_spindle, rig_opt))
        _key_hide(ob_b2, 0, True, recursive=rec)
        _key_hide(ob_b2, 105, True, recursive=rec)
        _key_hide(ob_b2, 106, False, recursive=rec)

    for fr_r, sc_r in [(0, 0.85), (5, 1.25), (28, 0.95), (52, 1.20), (78, 0.95), (105, 1.20)]:
        B.key_vec(ring, "scale", fr_r, (sc_r, sc_r, sc_r), "BEZIER")

    B.key_vec(head_opt, "rotation_euler", 106, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head_opt, "rotation_euler", 215, (0.0, 0.0, math.radians(-360.0 * 9)), "LINEAR")

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (52.0, -118.0, 96.0), (0.0, -4.0, 18.0), lens=48.0, fstop=5.6)
    # Beat 1 (0..105): High 3/4 establishing hero framing all 6 petals + 5 symmetric equator balls + ruby clash
    _key_cam(cam, 0,   (52.0, -118.0, 96.0), (0.0, -4.0, 18.0), lens=48.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 105, (38.0, -104.0, 82.0), (0.0, -6.0, 17.0), lens=48.0, fstop=5.6, interp="CONSTANT")
    # Beat 2 (106..215): Hard cut to wide 3/4 EMAG CNC machining hero
    _key_cam(cam, 106, (86.0, -112.0, 54.0), (0.0, -10.0, 48.0), lens=45.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 215, (72.0, -96.0, 52.0),  (0.0, -12.0, 47.0), lens=45.0, fstop=5.6, interp="BEZIER")
    sc.frame_set(15)
    return B.save_blend("act1.blend")


def build_title():
    """Title slam (f 216..284, 7.2-9.5s): Black silence break -> rim-lit 6-flute R13.08 crown facing camera."""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.35, bg_bot=(0.22, 0.25, 0.30), bg_top=(0.48, 0.54, 0.62))
    sc.frame_start, sc.frame_end = 216, 284

    rig, head = B.build_form_cutter("Cutter_Title", with_holder=False, shank_len=36.0)
    rig.rotation_mode = "XYZ"
    rig.location = Vector((0.0, 0.0, -2.0))
    rig.rotation_euler = Euler((math.radians(108.0), math.radians(-16.0), 0.0), "XYZ")
    B.key_vec(head, "rotation_euler", 225, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 284, (0.0, 0.0, math.radians(115.0)), "LINEAR")

    l_rim1 = B.area_light("Title_KeyL", (58.0, 100.0), (-40.0, -36.0, 24.0), 6.2, (1.0, 0.92, 0.80), (0, 0, 2), 70.0)
    l_rim2 = B.area_light("Title_RimR", (55.0, 100.0), (42.0, 24.0, 22.0), 6.8, (0.85, 0.93, 1.0), (0, 0, 2), 70.0)
    l_fill = B.area_light("Title_Fill", (68.0, 78.0), (8.0, -50.0, -10.0), 4.8, (1.0, 0.95, 0.88), (0, 0, 0), 82.0)
    for lo in (l_rim1, l_rim2, l_fill):
        orig_e = lo.data.energy
        lo.data.energy = 0.0
        lo.data.keyframe_insert("energy", frame=216)
        lo.data.keyframe_insert("energy", frame=224)
        lo.data.energy = orig_e * 1.45
        lo.data.keyframe_insert("energy", frame=227)
        lo.data.energy = orig_e
        lo.data.keyframe_insert("energy", frame=255)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (6.0, -56.0, 15.0), (0.0, 0.0, 4.2), lens=52.0, fstop=5.6)
    _key_cam(cam, 225, (6.0, -56.0, 15.0), (0.0, 0.0, 4.2), lens=52.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 284, (2.0, -47.0, 12.0), (0.0, 0.0, 3.8), lens=52.0, fstop=5.6, interp="BEZIER")
    sc.frame_set(245)
    return B.save_blend("title.blend")


def build_act2():
    """Act 2 (f 285..464, 9.5-15.5s): Tight full star race turntable -> macro Track #0 + Phi22.23 ball."""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 285, 464

    race = B.build_star_race("StarRace_Full", mode="full")
    ball_pos = tuple(DATA["ball_center_s0_world"])
    ball = B.build_steel_ball("Act2_SteelBall", loc=ball_pos, radius=BALL_R)
    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, 0.0, WIDTH * 0.5), bore_boost=1.25, scale=1.02)

    B.key_vec(race, "rotation_euler", 285, (0.0, 0.0, math.radians(-28.0)), "LINEAR")
    B.key_vec(race, "rotation_euler", 369, (0.0, 0.0, math.radians(125.0)), "LINEAR")
    B.key_vec(race, "rotation_euler", 370, (0.0, 0.0, 0.0), "CONSTANT")
    B.key_vec(race, "rotation_euler", 464, (0.0, 0.0, 0.0), "LINEAR")

    _key_hide(ball, 285, True, recursive=False)
    _key_hide(ball, 369, True, recursive=False)
    _key_hide(ball, 370, False, recursive=False)
    bx, by, bz = ball_pos
    B.key_vec(ball, "location", 370, (bx, by - 9.0, bz + 14.0), "BEZIER")
    B.key_vec(ball, "location", 404, (bx, by, bz), "BEZIER")
    B.key_vec(ball, "location", 464, (bx, by, bz), "BEZIER")

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (36.0, -124.0, 62.0), (0.0, 0.0, WIDTH * 0.5 + 4.5), lens=50.0, fstop=5.6)
    _key_cam(cam, 285, (36.0, -124.0, 62.0), (0.0, 0.0, WIDTH * 0.5 + 4.5), lens=50.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 369, (-24.0, -116.0, 56.0), (0.0, 0.0, WIDTH * 0.5 + 4.5), lens=50.0, fstop=5.6, interp="CONSTANT")
    _key_cam(cam, 370, (26.0, -90.0, 36.0),   (0.0, by, bz + 4.5), lens=52.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 464, (16.0, -76.0, 30.0),   (0.0, by, bz + 3.5), lens=52.0, fstop=6.3, interp="BEZIER")
    sc.frame_set(330)
    return B.save_blend("act2.blend")


def build_act3():
    """Act 3 (f 465..734, 15.5-24.5s): Horizontal bisected cutaway + laser slice + 44 deg contact beads."""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 465, 734

    B.build_star_race("StarRace_Cut", mode="cutaway")
    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, -PCD_R * 0.85, Z_EQ), bore_boost=1.30, scale=1.04)

    m_plane = B.mat_emission("Mat_LaserSlice", (0.02, 0.55, 0.96), 2.4, alpha=0.22)
    slice_plane = B.build_plane_rect(
        "LaserSlicePlane", (0.0, -PCD_R + 5.0, Z_EQ + 0.15), (24.0, 14.5),
        rot_euler=(0.0, 0.0, 0.0), mat=m_plane,
    )
    B.key_vec(slice_plane, "scale", 465, (0.05, 0.05, 1.0), "BEZIER")
    B.key_vec(slice_plane, "scale", 510, (1.0, 1.0, 1.0), "BEZIER")

    sec_pts = np.asarray(DATA["normal_section_3d"], dtype=float).copy()
    sec_pts[:, 2] += 0.20
    B.build_curve_tube("EllipseCurve_3D", sec_pts, radius=0.34, mat=B.mat_emission("Mat_EllipseRibbon", (0.12, 0.90, 1.0), 6.0))

    ball_pos = tuple(DATA["ball_center_s0_world"])
    bx, by, bz = ball_pos
    ball = B.build_steel_ball("SteelBall_2223", loc=ball_pos, radius=BALL_R)
    B.key_vec(ball, "location", 465, (bx, by - 11.0, bz + 18.0), "BEZIER")
    B.key_vec(ball, "location", 550, (bx, by - 4.5, bz + 8.5), "BEZIER")
    B.key_vec(ball, "location", 600, (bx, by, bz), "BEZIER")
    B.key_vec(ball, "location", 734, (bx, by, bz), "BEZIER")
    ball_glass = B.build_steel_ball("SteelBall_2223_Glass", loc=ball_pos, radius=BALL_R)
    ball_glass.data.materials.clear()
    ball_glass.data.materials.append(B.mat_glass_shell("Mat_BallGlass44", tint=(0.62, 0.84, 1.0), opacity=0.14))
    ball_glass.visible_shadow = False
    _key_hide(ball, 465, False, recursive=False)
    _key_hide(ball, 599, False, recursive=False)
    _key_hide(ball, 600, True, recursive=False)
    _key_hide(ball_glass, 465, True, recursive=False)
    _key_hide(ball_glass, 599, True, recursive=False)
    _key_hide(ball_glass, 600, False, recursive=False)

    m_bead = B.mat_emission("Mat_ContactBead44", (1.0, 0.62, 0.02), 6.5)
    for i_b, pt in enumerate(np.asarray(DATA["contact_beads_44_world"], dtype=float)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=0.90, location=(float(pt[0]), float(pt[1]), float(pt[2]) + 0.25))
        bead = bpy.context.active_object
        bead.name = f"ContactBead44_{i_b}"
        bead.data.materials.append(m_bead)
        bead.visible_shadow = False
        _key_hide(bead, 465, True, recursive=False)
        _key_hide(bead, 599, True, recursive=False)
        _key_hide(bead, 600, False, recursive=False)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (24.0, -106.0, 64.0), (0.0, -27.0, Z_EQ + 18.0), lens=50.0, fstop=6.3)
    _key_cam(cam, 465, (24.0, -106.0, 64.0), (0.0, -27.0, Z_EQ + 18.0), lens=50.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 575, (16.0, -90.0, 58.0),  (0.0, -27.0, Z_EQ + 17.0), lens=52.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 734, (6.0, -84.0, 54.0),   (0.0, -27.0, Z_EQ + 16.5), lens=52.0, fstop=6.3, interp="BEZIER")
    sc.frame_set(640)
    return B.save_blend("act3.blend")


def build_act4():
    """Act 4 (f 735..1034, 24.5-34.5s): Sapphire glass entry -> dense quaternion EXTREME MACRO 3D contact arc!"""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 735, 1034

    race_glass = B.build_star_race("StarRace_Glass", mode="glass")
    rig, head = B.build_form_cutter("Cutter_R1308", with_holder=False, shank_len=30.0)

    P_hit, q_hit = B.interp_tool_pose(0.0)
    P_above = P_hit + Vector((0.0, -15.0, 13.0))
    rig.rotation_mode = "QUATERNION"
    rig.location = P_above
    rig.rotation_quaternion = q_hit
    B.key_vec(rig, "location", 735, tuple(P_above), "BEZIER")
    B.key_vec(rig, "location", 815, tuple(P_hit), "BEZIER")
    B.key_vec(rig, "location", 1034, tuple(P_hit), "BEZIER")
    B.key_vec(head, "rotation_euler", 735, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 1034, (0.0, 0.0, math.radians(-210.0)), "LINEAR")

    _key_hide(race_glass, 735, False)
    _key_hide(race_glass, 855, False)
    _key_hide(race_glass, 856, True)

    extras = B.build_contact_curve_3d(with_ref_plane=True, with_drops=True, strength=2.2, tube_r=0.25)
    for ob in extras:
        _key_hide(ob, 735, True, recursive=False)
        _key_hide(ob, 811, True, recursive=False)
        _key_hide(ob, 812, False, recursive=False)

    c_mid = _contact_center_world()
    B.point_light("ContactGlow", (c_mid.x, c_mid.y - 4.0, c_mid.z + 2.0), 1.9, (1.0, 0.45, 0.08), radius=4.0)
    B.setup_cinema_lights(target=(c_mid.x, c_mid.y, c_mid.z), bore_boost=1.35, cutter_boost=1.80, scale=1.02)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (40.0, -104.0, 40.0), (0.0, -27.0, Z_EQ + 5.5), lens=50.0, fstop=7.1)
    _key_cam(cam, 735, (40.0, -104.0, 40.0), (0.0, -27.0, Z_EQ + 5.5), lens=50.0, fstop=7.1, interp="BEZIER")
    _key_cam(cam, 855, (30.0, -82.0, 30.0),  (c_mid.x, c_mid.y, c_mid.z + 2.0), lens=50.0, fstop=7.1, interp="CONSTANT")
    tgt_s = (c_mid.x, c_mid.y - 1.0, c_mid.z + 2.6)
    _key_cam(cam, 856,  (c_mid.x + 28.0, c_mid.y + 42.0, c_mid.z + 24.0), tgt_s, lens=54.0, fstop=9.0, interp="BEZIER")
    _key_cam(cam, 900,  (c_mid.x + 16.0, c_mid.y + 47.0, c_mid.z + 22.0), tgt_s, lens=54.0, fstop=9.0, interp="BEZIER")
    _key_cam(cam, 945,  (c_mid.x + 2.0,  c_mid.y + 49.0, c_mid.z + 20.0), tgt_s, lens=54.0, fstop=9.0, interp="BEZIER")
    _key_cam(cam, 990,  (c_mid.x - 13.0, c_mid.y + 46.0, c_mid.z + 21.0), tgt_s, lens=54.0, fstop=9.0, interp="BEZIER")
    _key_cam(cam, 1034, (c_mid.x - 26.0, c_mid.y + 40.0, c_mid.z + 22.0), tgt_s, lens=54.0, fstop=9.0, interp="BEZIER")
    sc.frame_set(975)
    return B.save_blend("act4.blend")


def build_act5():
    """Act 5 (f 1035..1379, 34.5-46.0s): 3 tight macro contact beats with refined ruby-crystal ghosts!"""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 1035, 1379

    race_full = B.build_star_race("StarRace_Full", mode="full")
    race_cut = B.build_star_race("StarRace_Cut", mode="cutaway")

    m_ghost = B.mat_ghost_red("Mat_GhostFail")
    rig_nb, head_nb = B.build_form_cutter(
        "Ghost_R1111", profile_r=DATA["cutter_nb_r"], profile_z=DATA["cutter_nb_z"],
        with_holder=False, shank_len=26.0, mat_head=m_ghost, mat_shank=m_ghost,
    )
    rig_nb.visible_shadow = False
    for ch in rig_nb.children_recursive:
        ch.visible_shadow = False
    _set_rig_pose(rig_nb, 0.0)

    rig_ng, head_ng = B.build_form_cutter(
        "Ghost_R1150", profile_r=DATA["cutter_ng_r"], profile_z=DATA["cutter_ng_z"],
        with_holder=False, shank_len=26.0, mat_head=m_ghost, mat_shank=m_ghost,
    )
    rig_ng.visible_shadow = False
    for ch in rig_ng.children_recursive:
        ch.visible_shadow = False
    _set_rig_pose(rig_ng, 0.0)

    rig_opt, head_opt = B.build_form_cutter("Cutter_R1308", with_holder=False, shank_len=26.0)
    _set_rig_pose(rig_opt, 0.0)

    overcut_arcs = B.build_contact_curve_3d(with_ref_plane=False, with_drops=False, mat_color=(1.0, 0.08, 0.04), strength=3.0, tube_r=0.30)
    opt_arcs = B.build_contact_curve_3d(with_ref_plane=False, with_drops=False, mat_color=(1.0, 0.22, 0.02), strength=2.4, tube_r=0.28)
    sec_pts = np.asarray(DATA["normal_section_3d"], dtype=float).copy()
    sec_pts[:, 2] += 0.18
    cyan_rib = B.build_curve_tube("Act5_CyanEllipse", sec_pts, radius=0.34, mat=B.mat_emission("Mat_Act5Cyan", (0.10, 0.88, 1.0), 4.5))

    _key_hide(race_full, 1035, False); _key_hide(race_full, 1139, False); _key_hide(race_full, 1140, True);  _key_hide(race_full, 1244, True);  _key_hide(race_full, 1245, False)
    _key_hide(race_cut,  1035, True);  _key_hide(race_cut,  1139, True);  _key_hide(race_cut,  1140, False); _key_hide(race_cut,  1244, False); _key_hide(race_cut,  1245, True)
    _key_hide(rig_nb,    1035, False); _key_hide(rig_nb,    1139, False); _key_hide(rig_nb,    1140, True)
    _key_hide(rig_ng,    1035, True);  _key_hide(rig_ng,    1139, True);  _key_hide(rig_ng,    1140, False); _key_hide(rig_ng,    1244, False); _key_hide(rig_ng,    1245, True)
    _key_hide(rig_opt,   1035, True);  _key_hide(rig_opt,   1244, True);  _key_hide(rig_opt,   1245, False)
    for ob in overcut_arcs:
        _key_hide(ob, 1035, False, recursive=False); _key_hide(ob, 1139, False, recursive=False); _key_hide(ob, 1140, True, recursive=False)
    _key_hide(cyan_rib, 1035, True, recursive=False); _key_hide(cyan_rib, 1139, True, recursive=False); _key_hide(cyan_rib, 1140, False, recursive=False); _key_hide(cyan_rib, 1244, False, recursive=False); _key_hide(cyan_rib, 1245, True, recursive=False)
    for ob in opt_arcs:
        _key_hide(ob, 1035, True, recursive=False); _key_hide(ob, 1244, True, recursive=False); _key_hide(ob, 1245, False, recursive=False)

    B.key_vec(head_nb,  "rotation_euler", 1035, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head_nb,  "rotation_euler", 1139, (0.0, 0.0, math.radians(-120.0)), "LINEAR")
    B.key_vec(head_ng,  "rotation_euler", 1140, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head_ng,  "rotation_euler", 1244, (0.0, 0.0, math.radians(-120.0)), "LINEAR")
    B.key_vec(head_opt, "rotation_euler", 1245, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head_opt, "rotation_euler", 1379, (0.0, 0.0, math.radians(-160.0)), "LINEAR")

    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, -27.0, Z_EQ + 2.0), bore_boost=1.30, cutter_boost=1.55, scale=1.06)

    _CAM_PREV_Q.clear()
    c_mid = _contact_center_world()
    cam = B.make_camera("Camera", (34.0, -76.0, 30.0), (0.0, -27.0, Z_EQ + 12.0), lens=54.0, fstop=6.3)
    _key_cam(cam, 1035, (34.0, -76.0, 30.0), (0.0, -27.0, Z_EQ + 12.0), lens=54.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 1139, (25.0, -70.0, 27.0), (0.0, -28.0, Z_EQ + 11.0), lens=54.0, fstop=6.3, interp="CONSTANT")
    _key_cam(cam, 1140, (32.0, -76.0, 49.0), (0.0, -27.0, Z_EQ + 13.5), lens=54.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 1244, (22.0, -70.0, 45.0), (0.0, -28.0, Z_EQ + 12.5), lens=54.0, fstop=6.3, interp="CONSTANT")
    _key_cam(cam, 1245, (48.0, -52.0, 32.0), (c_mid.x, c_mid.y - 2.0, Z_EQ + 12.0), lens=54.0, fstop=7.1, interp="BEZIER")
    _key_cam(cam, 1379, (38.0, -60.0, 27.0), (c_mid.x, c_mid.y - 2.0, Z_EQ + 11.0), lens=54.0, fstop=7.1, interp="BEZIER")
    sc.frame_set(1090)
    return B.save_blend("act5.blend")


def build_act6():
    """Act 6 (f 1380..1709, 46.0-57.0s) — Real EMAG Suspended-Mandrel Bottom-to-Top CNC Machining!"""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 1380, 1709

    s_start, s_end = 0.56, -0.44
    race = B.build_star_race("StarRace_Cutting_EMAG", mode="cutting", n_cut_keys=24, emag=True, reverse_cut=True)
    upper_chuck = B.build_emag_upper_spindle(z_top=B.EMAG_Z_TOP, z_bot=B.EMAG_Z_BOT)
    rig, head = B.build_form_cutter("Cutter_R1308_EMAG", with_holder=True, emag_collar=True, shank_len=28.0)
    sparks = B.build_cutting_sparks("Act6_Sparks", origin=(0.0, 2.0, 2.0), count=56, seed=77, strength=17.0)
    sparks.parent = rig

    B.build_stage_floor(z=-98.0)
    B.setup_cinema_lights(target=(0.0, -18.0, 47.0), bore_boost=1.35, cutter_boost=1.60, scale=1.08)

    for ob in (race, upper_chuck):
        _key_hide(ob, 1380, True)
        _key_hide(ob, 1513, True)
        _key_hide(ob, 1514, False)
    _key_hide(sparks, 1380, True, recursive=False)
    _key_hide(sparks, 1513, True, recursive=False)
    _key_hide(sparks, 1514, False, recursive=False)

    _set_rig_pose_emag(rig, 0.0, frame=1380, interp="LINEAR")
    _set_rig_pose_emag(rig, 0.0, frame=1513, interp="CONSTANT")
    s_slow = s_start + 0.84 * (s_end - s_start)
    for fr, sv in [
        (1514, s_start),
        (1548, s_start + 0.21 * (s_end - s_start)),
        (1582, s_start + 0.42 * (s_end - s_start)),
        (1616, s_start + 0.63 * (s_end - s_start)),
        (1649, s_slow),
        (1679, s_slow + 0.08 * (s_end - s_start)),
        (1709, s_end),
    ]:
        _set_rig_pose_emag(rig, sv, frame=fr, interp="LINEAR")

    _animate_cutting_keys(race, 1514, 1649, 1709, u_slow=0.84)

    B.key_vec(head, "rotation_euler", 1380, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 1514, (0.0, 0.0, math.radians(-280.0)), "LINEAR")
    B.key_vec(head, "rotation_euler", 1649, (0.0, 0.0, math.radians(-360.0 * 11)), "LINEAR")
    B.key_vec(head, "rotation_euler", 1709, (0.0, 0.0, math.radians(-360.0 * 11.7)), "LINEAR")

    P0, _ = B.interp_tool_pose_emag(0.0)
    Pslow, _ = B.interp_tool_pose_emag(s_slow)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (25.0, -38.0, P0.z - 13.0), (P0.x, P0.y, P0.z + 2.0), lens=52.0, fstop=6.3)
    _key_cam(cam, 1380, (25.0, P0.y - 38.0, P0.z - 13.0), (P0.x, P0.y, P0.z + 2.0), lens=52.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 1450, (16.0, P0.y - 42.0, P0.z - 15.0), (P0.x, P0.y, P0.z + 2.0), lens=52.0, fstop=6.3, interp="BEZIER")
    _key_cam(cam, 1513, (46.0, P0.y - 96.0, P0.z - 40.0), (P0.x, P0.y - 12.0, P0.z - 28.0), lens=48.0, fstop=6.3, interp="CONSTANT")
    _key_cam(cam, 1514, (82.0, -104.0, 46.0), (0.0, -16.0, 46.0), lens=46.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 1648, (72.0, -92.0, 50.0),  (0.0, -16.0, 49.0), lens=46.0, fstop=5.6, interp="CONSTANT")
    _key_cam(cam, 1650, (Pslow.x + 42.0, Pslow.y - 40.0, Pslow.z + 4.0), (Pslow.x, Pslow.y + 2.0, Pslow.z - 2.0), lens=54.0, fstop=7.1, interp="BEZIER")
    _key_cam(cam, 1709, (Pslow.x + 36.0, Pslow.y - 34.0, Pslow.z + 6.0), (Pslow.x, Pslow.y + 2.0, Pslow.z - 1.0), lens=54.0, fstop=7.1, interp="BEZIER")
    sc.frame_set(1585)
    return B.save_blend("act6.blend")


def build_act7():
    """Act 7 (f 1710..1994, 57.0-66.5s): 6 oscillating Phi22.23 chrome balls + laser scan -> hero finale."""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, exposure=0.55)
    B.setup_studio_world(sc, hdr_strength=1.45)
    sc.frame_start, sc.frame_end = 1710, 1994

    B.build_star_race("StarRace_Full", mode="full")
    balls = B.build_steel_balls(count=6)
    bf = DATA["ball_frames_world"]
    n_bf = len(bf)
    for fr in range(1710, 1995, 5):
        u = ((fr - 1710) / 140.0) % 1.0
        idx = int(round(u * (n_bf - 1)))
        for k, b in enumerate(balls):
            pos = bf[idx, k]
            B.key_vec(b, "location", fr, (float(pos[0]), float(pos[1]), float(pos[2])), "LINEAR")

    rig, head = B.build_form_cutter("Cutter_Finale", with_holder=True, shank_len=30.0)
    P_fin, q_fin = B.interp_tool_pose(0.0)
    rig.rotation_mode = "QUATERNION"
    rig.location = P_fin + Vector((27.0, -9.0, 29.0))
    rig.rotation_quaternion = q_fin
    _key_hide(rig, 1710, True)
    _key_hide(rig, 1874, True)
    _key_hide(rig, 1875, False)
    B.key_vec(head, "rotation_euler", 1875, (0.0, 0.0, 0.0), "LINEAR")
    B.key_vec(head, "rotation_euler", 1994, (0.0, 0.0, math.radians(-180.0)), "LINEAR")

    m_las = B.mat_emission("Mat_MetrologyLaser", (0.02, 0.55, 0.96), 4.8, alpha=0.35)
    laser = B.build_plane_rect("MetrologyLaser", (0.0, -PCD_R, Z_EQ), (80.0, 0.72),
                               rot_euler=(0.0, 0.0, 0.0), mat=m_las)
    B.key_vec(laser, "location", 1710, (0.0, -9.0, 2.0), "BEZIER")
    B.key_vec(laser, "location", 1825, (0.0, -9.0, WIDTH - 1.5), "BEZIER")
    B.key_vec(laser, "location", 1874, (0.0, -9.0, Z_EQ), "BEZIER")
    _key_hide(laser, 1710, False, recursive=False)
    _key_hide(laser, 1874, False, recursive=False)
    _key_hide(laser, 1875, True, recursive=False)

    B.build_stage_floor(z=-0.05)
    B.setup_cinema_lights(target=(0.0, 0.0, WIDTH * 0.5), bore_boost=1.30, cutter_boost=1.40, scale=1.04)

    _CAM_PREV_Q.clear()
    cam = B.make_camera("Camera", (34.0, -130.0, 62.0), (0.0, -4.0, WIDTH * 0.5 + 26.5), lens=50.0, fstop=5.6)
    _key_cam(cam, 1710, (34.0, -130.0, 62.0), (0.0, -4.0, WIDTH * 0.5 + 26.5), lens=50.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 1874, (25.0, -120.0, 58.0), (0.0, -4.0, WIDTH * 0.5 + 24.5), lens=50.0, fstop=5.6, interp="CONSTANT")
    _key_cam(cam, 1875, (50.0, -138.0, 68.0), (4.0, -4.0, WIDTH * 0.5 + 16.0), lens=48.0, fstop=5.6, interp="BEZIER")
    _key_cam(cam, 1994, (60.0, -158.0, 76.0), (4.0, -4.0, WIDTH * 0.5 + 16.0), lens=48.0, fstop=5.6, interp="BEZIER")
    sc.frame_set(1810)
    return B.save_blend("act7.blend")


def build_cover():
    """Dedicated 4K portrait cover scene (clean 3/4 side profile in lower 52%)."""
    sc = B.clear_scene_safe()
    B.setup_cycles_5090(sc, res_x=2160, res_y=3840, samples=96, adaptive_threshold=0.015,
                        exposure=0.55, motion_blur=False)
    B.setup_studio_world(sc, hdr_strength=1.45, bg_bot=(0.24, 0.27, 0.32), bg_top=(0.50, 0.56, 0.64))
    sc.frame_start, sc.frame_end = 0, 0

    B.build_star_race("StarRace_Cover", mode="full")
    rig, head = B.build_form_cutter("Cutter_Cover", with_holder=False, shank_len=30.0)
    _set_rig_pose(rig, 0.0)
    head.rotation_euler = Euler((0.0, 0.0, math.radians(-18.0)), "XYZ")

    B.build_contact_curve_3d(with_ref_plane=False, with_drops=True, mat_color=(1.0, 0.20, 0.01), strength=2.6, tube_r=0.30)
    adj_ball = DATA["ball_frames_world"][100, 1]
    B.build_steel_ball("Cover_SteelBall", loc=(float(adj_ball[0]), float(adj_ball[1]), float(adj_ball[2])), radius=BALL_R)

    B.build_fixture_plate(z_top=0.0)
    B.build_stage_floor(z=-22.0)
    B.setup_cinema_lights(target=(0.0, -8.0, WIDTH * 0.5), bore_boost=1.40, cutter_boost=1.60, scale=1.10)

    B.make_camera("Camera", (132.0, -108.0, 70.0), (0.0, -8.0, 48.0), lens=42.0, fstop=6.3, focus_dist=170.0)
    return B.save_blend("cover.blend")


def build_all():
    paths = {}
    for name, fn in [
        ("act1", build_act1),
        ("title", build_title),
        ("act2", build_act2),
        ("act3", build_act3),
        ("act4", build_act4),
        ("act5", build_act5),
        ("act6", build_act6),
        ("act7", build_act7),
        ("cover", build_cover),
    ]:
        paths[name] = fn()
    return paths


if __name__ == "__main__":
    print(build_all())

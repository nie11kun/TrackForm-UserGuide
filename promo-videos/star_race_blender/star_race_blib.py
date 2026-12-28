"""Brand-New High-Torque EV Star Race (Phi68.4 x 26.6, bore Phi30.6, ball Phi22.225, PCD Phi70.0)
— 38-deg 6-Flute Form Milling Cutter Blender 5.3 Library.

Unit system: 1 BU = 1 mm (scale_length = 0.001).
World coords: right-handed RotZ(-90 deg) + shift Z by -ws.z0 from TrackForm kernel.
EMAG coords: right-handed RotY(180 deg) + shift Z by EMAG_Z_TOP=60.0 (suspended at z in [33.4, 60.0]).
Reference Track #0 faces straight toward -Y (toward the front studio camera).

CRITICAL: NEVER call bpy.ops.wm.read_factory_settings() inside Blender MCP!
"""
import json
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FACTS = json.load(open(os.path.join(HERE, "facts.json"), encoding="utf-8"))
DATA = np.load(os.path.join(HERE, "data.npz"))
SCENES_DIR = os.path.join(HERE, "scenes")
os.makedirs(SCENES_DIR, exist_ok=True)

STUDIO_HDR = r"C:\Program Files\Blender Foundation\Blender 5.3\5.3\datafiles\studiolights\world\studio.exr"

BALL_R = float(FACTS["rb"])                 # 11.1125 mm
PCD_R = float(FACTS["pcd"]) * 0.5           # 35.0 mm
SPHERE_R = float(FACTS["sphere_d"]) * 0.5   # 34.2 mm
WIDTH = float(FACTS["width"])               # 26.6 mm
BORE_R = float(FACTS["bore_d"]) * 0.5       # 15.3 mm
Z_EQ = float(FACTS["z_equator"])            # ~10.35 mm
OPT_R = float(FACTS["opt_R"])               # 13.080 mm
NUM_FLUTES = 6

EMAG_Z_TOP = 60.0
EMAG_Z_BOT = EMAG_Z_TOP - WIDTH             # 33.4 mm
_M_EMAG = np.diag([-1.0, 1.0, -1.0])        # det = +1 proper rotation (RotY 180 deg)

_S_ARR = np.asarray(DATA["s_samples"], dtype=float)
IDX_S0 = int(np.argmin(np.abs(_S_ARR - 0.0)))


def to_emag_pts(pts):
    """Map world Star Race points into EMAG suspended-mandrel orientation (Track #0 faces -Y!)."""
    arr = np.asarray(pts, dtype=float).copy()
    arr[..., 0] = -arr[..., 0]
    arr[..., 2] = EMAG_Z_TOP - arr[..., 2]
    return arr


# ============================================================================ Safe Reset & RTX 5090 OptiX
def clear_scene_safe():
    sc = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col, do_unlink=True)
    for blk in (
        bpy.data.meshes, bpy.data.curves, bpy.data.materials,
        bpy.data.lights, bpy.data.cameras, bpy.data.worlds,
        bpy.data.node_groups, bpy.data.images, bpy.data.actions,
    ):
        for item in list(blk):
            try:
                blk.remove(item, do_unlink=True)
            except Exception:
                pass
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.001
    sc.render.fps = 30
    sc.frame_start = 0
    sc.frame_end = 100
    sc.frame_set(0)
    sc.timeline_markers.clear()
    return sc


def pick_agx_look(sc, preferred=("AgX - Base Contrast", "None", "AgX - Medium Low Contrast")):
    sc.view_settings.view_transform = "AgX"
    for name in preferred:
        try:
            sc.view_settings.look = name
            return name
        except TypeError:
            continue
    return "None"


def setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=48, adaptive_threshold=0.020,
                      exposure=0.55, motion_blur=False, look=None):
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    sc.cycles.device = "GPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = adaptive_threshold
    sc.cycles.adaptive_min_samples = max(8, samples // 4)
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPTIX"
    sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    sc.cycles.use_auto_tile = False
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 6
    sc.cycles.transmission_bounces = 8
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.volume_bounces = 0
    sc.cycles.blur_glossy = 0.20
    sc.cycles.sample_clamp_direct = 18.0
    sc.cycles.sample_clamp_indirect = 8.0
    if hasattr(sc.render, "use_persistent_data"):
        sc.render.use_persistent_data = True

    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = motion_blur
    sc.render.motion_blur_shutter = 0.45

    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = look if look is not None else pick_agx_look(sc)
    sc.view_settings.exposure = exposure
    sc.view_settings.gamma = 1.0

    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.compression = 15


def link(ob, col=None):
    target = col if col is not None else bpy.context.scene.collection
    if ob.name not in target.objects:
        target.objects.link(ob)
    return ob


def look_at(ob, target, up="Y"):
    d = Vector(target) - ob.location
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.normalized().to_track_quat("-Z", up)


def make_camera(name, loc, target, lens=50.0, fstop=5.6, focus_dist=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = 36.0
    cd.clip_start = 0.5
    cd.clip_end = 2500.0
    co = link(bpy.data.objects.new(name, cd))
    co.rotation_mode = "QUATERNION"
    co.location = Vector(loc)
    d = Vector(target) - co.location
    co.rotation_quaternion = d.normalized().to_track_quat("-Z", "Y")
    if fstop is not None:
        cd.dof.use_dof = True
        cd.dof.focus_distance = focus_dist if focus_dist is not None else (Vector(target) - Vector(loc)).length
        cd.dof.aperture_fstop = fstop
    else:
        cd.dof.use_dof = False
    bpy.context.scene.camera = co
    return co


def _iter_fcurves(act):
    if act is None:
        return []
    fcs = []
    if hasattr(act, "fcurves"):
        fcs.extend(act.fcurves)
    elif hasattr(act, "layers"):
        for lay in act.layers:
            for st in lay.strips:
                for cb in getattr(st, "channelbags", []):
                    fcs.extend(cb.fcurves)
    return fcs


def key_prop(id_block, prop, frame, val, interp="BEZIER"):
    if "." in prop:
        grp, attr = prop.split(".", 1)
        setattr(getattr(id_block, grp), attr, val)
    else:
        setattr(id_block, prop, val)
    id_block.keyframe_insert(data_path=prop, frame=frame)
    if id_block.animation_data and id_block.animation_data.action:
        for fc in _iter_fcurves(id_block.animation_data.action):
            if fc.data_path == prop:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - frame) < 0.01:
                        kp.interpolation = interp


def key_vec(ob, prop, frame, val, interp="BEZIER"):
    key_prop(ob, prop, frame, val, interp=interp)


def set_pose_matrix(P_w, R_w):
    m = Matrix.Identity(4)
    for r in range(3):
        for c in range(3):
            m[r][c] = float(R_w[r, c])
        m[r][3] = float(P_w[r])
    return m


def interp_tool_pose(s_val):
    s_arr = _S_ARR
    P_arr = DATA["tool_P_world"]
    R_arr = DATA["tool_R_world"]
    s_cl = max(float(s_arr[0]), min(float(s_arr[-1]), float(s_val)))
    idx = int(np.searchsorted(s_arr, s_cl, side="right")) - 1
    idx = max(0, min(len(s_arr) - 2, idx))
    t = (s_cl - float(s_arr[idx])) / max(1e-9, float(s_arr[idx + 1] - s_arr[idx]))
    P = (1.0 - t) * P_arr[idx] + t * P_arr[idx + 1]
    q0 = set_pose_matrix(P_arr[idx], R_arr[idx]).to_quaternion()
    q1 = set_pose_matrix(P_arr[idx + 1], R_arr[idx + 1]).to_quaternion()
    if q0.dot(q1) < 0.0:
        q1.negate()
    q = q0.slerp(q1, t)
    return Vector((float(P[0]), float(P[1]), float(P[2]))), q


def interp_tool_pose_emag(s_val):
    s_arr = _S_ARR
    P_arr = DATA["tool_P_world"]
    R_arr = DATA["tool_R_world"]
    s_cl = max(float(s_arr[0]), min(float(s_arr[-1]), float(s_val)))
    idx = int(np.searchsorted(s_arr, s_cl, side="right")) - 1
    idx = max(0, min(len(s_arr) - 2, idx))
    t = (s_cl - float(s_arr[idx])) / max(1e-9, float(s_arr[idx + 1] - s_arr[idx]))
    P_w = (1.0 - t) * P_arr[idx] + t * P_arr[idx + 1]
    P_e = to_emag_pts(P_w)
    q0 = set_pose_matrix(to_emag_pts(P_arr[idx]), _M_EMAG @ R_arr[idx]).to_quaternion()
    q1 = set_pose_matrix(to_emag_pts(P_arr[idx + 1]), _M_EMAG @ R_arr[idx + 1]).to_quaternion()
    if q0.dot(q1) < 0.0:
        q1.negate()
    q = q0.slerp(q1, t)
    return Vector((float(P_e[0]), float(P_e[1]), float(P_e[2]))), q


# ============================================================================ World & Studio Lighting
def setup_studio_world(sc, hdr_strength=1.45, bg_bot=(0.24, 0.27, 0.32),
                       bg_top=(0.50, 0.56, 0.64), rot_z=0.55):
    w = bpy.data.worlds.new("StudioWorld")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, Lk = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputWorld")
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.0, rot_z)
    Lk.new(tc.outputs["Generated"], mp.inputs["Vector"])
    env = N.new("ShaderNodeTexEnvironment")
    if os.path.exists(STUDIO_HDR):
        env.image = bpy.data.images.load(STUDIO_HDR)
    Lk.new(mp.outputs["Vector"], env.inputs["Vector"])
    bg_env = N.new("ShaderNodeBackground")
    bg_env.inputs["Strength"].default_value = hdr_strength
    Lk.new(env.outputs["Color"], bg_env.inputs["Color"])

    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.25, (*bg_bot, 1.0)
    e[1].position, e[1].color = 0.80, (*bg_top, 1.0)
    Lk.new(sep.outputs["Z"], ramp.inputs["Fac"])
    bg_cam = N.new("ShaderNodeBackground")
    bg_cam.inputs["Strength"].default_value = 1.0
    Lk.new(ramp.outputs["Color"], bg_cam.inputs["Color"])

    lp = N.new("ShaderNodeLightPath")
    mix = N.new("ShaderNodeMixShader")
    Lk.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    Lk.new(bg_env.outputs["Background"], mix.inputs[1])
    Lk.new(bg_cam.outputs["Background"], mix.inputs[2])
    Lk.new(mix.outputs["Shader"], out.inputs["Surface"])
    return w


def area_light(name, size_xy, loc, energy, color, target, spread_deg=65.0):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size_xy
    ld.energy = energy
    ld.color = color
    ld.spread = math.radians(spread_deg)
    lo = link(bpy.data.objects.new(name, ld))
    lo.location = Vector(loc)
    lo.visible_camera = False
    look_at(lo, target)
    return lo


def point_light(name, loc, energy, color, radius=2.0):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    lo = link(bpy.data.objects.new(name, ld))
    lo.location = Vector(loc)
    return lo


def setup_cinema_lights(target=(0.0, -8.0, 13.0), bore_boost=1.0, cutter_boost=1.0, scale=1.0):
    tx, ty, tz = target
    return [
        area_light("Overhead_Scrim", (260.0, 220.0), (tx, ty - 22.0, tz + 170.0),
                   14.0 * scale, (0.99, 0.99, 1.0), target, spread_deg=95.0),
        area_light("Key_Daylight", (150.0, 190.0), (tx - 125.0, ty - 145.0, tz + 96.0),
                   11.5 * scale, (1.0, 0.97, 0.93), target, spread_deg=82.0),
        area_light("Bore_WrapFill", (150.0, 170.0), (tx + 115.0, ty - 135.0, tz + 58.0),
                   9.5 * scale * bore_boost, (0.93, 0.97, 1.0), target, spread_deg=88.0),
        area_light("Rim_Silver", (90.0, 210.0), (tx + 100.0, ty + 110.0, tz + 82.0),
                   10.0 * scale, (0.86, 0.93, 1.0), target, spread_deg=68.0),
        area_light("Cutter_Bronze", (65.0, 115.0), (tx - 70.0, ty - 90.0, tz + 38.0),
                   5.5 * scale * cutter_boost, (1.0, 0.88, 0.72), (tx, ty - 18.0, tz), spread_deg=60.0),
    ]


# ============================================================================ PBR Materials
def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bs


def _noise(nt, vec, scale, detail=5.0, rough=0.58):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs["Vector"])
    return n


def _maprange(nt, sock, a, b, c, d):
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value = a
    r.inputs["From Max"].default_value = b
    r.inputs["To Min"].default_value = c
    r.inputs["To Max"].default_value = d
    nt.links.new(sock, r.inputs["Value"])
    return r.outputs["Result"]


def mat_turned_steel(name="Mat_OuterSteel", base=(0.74, 0.77, 0.82), period=0.14, rough=0.18):
    m, nt, bs = _new_mat(name)
    N, Lk = nt.nodes, nt.links
    bs.inputs["Base Color"].default_value = (*base, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Anisotropic"].default_value = 0.65
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Object"], sep.inputs["Vector"])
    wave = N.new("ShaderNodeMath"); wave.operation = "MULTIPLY"; wave.inputs[1].default_value = 2.0 * math.pi / period
    Lk.new(sep.outputs["Z"], wave.inputs[0])
    sn = N.new("ShaderNodeMath"); sn.operation = "SINE"
    Lk.new(wave.outputs["Value"], sn.inputs[0])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.004
    Lk.new(sn.outputs["Value"], bump.inputs["Height"])
    Lk.new(bump.outputs["Normal"], bs.inputs["Normal"])
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.14, 3.0).outputs["Fac"], 0.3, 0.7, rough - 0.025, rough + 0.03)
    Lk.new(rv, bs.inputs["Roughness"])
    return m


def mat_ground_track(name="Mat_GroundTrack"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.36, 0.60, 0.88, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Anisotropic"].default_value = 0.72
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(_noise(nt, tc.outputs["Object"], 38.0, 5.0).outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.25, 3.0).outputs["Fac"], 0.3, 0.7, 0.095, 0.145)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_bore_steel(name="Mat_BoreSteel"):
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.50, 0.54, 0.60, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Roughness"].default_value = 0.28
    return m


def mat_cut_face(name="Mat_CutFace"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.62, 0.65, 0.70, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Anisotropic"].default_value = 0.42
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.28, 3.0).outputs["Fac"], 0.3, 0.7, 0.22, 0.29)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_tialn_cutter(name="Mat_TiAlN_Cutter"):
    m, nt, bs = _new_mat(name)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    attr = N.new("ShaderNodeAttribute"); attr.attribute_name = "edge"
    mix_col = N.new("ShaderNodeMix"); mix_col.data_type = "RGBA"
    Lk.new(attr.outputs["Fac"], mix_col.inputs["Factor"])
    mix_col.inputs["A"].default_value = (0.42, 0.27, 0.19, 1.0)
    mix_col.inputs["B"].default_value = (0.90, 0.66, 0.38, 1.0)
    Lk.new(mix_col.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = 1.0
    rv = _maprange(nt, attr.outputs["Fac"], 0.0, 1.0, 0.22, 0.10)
    Lk.new(rv, bs.inputs["Roughness"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.028
    bump.inputs["Distance"].default_value = 0.002
    Lk.new(_noise(nt, tc.outputs["Object"], 55.0, 4.0).outputs["Fac"], bump.inputs["Height"])
    Lk.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def mat_carbide_shank(name="Mat_CarbideShank"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.58, 0.56, 0.54, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Anisotropic"].default_value = 0.60
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.25, 3.0).outputs["Fac"], 0.3, 0.7, 0.18, 0.25)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_holder_dark(name="Mat_HolderDark"):
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.24, 0.27, 0.32, 1.0)
    bs.inputs["Metallic"].default_value = 0.95
    bs.inputs["Roughness"].default_value = 0.24
    return m


def mat_brushed_brass(name="Mat_BrushedBrass"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.84, 0.68, 0.34, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Anisotropic"].default_value = 0.55
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.25, 3.0).outputs["Fac"], 0.3, 0.7, 0.15, 0.22)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_chrome_ball(name="Mat_ChromeBall"):
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.94, 0.95, 0.97, 1.0)
    bs.inputs["Metallic"].default_value = 1.0
    bs.inputs["Roughness"].default_value = 0.025
    return m


def mat_glass_shell(name="Mat_GlassShell", tint=(0.08, 0.34, 0.76), opacity=0.06):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, Lk = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    tr = N.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.98, 0.99, 1.0, 1.0)
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*tint, 1.0)
    em.inputs["Strength"].default_value = 0.95
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.28
    fac = _maprange(nt, lw.outputs["Facing"], 0.0, 1.0, opacity, 0.34)
    mix = N.new("ShaderNodeMixShader")
    Lk.new(fac, mix.inputs["Fac"])
    Lk.new(tr.outputs["BSDF"], mix.inputs[1])
    Lk.new(em.outputs["Emission"], mix.inputs[2])
    Lk.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_ghost_red(name="Mat_GhostRed"):
    """Refined ruby-crystal translucent warning cutter — crisp flutes + groove wall visible behind it!"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, Lk = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    tr = N.new("ShaderNodeBsdfTransparent")
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.92, 0.04, 0.02, 1.0)
    em.inputs["Strength"].default_value = 2.2
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.32
    fac = _maprange(nt, lw.outputs["Facing"], 0.0, 1.0, 0.10, 0.46)
    mix = N.new("ShaderNodeMixShader")
    Lk.new(fac, mix.inputs["Fac"])
    Lk.new(tr.outputs["BSDF"], mix.inputs[1])
    Lk.new(em.outputs["Emission"], mix.inputs[2])
    Lk.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_emission(name, color, strength=2.2, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    if alpha >= 0.999:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    else:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_bright_stage(name="Mat_BrightStage"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.36, 0.39, 0.44, 1.0)
    bs.inputs["Metallic"].default_value = 0.25
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.48
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.08, 4.0).outputs["Fac"], 0.3, 0.7, 0.24, 0.30)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_fixture_plate(name="Mat_FixturePlate"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.20, 0.24, 0.30, 1.0)
    bs.inputs["Metallic"].default_value = 0.85
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.18, 4.0).outputs["Fac"], 0.3, 0.7, 0.26, 0.34)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


# ============================================================================ Geometry: Star Race
def _build_star_race_mesh(name, quads, surf, mix, ray=None):
    n_q = len(quads)
    flat_c = quads.reshape(-1, 3)
    surf_rep = np.repeat(surf, 4)
    if ray is not None:
        ray_rep = ray.reshape(-1)
        keys = np.column_stack([
            np.round(flat_c / 1e-4).astype(np.int64),
            surf_rep.astype(np.int64),
            ray_rep.astype(np.int64),
        ])
    else:
        keys = np.column_stack([
            np.round(flat_c / 1e-4).astype(np.int64),
            surf_rep.astype(np.int64),
        ])
    _, first_idx, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    verts = flat_c[first_idx].astype(np.float64)
    faces = inv.reshape(n_q, 4).tolist()
    fmat = np.where(mix >= 0.5, 1, np.where(surf == 2, 2, 0)).astype(np.int32)

    me = bpy.data.meshes.new(name + "_Mesh")
    me.from_pydata(verts.tolist(), [], faces)
    me.polygons.foreach_set("material_index", fmat.tolist())
    smooth_flags = [int(s) not in (3, 4) for s in surf]
    me.polygons.foreach_set("use_smooth", smooth_flags)
    me.update()
    return me, first_idx, inv


def build_star_race(name="StarRace", mode="full", n_cut_keys=24, emag=False, reverse_cut=False):
    q_cut = to_emag_pts(DATA["work_cut"]).astype(np.float32) if emag else DATA["work_cut"]
    q_uncut = to_emag_pts(DATA["work_uncut"]).astype(np.float32) if emag else DATA["work_uncut"]
    surf = DATA["work_surf"]
    mix = DATA["work_mix"]
    ray = DATA["work_ray"]

    if mode == "cutting":
        me, first_idx, _ = _build_star_race_mesh(name, q_uncut, surf, mix, ray=ray)
        ob = link(bpy.data.objects.new(name, me))
        ob.shape_key_add(name="Basis", from_mix=False)
        flat_cut = q_cut.reshape(-1, 3)
        flat_uncut = q_uncut.reshape(-1, 3)
        ray_flat = ray.reshape(-1)
        v_cut = flat_cut[first_idx]
        v_uncut = flat_uncut[first_idx]
        v_ray = ray_flat[first_idx]
        if reverse_cut and "work_s_key_rev" in DATA and "work_frac_rev" in DATA:
            s_key = np.asarray(DATA["work_s_key_rev"], dtype=float)
            frac = np.asarray(DATA["work_frac_rev"], dtype=float)
            s_start, s_end = 0.56, -0.44
            s_asc = -s_key
        else:
            s_key = np.asarray(DATA["work_s_key"], dtype=float)
            frac = np.asarray(DATA["work_frac"], dtype=float)
            s_start, s_end = float(FACTS["s_cut_0"]), float(FACTS["s_cut_1"])
            s_asc = s_key
        dyn_mask = v_ray >= 0
        ray_idx_safe = np.maximum(v_ray, 0)
        delta_v = v_cut - v_uncut
        for k in range(n_cut_keys):
            u = float(k + 1) / float(n_cut_keys)
            s_cur = s_start + u * (s_end - s_start)
            q_cur = -s_cur if (reverse_cut and "work_s_key_rev" in DATA) else s_cur
            if len(s_asc) == 0 or q_cur >= s_asc[-1]:
                f_ray = np.ones(len(frac), dtype=float)
            elif q_cur < s_asc[0]:
                f_ray = np.zeros(len(frac), dtype=float)
            else:
                x = float(np.interp(q_cur, s_asc, np.arange(len(s_asc))))
                k0 = int(math.floor(x))
                k1 = min(k0 + 1, len(s_asc) - 1)
                t = x - k0
                f_ray = frac[:, k0] * (1.0 - t) + frac[:, k1] * t
            f_v = np.where(dyn_mask, f_ray[ray_idx_safe], 1.0)[:, None]
            pos = np.where(dyn_mask[:, None], v_uncut + delta_v * f_v, v_cut)
            sk = ob.shape_key_add(name=f"Cut_{k:02d}", from_mix=False)
            sk.data.foreach_set("co", pos.astype(np.float32).reshape(-1))
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
    else:
        me, _, _ = _build_star_race_mesh(name, q_cut, surf, mix)
        ob = link(bpy.data.objects.new(name, me))
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if mode == "cutaway":
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            res_bi = bmesh.ops.bisect_plane(
                bm, geom=geom,
                plane_co=(0.0, 0.0, Z_EQ),
                plane_no=(0.0, 0.0, 1.0),
                clear_outer=True,
                use_snap_center=False,
            )
            cut_edges = [e for e in res_bi["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if len(cut_edges) >= 3:
                try:
                    res_fill = bmesh.ops.triangle_fill(bm, edges=cut_edges, use_beauty=True)
                    for f in res_fill.get("geom", []):
                        if isinstance(f, bmesh.types.BMFace):
                            c = f.calc_center_median()
                            if math.hypot(c.x, c.y) < BORE_R - 0.15:
                                bm.faces.remove(f)
                            else:
                                f.material_index = 3
                                f.smooth = False
                except Exception:
                    res_fill = bmesh.ops.edgeloop_fill(bm, edges=cut_edges)
                    for f in res_fill.get("faces", []):
                        f.material_index = 3
                        f.smooth = False
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()

    if mode == "glass":
        gm = mat_glass_shell(name + "_Glass", tint=(0.08, 0.34, 0.76), opacity=0.06)
        for _ in range(4):
            ob.data.materials.append(gm)
        ob.visible_shadow = False
    else:
        ob.data.materials.append(mat_turned_steel(name + "_Outer"))
        ob.data.materials.append(mat_ground_track(name + "_Track"))
        ob.data.materials.append(mat_bore_steel(name + "_Bore"))
        ob.data.materials.append(mat_cut_face(name + "_CutFace"))
    return ob


# ============================================================================ Geometry: 6-Flute Form Cutter
def build_form_cutter(name="Cutter_StarRace", profile_r=None, profile_z=None,
                      num_flutes=NUM_FLUTES, shank_len=32.0, with_holder=True,
                      emag_collar=False, mat_head=None, mat_shank=None):
    if profile_r is None:
        profile_r = DATA["cutter_opt_r"]
    if profile_z is None:
        profile_z = DATA["cutter_opt_z"]
    rz = np.column_stack([np.asarray(profile_r, float), np.asarray(profile_z, float)])
    rz = rz[np.argsort(rz[:, 1])]
    idx = np.unique(np.linspace(0, len(rz) - 1, 48).astype(int))
    rs_p = rz[idx, 0]
    zs_p = rz[idx, 1]
    z_bot = float(zs_p[0])
    z_top = float(zs_p[-1])
    shank_r = 5.6

    z_full = np.concatenate([[z_bot - 1.1, z_bot - 0.15], zs_p, [z_top + 0.12]])
    r_full = np.concatenate([[shank_r, max(shank_r, float(rs_p[0]) - 0.2)], rs_p, [max(5.0, float(rs_p[-1]) - 0.35)]])
    n_z = len(z_full)
    n_th = 216

    def flute_factor(theta_rad):
        ph = (theta_rad * num_flutes / (2.0 * math.pi)) % 1.0
        if ph < 0.08:
            t = ph / 0.08
            s = t * t * (3.0 - 2.0 * t)
            return -0.22 * (1.0 - s), 0.78 * s
        elif ph < 0.28:
            t = (ph - 0.08) / 0.20
            return -0.045 * t, 1.0 - 0.55 * t
        elif ph < 0.86:
            t = (ph - 0.28) / 0.58
            d = 0.045 + 0.225 * math.sin(math.pi * t) ** 0.85
            return -d, 0.0
        else:
            t = (ph - 0.86) / 0.14
            s = t * t * (3.0 - 2.0 * t)
            return -0.045 - 0.175 * (1.0 - s), 0.15 * s

    verts = []
    edge_attr = []
    for k in range(n_z):
        z = float(z_full[k])
        r0 = float(r_full[k])
        in_crown = 1.0 if (z_bot + 0.08 <= z <= z_top - 0.08) else 0.0
        if z_bot - 1.0 <= z < z_bot + 0.08:
            in_crown = (z - (z_bot - 1.0)) / 1.08
        elif z_top - 0.08 < z <= z_top + 0.12:
            in_crown = ((z_top + 0.12) - z) / 0.20
        in_crown = max(0.0, min(1.0, in_crown))
        for i in range(n_th):
            th = 2.0 * math.pi * i / n_th
            df, e_val = flute_factor(th)
            r = max(4.0, r0 * (1.0 + df * in_crown * 0.90))
            verts.append((r * math.cos(th), r * math.sin(th), z))
            edge_attr.append(e_val * in_crown)

    faces = []
    for k in range(n_z - 1):
        for i in range(n_th):
            i2 = (i + 1) % n_th
            faces.append((k * n_th + i, k * n_th + i2, (k + 1) * n_th + i2, (k + 1) * n_th + i))

    c_bot = len(verts)
    verts.append((0.0, 0.0, float(z_full[0])))
    edge_attr.append(0.0)
    for i in range(n_th):
        faces.append((c_bot, (i + 1) % n_th, i))
    c_top = len(verts)
    verts.append((0.0, 0.0, float(z_full[-1])))
    edge_attr.append(0.0)
    base_t = (n_z - 1) * n_th
    for i in range(n_th):
        faces.append((c_top, base_t + i, base_t + (i + 1) % n_th))

    me = bpy.data.meshes.new(name + "_HeadMesh")
    me.from_pydata(verts, [], faces)
    at = me.attributes.new("edge", "FLOAT", "POINT")
    at.data.foreach_set("value", np.asarray(edge_attr, dtype=np.float32))
    me.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.85 for p in me.polygons])
    me.update()

    rig = link(bpy.data.objects.new(name + "_Rig", None))
    rig.rotation_mode = "QUATERNION"

    head = link(bpy.data.objects.new(name, me))
    head.data.materials.append(mat_head or mat_tialn_cutter(name + "_TiAlN"))
    head.parent = rig

    m_sh = mat_shank or mat_carbide_shank(name + "_ShankMat")
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=shank_r, depth=shank_len,
        location=(0.0, 0.0, z_bot - 1.1 - shank_len * 0.5),
    )
    sh = bpy.context.active_object
    sh.name = name + "_Shank"
    sh.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in sh.data.polygons])
    sh.data.materials.append(m_sh)
    sh.parent = head

    if with_holder:
        m_hd = mat_holder_dark(name + "_HolderMat")
        m_ring = mat_turned_steel(name + "_ColletNut", base=(0.52, 0.54, 0.58), period=0.14, rough=0.22)
        hz0 = z_bot - 1.1 - shank_len + 4.0
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=10.5, depth=12.0, location=(0.0, 0.0, hz0 - 6.0))
        cn = bpy.context.active_object
        cn.name = name + "_ColletNut"
        cn.data.materials.append(m_ring)
        cn.parent = head
        bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=19.0, radius2=10.0, depth=28.0, location=(0.0, 0.0, hz0 - 26.0))
        hb = bpy.context.active_object
        hb.name = name + "_HolderBody"
        hb.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in hb.data.polygons])
        hb.data.materials.append(m_hd)
        hb.parent = head
        if emag_collar:
            bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=21.0, depth=8.0, location=(0.0, 0.0, hz0 - 44.0))
            br = bpy.context.active_object
            br.name = name + "_BrassCollar"
            br.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in br.data.polygons])
            br.data.materials.append(mat_brushed_brass(name + "_BrassMat"))
            br.parent = head
            bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=26.5, depth=15.0, location=(0.0, 0.0, hz0 - 55.5))
            sb = bpy.context.active_object
            sb.name = name + "_SpindleBase"
            sb.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in sb.data.polygons])
            sb.data.materials.append(m_ring)
            sb.parent = head

    return rig, head


# ============================================================================ EMAG Suspended Mandrel Chuck
def build_emag_upper_spindle(z_top=EMAG_Z_TOP, z_bot=EMAG_Z_BOT):
    root = link(bpy.data.objects.new("UpperSpindle", None))
    m_chuck = mat_holder_dark("UpperChuckMat")
    m_steel = mat_turned_steel("UpperSpindleSteel", base=(0.68, 0.71, 0.76), period=0.16, rough=0.20)
    m_bore = mat_bore_steel("UpperMandrelSleeve")

    def add_cyl(nm, r, h, zc, mat, verts=128):
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=(0.0, 0.0, zc))
        ob = bpy.context.active_object
        ob.name = nm
        ob.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in ob.data.polygons])
        ob.data.materials.append(mat)
        ob.parent = root
        return ob

    # Lower center lock-nut cap (r=11.5 < BORE_R 15.3)
    add_cyl("LockNutCap", 11.5, 3.6, z_bot - 1.8, m_chuck, verts=96)
    # Bore expanding sleeve
    add_cyl("MandrelSleeve", BORE_R - 0.30, z_top - z_bot + 0.5, (z_top + z_bot) * 0.5, m_bore, verts=96)
    # Slim clearance neck above z_top (r=15.8 over z_top..z_top+12.5)
    add_cyl("ChuckNeck", 15.8, 12.5, z_top + 6.25, m_chuck, verts=96)
    # Tapered collet cone
    bpy.ops.mesh.primitive_cone_add(
        vertices=128, radius1=16.0, radius2=39.0, depth=21.0,
        location=(0.0, 0.0, z_top + 23.0),
    )
    cone = bpy.context.active_object
    cone.name = "ColletCone"
    cone.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in cone.data.polygons])
    cone.data.materials.append(m_chuck)
    cone.parent = root
    # Heavy upper brushed-steel spindle drum
    add_cyl("SpindleDrum", 50.0, 48.0, z_top + 33.5 + 24.0, m_steel, verts=128)
    add_cyl("SpindleTrim", 42.5, 4.2, z_top + 33.5 - 1.0, m_steel, verts=128)
    return root


# ============================================================================ Auxiliary Visual Assets
def build_curve_tube(name, pts_3d, radius=0.22, mat=None):
    cd = bpy.data.curves.new(name + "_Curve", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 6
    cd.resolution_u = 16
    sp = cd.splines.new("POLY")
    pts = np.asarray(pts_3d, dtype=float)
    sp.points.add(len(pts) - 1)
    for i, (x, y, z) in enumerate(pts):
        sp.points[i].co = (float(x), float(y), float(z), 1.0)
    ob = link(bpy.data.objects.new(name, cd))
    if mat:
        ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob


def build_contact_curve_3d(with_ref_plane=False, with_drops=False,
                           mat_color=(1.0, 0.16, 0.0), strength=2.2, tube_r=0.24):
    P0 = np.asarray(DATA["tool_P_world"][IDX_S0], dtype=float)
    R0 = np.asarray(DATA["tool_R_world"][IDX_S0], dtype=float)
    c_loc = np.asarray(DATA["contact_3d_local"], dtype=float).copy()
    rr = np.hypot(c_loc[:, 0], c_loc[:, 1])
    rr_s = np.where(rr > 1e-6, rr, 1.0)
    c_loc[:, 0] += 0.11 * (c_loc[:, 0] / rr_s)
    c_loc[:, 1] += 0.11 * (c_loc[:, 1] / rr_s)
    c_world = c_loc @ R0.T + P0

    max_step = float(np.max(np.linalg.norm(np.diff(c_world, axis=0), axis=1)))
    assert max_step < 0.25, f"Contact curve jump detected: {max_step}"

    m_sc = mat_emission("Mat_ContactArc3D", mat_color, strength)
    t_s = build_curve_tube("Contact_Arc3D", c_world[::2], radius=tube_r, mat=m_sc)
    extras = [t_s]

    if with_ref_plane:
        cx_mid = float(np.mean(c_loc[:, 0]))
        cz_mid = float(np.mean(c_loc[:, 2]))
        sx = float(np.ptp(c_loc[:, 0])) + 3.4
        sz = float(np.ptp(c_loc[:, 2])) + 3.0
        corners_loc = np.array([
            [cx_mid - sx * 0.5, 0.0, cz_mid - sz * 0.5],
            [cx_mid + sx * 0.5, 0.0, cz_mid - sz * 0.5],
            [cx_mid + sx * 0.5, 0.0, cz_mid + sz * 0.5],
            [cx_mid - sx * 0.5, 0.0, cz_mid + sz * 0.5],
        ])
        corners_w = corners_loc @ R0.T + P0
        me = bpy.data.meshes.new("RefPlane_Mesh")
        me.from_pydata(corners_w.tolist(), [], [(0, 1, 2, 3)])
        me.update()
        rp = link(bpy.data.objects.new("RefPlane_Meridian", me))
        rp.data.materials.append(mat_emission("Mat_RefPlane", (0.04, 0.36, 0.92), 1.2, alpha=0.22))
        rp.visible_shadow = False
        extras.append(rp)

    if with_drops:
        cd = bpy.data.curves.new("DropLines_Curve", "CURVE")
        cd.dimensions = "3D"
        cd.bevel_depth = 0.06
        cd.bevel_resolution = 3
        step = max(1, len(c_loc) // 18)
        for i in range(0, len(c_loc), step):
            p_a = c_loc[i] @ R0.T + P0
            p_b = np.array([c_loc[i, 0], 0.0, c_loc[i, 2]]) @ R0.T + P0
            sp = cd.splines.new("POLY")
            sp.points.add(1)
            sp.points[0].co = (float(p_a[0]), float(p_a[1]), float(p_a[2]), 1.0)
            sp.points[1].co = (float(p_b[0]), float(p_b[1]), float(p_b[2]), 1.0)
        dl = link(bpy.data.objects.new("DropLines_Arc", cd))
        dl.data.materials.append(mat_emission("Mat_DropLines", (0.02, 0.30, 0.98), 2.4))
        dl.visible_shadow = False
        extras.append(dl)

    return extras


def build_plane_rect(name, center, size_xy, rot_euler=(0, 0, 0), mat=None):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=center, rotation=rot_euler)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (size_xy[0], size_xy[1], 1.0)
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob


def build_steel_ball(name="SteelBall", loc=(0.0, -PCD_R, Z_EQ), radius=BALL_R):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.data.materials.append(mat_chrome_ball())
    return ob


def build_steel_balls(count=6):
    m = mat_chrome_ball("Mat_ChromeBallShared")
    balls = []
    for k in range(count):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=26, radius=BALL_R, location=(0, 0, 0))
        ob = bpy.context.active_object
        ob.name = f"SteelBall_{k}"
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
        ob.data.materials.append(m)
        balls.append(ob)
    return balls


def build_stage_floor(z=-0.05, size=900.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, z))
    fl = bpy.context.active_object
    fl.name = "StageFloor"
    fl.data.materials.append(mat_bright_stage())
    return fl


def build_fixture_plate(z_top=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=48.0, depth=14.0, location=(0.0, 0.0, z_top - 7.0))
    pl = bpy.context.active_object
    pl.name = "FixturePlate"
    pl.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.5 for p in pl.data.polygons])
    pl.data.materials.append(mat_fixture_plate())
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=82.0, depth=8.0, location=(0.0, 0.0, z_top - 18.0))
    bs = bpy.context.active_object
    bs.name = "FixtureBase"
    bs.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.5 for p in bs.data.polygons])
    bs.data.materials.append(mat_holder_dark("FixtureBaseMat"))
    return pl, bs


def build_cutting_sparks(name="Sparks", origin=(0.0, 0.0, 2.0),
                         count=52, seed=42, color=(1.0, 0.56, 0.14), strength=15.0, spread=1.0):
    rng = random.Random(seed)
    bm = bmesh.new()
    ox, oy, oz = origin
    for _ in range(count):
        ang = rng.uniform(-0.75, 0.75) * spread
        elev = rng.uniform(-0.28, 0.50) * spread
        dist = rng.uniform(2.0, 20.0) * spread
        length = rng.uniform(1.0, 4.0) * spread
        rad = rng.uniform(0.05, 0.10)
        dir_v = Vector((math.sin(ang), -abs(math.cos(ang)) * 0.8 - 0.3, elev)).normalized()
        p0 = Vector((ox, oy, oz)) + dir_v * dist
        p1 = p0 + dir_v * length
        up = Vector((0, 0, 1)) if abs(dir_v.z) < 0.9 else Vector((1, 0, 0))
        s1 = dir_v.cross(up).normalized() * rad
        s2 = dir_v.cross(s1).normalized() * rad
        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p0 + dir_v * (length * 0.3) + s1)
        v2 = bm.verts.new(p1)
        v3 = bm.verts.new(p0 + dir_v * (length * 0.3) - s1)
        v4 = bm.verts.new(p0 + dir_v * (length * 0.3) + s2)
        v5 = bm.verts.new(p0 + dir_v * (length * 0.3) - s2)
        bm.faces.new((v0, v1, v2, v3))
        bm.faces.new((v0, v4, v2, v5))
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.data.materials.append(mat_emission(name + "_Mat", color, strength))
    ob.visible_shadow = False
    return ob


def save_blend(filename):
    path = os.path.join(SCENES_DIR, filename)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return path

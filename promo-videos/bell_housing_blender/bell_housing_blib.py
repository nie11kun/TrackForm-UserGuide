"""Brand-New 8-Ball Compact EV Gothic-Arch Fixed CV-Joint Bell Housing
(Phi74.4 inner sphere, width 35.0, ball Phi17.462, PCD Phi68.500, 38 deg 3-arc G1 tangent cutter)
Blender 5.3 Library.

Unit system: 1 BU = 1 mm (scale_length = 0.001).
World coords (from generate_data_bell_housing.py, right-handed det=+1):
    - Bell stem base rests cleanly at z = 0.0 mm
    - Bell mouth opens upward at z ≈ 108.53 mm
    - half=True cut plane lies on y = 0 facing straight toward front -Y camera
    - Reference Track #0 runs vertically down the unobstructed back wall (x = 0, y ≈ +rp)

CRITICAL: NEVER call bpy.ops.wm.read_factory_settings() inside Blender MCP!
"""
import json
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FACTS = json.load(open(os.path.join(HERE, "facts.json"), encoding="utf-8"))
DATA = np.load(os.path.join(HERE, "data.npz"))
SCENES_DIR = os.path.join(HERE, "scenes")
os.makedirs(SCENES_DIR, exist_ok=True)

STUDIO_HDR = r"C:\Program Files\Blender Foundation\Blender 5.3\5.3\datafiles\studiolights\world\studio.exr"

BALL_R = float(FACTS["rb"])                 # 8.731 mm
PCD_R = float(FACTS["pcd"]) * 0.5           # 34.25 mm
WORLD_MOUTH_Z = float(FACTS["world_mouth_z"])
WORLD_CAV_BOT_Z = float(FACTS["world_cav_bot_z"])
WORLD_O_Z = float(FACTS["world_O_z"])
WORLD_OP_Z = float(FACTS["world_Op_z"])
NUM_FLUTES = 6

_S_ARR = np.asarray(DATA["s_samples"], dtype=float)
IDX_S0 = int(np.argmin(np.abs(_S_ARR - 0.0)))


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
    sc.render.fps = 60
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


def setup_cycles_5090(sc, res_x=1080, res_y=1920, samples=24, adaptive_threshold=0.025,
                      exposure=-0.35, motion_blur=False, look=None):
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
    sc.cycles.adaptive_min_samples = max(6, samples // 3)
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPTIX"
    sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    sc.cycles.use_auto_tile = False
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 4
    sc.cycles.transmission_bounces = 6
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.volume_bounces = 0
    sc.cycles.blur_glossy = 0.25
    sc.cycles.sample_clamp_direct = 14.0
    sc.cycles.sample_clamp_indirect = 6.0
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
    sc.render.image_settings.color_depth = "8"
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


def make_camera(name, loc, target, lens=46.0, fstop=6.3, focus_dist=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "HORIZONTAL"
    cd.sensor_width = 36.0
    cd.clip_start = 0.5
    cd.clip_end = 3000.0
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


def mat4_from_PR(P_w, R_w):
    m = Matrix.Identity(4)
    for r in range(3):
        for c in range(3):
            m[r][c] = float(R_w[r, c])
        m[r][3] = float(P_w[r])
    return m


def interp_tool_pose(s_val, use_b20=False):
    s_arr = _S_ARR
    P_arr = DATA["tool20_P_world"] if use_b20 else DATA["tool_P_world"]
    R_arr = DATA["tool20_R_world"] if use_b20 else DATA["tool_R_world"]
    s_cl = max(float(s_arr[0]), min(float(s_arr[-1]), float(s_val)))
    idx = int(np.searchsorted(s_arr, s_cl, side="right")) - 1
    idx = max(0, min(len(s_arr) - 2, idx))
    t = (s_cl - float(s_arr[idx])) / max(1e-9, float(s_arr[idx + 1] - s_arr[idx]))
    P = (1.0 - t) * P_arr[idx] + t * P_arr[idx + 1]
    q0 = mat4_from_PR(P_arr[idx], R_arr[idx]).to_quaternion()
    q1 = mat4_from_PR(P_arr[idx + 1], R_arr[idx + 1]).to_quaternion()
    if q0.dot(q1) < 0.0:
        q1.negate()
    q = q0.slerp(q1, t)
    return Vector((float(P[0]), float(P[1]), float(P[2]))), q


# ============================================================================ Bright Steel-Blue HDR Studio
def setup_studio_world(sc, hdr_strength=1.18,
                       bg_bot=(0.030, 0.058, 0.106),
                       bg_mid=(0.064, 0.112, 0.188),
                       bg_top=(0.038, 0.072, 0.128),
                       rot_z=0.55):
    """Bright wide-latitude steel-blue HDR studio (zero pure black!)."""
    w = bpy.data.worlds.new("SteelBlueStudioWorld")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, Lk = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputWorld")

    # Continuous reflection HDR environment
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

    # Camera-visible vertical steel-blue gradient cyclorama
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.22, (*bg_bot, 1.0)
    cr.elements[1].position, cr.elements[1].color = 0.56, (*bg_mid, 1.0)
    e_top = cr.elements.new(0.88)
    e_top.color = (*bg_top, 1.0)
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


def area_light(name, size_xy, loc, energy, color, target, spread_deg=80.0):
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


def point_light(name, loc, energy, color, radius=14.0):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    lo = link(bpy.data.objects.new(name, ld))
    lo.location = Vector(loc)
    return lo


def setup_cinema_lights(target=(0.0, 0.0, 68.0), cavity_fill=True,
                        cavity_loc=(0.0, -24.0, 86.0), cavity_energy=18.0,
                        scale=1.0):
    tx, ty, tz = target
    lights = [
        area_light("Overhead_Scrim", (340.0, 280.0), (tx, ty - 30.0, tz + 210.0),
                   24.0 * scale, (0.98, 0.99, 1.0), target, spread_deg=100.0),
        area_light("Key_Warm", (200.0, 240.0), (tx - 165.0, ty - 185.0, tz + 125.0),
                   22.0 * scale, (1.0, 0.96, 0.91), target, spread_deg=85.0),
        area_light("Fill_Cool", (210.0, 220.0), (tx + 170.0, ty - 165.0, tz + 78.0),
                   16.0 * scale, (0.86, 0.94, 1.0), target, spread_deg=92.0),
        area_light("Rim_SkyCyan", (130.0, 250.0), (tx + 135.0, ty + 145.0, tz + 115.0),
                   18.0 * scale, (0.76, 0.92, 1.0), target, spread_deg=72.0),
        area_light("Low_Front_Bounce", (220.0, 140.0), (tx, ty - 190.0, tz - 15.0),
                   10.0 * scale, (0.88, 0.93, 1.0), target, spread_deg=96.0),
    ]
    if cavity_fill:
        lights.append(point_light("Cavity_Fill", cavity_loc, cavity_energy * scale, (0.94, 0.97, 1.0), radius=18.0))
    return lights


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


def _noise(nt, vec, scale, detail=4.0, rough=0.55):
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


def mat_outer_steel(name="Mat_OuterSteel"):
    m, nt, bs = _new_mat(name)
    N, Lk = nt.nodes, nt.links
    bs.inputs["Base Color"].default_value = (0.72, 0.76, 0.82, 1.0)
    bs.inputs["Metallic"].default_value = 0.95
    bs.inputs["Anisotropic"].default_value = 0.58
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Object"], sep.inputs["Vector"])
    wave = N.new("ShaderNodeMath"); wave.operation = "MULTIPLY"; wave.inputs[1].default_value = 2.0 * math.pi / 0.18
    Lk.new(sep.outputs["Z"], wave.inputs[0])
    sn = N.new("ShaderNodeMath"); sn.operation = "SINE"
    Lk.new(wave.outputs["Value"], sn.inputs[0])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.032
    bump.inputs["Distance"].default_value = 0.004
    Lk.new(sn.outputs["Value"], bump.inputs["Height"])
    Lk.new(bump.outputs["Normal"], bs.inputs["Normal"])
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.15, 3.0).outputs["Fac"], 0.3, 0.7, 0.18, 0.25)
    Lk.new(rv, bs.inputs["Roughness"])
    return m


def mat_ground_track(name="Mat_GroundTrack"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.20, 0.52, 0.92, 1.0)
    bs.inputs["Metallic"].default_value = 0.94
    bs.inputs["Anisotropic"].default_value = 0.65
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.032
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(_noise(nt, tc.outputs["Object"], 34.0, 4.0).outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.22, 3.0).outputs["Fac"], 0.3, 0.7, 0.11, 0.16)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_mouth_chamfer(name="Mat_MouthChamfer"):
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.52, 0.74, 0.90, 1.0)
    bs.inputs["Metallic"].default_value = 0.92
    bs.inputs["Roughness"].default_value = 0.18
    return m


def mat_cavity_steel(name="Mat_CavitySteel"):
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.58, 0.64, 0.72, 1.0)
    bs.inputs["Metallic"].default_value = 0.92
    bs.inputs["Roughness"].default_value = 0.23
    return m


def mat_cut_face(name="Mat_CutFace"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.52, 0.58, 0.66, 1.0)
    bs.inputs["Metallic"].default_value = 0.88
    bs.inputs["Anisotropic"].default_value = 0.38
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.25, 3.0).outputs["Fac"], 0.3, 0.7, 0.23, 0.30)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_tialn_cutter(name="Mat_TiAlN_Cutter"):
    m, nt, bs = _new_mat(name)
    N, Lk = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    attr = N.new("ShaderNodeAttribute"); attr.attribute_name = "edge"
    mix_col = N.new("ShaderNodeMix"); mix_col.data_type = "RGBA"
    Lk.new(attr.outputs["Fac"], mix_col.inputs["Factor"])
    mix_col.inputs["A"].default_value = (0.48, 0.28, 0.18, 1.0)
    mix_col.inputs["B"].default_value = (0.94, 0.68, 0.38, 1.0)
    Lk.new(mix_col.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Metallic"].default_value = 0.96
    rv = _maprange(nt, attr.outputs["Fac"], 0.0, 1.0, 0.23, 0.11)
    Lk.new(rv, bs.inputs["Roughness"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.024
    bump.inputs["Distance"].default_value = 0.002
    Lk.new(_noise(nt, tc.outputs["Object"], 50.0, 4.0).outputs["Fac"], bump.inputs["Height"])
    Lk.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def mat_carbide_shank(name="Mat_CarbideShank"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.62, 0.65, 0.70, 1.0)
    bs.inputs["Metallic"].default_value = 0.95
    bs.inputs["Anisotropic"].default_value = 0.55
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.25, 3.0).outputs["Fac"], 0.3, 0.7, 0.18, 0.24)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


def mat_holder_dark(name="Mat_HolderDark"):
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.28, 0.33, 0.40, 1.0)
    bs.inputs["Metallic"].default_value = 0.90
    bs.inputs["Roughness"].default_value = 0.25
    return m


def mat_champagne_ball(name="Mat_ChampagneBall"):
    """Champagne bearing steel gold (#eab949) — pops magnificently against sapphire grooves."""
    m, nt, bs = _new_mat(name)
    bs.inputs["Base Color"].default_value = (0.86, 0.62, 0.18, 1.0)
    bs.inputs["Metallic"].default_value = 0.96
    bs.inputs["Roughness"].default_value = 0.12
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.18
        bs.inputs["Coat Roughness"].default_value = 0.08
    return m


def mat_glass_tint(name, color, opacity=0.14, emit_strength=1.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, Lk = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    tr = N.new("ShaderNodeBsdfTransparent")
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = emit_strength
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.30
    fac = _maprange(nt, lw.outputs["Facing"], 0.0, 1.0, opacity, min(0.65, opacity * 3.2))
    mix = N.new("ShaderNodeMixShader")
    Lk.new(fac, mix.inputs["Fac"])
    Lk.new(tr.outputs["BSDF"], mix.inputs[1])
    Lk.new(em.outputs["Emission"], mix.inputs[2])
    Lk.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def mat_emission(name, color, strength=3.0, alpha=1.0):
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


def mat_slate_stage(name="Mat_SlateStage"):
    m, nt, bs = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bs.inputs["Base Color"].default_value = (0.14, 0.20, 0.28, 1.0)
    bs.inputs["Metallic"].default_value = 0.22
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.45
    rv = _maprange(nt, _noise(nt, tc.outputs["Object"], 0.06, 3.0).outputs["Fac"], 0.3, 0.7, 0.27, 0.34)
    nt.links.new(rv, bs.inputs["Roughness"])
    return m


# ============================================================================ Bell Housing Mesh Builder
def _surf_to_mat_idx(surf, mix):
    """Map work.surf IDs to 5 material slots:
        0: Outer steel (surf 4..8)
        1: Sapphire ground ball track (mix >= 0.5 or surf == 1)
        2: Sky-silver mouth chamfer (surf == 2)
        3: Inner spherical cavity & floor (surf == 0, 3)
        4: Half-section cut face (surf == 9, 10)
    """
    idx = np.zeros(len(surf), dtype=np.int32)
    idx = np.where((surf == 0) | (surf == 3), 3, idx)
    idx = np.where(surf == 2, 2, idx)
    idx = np.where((surf == 9) | (surf == 10), 4, idx)
    idx = np.where((mix >= 0.5) | (surf == 1), 1, idx)
    return idx


def _build_bell_mesh(name, quads, surf, mix, ray=None):
    n_q = len(quads)
    flat_c = np.ascontiguousarray(quads.reshape(-1, 3))
    r = np.round(flat_c / 1e-4).astype(np.int64)
    surf_rep = np.repeat(surf, 4).astype(np.int32)
    if ray is not None:
        keys = np.empty(len(flat_c), dtype=[("x", "i8"), ("y", "i8"), ("z", "i8"), ("s", "i4"), ("r", "i4")])
        keys["x"], keys["y"], keys["z"], keys["s"], keys["r"] = r[:, 0], r[:, 1], r[:, 2], surf_rep, ray.reshape(-1).astype(np.int32)
    else:
        keys = np.empty(len(flat_c), dtype=[("x", "i8"), ("y", "i8"), ("z", "i8"), ("s", "i4")])
        keys["x"], keys["y"], keys["z"], keys["s"] = r[:, 0], r[:, 1], r[:, 2], surf_rep
    _, first_idx, inv = np.unique(keys, return_index=True, return_inverse=True)
    verts = flat_c[first_idx].astype(np.float64)
    faces = inv.reshape(n_q, 4)

    # Analytical quad winding orientation in NumPy (verified from TrackForm surface normals):
    # Inner spherical cavity (0), machined grooves (1), mouth chamfer (2), and right cut face (10)
    # must flip so all face normals point cleanly outward into the open cavity / camera.
    flip_mask = np.isin(surf, [0, 1, 2, 10])
    # Check inner cavity floor (surf == 3) orientation if present (open cavity faces +Z upward).
    m3 = surf == 3
    if np.any(m3):
        n3 = np.cross(quads[m3, 1] - quads[m3, 0], quads[m3, 2] - quads[m3, 0])
        if float(np.mean(n3[:, 2])) < 0.0:
            flip_mask = flip_mask | m3
    if np.any(flip_mask):
        faces = faces.copy()
        faces[flip_mask] = faces[flip_mask][:, [0, 3, 2, 1]]

    fmat = _surf_to_mat_idx(surf, mix)

    me = bpy.data.meshes.new(name + "_Mesh")
    me.from_pydata(verts.tolist(), [], faces.tolist())
    me.polygons.foreach_set("material_index", fmat.tolist())
    # Flat shading on cut faces (9, 10) and flat end faces (5, 7, 8)
    smooth_flags = [int(s) not in (5, 7, 8, 9, 10) for s in surf]
    me.polygons.foreach_set("use_smooth", smooth_flags)
    me.update()
    return me, first_idx


def _attach_bell_materials(ob, name):
    ob.data.materials.append(mat_outer_steel(name + "_Outer"))
    ob.data.materials.append(mat_ground_track(name + "_Track"))
    ob.data.materials.append(mat_mouth_chamfer(name + "_Chamfer"))
    ob.data.materials.append(mat_cavity_steel(name + "_Cavity"))
    ob.data.materials.append(mat_cut_face(name + "_CutFace"))


def build_bell_half(name="BellHousing_Half", cutting=False, n_cut_keys=24):
    q_cut = DATA["work_half_cut"]
    q_uncut = DATA["work_half_uncut"]
    surf = DATA["work_half_surf"]
    mix = DATA["work_half_mix"]
    ray = DATA["work_half_ray"]

    if cutting:
        me, first_idx = _build_bell_mesh(name, q_uncut, surf, mix, ray=ray)
        ob = link(bpy.data.objects.new(name, me))
        ob.shape_key_add(name="Basis", from_mix=False)
        flat_cut = q_cut.reshape(-1, 3)
        flat_uncut = q_uncut.reshape(-1, 3)
        ray_flat = ray.reshape(-1)
        v_cut = flat_cut[first_idx]
        v_uncut = flat_uncut[first_idx]
        v_ray = ray_flat[first_idx]
        s_key = np.asarray(DATA["work_half_s_key"], dtype=float)
        frac = np.asarray(DATA["work_half_frac"], dtype=float)
        s_start, s_end = float(FACTS["s_cut_0"]), float(FACTS["s_cut_1"])
        dyn_mask = v_ray >= 0
        ray_safe = np.maximum(v_ray, 0)
        delta_v = v_cut - v_uncut
        for k in range(n_cut_keys):
            u = float(k + 1) / float(n_cut_keys)
            s_cur = s_start + u * (s_end - s_start)
            if len(s_key) == 0 or s_cur >= s_key[-1]:
                f_ray = np.ones(len(frac), dtype=float)
            elif s_cur < s_key[0]:
                f_ray = np.zeros(len(frac), dtype=float)
            else:
                x = float(np.interp(s_cur, s_key, np.arange(len(s_key))))
                k0 = int(math.floor(x))
                k1 = min(k0 + 1, len(s_key) - 1)
                t = x - k0
                f_ray = frac[:, k0] * (1.0 - t) + frac[:, k1] * t
            f_v = np.where(dyn_mask, f_ray[ray_safe], 1.0)[:, None]
            pos = np.where(dyn_mask[:, None], v_uncut + delta_v * f_v, v_cut)
            sk = ob.shape_key_add(name=f"Cut_{k:02d}", from_mix=False)
            sk.data.foreach_set("co", pos.astype(np.float32).reshape(-1))
        ob.data.update()
    else:
        me, _ = _build_bell_mesh(name, q_cut, surf, mix)
        ob = link(bpy.data.objects.new(name, me))
        ob.data.update()

    _attach_bell_materials(ob, name)
    return ob


def build_bell_full(name="BellHousing_Full"):
    q_cut = DATA["work_full_cut"]
    surf = DATA["work_full_surf"]
    mix = DATA["work_full_mix"]
    me, _ = _build_bell_mesh(name, q_cut, surf, mix)
    ob = link(bpy.data.objects.new(name, me))
    ob.data.update()
    _attach_bell_materials(ob, name)
    return ob


# ============================================================================ 6-Flute 3-Arc Form Cutter
def build_curve_tube(name, pts_3d, radius=0.22, mat=None):
    cd = bpy.data.curves.new(name + "_Curve", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 5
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


def add_3arc_glow_ribs(parent, tube_r=0.19):
    """Add 3 vivid color-coded glowing G1-tangent arc meridian ribs + flat tip ring (Phi8.10 mm).
    Emission strength tuned for AgX so colors stay saturated (cyan / gold / orange), NOT white!
    """
    colors = [
        ("Arc0_Cyan", (0.00, 0.72, 1.00)),
        ("Arc1_Gold", (1.00, 0.56, 0.00)),
        ("Arc2_Orange", (1.00, 0.14, 0.00)),
    ]
    objs = []
    for sgn in (1.0, -1.0):
        for k, (tag, col) in enumerate(colors):
            rz = np.asarray(DATA[f"arc3_seg{k}_rz"], dtype=float)
            pts = np.column_stack([sgn * (rz[:, 0] + 0.16), np.zeros(len(rz)), rz[:, 1]])
            ob = build_curve_tube(
                f"{parent.name}_{tag}_{'P' if sgn > 0 else 'N'}",
                pts, radius=tube_r,
                mat=mat_emission(f"Mat_{parent.name}_{tag}", col, 2.15),
            )
            ob.parent = parent
            objs.append(ob)

    tip_z = float(FACTS["arc3_tip_z"])
    tip_r = float(FACTS["arc3_tip_d"]) * 0.5 + 0.14
    n_p = 48
    ang = np.linspace(0.0, 2.0 * math.pi, n_p + 1)
    ring_pts = np.column_stack([tip_r * np.cos(ang), tip_r * np.sin(ang), np.full(n_p + 1, tip_z + 0.06)])
    ring = build_curve_tube(
        f"{parent.name}_TipRing", ring_pts, radius=tube_r * 0.90,
        mat=mat_emission(f"Mat_{parent.name}_TipRing", (0.00, 0.88, 0.52), 2.30),
    )
    ring.parent = parent
    objs.append(ring)

    z_joints = FACTS["arc3_z_joints"]
    for j_idx, zj in enumerate(z_joints[1:3]):
        seg_rz = np.asarray(DATA[f"arc3_seg{j_idx}_rz"], dtype=float)
        rj = float(np.interp(zj, seg_rz[:, 1], seg_rz[:, 0])) + 0.14
        jpts = np.column_stack([rj * np.cos(ang), rj * np.sin(ang), np.full(n_p + 1, float(zj))])
        jr = build_curve_tube(
            f"{parent.name}_Joint{j_idx}", jpts, radius=tube_r * 0.55,
            mat=mat_emission(f"Mat_{parent.name}_Joint{j_idx}", (0.85, 0.94, 1.0), 1.6),
        )
        jr.parent = parent
        objs.append(jr)
    return objs


def build_form_cutter(name="Cutter_3Arc", profile_r=None, profile_z=None,
                      num_flutes=NUM_FLUTES, shank_len=36.0, with_holder=True,
                      mat_head=None, mat_shank=None, show_3arc_ribs=False):
    if profile_r is None:
        profile_r = DATA["cutter_arc3_r"]
    if profile_z is None:
        profile_z = DATA["cutter_arc3_z"]
    rz = np.column_stack([np.asarray(profile_r, float), np.asarray(profile_z, float)])
    rz = rz[np.argsort(rz[:, 1])]
    idx = np.unique(np.linspace(0, len(rz) - 1, 56).astype(int))
    rs_p = rz[idx, 0]
    zs_p = rz[idx, 1]
    z_bot = float(zs_p[0])
    z_top = float(zs_p[-1])
    shank_r = min(5.4, max(3.6, float(rs_p[0]) * 0.62))

    # Build straight cylindrical lead into arc body
    z_full = np.concatenate([[z_bot - 1.2, z_bot - 0.18], zs_p, [z_top + 0.10]])
    r_full = np.concatenate([[shank_r, max(shank_r, float(rs_p[0]) - 0.15)], rs_p, [max(2.6, float(rs_p[-1]) - 0.25)]])
    n_z = len(z_full)
    n_th = 192

    def flute_factor(theta_rad):
        ph = (theta_rad * num_flutes / (2.0 * math.pi)) % 1.0
        if ph < 0.08:
            t = ph / 0.08
            s = t * t * (3.0 - 2.0 * t)
            return -0.20 * (1.0 - s), 0.78 * s
        elif ph < 0.28:
            t = (ph - 0.08) / 0.20
            return -0.04 * t, 1.0 - 0.55 * t
        elif ph < 0.86:
            t = (ph - 0.28) / 0.58
            d = 0.04 + 0.21 * math.sin(math.pi * t) ** 0.85
            return -d, 0.0
        else:
            t = (ph - 0.86) / 0.14
            s = t * t * (3.0 - 2.0 * t)
            return -0.04 - 0.16 * (1.0 - s), 0.15 * s

    verts = []
    edge_attr = []
    for k in range(n_z):
        z = float(z_full[k])
        r0 = float(r_full[k])
        if z_bot + 0.05 <= z <= z_top - 0.06:
            in_crown = 1.0
        elif z_bot - 1.0 <= z < z_bot + 0.05:
            in_crown = (z - (z_bot - 1.0)) / 1.05
        elif z_top - 0.06 < z <= z_top + 0.10:
            in_crown = ((z_top + 0.10) - z) / 0.16
        else:
            in_crown = 0.0
        in_crown = max(0.0, min(1.0, in_crown))
        for i in range(n_th):
            th = 2.0 * math.pi * i / n_th
            df, e_val = flute_factor(th)
            r = max(2.2, r0 * (1.0 + df * in_crown * 0.88))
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
        location=(0.0, 0.0, z_bot - 1.2 - shank_len * 0.5),
    )
    sh = bpy.context.active_object
    sh.name = name + "_Shank"
    sh.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in sh.data.polygons])
    sh.data.materials.append(m_sh)
    sh.parent = head

    if with_holder:
        m_hd = mat_holder_dark(name + "_HolderMat")
        m_ring = mat_outer_steel(name + "_ColletRing")
        hz0 = z_bot - 1.2 - shank_len + 3.0
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=9.2, depth=11.0, location=(0.0, 0.0, hz0 - 5.5))
        cn = bpy.context.active_object
        cn.name = name + "_ColletNut"
        cn.data.materials.append(m_ring)
        cn.parent = head
        bpy.ops.mesh.primitive_cone_add(vertices=72, radius1=16.5, radius2=8.8, depth=26.0, location=(0.0, 0.0, hz0 - 24.0))
        hb = bpy.context.active_object
        hb.name = name + "_HolderBody"
        hb.data.polygons.foreach_set("use_smooth", [abs(p.normal.z) < 0.7 for p in hb.data.polygons])
        hb.data.materials.append(m_hd)
        hb.parent = head

    if show_3arc_ribs:
        add_3arc_glow_ribs(rig, tube_r=0.25)

    return rig, head


def build_clearance_envelope(name, w_arr, rho_arr, color=(0.12, 0.92, 0.45), opacity=0.14, emit_strength=1.4):
    """Build translucent revolved clearance corridor mesh in tool-local coords (-w along local Z)."""
    ws = np.asarray(w_arr, dtype=float)
    rs = np.asarray(rho_arr, dtype=float)
    # Sample up to w = 44 mm for clean visual inside bell cavity
    mask = ws <= 46.0
    ws, rs = ws[mask], rs[mask]
    n_th = 48
    verts = []
    for wv, rv in zip(ws, rs):
        z = -float(wv)
        r = max(2.0, float(rv))
        for i in range(n_th):
            th = 2.0 * math.pi * i / n_th
            verts.append((r * math.cos(th), r * math.sin(th), z))
    faces = []
    for k in range(len(ws) - 1):
        for i in range(n_th):
            i2 = (i + 1) % n_th
            faces.append((k * n_th + i, k * n_th + i2, (k + 1) * n_th + i2, (k + 1) * n_th + i))
    me = bpy.data.meshes.new(name + "_Mesh")
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    ob = link(bpy.data.objects.new(name, me))
    ob.data.materials.append(mat_glass_tint(name + "_Mat", color, opacity=opacity, emit_strength=emit_strength))
    ob.visible_shadow = False
    return ob


# ============================================================================ Props & Helpers
def build_steel_balls(count=8, use_half=False, frame_idx=100):
    m = mat_champagne_ball("Mat_ChampagneBallShared")
    bf = DATA["ball_frames_half_world"] if use_half else DATA["ball_frames_world"]
    n_use = min(count, bf.shape[1])
    balls = []
    for k in range(n_use):
        loc = bf[frame_idx, k]
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=26, radius=BALL_R,
                                             location=(float(loc[0]), float(loc[1]), float(loc[2])))
        ob = bpy.context.active_object
        ob.name = f"SteelBall_{'H' if use_half else 'F'}_{k}"
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
        ob.data.materials.append(m)
        balls.append(ob)
    return balls


def build_clash_ring(name, center, radius=10.0, rot_euler=(0.0, 0.0, 0.0), color=(1.0, 0.14, 0.06), strength=8.5, tube_r=0.55):
    cd = bpy.data.curves.new(name + "_Curve", "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = tube_r
    cd.bevel_resolution = 5
    sp = cd.splines.new("POLY")
    n_p = 48
    sp.points.add(n_p)
    for i in range(n_p + 1):
        a = 2.0 * math.pi * i / n_p
        sp.points[i].co = (radius * math.cos(a), 0.0, radius * math.sin(a), 1.0)
    ring = link(bpy.data.objects.new(name, cd))
    ring.location = Vector(center)
    ring.rotation_euler = Euler(rot_euler, "XYZ")
    ring.data.materials.append(mat_emission(name + "_Mat", color, strength))
    ring.visible_shadow = False
    return ring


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


def build_stage_floor(z=-0.05, size=1400.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, z))
    fl = bpy.context.active_object
    fl.name = "StageFloor"
    fl.data.materials.append(mat_slate_stage())
    return fl


def build_cutting_sparks(name="Sparks", origin=(0.0, 0.0, 3.0),
                         count=52, seed=42, color=(1.0, 0.56, 0.14), strength=14.0, spread=1.0):
    rng = random.Random(seed)
    bm = bmesh.new()
    ox, oy, oz = origin
    for _ in range(count):
        ang = rng.uniform(-0.85, 0.85) * spread
        elev = rng.uniform(-0.32, 0.52) * spread
        dist = rng.uniform(2.0, 18.0) * spread
        length = rng.uniform(1.0, 3.8) * spread
        rad = rng.uniform(0.05, 0.11)
        dir_v = Vector((math.sin(ang), -abs(math.cos(ang)) * 0.8 - 0.25, elev)).normalized()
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

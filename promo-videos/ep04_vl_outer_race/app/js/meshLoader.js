import * as THREE from 'three';

function unpackArrays(buf, layout) {
  const out = {};
  for (const [name, spec] of Object.entries(layout)) {
    if (spec.dtype === 'float32') {
      out[name] = new Float32Array(buf, spec.offset, spec.length);
    } else if (spec.dtype === 'int32') {
      out[name] = new Int32Array(buf, spec.offset, spec.length);
    } else if (spec.dtype === 'uint8') {
      out[name] = new Uint8Array(buf, spec.offset, spec.length);
    }
  }
  return out;
}

function sanitizeNormals(arr) {
  for (let i = 0; i < arr.length; i += 3) {
    const nx = arr[i];
    const ny = arr[i + 1];
    const nz = arr[i + 2];
    const len = Math.hypot(nx, ny, nz);
    if (!Number.isFinite(len) || len < 1e-6) {
      arr[i] = 0;
      arr[i + 1] = 0;
      arr[i + 2] = 1;
    } else if (Math.abs(len - 1.0) > 1e-3) {
      arr[i] = nx / len;
      arr[i + 1] = ny / len;
      arr[i + 2] = nz / len;
    }
  }
}

// Rich, wide-latitude precision-ground industrial PBR palette
const COL_STEEL    = [0.68, 0.74, 0.81]; // precision-ground alloy steel
const COL_GROOVE   = [0.10, 0.48, 0.92]; // vibrant cobalt-azure groove
const COL_CHAMFER  = [0.44, 0.68, 0.86]; // distinct mouth chamfer (surf == 2)
const COL_CUTPLANE = [0.50, 0.57, 0.66]; // architectural titanium-slate cut face (surf == 9|10)
const COL_HOT      = [2.60, 1.05, 0.24]; // incandescent cutting frontier lip

// Tool kinds matching trackform.scene3d (TOOL_A=3, TOOL_B=4, TOOL_NECK=5, TOOL_FLANGE=6)
const TOOL_COLORS = {
  3: [0.88, 0.17, 0.23], // vivid crimson cutter stripe
  4: [0.84, 0.88, 0.93], // crisp brushed silver stripe
  5: [0.40, 0.48, 0.58], // satin titanium neck
  6: [0.52, 0.59, 0.68], // steel shank flange
};

function makeWorkMaterial() {
  return new THREE.MeshPhysicalMaterial({
    vertexColors: true,
    metalness: 0.80,
    roughness: 0.27,
    clearcoat: 0.08,
    clearcoatRoughness: 0.22,
    envMapIntensity: 1.08,
    side: THREE.DoubleSide,
  });
}

function makeToolMaterial() {
  return new THREE.MeshPhysicalMaterial({
    vertexColors: true,
    metalness: 0.78,
    roughness: 0.25,
    clearcoat: 0.08,
    clearcoatRoughness: 0.20,
    envMapIntensity: 1.08,
    side: THREE.DoubleSide,
  });
}

function buildStaticColors(st) {
  const stCount = st.pos.length / 3;
  const stColors = new Float32Array(stCount * 3);
  const surf = st.surf;
  for (let i = 0; i < stCount; i++) {
    const m = st.mix[i];
    const sf = surf ? surf[i] : 0;
    let base = COL_STEEL;
    if (sf === 2) {
      base = COL_CHAMFER;
    } else if (sf === 9 || sf === 10) {
      base = COL_CUTPLANE;
    }
    stColors[i * 3 + 0] = base[0] * (1 - m) + COL_GROOVE[0] * m;
    stColors[i * 3 + 1] = base[1] * (1 - m) + COL_GROOVE[1] * m;
    stColors[i * 3 + 2] = base[2] * (1 - m) + COL_GROOVE[2] * m;
  }
  return stColors;
}

function buildToolMesh(tl, mat) {
  const tlCount = tl.pos.length / 3;
  const tlCol = new Float32Array(tlCount * 3);
  for (let i = 0; i < tlCount; i++) {
    const k = tl.kind[i];
    const c = TOOL_COLORS[k] || COL_STEEL;
    tlCol[i * 3 + 0] = c[0];
    tlCol[i * 3 + 1] = c[1];
    tlCol[i * 3 + 2] = c[2];
  }
  const tlGeo = new THREE.BufferGeometry();
  tlGeo.setAttribute('position', new THREE.BufferAttribute(tl.pos, 3));
  tlGeo.setAttribute('normal', new THREE.BufferAttribute(tl.nrm, 3));
  tlGeo.setAttribute('color', new THREE.BufferAttribute(tlCol, 3));
  const mesh = new THREE.Mesh(tlGeo, mat);
  mesh.matrixAutoUpdate = false;
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function makePoseSetter(toolMesh, poses) {
  const tmpMatPose = new THREE.Matrix4();
  const tmpMatSpin = new THREE.Matrix4();
  return function setToolByU(u, spinRad = 0) {
    const clamped = Math.max(0, Math.min(1, u));
    const idxF = clamped * (poses.length - 1);
    const i0 = Math.floor(idxF);
    const i1 = Math.min(poses.length - 1, i0 + 1);
    const a = idxF - i0;

    const p0 = poses[i0];
    const p1 = poses[i1];
    const px = p0.P[0] * (1 - a) + p1.P[0] * a;
    const py = p0.P[1] * (1 - a) + p1.P[1] * a;
    const pz = p0.P[2] * (1 - a) + p1.P[2] * a;

    const R = new Float32Array(9);
    for (let k = 0; k < 9; k++) R[k] = p0.R[k] * (1 - a) + p1.R[k] * a;
    tmpMatPose.set(
      R[0], R[1], R[2], px,
      R[3], R[4], R[5], py,
      R[6], R[7], R[8], pz,
      0, 0, 0, 1
    );
    tmpMatSpin.makeRotationZ(spinRad);
    toolMesh.matrix.multiplyMatrices(tmpMatPose, tmpMatSpin);
    toolMesh.matrixWorldNeedsUpdate = true;

    return {
      s: p0.s * (1 - a) + p1.s * a,
      P: [px, py, pz],
      dTip: [R[2], R[5], R[8]],
    };
  };
}

export async function loadHeroAsset(prefix) {
  const [metaRes, stRes, dyRes, tlRes] = await Promise.all([
    fetch(`../data/${prefix}_meta.json`),
    fetch(`../data/${prefix}_work_static.bin`),
    fetch(`../data/${prefix}_work_dyn.bin`),
    fetch(`../data/${prefix}_tool.bin`),
  ]);

  const meta = await metaRes.json();
  const [stBuf, dyBuf, tlBuf] = await Promise.all([
    stRes.arrayBuffer(),
    dyRes.arrayBuffer(),
    tlRes.arrayBuffer(),
  ]);

  const st = unpackArrays(stBuf, meta.work_static);
  const dy = unpackArrays(dyBuf, meta.work_dyn);
  const tl = unpackArrays(tlBuf, meta.tool);

  sanitizeNormals(st.nrm);
  sanitizeNormals(dy.cutNrm);
  sanitizeNormals(dy.uncutNrm);
  sanitizeNormals(tl.nrm);

  const [nRay, K] = meta.work_dyn.frac.shape;
  const root = new THREE.Group();

  const stGeo = new THREE.BufferGeometry();
  stGeo.setAttribute('position', new THREE.BufferAttribute(st.pos, 3));
  stGeo.setAttribute('normal', new THREE.BufferAttribute(st.nrm, 3));
  stGeo.setAttribute('color', new THREE.BufferAttribute(buildStaticColors(st), 3));

  const workMat = makeWorkMaterial();
  const staticMesh = new THREE.Mesh(stGeo, workMat);
  staticMesh.castShadow = true;
  staticMesh.receiveShadow = true;
  root.add(staticMesh);

  const dyCount = dy.cutPos.length / 3;
  const dyPos = new Float32Array(dy.cutPos);
  const dyNrm = new Float32Array(dy.cutNrm);
  const dyCol = new Float32Array(dyCount * 3);

  const dyGeo = new THREE.BufferGeometry();
  const dyPosAttr = new THREE.BufferAttribute(dyPos, 3);
  const dyNrmAttr = new THREE.BufferAttribute(dyNrm, 3);
  const dyColAttr = new THREE.BufferAttribute(dyCol, 3);
  dyPosAttr.setUsage(THREE.DynamicDrawUsage);
  dyNrmAttr.setUsage(THREE.DynamicDrawUsage);
  dyColAttr.setUsage(THREE.DynamicDrawUsage);
  dyGeo.setAttribute('position', dyPosAttr);
  dyGeo.setAttribute('normal', dyNrmAttr);
  dyGeo.setAttribute('color', dyColAttr);

  const dynMesh = new THREE.Mesh(dyGeo, workMat);
  dynMesh.castShadow = true;
  dynMesh.receiveShadow = true;
  root.add(dynMesh);

  const toolMat = makeToolMaterial();
  const toolMesh = buildToolMesh(tl, toolMat);
  root.add(toolMesh);

  // Silky champagne-gold bearing steel balls (rich metallic rolloff)
  const ballGeo = new THREE.SphereGeometry(meta.ball_r, 48, 36);
  const ballMat = new THREE.MeshPhysicalMaterial({
    color: 0xeab949,
    metalness: 0.86,
    roughness: 0.16,
    clearcoat: 0.18,
    clearcoatRoughness: 0.14,
    envMapIntensity: 1.12,
  });
  const maxBalls = Math.max(1, meta.n_tracks);
  const ballMeshes = [];
  const ballsGroup = new THREE.Group();
  for (let i = 0; i < maxBalls; i++) {
    const bm = new THREE.Mesh(ballGeo, ballMat);
    bm.visible = false;
    bm.castShadow = true;
    bm.receiveShadow = true;
    ballsGroup.add(bm);
    ballMeshes.push(bm);
  }
  root.add(ballsGroup);

  const sKey = dy.sKey;
  const frac = dy.frac;
  const fRayBuf = new Float32Array(nRay);
  let lastSCur = Symbol('unset');

  function updateCut(sCur) {
    const cacheKey = (sCur === null || sCur === undefined || sCur >= sKey[K - 1]) ? 'FULL' : sCur;
    if (lastSCur === cacheKey) return;
    lastSCur = cacheKey;

    if (cacheKey === 'FULL') {
      fRayBuf.fill(1.0);
    } else if (sCur <= sKey[0]) {
      fRayBuf.fill(0.0);
    } else {
      let lo = 0;
      let hi = K - 1;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (sKey[mid] <= sCur) lo = mid;
        else hi = mid;
      }
      const denom = Math.max(1e-9, sKey[hi] - sKey[lo]);
      const t = (sCur - sKey[lo]) / denom;
      for (let r = 0; r < nRay; r++) {
        const base = r * K;
        fRayBuf[r] = frac[base + lo] * (1 - t) + frac[base + hi] * t;
      }
    }

    const cutP = dy.cutPos;
    const unP = dy.uncutPos;
    const cutN = dy.cutNrm;
    const unN = dy.uncutNrm;
    const dyMix = dy.mix;
    const rayIdx = dy.rayIdx;

    for (let i = 0; i < dyCount; i++) {
      const r = rayIdx[i];
      const f = r >= 0 ? fRayBuf[r] : 1.0;
      const i3 = i * 3;

      if (f >= 0.9999) {
        dyPos[i3] = cutP[i3];
        dyPos[i3 + 1] = cutP[i3 + 1];
        dyPos[i3 + 2] = cutP[i3 + 2];
        dyNrm[i3] = cutN[i3];
        dyNrm[i3 + 1] = cutN[i3 + 1];
        dyNrm[i3 + 2] = cutN[i3 + 2];
      } else if (f <= 0.0001) {
        dyPos[i3] = unP[i3];
        dyPos[i3 + 1] = unP[i3 + 1];
        dyPos[i3 + 2] = unP[i3 + 2];
        dyNrm[i3] = unN[i3];
        dyNrm[i3 + 1] = unN[i3 + 1];
        dyNrm[i3 + 2] = unN[i3 + 2];
      } else {
        const inv = 1.0 - f;
        dyPos[i3] = unP[i3] * inv + cutP[i3] * f;
        dyPos[i3 + 1] = unP[i3 + 1] * inv + cutP[i3 + 1] * f;
        dyPos[i3 + 2] = unP[i3 + 2] * inv + cutP[i3 + 2] * f;
        const nx = unN[i3] * inv + cutN[i3] * f;
        const ny = unN[i3 + 1] * inv + cutN[i3 + 1] * f;
        const nz = unN[i3 + 2] * inv + cutN[i3 + 2] * f;
        const len = Math.hypot(nx, ny, nz) || 1.0;
        dyNrm[i3] = nx / len;
        dyNrm[i3 + 1] = ny / len;
        dyNrm[i3 + 2] = nz / len;
      }

      const m = dyMix[i] * f;
      let cr = COL_STEEL[0] * (1 - m) + COL_GROOVE[0] * m;
      let cg = COL_STEEL[1] * (1 - m) + COL_GROOVE[1] * m;
      let cb = COL_STEEL[2] * (1 - m) + COL_GROOVE[2] * m;
      if (f > 0.06 && f < 0.88 && dyMix[i] > 0.25) {
        const heat = Math.sin(((f - 0.06) / 0.82) * Math.PI);
        const w = heat * 0.72;
        cr = cr * (1 - w) + COL_HOT[0] * w;
        cg = cg * (1 - w) + COL_HOT[1] * w;
        cb = cb * (1 - w) + COL_HOT[2] * w;
      }
      dyCol[i3] = cr;
      dyCol[i3 + 1] = cg;
      dyCol[i3 + 2] = cb;
    }

    dyPosAttr.needsUpdate = true;
    dyNrmAttr.needsUpdate = true;
    dyColAttr.needsUpdate = true;
  }

  const setToolByU = makePoseSetter(toolMesh, meta.tool_poses);

  function setBallsByU(u, show = true, scale = 1.0) {
    if (!show) {
      for (const bm of ballMeshes) bm.visible = false;
      return;
    }
    const frames = meta.ball_frames;
    const clamped = ((u % 1) + 1) % 1;
    const idxF = clamped * (frames.length - 1);
    const i0 = Math.floor(idxF);
    const i1 = Math.min(frames.length - 1, i0 + 1);
    const a = idxF - i0;
    const f0 = frames[i0];
    const f1 = frames[i1];
    const count = Math.min(f0.length, ballMeshes.length);
    for (let i = 0; i < ballMeshes.length; i++) {
      const bm = ballMeshes[i];
      if (i < count) {
        bm.visible = true;
        bm.position.set(
          f0[i][0] * (1 - a) + f1[i][0] * a,
          f0[i][1] * (1 - a) + f1[i][1] * a,
          f0[i][2] * (1 - a) + f1[i][2] * a
        );
        bm.scale.setScalar(scale);
      } else {
        bm.visible = false;
      }
    }
  }

  updateCut(null);

  return {
    meta,
    root,
    staticMesh,
    dynMesh,
    toolMesh,
    workMat,
    toolMat,
    ballMat,
    ballMeshes,
    updateCut,
    setToolByU,
    setBallsByU,
  };
}

export async function loadStaticShell(prefix) {
  const [metaRes, stRes] = await Promise.all([
    fetch(`../data/${prefix}_meta.json`),
    fetch(`../data/${prefix}_work_static.bin`),
  ]);
  const meta = await metaRes.json();
  const stBuf = await stRes.arrayBuffer();
  const st = unpackArrays(stBuf, meta.work_static);
  sanitizeNormals(st.nrm);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(st.pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(st.nrm, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(buildStaticColors(st), 3));

  const mat = makeWorkMaterial();
  mat.transparent = true;
  mat.opacity = 1.0;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = false;
  mesh.receiveShadow = true;

  return { meta, mesh, mat };
}

export async function loadToolAsset(prefix) {
  const [metaRes, tlRes] = await Promise.all([
    fetch(`../data/${prefix}_meta.json`),
    fetch(`../data/${prefix}_tool.bin`),
  ]);
  const meta = await metaRes.json();
  const tlBuf = await tlRes.arrayBuffer();
  const tl = unpackArrays(tlBuf, meta.tool);
  sanitizeNormals(tl.nrm);

  const mat = makeToolMaterial();
  const mesh = buildToolMesh(tl, mat);
  const setToolByU = makePoseSetter(mesh, meta.tool_poses);
  return { meta, mesh, mat, setToolByU };
}

import * as THREE from 'three';

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function smoothstep(a, b, x) { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); }
function lerp(a, b, t) { return a + (b - a) * t; }

/**
 * Glowing 3-color G1 tangent-arc meridian ribs + flat tip-face ring for VL10000A 3-arc cutter.
 */
function buildComputedToolRibs(arc3Data) {
  const group = new THREE.Group();
  if (!arc3Data || !arc3Data.prof_r || !arc3Data.prof_z) return group;

  const pr = arc3Data.prof_r;
  const pz = arc3Data.prof_z;
  const z1 = arc3Data.arcs?.[0]?.z1 ?? 3.294;
  const z2 = arc3Data.arcs?.[1]?.z1 ?? 5.538;

  const segDefs = [
    { color: 0x34d399, test: (z) => z <= z1 + 0.12 },                 // R1 15.466 emerald
    { color: 0x38bdf8, test: (z) => z >= z1 - 0.12 && z <= z2 + 0.12 }, // R2 52.497 sky
    { color: 0xfbbf24, test: (z) => z >= z2 - 0.12 },                 // R3 2430.862 gold
  ];

  const rPad = 0.25;
  for (const sgn of [1, -1]) {
    for (const def of segDefs) {
      const pts = [];
      for (let i = 0; i < pr.length; i++) {
        if (def.test(pz[i])) pts.push(new THREE.Vector3(sgn * (pr[i] + rPad), 0, pz[i]));
      }
      if (pts.length >= 2) {
        const curve = new THREE.CatmullRomCurve3(pts);
        const geo = new THREE.TubeGeometry(curve, Math.max(14, pts.length * 2), 0.28, 8, false);
        group.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: def.color })));
      }
    }
  }

  const jointZs = [arc3Data.arcs[0].z0, z1, z2, pz[pz.length - 1]];
  const jointCols = [0x94a3b8, 0x34d399, 0x38bdf8, 0xf8fafc];
  jointZs.forEach((zj, idx) => {
    let bestI = 0, bestD = Infinity;
    for (let i = 0; i < pz.length; i++) {
      const d = Math.abs(pz[i] - zj);
      if (d < bestD) { bestD = d; bestI = i; }
    }
    const rad = pr[bestI] + rPad * 0.9;
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(rad, idx === 3 ? 0.26 : 0.14, 10, 64),
      new THREE.MeshBasicMaterial({ color: jointCols[idx], transparent: true, opacity: idx === 3 ? 0.96 : 0.72 })
    );
    ring.position.z = pz[bestI];
    group.add(ring);
  });

  // Floating datum halo around cutter head
  const haloPts = [];
  for (let k = 0; k <= 72; k++) {
    const a = (k / 72) * Math.PI * 2;
    haloPts.push(new THREE.Vector3(Math.cos(a) * 15.8, Math.sin(a) * 15.8, 5.8));
  }
  group.add(
    new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(haloPts),
      new THREE.LineBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.45 })
    )
  );
  return group;
}

/**
 * Exact 3D translucent crimson spear-tip mesh representing the 20.3 mm severed theoretical blade
 * (z = 10.5 -> 30.818 mm) revolving around tool-local +Z.
 */
function buildTruncatedSpear(tail) {
  const group = new THREE.Group();
  if (!tail || !tail.r || tail.r.length < 2) return group;

  const lathePts = [];
  for (let i = 0; i < tail.r.length; i++) {
    lathePts.push(new THREE.Vector2(Math.max(0.01, tail.r[i]), tail.z[i]));
  }
  const latheGeo = new THREE.LatheGeometry(lathePts, 48);
  // Align lathe +Y axis -> tool-local +Z axis
  latheGeo.rotateX(Math.PI / 2);

  const solidMat = new THREE.MeshBasicMaterial({
    color: 0xf43f5e,
    transparent: true,
    opacity: 0.34,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const wireMat = new THREE.MeshBasicMaterial({
    color: 0xfda4af,
    wireframe: true,
    transparent: true,
    opacity: 0.48,
    depthWrite: false,
  });
  const solidMesh = new THREE.Mesh(latheGeo, solidMat);
  const wireMesh = new THREE.Mesh(latheGeo, wireMat);
  group.add(solidMesh, wireMesh);

  // Glowing golden slice-plane ring at z = 10.5
  const sliceRingMat = new THREE.MeshBasicMaterial({
    color: 0xfbbf24,
    transparent: true,
    opacity: 0.95,
  });
  const sliceRing = new THREE.Mesh(new THREE.TorusGeometry(tail.r[0] + 0.55, 0.32, 10, 64), sliceRingMat);
  sliceRing.position.z = tail.z_cut;

  return { group, solidMat, wireMat, sliceRing, sliceRingMat };
}

export function createSceneChoreographer(studio, vlAsset, heroTool, curvesData, particles) {
  const { scene, camera, floorGroup, cavityFillLight, keyLight, fillLight, rimLight } = studio;

  scene.add(vlAsset.root);

  // --- Act 2 Spatial Meshing Rays on skewed Track #0 ---
  const raysGroup = new THREE.Group();
  const rayItems = [];
  const crData = vlAsset.meta.contact_rays;
  if (crData) {
    const pVec = new THREE.Vector3(...crData.P);
    const dVec = new THREE.Vector3(...crData.d_tip);
    raysGroup.add(
      new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([
          pVec.clone().addScaledVector(dVec, -28),
          pVec.clone().addScaledVector(dVec, 16),
        ]),
        new THREE.LineBasicMaterial({ color: 0xfbbf24, transparent: true, opacity: 0.95 })
      )
    );

    const profPts = crData.profile_world.map((v) => new THREE.Vector3(v[0], v[1], v[2]));
    const profTube = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(profPts), 48, 0.24, 8, false),
      new THREE.MeshBasicMaterial({ color: 0xfb7185, transparent: true, opacity: 0.94 })
    );
    raysGroup.add(profTube);

    // Full symmetric U-curve on Track #0
    const halfPts = crData.rays.map((r) => new THREE.Vector3(...r.S));
    const fullPts = [
      ...halfPts.slice().reverse().map((p) => new THREE.Vector3(p.x, -p.y, p.z)),
      ...halfPts,
    ];
    const contactTube = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(fullPts), 72, 0.28, 8, false),
      new THREE.MeshBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.98 })
    );
    raysGroup.add(contactTube);

    const dotGeo = new THREE.SphereGeometry(0.42, 12, 10);
    const dotQGeo = new THREE.SphereGeometry(0.58, 14, 10);
    const rayMat = new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.92 });
    const dotSMat = new THREE.MeshBasicMaterial({ color: 0xbae6fd });
    const dotQMat = new THREE.MeshBasicMaterial({ color: 0xfbbf24 });

    for (const r of crData.rays) {
      const sPt = new THREE.Vector3(...r.S);
      const qPt = new THREE.Vector3(...r.Q);
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([sPt, qPt]), rayMat.clone());
      const dotS = new THREE.Mesh(dotGeo, dotSMat); dotS.position.copy(sPt);
      const dotQ = new THREE.Mesh(dotQGeo, dotQMat); dotQ.position.copy(qPt);
      raysGroup.add(line, dotS, dotQ);
      rayItems.push({ line, dotS, dotQ });
    }
    raysGroup.userData.contactTube = contactTube;
    raysGroup.userData.profTube = profTube;
  }
  raysGroup.visible = false;
  vlAsset.root.add(raysGroup);

  // --- Dedicated Standalone 3D Computed Form Cutter + Severed 20.3 mm Spear ---
  const heroToolPivot = new THREE.Group();
  const heroToolSpin = new THREE.Group();
  heroTool.mesh.matrixAutoUpdate = true;
  heroTool.mesh.matrix.identity();
  heroTool.mesh.position.set(0, 0, 0);
  heroTool.mesh.rotation.set(0, 0, 0);
  heroTool.mesh.scale.set(1, 1, 1);
  heroTool.mesh.visible = true;
  heroToolSpin.add(heroTool.mesh);

  const heroRibs = buildComputedToolRibs(curvesData.vl10000a.arc3_multi);
  heroToolSpin.add(heroRibs);

  const spear = buildTruncatedSpear(curvesData.vl10000a.trunc_tail);
  spear.group.visible = false;
  spear.sliceRing.visible = false;
  heroToolPivot.add(spear.group, spear.sliceRing);

  heroToolPivot.add(heroToolSpin);
  heroToolPivot.visible = false;
  scene.add(heroToolPivot);

  const tmpVecA = new THREE.Vector3();
  const tmpVecB = new THREE.Vector3();
  const tmpCamPos = new THREE.Vector3();
  const tmpTarget = new THREE.Vector3();

  function update(t, act, actProg) {
    vlAsset.root.visible = true;
    vlAsset.root.position.set(0, 0, 0);
    vlAsset.root.rotation.set(0, 0, 0);
    vlAsset.toolMesh.visible = false;
    vlAsset.setBallsByU(0, false);
    raysGroup.visible = false;

    heroToolPivot.visible = false;
    heroToolPivot.position.set(0, 0, 0);
    heroToolPivot.scale.setScalar(1.0);
    heroRibs.visible = true;
    spear.group.visible = false;
    spear.group.position.set(0, 0, 0);
    spear.group.rotation.set(0, 0, 0);
    spear.sliceRing.visible = false;

    keyLight.position.set(85, 105, -75);
    fillLight.position.set(-80, 48, 85);
    rimLight.position.set(-40, 32, -95);
    cavityFillLight.position.set(38, 18, -32);
    cavityFillLight.intensity = 1.35;
    floorGroup.position.y = -58;
    floorGroup.rotation.y = t * 0.05;

    let sparkOrigin = null, sparkDir = null, sparkIntensity = 0, sCurOut = 0;
    if (!act) return { sCur: 0 };

    if (act.id === 'act1') {
      const tAct = t - act.start;
      const hookDur = 3.4;

      if (tAct < hookDur) {
        // CAM 1: Chopped-Blade Mystery Hook — golden laser slices off exact 20.3mm crimson spear tip!
        vlAsset.root.visible = false;
        heroToolPivot.visible = true;
        heroToolPivot.position.set(-4, -2, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + 0.14, 0, 0);
        heroToolPivot.scale.setScalar(0.95);
        heroToolSpin.rotation.z = t * 1.1;

        spear.group.visible = true;
        spear.sliceRing.visible = true;

        // 0.0..0.7s attached -> 0.7..1.3s laser slice flash -> 1.3..3.4s drifts upward & fades
        const sliceT = clamp01((tAct - 0.72) / 0.55);
        const driftT = smoothstep(0.95, 3.35, tAct);
        spear.group.position.set(driftT * 2.5, 0, driftT * 14.0);
        spear.group.rotation.set(0, driftT * 0.18, driftT * 0.32);
        spear.solidMat.opacity = 0.38 * (1 - driftT * 0.55);
        spear.wireMat.opacity = 0.54 * (1 - driftT * 0.45);

        const ringScale = 1.0 + Math.sin(sliceT * Math.PI) * 0.42;
        spear.sliceRing.scale.setScalar(ringScale);
        spear.sliceRingMat.opacity = tAct < 2.2 ? 0.96 : 0.96 * (1 - smoothstep(2.2, 3.3, tAct));

        keyLight.position.set(48, 66, 72);
        fillLight.position.set(-56, 28, 46);
        cavityFillLight.position.set(0, 18, 38);
        cavityFillLight.intensity = 1.55;
        floorGroup.position.y = -68;

        tmpTarget.set(-4, 0, 0);
        tmpCamPos.set(lerp(-18, 18, tAct / hookDur), lerp(16, 12, tAct / hookDur), lerp(128, 108, tAct / hookDur));
      } else {
        // CAM 2: Elevated 3/4 Reveal of 6 Alternating ±16° Skewed Tracks + 6 Champagne-Gold Ø21 Balls
        const revP = clamp01((tAct - hookDur) / Math.max(0.8, (act.end - act.start) - hookDur));
        vlAsset.updateCut(null);
        vlAsset.setBallsByU(0.18 + revP * 0.55, true, smoothstep(0.08, 0.30, revP));
        vlAsset.root.rotation.set(0.24, lerp(-0.55, 0.35, revP), 0.04);

        tmpTarget.set(0, -10, 0);
        tmpCamPos.set(lerp(-64, -46, revP), lerp(76, 62, revP), lerp(148, 134, revP));
      }
    } else if (act.id === 'act2') {
      // CAM 3: Unobstructed +X / -Z Skewed Groove Close-Up showing 16° angle, U-curve & 18 meshing rays
      vlAsset.updateCut(null);
      vlAsset.setBallsByU(0, false);
      raysGroup.visible = true;
      if (raysGroup.userData.contactTube) {
        raysGroup.userData.contactTube.material.opacity = smoothstep(0.06, 0.25, actProg) * 0.98;
      }
      if (raysGroup.userData.profTube) {
        raysGroup.userData.profTube.material.opacity = smoothstep(0.20, 0.48, actProg) * 0.94;
      }
      rayItems.forEach((item, idx) => {
        const rp = smoothstep(0.05 + idx * 0.022, 0.20 + idx * 0.022, actProg);
        item.line.visible = rp > 0.01;
        item.dotS.visible = rp > 0.01;
        item.dotQ.visible = rp > 0.32;
        item.line.material.opacity = rp * 0.92;
      });

      vlAsset.root.rotation.set(0, 0, 0);
      tmpTarget.set(22, -16, -2);
      tmpCamPos.set(lerp(116, 98, actProg), lerp(32, 20, actProg), lerp(-92, -74, actProg));
      cavityFillLight.position.set(55, 22, -45);
      cavityFillLight.intensity = 1.65;
    } else if (act.id === 'act3') {
      vlAsset.updateCut(null);
      if (actProg < 0.48) {
        // CAM 4A: Front-Axial Elevated View (red 387.1 μm fail card below)
        vlAsset.setBallsByU(0, false);
        vlAsset.root.rotation.set(0.18, lerp(-0.12, 0.16, actProg / 0.48), 0);
        tmpTarget.set(0, -24, 0);
        tmpCamPos.set(22, 62, -148);
      } else {
        // CAM 4B: Opposite 3/4 View with golden balls seated (green 7 μm / 0.077 OK card below)
        const gp = (actProg - 0.48) / 0.52;
        vlAsset.setBallsByU(0.50 + gp * 0.25, true, smoothstep(0.48, 0.65, actProg));
        vlAsset.root.rotation.set(0.14, lerp(0.35, -0.18, gp), 0.04);
        tmpTarget.set(0, -24, 0);
        tmpCamPos.set(-116, 52, 118);
      }
    } else if (act.id === 'act4') {
      // ⭐ MANDATORY STANDALONE 3D COMPUTED FORM CUTTER SHOWCASE (VL10000A 3-Arc!)
      vlAsset.root.visible = false;
      heroToolPivot.visible = true;

      keyLight.position.set(48, 66, 72);
      fillLight.position.set(-56, 26, 46);
      rimLight.position.set(-28, 45, -58);
      cavityFillLight.position.set(0, 18, 38);
      cavityFillLight.intensity = 1.65;
      floorGroup.position.y = -68;

      if (actProg < 0.50) {
        // CAM 5A: Dynamic Macro Orbit showing exact 3-arc cutting head + glowing ribs + faint severed ghost
        const op = actProg / 0.50;
        heroToolPivot.position.set(-4, 0, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + 0.40, 0.0, lerp(-0.20, 0.18, op));
        heroToolSpin.rotation.z = t * 1.45;
        heroToolPivot.scale.setScalar(1.04);

        const ghostOp = (1 - smoothstep(0.05, 0.55, op)) * 0.22;
        spear.group.visible = ghostOp > 0.01;
        spear.solidMat.opacity = ghostOp * 0.6;
        spear.wireMat.opacity = ghostOp;

        const ang = lerp(-0.55, 0.52, op);
        tmpTarget.set(-4, -10, 0);
        tmpCamPos.set(Math.sin(ang) * 124 - 4, lerp(28, 22, op), Math.cos(ang) * 124);
      } else {
        // CAM 5B: Upright 1:1 Profile Elevation mirroring the 3-Arc CAD Blueprint directly below!
        const pp = smoothstep(0.50, 0.72, actProg);
        heroToolPivot.position.set(-4, 2, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + lerp(0.22, 0.0, pp), 0.0, 0.0);
        heroToolSpin.rotation.z = lerp(0.75, 0.0, pp);
        heroToolPivot.scale.setScalar(1.10);

        tmpTarget.set(-4, -10, 0);
        tmpCamPos.set(-4, 14, lerp(128, 142, pp));
      }
    } else if (act.id === 'act5') {
      if (actProg < 0.52) {
        // CAM 6A: Unobstructed +X / -Z Tracking Shot along 16° skewed linear cutting pass!
        const cutU = smoothstep(0.02, 0.50, actProg);
        const pose = vlAsset.setToolByU(cutU, t * 26.0);
        sCurOut = pose.s;
        vlAsset.updateCut(pose.s);
        vlAsset.toolMesh.visible = true;
        vlAsset.setBallsByU(0, false);

        vlAsset.root.rotation.set(0, 0, 0);
        vlAsset.root.updateMatrixWorld(true);

        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 5.2);
        tmpVecA.applyMatrix4(vlAsset.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(0.78, 0.65, -0.45).normalize();
        sparkIntensity = cutU > 0.04 && cutU < 0.96 ? 1.0 : 0.0;

        tmpTarget.set(pose.P[0] * 0.68, -10, pose.P[2] * 0.45);
        tmpCamPos.set(lerp(116, 102, cutU), lerp(36, 20, cutU), lerp(-88, -108, cutU));
        cavityFillLight.position.set(55, 22, -45);
        cavityFillLight.intensity = 1.65;
      } else {
        // CAM 6B: Axial End-Face Close-Up of 6 Alternating Ø21 Balls reciprocating cleanly
        const bp = (actProg - 0.52) / 0.48;
        vlAsset.updateCut(null);
        vlAsset.toolMesh.visible = false;
        vlAsset.setBallsByU(bp * 1.35, true, 1.0);

        vlAsset.root.rotation.set(0.20, lerp(-0.18, 0.28, bp), 0.04);
        tmpTarget.set(0, -22, 0);
        tmpCamPos.set(-46, 48, 152);
      }
    } else if (act.id === 'act6') {
      // CAM 7: Dual Hero Finale (VL Alternating Star Race + Floating Computed 3-Arc Cutter clearly side-by-side!)
      vlAsset.updateCut(null);
      vlAsset.setBallsByU(t * 0.14, true, 1.0);
      vlAsset.root.position.set(22, 6, -10);
      vlAsset.root.rotation.set(0.22, lerp(-0.22, 0.24, actProg), 0.04);

      heroToolPivot.visible = true;
      heroToolPivot.position.set(-28, 8, 18);
      heroToolPivot.rotation.set(-Math.PI / 2 + 0.26, 0.24, -0.14);
      heroToolSpin.rotation.z = t * 1.15;
      heroToolPivot.scale.setScalar(0.76);

      keyLight.position.set(-70, 95, 95);
      fillLight.position.set(85, 45, 70);
      tmpTarget.set(0, -24, 0);
      tmpCamPos.set(-8, 42, 208);
    }

    camera.position.copy(tmpCamPos);
    camera.lookAt(tmpTarget);
    particles.update(t, sparkOrigin, sparkDir, sparkIntensity);

    return { sCur: sCurOut };
  }

  return { update };
}

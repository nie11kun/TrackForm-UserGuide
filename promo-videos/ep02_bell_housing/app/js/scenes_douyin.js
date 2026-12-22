import * as THREE from 'three';

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function smoothstep(a, b, x) {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function buildClearanceRings(clData, colorHex, opacity = 0.88) {
  const group = new THREE.Group();
  if (clData && clData.rings) {
    const mat = new THREE.LineBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity,
    });
    for (let idx = 0; idx < clData.rings.length; idx += 2) {
      const [zTool, rho] = clData.rings[idx];
      const pts = [];
      for (let k = 0; k <= 48; k++) {
        const a = (k / 48) * Math.PI * 2;
        pts.push(new THREE.Vector3(Math.cos(a) * rho, Math.sin(a) * rho, zTool));
      }
      group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), mat));
    }
  }
  return group;
}

/**
 * Builds glowing 3-color G1 tangent-arc meridian ribs + flat tip-face ring
 * hugging the exact computed AC2600i 3-arc cutter head in tool-local coords (+Z tip).
 */
function buildComputedToolRibs(arc3Data) {
  const group = new THREE.Group();
  if (!arc3Data || !arc3Data.prof_r || !arc3Data.prof_z) return group;

  const pr = arc3Data.prof_r;
  const pz = arc3Data.prof_z;
  const z1 = arc3Data.arcs?.[0]?.z1 ?? 2.15;
  const z2 = arc3Data.arcs?.[1]?.z1 ?? 3.95;

  const segDefs = [
    { color: 0x34d399, test: (z) => z <= z1 + 0.08 },             // R1 emerald
    { color: 0x38bdf8, test: (z) => z >= z1 - 0.08 && z <= z2 + 0.08 }, // R2 sky
    { color: 0xfbbf24, test: (z) => z >= z2 - 0.08 },             // R3 gold
  ];

  // Radial outward offset so ribs float crisply just outside the machined metal surface
  const rPad = 0.24;
  for (const sgn of [1, -1]) {
    for (const def of segDefs) {
      const pts = [];
      for (let i = 0; i < pr.length; i++) {
        if (def.test(pz[i])) {
          pts.push(new THREE.Vector3(sgn * (pr[i] + rPad), 0, pz[i]));
        }
      }
      if (pts.length >= 2) {
        const curve = new THREE.CatmullRomCurve3(pts);
        const geo = new THREE.TubeGeometry(curve, Math.max(12, pts.length * 2), 0.28, 8, false);
        const mat = new THREE.MeshBasicMaterial({ color: def.color });
        group.add(new THREE.Mesh(geo, mat));
      }
    }
  }

  // Crisp glowing rings at the 3 tangent joints & tip face
  const jointZs = [arc3Data.arcs[0].z0, z1, z2, pz[pz.length - 1]];
  const jointCols = [0x94a3b8, 0x34d399, 0x38bdf8, 0xf8fafc];
  jointZs.forEach((zj, idx) => {
    let bestI = 0;
    let bestD = Infinity;
    for (let i = 0; i < pz.length; i++) {
      const d = Math.abs(pz[i] - zj);
      if (d < bestD) { bestD = d; bestI = i; }
    }
    const rad = pr[bestI] + rPad * 0.9;
    const ringGeo = new THREE.TorusGeometry(rad, idx === 3 ? 0.26 : 0.14, 10, 64);
    const ringMat = new THREE.MeshBasicMaterial({
      color: jointCols[idx],
      transparent: true,
      opacity: idx === 3 ? 0.96 : 0.72,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.position.z = pz[bestI];
    group.add(ring);
  });

  // Subtle floating precision datum circle around cutter head
  const haloPts = [];
  for (let k = 0; k <= 72; k++) {
    const a = (k / 72) * Math.PI * 2;
    haloPts.push(new THREE.Vector3(Math.cos(a) * 14.5, Math.sin(a) * 14.5, 2.5));
  }
  group.add(
    new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(haloPts),
      new THREE.LineBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.45 })
    )
  );

  return group;
}

export function createDouyinChoreographer(studio, bellHalf, bellFull, b20Tool, heroTool, curvesData, particles) {
  const { scene, camera, floorGroup, cavityFillLight, keyLight, fillLight, rimLight } = studio;

  scene.add(bellHalf.root);

  bellFull.mesh.visible = false;
  bellHalf.root.add(bellFull.mesh);

  b20Tool.mesh.visible = false;
  bellHalf.root.add(b20Tool.mesh);

  const ringsB36 = buildClearanceRings(bellHalf.meta.clearance, 0x34d399, 0.92);
  ringsB36.visible = false;
  bellHalf.toolMesh.add(ringsB36);

  const ringsB20 = buildClearanceRings(b20Tool.meta.clearance, 0xfb7185, 0.96);
  ringsB20.visible = false;
  b20Tool.mesh.add(ringsB20);

  // --- Act 2 Spatial Meshing Rays ---
  const raysGroup = new THREE.Group();
  const rayItems = [];
  const crData = bellHalf.meta.contact_rays;
  if (crData) {
    const pVec = new THREE.Vector3(...crData.P);
    const dVec = new THREE.Vector3(...crData.d_tip);
    const axisPts = [
      pVec.clone().addScaledVector(dVec, -34),
      pVec.clone().addScaledVector(dVec, 14),
    ];
    raysGroup.add(
      new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(axisPts),
        new THREE.LineBasicMaterial({ color: 0xfbbf24, transparent: true, opacity: 0.95 })
      )
    );

    const profPts = crData.profile_world.map((v) => new THREE.Vector3(v[0], v[1], v[2]));
    const profTube = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(profPts), 48, 0.22, 8, false),
      new THREE.MeshBasicMaterial({ color: 0xfb7185, transparent: true, opacity: 0.94 })
    );
    raysGroup.add(profTube);

    const halfPts = crData.rays.map((r) => new THREE.Vector3(...r.S));
    const uCurvePts = [
      ...halfPts.slice().reverse().map((p) => new THREE.Vector3(p.x, -p.y, p.z)),
      ...halfPts,
    ];
    const contactTube = new THREE.Mesh(
      new THREE.TubeGeometry(new THREE.CatmullRomCurve3(uCurvePts), 72, 0.30, 8, false),
      new THREE.MeshBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.98 })
    );
    raysGroup.add(contactTube);

    const dotGeo = new THREE.SphereGeometry(0.42, 12, 10);
    const dotAxisGeo = new THREE.SphereGeometry(0.58, 14, 10);
    const rayMat = new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.92 });
    const dotMatS = new THREE.MeshBasicMaterial({ color: 0xbae6fd });
    const dotMatQ = new THREE.MeshBasicMaterial({ color: 0xfbbf24 });

    for (const r of crData.rays) {
      const sPt = new THREE.Vector3(...r.S);
      const qPt = new THREE.Vector3(...r.Q);
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([sPt, qPt]), rayMat.clone());
      const dotS = new THREE.Mesh(dotGeo, dotMatS);
      dotS.position.copy(sPt);
      const dotQ = new THREE.Mesh(dotAxisGeo, dotMatQ);
      dotQ.position.copy(qPt);
      raysGroup.add(line, dotS, dotQ);
      rayItems.push({ line, dotS, dotQ });
    }
    raysGroup.userData.contactTube = contactTube;
    raysGroup.userData.profTube = profTube;
  }
  raysGroup.visible = false;
  bellHalf.root.add(raysGroup);

  // --- Dedicated Standalone Computed 3D Form Cutter Showcase Group ---
  const heroToolPivot = new THREE.Group();
  const heroToolSpin = new THREE.Group();
  heroTool.mesh.matrixAutoUpdate = true;
  heroTool.mesh.matrix.identity();
  heroTool.mesh.position.set(0, 0, 0);
  heroTool.mesh.rotation.set(0, 0, 0);
  heroTool.mesh.scale.set(1, 1, 1);
  heroTool.mesh.visible = true;
  heroToolSpin.add(heroTool.mesh);

  const heroRibs = buildComputedToolRibs(curvesData.ac2600i.arc3_multi);
  heroToolSpin.add(heroRibs);
  heroToolPivot.add(heroToolSpin);
  heroToolPivot.visible = false;
  scene.add(heroToolPivot);

  const tmpVecA = new THREE.Vector3();
  const tmpVecB = new THREE.Vector3();
  const tmpCamPos = new THREE.Vector3();
  const tmpTarget = new THREE.Vector3();

  function update(t, act, actProg) {
    // Reset defaults
    bellHalf.root.visible = true;
    bellHalf.root.position.set(0, 0, 0);
    bellHalf.root.rotation.set(0.06, 0, 0);
    bellHalf.staticMesh.visible = true;
    bellHalf.dynMesh.visible = true;
    bellHalf.toolMesh.visible = false;
    bellHalf.toolMat.opacity = 1.0;
    bellHalf.toolMat.transparent = false;
    bellFull.mesh.visible = false;
    bellFull.mat.opacity = 1.0;
    b20Tool.mesh.visible = false;
    ringsB36.visible = false;
    ringsB20.visible = false;
    raysGroup.visible = false;
    heroToolPivot.visible = false;
    heroToolPivot.position.set(0, 0, 0);
    heroToolPivot.scale.setScalar(1.0);
    heroRibs.visible = true;

    keyLight.position.set(-90, 110, -75);
    fillLight.position.set(85, 45, 80);
    rimLight.position.set(45, 32, -95);
    cavityFillLight.position.set(-48, 18, -36);
    cavityFillLight.intensity = 1.25;
    floorGroup.position.y = -58;
    floorGroup.rotation.y = t * 0.05;

    let sparkOrigin = null;
    let sparkDir = null;
    let sparkIntensity = 0;
    let sCurOut = 0;
    let isB20Phase = false;

    if (!act) return { sCur: 0, isB20: false, clB36: bellHalf.meta.clearance, clB20: b20Tool.meta.clearance };

    if (act.id === 'act1') {
      const tAct = t - act.start;
      const hookDur = 3.1;

      if (tAct < hookDur) {
        // CAM 1: Dramatic Blind-End Collision Push-In Hook (β=20° red alert!)
        const hp = clamp01(tAct / hookDur);
        isB20Phase = true;
        bellHalf.updateCut(null);
        bellHalf.setBallsByU(0, false);
        b20Tool.mesh.visible = true;
        b20Tool.setToolByU(0.94, t * 14.0);
        ringsB20.visible = true;
        bellHalf.root.rotation.set(0.06, 0.02, 0.0);

        tmpTarget.set(12, -16, -2);
        tmpCamPos.set(lerp(-218, -178, hp), lerp(42, 26, hp), lerp(-68, -46, hp));
        cavityFillLight.position.set(-40, 16, -30);
        cavityFillLight.intensity = 1.60;
      } else {
        // CAM 2: Elevated High 3/4 Exterior-to-Cutaway Dissolve Reveal
        const revP = clamp01((tAct - hookDur) / Math.max(0.8, (act.end - act.start) - hookDur));
        bellHalf.updateCut(null);
        bellHalf.toolMesh.visible = true;
        bellHalf.setToolByU(lerp(0.28, 0.56, revP), t * 16.0);
        bellHalf.setBallsByU(0.18 + revP * 0.45, true, smoothstep(0.12, 0.36, revP));

        const shellOp = 1.0 - smoothstep(0.08, 0.56, revP);
        bellFull.mesh.visible = shellOp > 0.02;
        bellFull.mat.opacity = shellOp;

        bellHalf.root.rotation.set(0.10, lerp(-0.16, 0.08, revP), 0.0);
        tmpTarget.set(10, -8, 12);
        tmpCamPos.set(lerp(-172, -196, revP), lerp(124, 58, revP), lerp(-148, -96, revP));
        cavityFillLight.position.set(-48, 28, -46);
        cavityFillLight.intensity = 1.45;
      }
    } else if (act.id === 'act2') {
      // CAM 3: Unobstructed Front-Mouth Axial Chamfer & Meshing Rays Close-Up
      bellHalf.updateCut(null);
      bellHalf.setBallsByU(0, false);
      bellHalf.toolMesh.visible = false; // keep U-curve, meshing rays & mouth chamfer 100% unobstructed!

      raysGroup.visible = true;
      if (raysGroup.userData.contactTube) {
        raysGroup.userData.contactTube.material.opacity = smoothstep(0.05, 0.25, actProg) * 0.98;
      }
      if (raysGroup.userData.profTube) {
        raysGroup.userData.profTube.material.opacity = smoothstep(0.22, 0.50, actProg) * 0.94;
      }
      rayItems.forEach((item, idx) => {
        const rp = smoothstep(0.05 + idx * 0.022, 0.20 + idx * 0.022, actProg);
        item.line.visible = rp > 0.01;
        item.dotS.visible = rp > 0.01;
        item.dotQ.visible = rp > 0.32;
        item.line.material.opacity = rp * 0.92;
      });

      bellHalf.root.rotation.set(0.04, 0.0, 0.0);
      tmpTarget.set(16, -24, 6);
      tmpCamPos.set(lerp(-104, -84, actProg), lerp(36, 24, actProg), lerp(-184, -158, actProg));
      cavityFillLight.position.set(-28, 18, -46);
      cavityFillLight.intensity = 1.65;
    } else if (act.id === 'act3') {
      bellHalf.updateCut(null);
      bellHalf.setBallsByU(0, false);
      isB20Phase = actProg < 0.48;

      if (isB20Phase) {
        // CAM 4A: Low Side Cutaway Red Alert (β=20°)
        bellHalf.root.rotation.set(0.04, 0.0, 0.0);
        b20Tool.mesh.visible = true;
        b20Tool.setToolByU(0.94, t * 10.0);
        ringsB20.visible = true;

        tmpTarget.set(10, -24, -4);
        tmpCamPos.set(-228, 18, -42);
        cavityFillLight.position.set(-44, 14, -26);
        cavityFillLight.intensity = 1.50;
      } else {
        // CAM 4B: Crisp Snap-Cut to Elevated Oblique Green Safe (β=36°)
        const sp = smoothstep(0.48, 0.65, actProg);
        bellHalf.root.rotation.set(0.10, 0.04, 0.0);
        bellHalf.toolMesh.visible = true;
        bellHalf.setToolByU(0.94, t * 12.0);
        ringsB36.visible = true;

        tmpTarget.set(10, -24, -2);
        tmpCamPos.set(lerp(-192, -184, sp), lerp(88, 76, sp), lerp(-118, -104, sp));
        cavityFillLight.position.set(-42, 26, -38);
        cavityFillLight.intensity = 1.50;
      }
    } else if (act.id === 'act4') {
      // ⭐ DEDICATED STANDALONE COMPUTED 3D FORM CUTTER SHOWCASE
      bellHalf.root.visible = false;
      heroToolPivot.visible = true;

      // Studio lighting sculpted directly around origin (0, 0, 0) for gleaming jewelry-grade steel!
      keyLight.position.set(48, 62, 68);
      fillLight.position.set(-55, 22, 42);
      rimLight.position.set(-28, 45, -58);
      cavityFillLight.position.set(0, 18, 36);
      cavityFillLight.intensity = 1.65;
      floorGroup.position.y = -68;

      if (actProg < 0.50) {
        // CAM 5A: Dynamic Macro Orbit framing the entire 3-arc cutting head & glowing ribs in upper showcase!
        const op = actProg / 0.50;
        heroToolPivot.position.set(-4, 6, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + 0.42, 0.0, lerp(-0.22, 0.18, op));
        heroToolSpin.rotation.z = t * 1.45;
        heroToolPivot.scale.setScalar(1.08);

        const ang = lerp(-0.55, 0.52, op);
        tmpTarget.set(-4, -10, 0);
        tmpCamPos.set(Math.sin(ang) * 116 - 4, lerp(28, 22, op), Math.cos(ang) * 116);
      } else {
        // CAM 5B: Crisp Upright Profile Elevation dead-center above the matching 1:1 CAD blueprint!
        const pp = smoothstep(0.50, 0.72, actProg);
        heroToolPivot.position.set(-4, 6, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + lerp(0.24, 0.0, pp), 0.0, 0.0);
        heroToolSpin.rotation.z = lerp(0.75, 0.0, pp);
        heroToolPivot.scale.setScalar(1.18);

        tmpTarget.set(-4, -10, 0);
        tmpCamPos.set(-4, 14, lerp(128, 146, pp));
      }
    } else if (act.id === 'act5') {
      if (actProg < 0.54) {
        // CAM 6A: Sweeping Tracking Shot following full-stroke cutting into blind end
        const cutU = smoothstep(0.02, 0.52, actProg);
        const pose = bellHalf.setToolByU(cutU, t * 26.0);
        sCurOut = pose.s;
        bellHalf.updateCut(pose.s);
        bellHalf.toolMesh.visible = true;
        bellHalf.setBallsByU(0, false);

        bellHalf.root.rotation.set(0.06, 0.0, 0.0);
        bellHalf.root.updateMatrixWorld(true);

        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 3.6);
        tmpVecA.applyMatrix4(bellHalf.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(-0.62, 0.72, -0.58).normalize();
        sparkIntensity = cutU > 0.04 && cutU < 0.96 ? 1.0 : 0.0;

        tmpTarget.set(16, -8, 6);
        tmpCamPos.set(lerp(-124, -202, cutU), lerp(48, 52, cutU), lerp(-154, -70, cutU));
        cavityFillLight.position.set(-38, 18, -32);
        cavityFillLight.intensity = 1.60;
      } else {
        // CAM 6B: Tight Cavity Close-Up with champagne-gold steel balls reciprocating out-of-phase
        const bp = (actProg - 0.54) / 0.46;
        bellHalf.updateCut(null);
        bellHalf.toolMesh.visible = false;
        bellHalf.setBallsByU(bp * 1.4, true, 1.0);

        bellHalf.root.rotation.set(0.08, lerp(-0.08, 0.24, bp), 0.0);
        tmpTarget.set(14, -24, 10);
        tmpCamPos.set(-178, 44, -108);
        cavityFillLight.position.set(-40, 20, -34);
        cavityFillLight.intensity = 1.55;
      }
    } else if (act.id === 'act6') {
      // CAM 7: Dual Hero Finale (Bell Housing + Floating Upright Computed Cutter Side-by-Side!)
      bellHalf.updateCut(null);
      bellHalf.toolMesh.visible = true;
      bellHalf.setToolByU(0.50 + 0.06 * Math.sin(t * 0.9), t * 14.0);
      bellHalf.setBallsByU(t * 0.14, true, 1.0);
      bellHalf.root.position.set(14, 4, 8);
      bellHalf.root.rotation.set(0.08, lerp(-0.12, 0.18, actProg), 0.0);

      // Show smaller gleaming computed 3-arc cutter floating cleanly beside upper-left rim
      heroToolPivot.visible = true;
      heroToolPivot.position.set(-48, 30, -26);
      heroToolPivot.rotation.set(-Math.PI / 2 + 0.28, -0.35, -0.18);
      heroToolSpin.rotation.z = t * 1.1;
      heroToolPivot.scale.setScalar(0.68);

      tmpTarget.set(2, -26, 2);
      tmpCamPos.set(-224, 60, -104);
      cavityFillLight.position.set(-46, 24, -38);
      cavityFillLight.intensity = 1.55;
    }

    camera.position.copy(tmpCamPos);
    camera.lookAt(tmpTarget);
    particles.update(t, sparkOrigin, sparkDir, sparkIntensity);

    return {
      sCur: sCurOut,
      isB20: isB20Phase,
      clB36: bellHalf.meta.clearance,
      clB20: b20Tool.meta.clearance,
    };
  }

  return { update };
}

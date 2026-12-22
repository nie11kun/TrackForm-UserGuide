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

function buildClearanceRings(clData, colorHex, opacity = 0.85) {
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

export function createSceneChoreographer(studio, bellHalf, bellFull, b20Tool, particles) {
  const { scene, camera, floorGroup, cavityFillLight, keyLight, fillLight } = studio;

  scene.add(bellHalf.root);

  // Full exterior shell mounted inside bellHalf.root so it rotates identically during Act 1 cutaway dissolve
  bellFull.mesh.visible = false;
  bellHalf.root.add(bellFull.mesh);

  // Alternate beta=20° collision-comparison tool mounted inside bellHalf.root
  b20Tool.mesh.visible = false;
  bellHalf.root.add(b20Tool.mesh);

  // Clearance envelope rings on both tools for Act 3 comparison
  const ringsB36 = buildClearanceRings(bellHalf.meta.clearance, 0x34d399, 0.90);
  ringsB36.visible = false;
  bellHalf.toolMesh.add(ringsB36);

  const ringsB20 = buildClearanceRings(b20Tool.meta.clearance, 0xfb7185, 0.94);
  ringsB20.visible = false;
  b20Tool.mesh.add(ringsB20);

  // Also add a subtle danger collar highlight ring at w_min on b20 tool
  const b20MinZ = -(b20Tool.meta.clearance.w_min ?? 33.2);
  const b20MinR = (b20Tool.meta.clearance.min_diam ?? 6.0) * 0.5;
  {
    const pts = [];
    for (let k = 0; k <= 48; k++) {
      const a = (k / 48) * Math.PI * 2;
      pts.push(new THREE.Vector3(Math.cos(a) * b20MinR, Math.sin(a) * b20MinR, b20MinZ));
    }
    const dangerRing = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({ color: 0xef4444, transparent: true, opacity: 1.0 })
    );
    const collarGeo = new THREE.TorusGeometry(b20MinR, 0.45, 10, 40);
    const collar = new THREE.Mesh(
      collarGeo,
      new THREE.MeshBasicMaterial({ color: 0xf43f5e, transparent: true, opacity: 0.95 })
    );
    collar.position.z = b20MinZ;
    ringsB20.add(dangerRing, collar);
  }

  // --- Act 2 Spatial Meshing 3D Rays & Exact Meridian Curve inside Cavity ---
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
    const profCurve = new THREE.CatmullRomCurve3(profPts);
    const profTube = new THREE.Mesh(
      new THREE.TubeGeometry(profCurve, 48, 0.22, 8, false),
      new THREE.MeshBasicMaterial({ color: 0xfb7185, transparent: true, opacity: 0.92 })
    );
    raysGroup.add(profTube);

    // Full symmetric U-shaped 3D track contact curve on Track #0
    const halfPts = crData.rays.map((r) => new THREE.Vector3(...r.S));
    const uCurvePts = [
      ...halfPts.slice().reverse().map((p) => new THREE.Vector3(p.x, -p.y, p.z)),
      ...halfPts,
    ];
    const contactCurve3D = new THREE.CatmullRomCurve3(uCurvePts);
    const contactTube = new THREE.Mesh(
      new THREE.TubeGeometry(contactCurve3D, 72, 0.28, 8, false),
      new THREE.MeshBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.98 })
    );
    raysGroup.add(contactTube);

    const dotGeo = new THREE.SphereGeometry(0.42, 12, 10);
    const dotAxisGeo = new THREE.SphereGeometry(0.58, 14, 10);
    const rayMat = new THREE.LineBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.90,
    });
    const dotMatS = new THREE.MeshBasicMaterial({ color: 0xbae6fd });
    const dotMatQ = new THREE.MeshBasicMaterial({ color: 0xfbbf24 });

    for (const r of crData.rays) {
      const sPt = new THREE.Vector3(...r.S);
      const qPt = new THREE.Vector3(...r.Q);
      const lineGeo = new THREE.BufferGeometry().setFromPoints([sPt, qPt]);
      const line = new THREE.Line(lineGeo, rayMat.clone());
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

  const tmpVecA = new THREE.Vector3();
  const tmpVecB = new THREE.Vector3();
  const tmpCamPos = new THREE.Vector3();
  const tmpTarget = new THREE.Vector3();

  function update(t, act, actProg) {
    bellHalf.root.visible = true;
    bellHalf.staticMesh.visible = true;
    bellHalf.dynMesh.visible = true;
    bellHalf.toolMesh.visible = false;
    bellFull.mesh.visible = false;
    bellFull.mat.opacity = 1.0;
    bellHalf.workMat.opacity = 1.0;
    bellHalf.workMat.transparent = false;
    bellHalf.toolMat.opacity = 1.0;
    bellHalf.toolMat.transparent = false;
    b20Tool.mesh.visible = false;
    ringsB36.visible = false;
    ringsB20.visible = false;
    raysGroup.visible = false;

    // Default sculptural studio lighting oriented to illuminate (-X, -Z) open cavity cleanly
    keyLight.position.set(-90, 110, -75);
    fillLight.position.set(85, 45, 80);
    cavityFillLight.position.set(-48, 18, -36);
    cavityFillLight.intensity = 1.25;

    floorGroup.rotation.y = t * 0.04;

    let sparkOrigin = null;
    let sparkDir = null;
    let sparkIntensity = 0;
    let sCurOut = 0;
    let isB20Phase = false;

    if (!act) return { sCur: 0, isB20: false, clB36: bellHalf.meta.clearance, clB20: b20Tool.meta.clearance };

    if (act.id === 'act1') {
      const tAct = t - act.start;
      const hookDur = 3.2;

      if (tAct < hookDur) {
        // Golden 3s Cold-Open: bright unobstructed macro deep-cavity cutting + golden sparks
        const hookP = clamp01(tAct / hookDur);
        const cutU = lerp(0.24, 0.76, smoothstep(0.0, 1.0, hookP));
        const pose = bellHalf.setToolByU(cutU, t * 26.0);
        sCurOut = pose.s;
        bellHalf.updateCut(pose.s);
        bellHalf.toolMesh.visible = true;
        bellHalf.setBallsByU(0, false);

        bellHalf.root.rotation.set(0.06, 0.0, 0.0);
        bellHalf.root.updateMatrixWorld(true);

        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 3.8);
        tmpVecA.applyMatrix4(bellHalf.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(-0.65, 0.72, -0.55).normalize();
        sparkIntensity = 1.0;

        // Clean side-front 3/4 framing: pushes flange left, exposes cutter tip, chamfer & sparks!
        tmpTarget.set(16, -16, 4);
        tmpCamPos.set(lerp(-186, -168, hookP), lerp(48, 38, hookP), lerp(-72, -56, hookP));
        cavityFillLight.position.set(-34, 14, -28);
        cavityFillLight.intensity = 1.65;
      } else {
        // Phase 2: Real full exterior bell housing dissolves cleanly into half-sectioned interior + golden balls
        const revDur = Math.max(1.0, (act.end - act.start) - hookDur);
        const revP = clamp01((tAct - hookDur) / revDur);
        bellHalf.updateCut(null);
        bellHalf.toolMesh.visible = true;
        bellHalf.setToolByU(lerp(0.32, 0.56, smoothstep(0.0, 0.9, revP)), t * 14.0);
        bellHalf.setBallsByU(0.15 + revP * 0.5, true, smoothstep(0.15, 0.35, revP));

        // Full exterior fades smoothly from solid (revP 0..0.18) -> dissolved away (revP 0.60)
        const shellOp = 1.0 - smoothstep(0.14, 0.60, revP);
        bellFull.mesh.visible = shellOp > 0.02;
        bellFull.mat.opacity = shellOp;

        bellHalf.root.rotation.set(0.06, lerp(-0.14, 0.08, revP), 0.0);
        tmpTarget.set(10, -10, 12);
        tmpCamPos.set(lerp(-206, -198, revP), lerp(68, 56, revP), lerp(-128, -94, revP));
        cavityFillLight.position.set(-48, 22, -40);
        cavityFillLight.intensity = 1.45;
      }
    } else if (act.id === 'act2') {
      // 3/4 bright interior cutaway highlighting mouth chamfer (7.4×47°), Track #0 contact rays & meridian
      bellHalf.updateCut(null);
      bellHalf.setBallsByU(0, false);
      bellHalf.toolMesh.visible = actProg > 0.54;
      bellHalf.setToolByU(0.45, t * 8.0);
      bellHalf.toolMat.transparent = true;
      bellHalf.toolMat.opacity = smoothstep(0.54, 0.82, actProg);

      raysGroup.visible = true;
      if (raysGroup.userData.contactTube) {
        raysGroup.userData.contactTube.material.opacity = smoothstep(0.04, 0.25, actProg) * 0.98;
      }
      if (raysGroup.userData.profTube) {
        const pIn = smoothstep(0.24, 0.48, actProg);
        const pOut = 1.0 - smoothstep(0.60, 0.82, actProg);
        raysGroup.userData.profTube.material.opacity = pIn * pOut * 0.92;
      }
      rayItems.forEach((item, idx) => {
        const rp = smoothstep(0.08 + idx * 0.022, 0.22 + idx * 0.022, actProg);
        item.line.visible = rp > 0.01;
        item.dotS.visible = rp > 0.01;
        item.dotQ.visible = rp > 0.42;
        item.line.material.opacity = rp * 0.90;
      });

      bellHalf.root.rotation.set(0.06, 0.0, 0.0);
      const zoomP = smoothstep(0.0, 0.85, actProg);
      // Lift bell cup into upper 55% so O' vs O datum 2D diagram sits cleanly in lower canvas
      tmpTarget.set(16, -24, 4);
      tmpCamPos.set(lerp(-182, -162, zoomP), lerp(44, 34, zoomP), lerp(-98, -76, zoomP));
      cavityFillLight.position.set(-36, 16, -28);
      cavityFillLight.intensity = 1.55;
    } else if (act.id === 'act3') {
      // Blind-end interference showdown at u = 0.94: β=20° (Ø6.0 collision!) vs β=36° (Ø19.0 safe!)
      bellHalf.updateCut(null);
      bellHalf.setBallsByU(0, false);
      bellHalf.root.rotation.set(0.08, 0.02, 0.0);

      isB20Phase = actProg < 0.50;
      if (isB20Phase) {
        bellHalf.toolMesh.visible = false;
        b20Tool.mesh.visible = true;
        b20Tool.setToolByU(0.94, t * 8.0);
        ringsB20.visible = true;
      } else {
        b20Tool.mesh.visible = false;
        bellHalf.toolMesh.visible = true;
        bellHalf.setToolByU(0.94, t * 10.0);
        ringsB36.visible = true;
      }

      // Clean side-front cutaway showing full tool head + neck tilt + red/green clearance rings
      tmpTarget.set(10, -24, -4);
      tmpCamPos.set(-224, 52, -74);
      cavityFillLight.position.set(-45, 22, -35);
      cavityFillLight.intensity = 1.45;
    } else if (act.id === 'act4') {
      if (actProg < 0.54) {
        // Full-stroke unobstructed internal cutting (-29.6° -> +38.0°) with molten frontier & sparks
        const cutU = smoothstep(0.02, 0.52, actProg);
        const pose = bellHalf.setToolByU(cutU, t * 24.0);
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

        tmpTarget.set(16, -6, 6);
        tmpCamPos.set(lerp(-194, -184, cutU), lerp(52, 46, cutU), lerp(-82, -72, cutU));
        cavityFillLight.position.set(-38, 18, -32);
        cavityFillLight.intensity = 1.55;
      } else {
        // Smooth champagne-gold steel balls reciprocating out-of-phase inside spherical cavity
        const ballP = (actProg - 0.54) / 0.46;
        bellHalf.updateCut(null);
        bellHalf.toolMesh.visible = false;
        bellHalf.setBallsByU(ballP * 1.4, true, 1.0);

        bellHalf.root.rotation.set(0.08, lerp(-0.08, 0.22, ballP), 0.0);
        tmpTarget.set(12, -8, 10);
        tmpCamPos.set(-196, 56, -108);
        cavityFillLight.position.set(-40, 20, -34);
        cavityFillLight.intensity = 1.45;
      }
    } else if (act.id === 'act5') {
      // Upper hero showcase synced with 2D 1-Arc (8.37 μm) -> 3-Arc (0.82 μm) section below
      bellHalf.updateCut(null);
      bellHalf.toolMesh.visible = true;
      bellHalf.setToolByU(0.46 + 0.08 * Math.sin(actProg * Math.PI * 2), t * 14.0);
      const ballDrop = smoothstep(0.45, 0.78, actProg);
      bellHalf.setBallsByU(0.48, ballDrop > 0.05, ballDrop);

      bellHalf.root.rotation.set(0.08, lerp(-0.04, 0.14, actProg), 0.0);
      tmpTarget.set(14, -34, 8);
      tmpCamPos.set(-212, 60, -96);
      cavityFillLight.position.set(-44, 20, -36);
      cavityFillLight.intensity = 1.45;
    } else if (act.id === 'act6') {
      // Crisp upper 3-arc cutter close-up above 1:1 3-arc CAD profile vector drawing
      bellHalf.updateCut(null);
      bellHalf.toolMesh.visible = true;
      bellHalf.setToolByU(0.50 + 0.08 * Math.sin(actProg * Math.PI), t * 10.0);
      bellHalf.setBallsByU(0.2, false);

      bellHalf.root.rotation.set(0.07, lerp(0.02, 0.14, actProg), 0.0);
      tmpTarget.set(16, -32, 4);
      tmpCamPos.set(-196, 52, -78);
      cavityFillLight.position.set(-40, 18, -32);
      cavityFillLight.intensity = 1.50;
    } else if (act.id === 'act7') {
      // Slow luminous turntable finale in upper 55% above finale lockup
      bellHalf.updateCut(null);
      bellHalf.toolMesh.visible = true;
      bellHalf.setToolByU(0.52 + 0.08 * Math.sin(t * 0.7), t * 12.0);
      bellHalf.setBallsByU(t * 0.11, true, 1.0);

      bellHalf.root.rotation.set(0.08, lerp(-0.14, 0.22, actProg), 0.0);
      tmpTarget.set(12, -32, 10);
      tmpCamPos.set(-218, 62, -96);
      cavityFillLight.position.set(-46, 22, -38);
      cavityFillLight.intensity = 1.45;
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

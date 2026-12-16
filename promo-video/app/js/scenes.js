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

export function createSceneChoreographer(studio, ac3300, evl, particles) {
  const { scene, camera, floorGroup } = studio;

  scene.add(ac3300.root);
  scene.add(evl.root);
  evl.root.visible = false;

  // --- Act 1 Laser Scan Ring ---
  const scanGroup = new THREE.Group();
  const scanPlaneGeo = new THREE.RingGeometry(12, 46, 64);
  scanPlaneGeo.rotateX(Math.PI / 2);
  const scanPlaneMat = new THREE.MeshBasicMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.0,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const scanPlane = new THREE.Mesh(scanPlaneGeo, scanPlaneMat);
  scanGroup.add(scanPlane);
  ac3300.root.add(scanGroup);

  // --- Act 2 Spatial Meshing 3D Rays & Exact Meridian Curve ---
  const raysGroup = new THREE.Group();
  const rayItems = [];
  const crData = ac3300.meta.contact_rays;
  if (crData) {
    const pVec = new THREE.Vector3(...crData.P);
    const dVec = new THREE.Vector3(...crData.d_tip);
    const axisPts = [
      pVec.clone().addScaledVector(dVec, -36),
      pVec.clone().addScaledVector(dVec, 15),
    ];
    raysGroup.add(
      new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(axisPts),
        new THREE.LineBasicMaterial({ color: 0xfbbf24, transparent: true, opacity: 0.92 })
      )
    );

    const profPts = crData.profile_world.map((v) => new THREE.Vector3(v[0], v[1], v[2]));
    const profCurve = new THREE.CatmullRomCurve3(profPts);
    const profTube = new THREE.Mesh(
      new THREE.TubeGeometry(profCurve, 48, 0.18, 8, false),
      new THREE.MeshBasicMaterial({ color: 0xfb7185, transparent: true, opacity: 0.90 })
    );
    raysGroup.add(profTube);

    // Full symmetric U-shaped 3D track contact curve across both groove flanks
    const halfPts = crData.rays.map((r) => new THREE.Vector3(...r.S));
    const uCurvePts = [
      ...halfPts.slice().reverse().map((p) => new THREE.Vector3(p.x, -p.y, p.z)),
      ...halfPts,
    ];
    const contactCurve3D = new THREE.CatmullRomCurve3(uCurvePts);
    const contactTube = new THREE.Mesh(
      new THREE.TubeGeometry(contactCurve3D, 72, 0.24, 8, false),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.96 })
    );
    raysGroup.add(contactTube);

    const dotGeo = new THREE.SphereGeometry(0.36, 12, 10);
    const dotAxisGeo = new THREE.SphereGeometry(0.54, 14, 10);
    const rayMat = new THREE.LineBasicMaterial({
      color: 0x22d3ee,
      transparent: true,
      opacity: 0.88,
    });
    const dotMatS = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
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
  ac3300.root.add(raysGroup);

  // --- Act 5 VL Neck Clearance Envelope Rings ---
  const neckRingsGroup = new THREE.Group();
  const clData = evl.meta.clearance;
  if (clData && clData.rings) {
    const ringMat = new THREE.LineBasicMaterial({
      color: 0x22d3ee,
      transparent: true,
      opacity: 0.78,
    });
    for (let idx = 0; idx < clData.rings.length; idx += 2) {
      const [zTool, rho] = clData.rings[idx];
      const pts = [];
      for (let k = 0; k <= 44; k++) {
        const a = (k / 44) * Math.PI * 2;
        pts.push(new THREE.Vector3(Math.cos(a) * rho, Math.sin(a) * rho, zTool));
      }
      neckRingsGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), ringMat));
    }
  }
  neckRingsGroup.visible = false;
  evl.toolMesh.add(neckRingsGroup);

  const tmpVecA = new THREE.Vector3();
  const tmpVecB = new THREE.Vector3();
  const tmpCamPos = new THREE.Vector3();
  const tmpTarget = new THREE.Vector3();

  function update(t, act, actProg) {
    ac3300.root.visible = false;
    evl.root.visible = false;
    raysGroup.visible = false;
    neckRingsGroup.visible = false;
    scanGroup.visible = false;
    ac3300.wireMat.opacity = 0;
    ac3300.wireMesh.visible = false;
    evl.wireMesh.visible = false;
    ac3300.workMat.opacity = 1;
    ac3300.workMat.transparent = false;
    ac3300.toolMat.opacity = 1;
    ac3300.toolMat.transparent = false;
    studio.keyLight.position.set(55, 95, 95);

    floorGroup.rotation.y = t * 0.05;

    let sparkOrigin = null;
    let sparkDir = null;
    let sparkIntensity = 0;
    let sCurOut = 0;

    if (!act) return { sCur: 0, evlClearance: clData };

    if (act.id === 'act1') {
      ac3300.root.visible = true;
      const tAct = t - act.start;
      const hookDur = 3.2;

      if (tAct < hookDur) {
        // Golden 3s Cold-Open: immediate unobstructed +X / -Z back-groove macro cutting + molten sparks
        const hookP = clamp01(tAct / hookDur);
        const cutU = lerp(0.32, 0.72, smoothstep(0.0, 1.0, hookP));
        const pose = ac3300.setToolByU(cutU, t * 28.0);
        sCurOut = pose.s;
        ac3300.updateCut(pose.s);
        ac3300.toolMesh.visible = true;
        ac3300.setBallsByU(0, false);

        ac3300.root.rotation.set(0, 0, 0);
        ac3300.root.updateMatrixWorld(true);
        studio.keyLight.position.set(105, 85, -75);

        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 5.5);
        tmpVecA.applyMatrix4(ac3300.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(0.75, 0.78, -0.35).normalize();
        sparkIntensity = 1.0;

        // Tight dramatic macro push-in lifting cutting zone cleanly above hook typography
        tmpTarget.set(pose.P[0] * 0.80, -14.0, pose.P[2] * 0.55);
        tmpCamPos.set(
          tmpTarget.x + lerp(90, 74, hookP),
          tmpTarget.y + lerp(28, 18, hookP),
          tmpTarget.z + lerp(-56, -50, hookP)
        );
      } else {
        // Phase 2 (3.2s..end): crisp hero reveal — star race + all 6 golden balls + right-side cutter push-in
        const revDur = Math.max(1.0, (act.end - act.start) - hookDur);
        const revP = clamp01((tAct - hookDur) / revDur);
        ac3300.updateCut(null);
        ac3300.toolMesh.visible = true;
        ac3300.setToolByU(lerp(0.36, 0.54, smoothstep(0.0, 0.85, revP)), t * 14.0);
        ac3300.setBallsByU(0.18 + revP * 0.55, true, smoothstep(0.0, 0.14, revP));

        ac3300.root.rotation.set(-0.26, 0.08 + revP * 0.34, 0.06);
        tmpCamPos.set(lerp(-74, -52, revP), lerp(56, 48, revP), lerp(208, 182, revP));
        tmpTarget.set(4, -6, 0);
      }
    } else if (act.id === 'act2') {
      // Macro zoom onto Track #0 U-shaped contact curve, surface normal rays, and forming cutter
      ac3300.root.visible = true;
      ac3300.updateCut(null);
      ac3300.setBallsByU(0, false);
      ac3300.toolMesh.visible = actProg > 0.48;
      ac3300.setToolByU(0.5, t * 8.0);
      ac3300.toolMat.transparent = true;
      ac3300.toolMat.opacity = smoothstep(0.48, 0.78, actProg);

      raysGroup.visible = true;
      if (raysGroup.userData.contactTube) {
        raysGroup.userData.contactTube.material.opacity = smoothstep(0.04, 0.25, actProg) * 0.98;
      }
      if (raysGroup.userData.profTube) {
        // Fade profTube in as meridian preview, then gently yield to real 3D cutter mesh
        const pIn = smoothstep(0.24, 0.48, actProg);
        const pOut = 1 - smoothstep(0.58, 0.80, actProg);
        raysGroup.userData.profTube.material.opacity = pIn * pOut * 0.85;
      }
      rayItems.forEach((item, idx) => {
        const rp = smoothstep(0.08 + idx * 0.022, 0.22 + idx * 0.022, actProg);
        item.line.visible = rp > 0.01;
        item.dotS.visible = rp > 0.01;
        item.dotQ.visible = rp > 0.45;
        item.line.material.opacity = rp * 0.90;
      });

      // Align with TrackForm original frame (+X groove opening, -Z unobstructed back side)
      ac3300.root.rotation.set(0, 0, 0);
      studio.keyLight.position.set(105, 85, -75);
      const zoomP = smoothstep(0.05, 0.72, actProg);
      tmpTarget.set(lerp(24.0, 26.5, zoomP), lerp(-13.5, -13.0, zoomP), lerp(0.0, -0.5, zoomP));
      tmpCamPos.set(
        tmpTarget.x + lerp(104, 72, zoomP),
        tmpTarget.y + lerp(36, 22, zoomP),
        tmpTarget.z + lerp(-66, -46, zoomP)
      );
    } else if (act.id === 'act3') {
      ac3300.root.visible = true;

      if (actProg < 0.54) {
        // Showstopper 1: Unobstructed +X / -Z back-groove view matching _follow_view_inner()
        const cutU = smoothstep(0.02, 0.52, actProg);
        const pose = ac3300.setToolByU(cutU, t * 24.0);
        sCurOut = pose.s;
        ac3300.updateCut(pose.s);
        ac3300.toolMesh.visible = true;
        ac3300.setBallsByU(0, false);

        ac3300.root.rotation.set(0, 0, 0);
        ac3300.root.updateMatrixWorld(true);
        studio.keyLight.position.set(105, 85, -75);

        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 5.5);
        tmpVecA.applyMatrix4(ac3300.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(0.75, 0.78, -0.35).normalize();
        sparkIntensity = cutU > 0.05 && cutU < 0.96 ? 1.0 : 0.0;

        tmpTarget.set(pose.P[0] * 0.78, -5.5, pose.P[2] * 0.55);
        tmpCamPos.set(
          tmpTarget.x + lerp(96, 86, cutU),
          tmpTarget.y + lerp(34, 26, cutU),
          tmpTarget.z + lerp(-62, -68, cutU)
        );
      } else {
        // Phase 2: All 6 champagne-gold steel balls reciprocating out-of-phase
        const ballP = (actProg - 0.54) / 0.46;
        ac3300.updateCut(null);
        ac3300.toolMesh.visible = false;
        ac3300.setBallsByU(ballP * 1.4, true, 1.0);

        ac3300.root.rotation.set(-0.32, -0.35 + ballP * 0.85, 0.12);
        tmpCamPos.set(-45, 58, 198);
        tmpTarget.set(0, -6, 0);
      }
    } else if (act.id === 'act4') {
      // Upper hero showcase (zero flange obstruction) synced with pure 2D Gothic section below
      ac3300.root.visible = true;
      ac3300.updateCut(null);
      ac3300.toolMesh.visible = true;
      ac3300.setToolByU(0.5 + 0.05 * Math.sin(actProg * Math.PI * 2), t * 14.0);
      const ballDrop = smoothstep(0.50, 0.80, actProg);
      ac3300.setBallsByU(0.5, ballDrop > 0.05, ballDrop);

      ac3300.root.rotation.set(-0.24, 0.18 + actProg * 0.24, 0.06);
      tmpCamPos.set(-62, 62, 224);
      tmpTarget.set(6, -36, 0);
    } else if (act.id === 'act5') {
      // Showstopper 2: Full half-sectioned EVL12508M VL Skewed Outer Housing + glowing neck rings
      evl.root.visible = true;
      const cutU = smoothstep(0.06, 0.72, actProg);
      const pose = evl.setToolByU(cutU, t * 22.0);
      sCurOut = pose.s;
      evl.updateCut(pose.s);
      evl.toolMesh.visible = true;
      neckRingsGroup.visible = actProg > 0.30;

      evl.setBallsByU(actProg * 0.9, actProg > 0.62, smoothstep(0.62, 0.80, actProg));

      evl.root.rotation.set(0.18, 0.42 + Math.sin(actProg * Math.PI) * 0.14, 0.04);
      evl.root.updateMatrixWorld(true);

      if (cutU > 0.12 && cutU < 0.95) {
        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 3.0);
        tmpVecA.applyMatrix4(evl.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(-0.3, 0.75, 0.65).normalize();
        sparkIntensity = 0.88;
      }

      tmpCamPos.set(-154, 68, 258);
      tmpTarget.set(16, -14, 18);
    } else if (act.id === 'act6') {
      // Crisp upper 3D cutter & workpiece close-up above 1:1 CAD arc drawing
      ac3300.root.visible = true;
      ac3300.updateCut(null);
      ac3300.toolMesh.visible = true;
      ac3300.setToolByU(0.48 + 0.08 * Math.sin(actProg * Math.PI), t * 10.0);
      ac3300.setBallsByU(0.2, false);

      ac3300.root.rotation.set(-0.22, 0.26 + actProg * 0.22, 0.06);
      tmpCamPos.set(-60, 56, 200);
      tmpTarget.set(12, -34, 0);
    } else if (act.id === 'act7') {
      // Pure-content heroic turntable finale in upper 55% of frame
      ac3300.root.visible = true;
      ac3300.updateCut(null);
      ac3300.toolMesh.visible = true;
      ac3300.setToolByU(0.52 + 0.06 * Math.sin(t * 0.7), t * 12.0);
      ac3300.setBallsByU(t * 0.12, true, 1.0);

      ac3300.root.rotation.set(-0.26, 0.15 + actProg * 0.45, 0.08);
      tmpCamPos.set(-64, 64, 232);
      tmpTarget.set(4, -36, 0);
    }

    camera.position.copy(tmpCamPos);
    camera.lookAt(tmpTarget);
    particles.update(t, sparkOrigin, sparkDir, sparkIntensity);

    return { sCur: sCurOut, evlClearance: clData };
  }

  return { update };
}

import * as THREE from 'three';

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function smoothstep(a, b, x) { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); }
function lerp(a, b, t) { return a + (b - a) * t; }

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
 * Glowing emerald single-arc meridian ribs + cyan shank-tangent ring + crisp white flat-tip ring
 * hugging the exact computed EVL12508M beta=20° single-arc cutter head in tool-local coords (+Z tip).
 */
function buildSingleArcToolRibs(arc1Data) {
  const group = new THREE.Group();
  if (!arc1Data || !arc1Data.prof_r || !arc1Data.prof_z) return group;

  const pr = arc1Data.prof_r;
  const pz = arc1Data.prof_z;
  const rPad = 0.24;

  // Dual emerald meridian ribs tracing exact R = 15.569 arc on +/-X silhouettes
  for (const sgn of [1, -1]) {
    const pts = [];
    for (let i = 0; i < pr.length; i++) {
      pts.push(new THREE.Vector3(sgn * (pr[i] + rPad), 0, pz[i]));
    }
    if (pts.length >= 2) {
      const curve = new THREE.CatmullRomCurve3(pts);
      const geo = new THREE.TubeGeometry(curve, Math.max(24, pts.length * 2), 0.28, 8, false);
      group.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0x34d399 })));
    }
  }

  // Cyan ring at cylindrical shank tangency (z = zc) & crisp white ring at flat tip face (z = z_tip)
  const zc = arc1Data.zc ?? pz[0];
  let bestC = 0;
  let bestD = Infinity;
  for (let i = 0; i < pz.length; i++) {
    const d = Math.abs(pz[i] - zc);
    if (d < bestD) { bestD = d; bestC = i; }
  }
  const rCylRing = new THREE.Mesh(
    new THREE.TorusGeometry(pr[bestC] + rPad * 0.9, 0.17, 10, 64),
    new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.90 })
  );
  rCylRing.position.z = pz[bestC];
  group.add(rCylRing);

  const tipRing = new THREE.Mesh(
    new THREE.TorusGeometry(pr[pr.length - 1] + rPad * 0.85, 0.25, 10, 64),
    new THREE.MeshBasicMaterial({ color: 0xf8fafc, transparent: true, opacity: 0.96 })
  );
  tipRing.position.z = pz[pz.length - 1];
  group.add(tipRing);

  // Subtle floating precision datum circle framing the cutting head
  const haloPts = [];
  for (let k = 0; k <= 72; k++) {
    const a = (k / 72) * Math.PI * 2;
    haloPts.push(new THREE.Vector3(Math.cos(a) * 13.5, Math.sin(a) * 13.5, 1.2));
  }
  group.add(
    new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(haloPts),
      new THREE.LineBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.45 })
    )
  );

  return group;
}

export function createSceneChoreographer(studio, evlHalf, evlFull, b36Tool, heroTool, curvesData, particles) {
  const { scene, camera, floorGroup, cavityFillLight, keyLight, fillLight, rimLight } = studio;

  scene.add(evlHalf.root);

  evlFull.mesh.visible = false;
  evlHalf.root.add(evlFull.mesh);

  b36Tool.mesh.visible = false;
  evlHalf.root.add(b36Tool.mesh);

  // Crimson bottoming-failure alert ring right at the truncated b36 flat tip face
  const b36TipAlertMat = new THREE.MeshBasicMaterial({
    color: 0xf43f5e,
    transparent: true,
    opacity: 0.95,
  });
  const b36TipAlertRing = new THREE.Mesh(new THREE.TorusGeometry(9.9, 0.42, 12, 64), b36TipAlertMat);
  b36TipAlertRing.position.z = 4.0;
  b36TipAlertRing.visible = false;
  b36Tool.mesh.add(b36TipAlertRing);

  // Neck clearance rings extending toward -Z shank (74 mm overhang check)
  const ringsB20 = buildClearanceRings(evlHalf.meta.clearance, 0x34d399, 0.92);
  ringsB20.visible = false;
  evlHalf.toolMesh.add(ringsB20);

  const ringsB36 = buildClearanceRings(b36Tool.meta.clearance, 0xfb7185, 0.95);
  ringsB36.visible = false;
  b36Tool.mesh.add(ringsB36);

  // --- Act 2 Spatial Meshing Rays on skewed ±11° Track #0 ---
  const raysGroup = new THREE.Group();
  const rayItems = [];
  const crData = evlHalf.meta.contact_rays;
  if (crData) {
    const pVec = new THREE.Vector3(...crData.P);
    const dVec = new THREE.Vector3(...crData.d_tip);
    raysGroup.add(
      new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([
          pVec.clone().addScaledVector(dVec, -34),
          pVec.clone().addScaledVector(dVec, 14),
        ]),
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
  evlHalf.root.add(raysGroup);

  // --- Dedicated Standalone Computed 3D Single-Arc Form Cutter Showcase Group ---
  const heroToolPivot = new THREE.Group();
  const heroToolSpin = new THREE.Group();
  heroTool.mesh.matrixAutoUpdate = true;
  heroTool.mesh.matrix.identity();
  heroTool.mesh.position.set(0, 0, 0);
  heroTool.mesh.rotation.set(0, 0, 0);
  heroTool.mesh.scale.set(1, 1, 1);
  heroTool.mesh.visible = true;
  heroToolSpin.add(heroTool.mesh);

  const heroRibs = buildSingleArcToolRibs(curvesData.evl12508m.beta20_arc1);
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
    evlHalf.root.visible = true;
    evlHalf.root.position.set(0, 0, 0);
    evlHalf.root.rotation.set(0.06, 0, 0);
    evlHalf.staticMesh.visible = true;
    evlHalf.dynMesh.visible = true;
    evlHalf.toolMesh.visible = false;
    evlHalf.toolMat.opacity = 1.0;
    evlHalf.toolMat.transparent = false;
    evlFull.mesh.visible = false;
    evlFull.mat.opacity = 1.0;
    b36Tool.mesh.visible = false;
    b36TipAlertRing.visible = false;
    ringsB20.visible = false;
    ringsB36.visible = false;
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
    floorGroup.position.y = -62;
    floorGroup.rotation.y = t * 0.05;

    let sparkOrigin = null;
    let sparkDir = null;
    let sparkIntensity = 0;
    let sCurOut = 0;
    let isB36Phase = false;

    if (!act) return { sCur: 0, isB36: false };

    if (act.id === 'act1') {
      const tAct = t - act.start;

      if (tAct < 2.65) {
        // Shot 1A (0..2.65s): Low tight cutaway push-in + slight lateral orbit, b36Tool thrusting in with red alerts
        const hp = clamp01(tAct / 2.65);
        isB36Phase = true;
        evlHalf.updateCut(null);
        evlHalf.setBallsByU(0, false);
        b36Tool.mesh.visible = true;
        b36Tool.setToolByU(lerp(0.72, 0.90, hp), t * 16.0);
        ringsB36.visible = true;
        b36TipAlertRing.visible = true;
        b36TipAlertRing.scale.setScalar(1.0 + 0.10 * Math.sin(t * 18.0));
        evlHalf.root.rotation.set(0.06, lerp(-0.04, 0.06, hp), 0.0);

        tmpTarget.set(14, -14, -4);
        tmpCamPos.set(lerp(-210, -152, hp), lerp(32, 16, hp), lerp(-74, -40, hp));
        cavityFillLight.position.set(-40, 16, -32);
        cavityFillLight.intensity = 1.54;
      } else if (tAct < 6.50) {
        // Shot 1B (2.65..6.50s): Hard cut to high 3/4 full 8-slot exterior orbit dissolving into cutaway
        const bp = clamp01((tAct - 2.65) / (6.50 - 2.65));
        evlHalf.updateCut(null);
        evlHalf.toolMesh.visible = true;
        evlHalf.setToolByU(lerp(0.24, 0.52, bp), t * 16.0);
        evlHalf.setBallsByU(0, false);

        const shellOp = 1.0 - smoothstep(3.1, 5.4, tAct);
        evlFull.mesh.visible = shellOp > 0.02;
        evlFull.mat.opacity = shellOp;

        evlHalf.root.rotation.set(0.10, lerp(-0.18, 0.06, bp), 0.0);
        tmpTarget.set(12, -8, 14);
        tmpCamPos.set(lerp(-142, -202, bp), lerp(126, 60, bp), lerp(-172, -104, bp));
        cavityFillLight.position.set(-48, 28, -46);
        cavityFillLight.intensity = 1.44;
      } else {
        // Shot 1C (6.50s..end): Hard cut to -Z mouth close-up oblique tracking 4 alternating ±11° steel balls
        const sp = clamp01((tAct - 6.50) / Math.max(0.8, (act.end - act.start) - 6.50));
        evlHalf.updateCut(null);
        evlHalf.toolMesh.visible = true;
        evlHalf.setToolByU(lerp(0.52, 0.28, sp), t * 14.0);
        evlHalf.setBallsByU(0.15 + sp * 0.65, true, 1.0);

        evlHalf.root.rotation.set(0.06, lerp(0.08, -0.06, sp), 0.0);
        tmpTarget.set(16, -4, 4);
        tmpCamPos.set(lerp(-122, -154, sp), lerp(32, -6, sp), lerp(-184, -142, sp));
        cavityFillLight.position.set(-36, 20, -48);
        cavityFillLight.intensity = 1.46;
      }
    } else if (act.id === 'act2') {
      evlHalf.updateCut(null);
      evlHalf.setBallsByU(0, false);

      if (actProg < 0.33) {
        // Shot 2A (0..0.33): Wide side cutaway revealing full 74mm cantilevered shank & cavity ratio
        const p2a = clamp01(actProg / 0.33);
        evlHalf.toolMesh.visible = true;
        evlHalf.setToolByU(lerp(0.18, 0.84, p2a), t * 15.0);
        ringsB20.visible = true;

        evlHalf.root.rotation.set(0.05, lerp(-0.04, 0.04, p2a), 0.0);
        tmpTarget.set(8, -14, -16);
        tmpCamPos.set(lerp(-268, -234, p2a), lerp(26, 38, p2a), lerp(-28, -62, p2a));
        cavityFillLight.position.set(-48, 22, -34);
        cavityFillLight.intensity = 1.38;
      } else if (actProg < 0.67) {
        // Shot 2B (0.33..0.67): Hard cut to unobstructed -Z mouth macro with fast-growing 18 meshing rays
        const p2b = clamp01((actProg - 0.33) / 0.34);
        evlHalf.toolMesh.visible = false;
        raysGroup.visible = true;
        if (raysGroup.userData.contactTube) {
          raysGroup.userData.contactTube.material.opacity = smoothstep(0.02, 0.28, p2b) * 0.98;
        }
        if (raysGroup.userData.profTube) {
          raysGroup.userData.profTube.material.opacity = smoothstep(0.24, 0.62, p2b) * 0.94;
        }
        rayItems.forEach((item, idx) => {
          const rp = smoothstep(0.02 + idx * 0.032, 0.22 + idx * 0.032, p2b);
          item.line.visible = rp > 0.01;
          item.dotS.visible = rp > 0.01;
          item.dotQ.visible = rp > 0.36;
          item.line.material.opacity = rp * 0.92;
        });

        evlHalf.root.rotation.set(0.04, lerp(0.02, -0.04, p2b), 0.0);
        tmpTarget.set(22, -16, 4);
        tmpCamPos.set(lerp(-106, -76, p2b), lerp(42, 18, p2b), lerp(-166, -138, p2b));
        cavityFillLight.position.set(-28, 18, -46);
        cavityFillLight.intensity = 1.58;
      } else {
        // Shot 2C (0.67..1.00): Hard cut to extreme low-angle macro of b36 truncated flat tip + flashing alert
        const p2c = clamp01((actProg - 0.67) / 0.33);
        isB36Phase = true;
        b36Tool.mesh.visible = true;
        b36Tool.setToolByU(lerp(0.82, 0.90, p2c), t * 18.0);
        b36TipAlertRing.visible = true;
        b36TipAlertRing.scale.setScalar(1.0 + 0.12 * Math.sin(t * 24.0));

        evlHalf.root.rotation.set(0.04, lerp(0.0, 0.06, p2c), 0.0);
        tmpTarget.set(26, -10, 4);
        tmpCamPos.set(lerp(-148, -124, p2c), lerp(-20, -8, p2c), lerp(-88, -66, p2c));
        cavityFillLight.position.set(-34, 8, -36);
        cavityFillLight.intensity = 1.48;
      }
    } else if (act.id === 'act3') {
      evlHalf.updateCut(null);
      isB36Phase = actProg < 0.46;

      if (actProg < 0.24) {
        // Shot 3A (0..0.24): Low sweeping lateral cutaway, b36Tool advancing with red rings
        const p3a = clamp01(actProg / 0.24);
        evlHalf.setBallsByU(0, false);
        b36Tool.mesh.visible = true;
        b36Tool.setToolByU(lerp(0.66, 0.90, p3a), t * 12.0);
        ringsB36.visible = true;
        b36TipAlertRing.visible = true;
        b36TipAlertRing.scale.setScalar(1.0 + 0.09 * Math.sin(t * 16.0));

        evlHalf.root.rotation.set(0.04, lerp(-0.04, 0.06, p3a), 0.0);
        tmpTarget.set(14, -20, -4);
        tmpCamPos.set(lerp(-236, -194, p3a), lerp(10, 34, p3a), lerp(-34, -86, p3a));
        cavityFillLight.position.set(-44, 14, -28);
        cavityFillLight.intensity = 1.46;
      } else if (actProg < 0.46) {
        // Shot 3B (0.24..0.46): Hard cut to -Z axial close-up with 4 gold balls & b36 red alert ring
        const p3b = clamp01((actProg - 0.24) / 0.22);
        evlHalf.setBallsByU(0.28 + p3b * 0.45, true, 1.0);
        b36Tool.mesh.visible = true;
        b36Tool.setToolByU(0.84, t * 11.0);
        ringsB36.visible = true;
        b36TipAlertRing.visible = true;
        b36TipAlertRing.scale.setScalar(1.0 + 0.10 * Math.sin(t * 18.0));

        evlHalf.root.rotation.set(0.06, lerp(0.06, -0.04, p3b), 0.0);
        tmpTarget.set(20, -18, 2);
        tmpCamPos.set(lerp(-118, -94, p3b), lerp(18, 34, p3b), lerp(-168, -136, p3b));
        cavityFillLight.position.set(-34, 16, -42);
        cavityFillLight.intensity = 1.40;
      } else if (actProg < 0.73) {
        // Shot 3C (0.46..0.73): Beat-matched hard cut to high diving oblique view, green β=20° sweeping
        const p3c = clamp01((actProg - 0.46) / 0.27);
        evlHalf.setBallsByU(0, false);
        evlHalf.toolMesh.visible = true;
        evlHalf.setToolByU(lerp(0.22, 0.82, p3c), t * 15.0);
        ringsB20.visible = true;

        evlHalf.root.rotation.set(0.10, lerp(-0.08, 0.06, p3c), 0.0);
        tmpTarget.set(10, -18, -10);
        tmpCamPos.set(lerp(-194, -218, p3c), lerp(114, 52, p3c), lerp(-140, -92, p3c));
        cavityFillLight.position.set(-44, 28, -40);
        cavityFillLight.intensity = 1.45;
      } else {
        // Shot 3D (0.73..1.00): Sweeping pullback fly-past along the Ø19 -> Ø50mm 74mm green clearance funnel
        const p3d = clamp01((actProg - 0.73) / 0.27);
        evlHalf.setBallsByU(0, false);
        evlHalf.toolMesh.visible = true;
        evlHalf.setToolByU(0.80, t * 16.0);
        ringsB20.visible = true;

        evlHalf.root.rotation.set(0.06, lerp(0.06, -0.06, p3d), 0.0);
        tmpTarget.set(4, -16, -22);
        tmpCamPos.set(lerp(-168, -246, p3d), lerp(36, 26, p3d), lerp(-158, -78, p3d));
        cavityFillLight.position.set(-48, 22, -38);
        cavityFillLight.intensity = 1.42;
      }
    } else if (act.id === 'act4') {
      // DEDICATED STANDALONE COMPUTED 3D SINGLE-ARC FORM CUTTER SHOWCASE
      evlHalf.root.visible = false;
      heroToolPivot.visible = true;

      keyLight.position.set(48, 62, 68);
      fillLight.position.set(-55, 22, 42);
      rimLight.position.set(-28, 45, -58);
      cavityFillLight.position.set(0, 18, 36);
      cavityFillLight.intensity = 1.60;
      floorGroup.position.y = -78;

      if (actProg < 0.50) {
        // CAM 5A: Dynamic Macro Orbit around computed R15.569 single-arc head & emerald ribs
        const op = actProg / 0.50;
        heroToolPivot.position.set(0, 14, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + 0.38, 0.0, lerp(-0.18, 0.14, op));
        heroToolSpin.rotation.z = t * 1.45;
        heroToolPivot.scale.setScalar(1.20);

        const ang = lerp(-0.55, 0.52, op);
        tmpTarget.set(4, -6, 0);
        tmpCamPos.set(Math.sin(ang) * 118 + 4, lerp(28, 22, op), Math.cos(ang) * 118);
      } else {
        // CAM 5B: Crisp Upright 1:1 Profile Elevation centered cleanly above safe CAD blueprint!
        const pp = smoothstep(0.50, 0.72, actProg);
        heroToolPivot.position.set(0, 14, 0);
        heroToolPivot.rotation.set(-Math.PI / 2 + lerp(0.20, 0.0, pp), 0.0, 0.0);
        heroToolSpin.rotation.z = lerp(0.75, 0.0, pp);
        heroToolPivot.scale.setScalar(1.28);

        tmpTarget.set(3, -9, 0);
        tmpCamPos.set(3, 12, lerp(130, 146, pp));
      }
    } else if (act.id === 'act5') {
      if (actProg < 0.40) {
        // CAM 6A: Full-stroke oblique cutting pass along ±11° track with sparks (synced to narration!)
        const cutU = smoothstep(0.02, 0.38, actProg);
        const pose = evlHalf.setToolByU(cutU, t * 26.0);
        sCurOut = pose.s;
        evlHalf.updateCut(pose.s);
        evlHalf.toolMesh.visible = true;
        evlHalf.setBallsByU(0, false);

        evlHalf.root.rotation.set(0.06, 0.0, 0.0);
        evlHalf.root.updateMatrixWorld(true);

        tmpVecA.set(pose.P[0], pose.P[1], pose.P[2]);
        tmpVecB.set(pose.dTip[0], pose.dTip[1], pose.dTip[2]);
        tmpVecA.addScaledVector(tmpVecB, 3.4);
        tmpVecA.applyMatrix4(evlHalf.root.matrixWorld);
        sparkOrigin = tmpVecA.clone();
        sparkDir = new THREE.Vector3(-0.62, 0.70, -0.58).normalize();
        sparkIntensity = cutU > 0.04 && cutU < 0.96 ? 1.0 : 0.0;

        // Raised angle + softer key light prevents flat bottom-edge bloom flare
        keyLight.position.set(-70, 130, -55);
        tmpTarget.set(16, -6, 6);
        tmpCamPos.set(lerp(-148, -214, cutU), lerp(64, 72, cutU), lerp(-166, -82, cutU));
        cavityFillLight.position.set(-42, 22, -38);
        cavityFillLight.intensity = 1.28;
      } else {
        // CAM 6B: Axial-oblique close-up with 4 Ø18.55 champagne-gold balls reciprocating
        const bp = (actProg - 0.40) / 0.60;
        evlHalf.updateCut(null);
        evlHalf.toolMesh.visible = false;
        evlHalf.setBallsByU(bp * 1.4, true, 1.0);

        keyLight.position.set(-75, 128, -58);
        evlHalf.root.rotation.set(0.08, lerp(-0.08, 0.16, bp), 0.0);
        tmpTarget.set(14, -14, 2);
        tmpCamPos.set(lerp(-148, -132, bp), lerp(44, 38, bp), lerp(-162, -148, bp));
        cavityFillLight.position.set(-44, 24, -40);
        cavityFillLight.intensity = 1.22;
      }
    } else if (act.id === 'act6') {
      // CAM 7: Clean Dual-Hero Composition (EVL outer race + iconic horizontal-diagonal floating cutter in upper sky!)
      evlHalf.updateCut(null);
      evlHalf.toolMesh.visible = true;
      evlHalf.setToolByU(0.48 + 0.06 * Math.sin(t * 0.9), t * 14.0);
      evlHalf.setBallsByU(t * 0.14, true, 1.0);
      evlHalf.root.position.set(18, -8, 18);
      evlHalf.root.rotation.set(0.08, lerp(-0.10, 0.16, actProg), 0.0);

      // Gleaming R15.569 single-arc cutter glides in cleanly above the workpiece (zero overlap!)
      heroToolPivot.visible = true;
      heroToolPivot.position.set(-100.5, 58.2, -57.0);
      const dir = new THREE.Vector3(-0.134, -0.213, 0.968).normalize();
      heroToolPivot.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), dir);
      heroToolSpin.rotation.z = t * 1.15;
      heroToolPivot.scale.setScalar(0.76);

      tmpTarget.set(10, -12, 6);
      tmpCamPos.set(-278, 58, -142);
      cavityFillLight.position.set(-54, 30, -48);
      cavityFillLight.intensity = 1.42;
    }

    camera.position.copy(tmpCamPos);
    camera.lookAt(tmpTarget);
    particles.update(t, sparkOrigin, sparkDir, sparkIntensity);

    return {
      sCur: sCurOut,
      isB36: isB36Phase,
      clB20: evlHalf.meta.clearance,
    };
  }

  return { update };
}

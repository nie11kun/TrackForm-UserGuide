import * as THREE from 'three';

function hash(n) {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

/**
 * Deterministic velocity-streaked 3D spark arcs + subtle sunlit studio motes.
 */
export function createParticleSystem(scene) {
  const SPARK_COUNT = 220;
  const sparkPositions = new Float32Array(SPARK_COUNT * 6);
  const sparkColors = new Float32Array(SPARK_COUNT * 6);
  const sparkGeo = new THREE.BufferGeometry();
  sparkGeo.setAttribute('position', new THREE.BufferAttribute(sparkPositions, 3));
  sparkGeo.setAttribute('color', new THREE.BufferAttribute(sparkColors, 3));

  const sparkMat = new THREE.LineBasicMaterial({
    vertexColors: true,
    transparent: true,
    opacity: 0.96,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const sparks = new THREE.LineSegments(sparkGeo, sparkMat);
  sparks.frustumCulled = false;
  scene.add(sparks);

  // Subtle luminous studio dust motes
  const DUST_COUNT = 120;
  const dustBase = new Float32Array(DUST_COUNT * 3);
  const dustPos = new Float32Array(DUST_COUNT * 3);
  for (let i = 0; i < DUST_COUNT; i++) {
    dustBase[i * 3 + 0] = (hash(i * 3 + 1) - 0.5) * 210;
    dustBase[i * 3 + 1] = (hash(i * 3 + 2) - 0.5) * 230;
    dustBase[i * 3 + 2] = (hash(i * 3 + 3) - 0.5) * 190;
  }
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
  const dustMat = new THREE.PointsMaterial({
    color: 0xe0f2fe,
    size: 0.95,
    transparent: true,
    opacity: 0.22,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const dust = new THREE.Points(dustGeo, dustMat);
  dust.frustumCulled = false;
  scene.add(dust);

  function update(t, sparkOriginWorld, sparkDirWorld, intensity = 0.0) {
    for (let i = 0; i < DUST_COUNT; i++) {
      const i3 = i * 3;
      const spd = 0.32 + hash(i) * 0.6;
      dustPos[i3 + 0] = dustBase[i3 + 0] + Math.sin(t * 0.32 * spd + i) * 3.2;
      dustPos[i3 + 1] = ((dustBase[i3 + 1] + t * 2.1 * spd + 115) % 230) - 115;
      dustPos[i3 + 2] = dustBase[i3 + 2] + Math.cos(t * 0.28 * spd + i * 0.5) * 3.2;
    }
    dustGeo.attributes.position.needsUpdate = true;

    if (intensity <= 0.01 || !sparkOriginWorld) {
      sparks.visible = false;
      return;
    }
    sparks.visible = true;

    const ox = sparkOriginWorld.x;
    const oy = sparkOriginWorld.y;
    const oz = sparkOriginWorld.z;
    const dx = sparkDirWorld.x;
    const dy = sparkDirWorld.y;
    const dz = sparkDirWorld.z;
    const g = 24.0;

    for (let i = 0; i < SPARK_COUNT; i++) {
      const period = 0.34 + hash(i * 7 + 1) * 0.44;
      const phase = ((t / period) + hash(i * 11 + 2)) % 1.0;
      const ageHead = phase * period;
      const ageTail = Math.max(0.0, ageHead - 0.028);
      const fade = (1.0 - phase) * (1.0 - phase) * intensity;

      const spreadA = (hash(i * 13 + 3) - 0.5) * 2.1;
      const spreadB = (hash(i * 17 + 4) - 0.5) * 1.9;
      const spreadC = (hash(i * 19 + 5) - 0.5) * 1.5;
      const speed = 26.0 + hash(i * 23 + 6) * 36.0;

      const vx = (dx + spreadA) * speed;
      const vy = (dy + spreadB + 0.35) * speed;
      const vz = (dz + spreadC) * speed;

      const i6 = i * 6;
      sparkPositions[i6 + 0] = ox + vx * ageHead;
      sparkPositions[i6 + 1] = oy + vy * ageHead - g * ageHead * ageHead;
      sparkPositions[i6 + 2] = oz + vz * ageHead;

      sparkPositions[i6 + 3] = ox + vx * ageTail;
      sparkPositions[i6 + 4] = oy + vy * ageTail - g * ageTail * ageTail;
      sparkPositions[i6 + 5] = oz + vz * ageTail;

      // White-hot tip -> molten amber-gold tail (strong crisp contrast on steel-blue studio)
      sparkColors[i6 + 0] = 3.8 * fade;
      sparkColors[i6 + 1] = (2.4 - 0.6 * phase) * fade;
      sparkColors[i6 + 2] = (1.05 - 0.78 * phase) * fade;

      sparkColors[i6 + 3] = 2.1 * fade;
      sparkColors[i6 + 4] = 0.65 * fade;
      sparkColors[i6 + 5] = 0.08 * fade;
    }
    sparkGeo.attributes.position.needsUpdate = true;
    sparkGeo.attributes.color.needsUpdate = true;
  }

  return { update, sparks, dust };
}

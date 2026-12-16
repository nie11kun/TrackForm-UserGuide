import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

export const WIDTH = 1080;
export const HEIGHT = 1920;
const SS_W = 1620;
const SS_H = 2880;

function makeFeatheredSoftboxTexture() {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(128, 128, 12, 128, 128, 126);
  g.addColorStop(0.0, 'rgba(255,255,255,1.0)');
  g.addColorStop(0.45, 'rgba(255,255,255,0.72)');
  g.addColorStop(0.80, 'rgba(255,255,255,0.18)');
  g.addColorStop(1.0, 'rgba(255,255,255,0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function createStudio(canvas) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(1);
  renderer.setSize(WIDTH, HEIGHT, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  // AgX preserves rich metallic hue & highlights without ACES green/white blowout
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.04;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x04070d);
  // No distance fog so foreground/midground stays razor crisp and transparent
  scene.fog = null;

  const camera = new THREE.PerspectiveCamera(34, WIDTH / HEIGHT, 0.5, 1200);
  camera.position.set(0, 40, 140);

  // Luxury-watch optical studio PMREM with feathered softboxes & dark negative-fill zones
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envScene = new THREE.Scene();
  envScene.background = new THREE.Color(0x09101d);
  const softTex = makeFeatheredSoftboxTexture();

  const addSoftbox = (color, intensity, pos, rot, size) => {
    const mat = new THREE.MeshBasicMaterial({
      map: softTex,
      color: new THREE.Color(color).multiplyScalar(intensity),
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(size[0], size[1]), mat);
    m.position.set(...pos);
    m.rotation.set(...rot);
    envScene.add(m);
  };

  addSoftbox('#ffffff', 1.65, [-14, 42, 16], [Math.PI / 2.2, 0, 0], [34, 18]);
  addSoftbox('#e0f2fe', 1.35, [18, 40, -18], [Math.PI / 1.9, 0, 0], [36, 16]);
  addSoftbox('#93d5ff', 1.25, [-42, 12, 18], [0, Math.PI / 2.3, 0], [28, 42]);
  addSoftbox('#ffd59e', 1.10, [42, 8, -20], [0, -Math.PI / 2.2, 0], [26, 36]);
  addSoftbox('#60a5fa', 0.65, [0, -36, 18], [-Math.PI / 2, 0, 0], [56, 30]);

  const envRT = pmrem.fromScene(envScene, 0.04);
  scene.environment = envRT.texture;
  scene.environmentIntensity = 1.0;
  pmrem.dispose();
  softTex.dispose();

  // Balanced, zero-glare studio directional lights
  const hemi = new THREE.HemisphereLight(0xbbe6ff, 0x0b1220, 0.45);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xf8fbff, 1.35);
  keyLight.position.set(55, 95, 95);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 15;
  keyLight.shadow.camera.far = 380;
  keyLight.shadow.camera.left = -95;
  keyLight.shadow.camera.right = 95;
  keyLight.shadow.camera.top = 95;
  keyLight.shadow.camera.bottom = -95;
  keyLight.shadow.bias = -0.0005;
  keyLight.shadow.normalBias = 0.04;
  scene.add(keyLight);

  const cyanRim = new THREE.DirectionalLight(0x7dd3fc, 0.85);
  cyanRim.position.set(-75, 30, -55);
  scene.add(cyanRim);

  const amberRim = new THREE.DirectionalLight(0xfbbf24, 0.55);
  amberRim.position.set(65, -20, -60);
  scene.add(amberRim);

  // Subtle dark metrology floor grid
  const floorGroup = new THREE.Group();
  floorGroup.position.set(0, -48, 0);

  const ringMat = new THREE.LineBasicMaterial({
    color: 0x1e4e7a,
    transparent: true,
    opacity: 0.36,
  });
  for (const r of [24, 42, 60, 84, 114]) {
    const pts = [];
    for (let i = 0; i <= 96; i++) {
      const a = (i / 96) * Math.PI * 2;
      pts.push(new THREE.Vector3(Math.cos(a) * r, 0, Math.sin(a) * r));
    }
    floorGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), ringMat));
  }
  const spokePts = [];
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    spokePts.push(new THREE.Vector3(Math.cos(a) * 18, 0, Math.sin(a) * 18));
    spokePts.push(new THREE.Vector3(Math.cos(a) * 116, 0, Math.sin(a) * 116));
  }
  floorGroup.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(spokePts), ringMat));

  const discGeo = new THREE.CircleGeometry(150, 64);
  discGeo.rotateX(-Math.PI / 2);
  const discMat = new THREE.MeshStandardMaterial({
    color: 0x040812,
    metalness: 0.70,
    roughness: 0.48,
    transparent: true,
    opacity: 0.88,
  });
  const disc = new THREE.Mesh(discGeo, discMat);
  disc.position.y = -0.15;
  disc.receiveShadow = true;
  floorGroup.add(disc);
  scene.add(floorGroup);

  // 1.5x Supersampled 4x MSAA HDR EffectComposer; high bloom threshold (2.10) eliminates ALL metal glare!
  const rt = new THREE.WebGLRenderTarget(SS_W, SS_H, {
    type: THREE.HalfFloatType,
    samples: 4,
  });
  const composer = new EffectComposer(renderer, rt);
  composer.setPixelRatio(1);
  composer.setSize(SS_W, SS_H);
  composer.addPass(new RenderPass(scene, camera));
  const bloomPass = new UnrealBloomPass(
    new THREE.Vector2(SS_W, SS_H),
    0.12,
    0.20,
    2.10
  );
  composer.addPass(bloomPass);
  composer.addPass(new OutputPass());

  return {
    renderer,
    scene,
    camera,
    composer,
    bloomPass,
    floorGroup,
    keyLight,
    render() {
      composer.render();
    },
  };
}

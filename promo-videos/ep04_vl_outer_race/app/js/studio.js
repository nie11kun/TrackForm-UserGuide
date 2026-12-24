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
  const g = ctx.createRadialGradient(128, 128, 14, 128, 128, 126);
  g.addColorStop(0.0, 'rgba(255,255,255,1.0)');
  g.addColorStop(0.45, 'rgba(255,255,255,0.78)');
  g.addColorStop(0.78, 'rgba(255,255,255,0.28)');
  g.addColorStop(1.0, 'rgba(255,255,255,0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Smooth vertical-gradient cyclorama texture for bright, wide-latitude studio backdrop
 * (eliminates Ep 1's crushed #04070d black void).
 */
function makeCycloramaTexture(stops) {
  const c = document.createElement('canvas');
  c.width = 16;
  c.height = 512;
  const ctx = c.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, 0, 512);
  for (const [pos, col] of stops) {
    g.addColorStop(pos, col);
  }
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 16, 512);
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
  // AgX wide-latitude filmic tone mapping balanced for rich contrast & crisp metallic gleam
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 0.98;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x182638);
  scene.fog = null;

  const camera = new THREE.PerspectiveCamera(34, WIDTH / HEIGHT, 0.5, 1400);
  camera.position.set(-195, 52, -78);

  // 1. Rich steel-blue studio cyclorama sphere (no crushed black, rich metallic contrast!)
  const cycTex = makeCycloramaTexture([
    [0.0,  '#142030'], // deep architectural zenith
    [0.32, '#1c2d42'], // upper backdrop
    [0.50, '#2a415e'], // luminous subject-level halo
    [0.70, '#203148'], // lower mid
    [1.0,  '#172334'], // floor skirt
  ]);
  const cycMat = new THREE.MeshBasicMaterial({
    map: cycTex,
    side: THREE.BackSide,
    depthWrite: false,
    toneMapped: true,
  });
  const cycDome = new THREE.Mesh(new THREE.SphereGeometry(680, 48, 32), cycMat);
  scene.add(cycDome);

  // 2. Wide-Latitude 360° PMREM Environment Dome (smooth blurred strips -> zero polka-dot reflections!)
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envScene = new THREE.Scene();

  const envDomeTex = makeCycloramaTexture([
    [0.0,  '#b8d0e8'], // soft cool zenith skylight
    [0.34, '#7f9cb9'], // upper mid gradient
    [0.52, '#4a6480'], // continuous mid-horizon (rich steel rolloff)
    [0.74, '#32465e'], // lower bounce
    [1.0,  '#223144'], // studio floor bounce
  ]);
  const envDome = new THREE.Mesh(
    new THREE.SphereGeometry(120, 48, 32),
    new THREE.MeshBasicMaterial({ map: envDomeTex, side: THREE.BackSide })
  );
  envScene.add(envDome);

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

  // Elongated wide strip softboxes (luxury-watch style continuous highlights on spheres & cylinders)
  addSoftbox('#ffffff', 1.65, [-18, 56, -24], [Math.PI / 2.2, 0, 0.2], [96, 28]);
  addSoftbox('#d0e8ff', 1.35, [22, 46, 28], [Math.PI / 2.0, 0, -0.25], [88, 24]);
  addSoftbox('#c8e6ff', 1.25, [-66, 12, -10], [0, Math.PI / 2.05, 0], [82, 26]);
  addSoftbox('#ffe7c2', 1.15, [66, 14, 10], [0, -Math.PI / 2.05, 0], [78, 24]);
  addSoftbox('#a8cfff', 0.80, [0, -48, -10], [-Math.PI / 2, 0, 0], [96, 62]);

  const envRT = pmrem.fromScene(envScene, 0.085);
  scene.environment = envRT.texture;
  scene.environmentIntensity = 1.02;
  pmrem.dispose();
  softTex.dispose();
  envDomeTex.dispose();

  // 3. Sculptural multi-point optical studio lighting + controlled cavity fill
  const hemi = new THREE.HemisphereLight(0xe4f1ff, 0x3b526d, 0.62);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xfff8ec, 1.55);
  keyLight.position.set(-90, 110, -75);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 20;
  keyLight.shadow.camera.far = 420;
  keyLight.shadow.camera.left = -120;
  keyLight.shadow.camera.right = 120;
  keyLight.shadow.camera.top = 120;
  keyLight.shadow.camera.bottom = -120;
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = 0.04;
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight(0xb8dcff, 0.68);
  fillLight.position.set(85, 45, 80);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight(0x7dd3fc, 0.95);
  rimLight.position.set(45, 32, -95);
  scene.add(rimLight);

  // Soft sculpting cavity fill that reveals deep grooves without flattening contrast
  const cavityFillLight = new THREE.PointLight(0xe8f4ff, 1.25, 240, 1.0);
  cavityFillLight.position.set(-48, 18, -36);
  scene.add(cavityFillLight);

  // 4. Satin architectural slate metrology floor
  const floorGroup = new THREE.Group();
  floorGroup.position.set(0, -58, 0);

  const ringMat = new THREE.LineBasicMaterial({
    color: 0x60a5fa,
    transparent: true,
    opacity: 0.34,
  });
  for (const r of [28, 48, 70, 96, 128]) {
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
    spokePts.push(new THREE.Vector3(Math.cos(a) * 20, 0, Math.sin(a) * 20));
    spokePts.push(new THREE.Vector3(Math.cos(a) * 130, 0, Math.sin(a) * 130));
  }
  floorGroup.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(spokePts), ringMat));

  const discGeo = new THREE.CircleGeometry(180, 64);
  discGeo.rotateX(-Math.PI / 2);
  const discMat = new THREE.MeshStandardMaterial({
    color: 0x182436,
    metalness: 0.38,
    roughness: 0.56,
    transparent: true,
    opacity: 0.78,
  });
  const disc = new THREE.Mesh(discGeo, discMat);
  disc.position.y = -0.15;
  disc.receiveShadow = true;
  floorGroup.add(disc);
  scene.add(floorGroup);

  // 5. 1.5x Supersampled 4x MSAA HDR EffectComposer; high bloom threshold keeps steel razor-crisp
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
    0.09,
    0.20,
    2.20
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
    fillLight,
    rimLight,
    cavityFillLight,
    render() {
      composer.render();
    },
  };
}

import { createStudio } from './studio.js';
import { loadHeroAsset, loadStaticShell, loadToolAsset } from './meshLoader.js';
import { createParticleSystem } from './particles.js';
import { createHud2D } from './hud2d.js';
import { createSceneChoreographer } from './scenes.js';

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function smoothStepLocal(a, b, x) { const u = clamp01((x - a) / (b - a)); return u * u * (3 - 2 * u); }

async function boot() {
  const [timeline, curvesData, evlHalf, evlFull, b36Tool, heroTool] = await Promise.all([
    fetch('../data/timeline.json').then((r) => r.json()),
    fetch('../data/curves_data.json').then((r) => r.json()),
    loadHeroAsset('evl12508m_half'),
    loadStaticShell('evl12508m_full'),
    loadToolAsset('evl12508m_b36'),
    loadToolAsset('evl12508m_half'),
  ]);

  const glCanvas = document.getElementById('gl');
  const hudCanvas = document.getElementById('hud2d');
  const studio = createStudio(glCanvas);
  const particles = createParticleSystem(studio.scene);
  const hud2d = createHud2D(hudCanvas, curvesData);
  const choreographer = createSceneChoreographer(studio, evlHalf, evlFull, b36Tool, heroTool, curvesData, particles);

  const trackEl = document.getElementById('chapterTrack');
  const actFills = timeline.acts.map(() => {
    const seg = document.createElement('div');
    seg.className = 'chap-seg';
    const fill = document.createElement('div');
    fill.className = 'chap-seg-fill';
    seg.appendChild(fill);
    trackEl.appendChild(seg);
    return fill;
  });

  const actKicker = document.getElementById('actKicker');
  const finaleOverlay = document.getElementById('finaleOverlay');
  const subtitlePill = document.getElementById('subtitlePill');

  function renderAtTime(t) {
    const time = Math.max(0, Math.min(timeline.totalDuration, t));
    let curAct = timeline.acts[timeline.acts.length - 1];
    for (const a of timeline.acts) {
      if (time >= a.start && time <= a.end) { curAct = a; break; }
    }
    const actDur = Math.max(0.01, curAct.end - curAct.start);
    const actProg = clamp01((time - curAct.start) / actDur);

    timeline.acts.forEach((a, i) => {
      let pct = 0;
      if (time >= a.end) pct = 100;
      else if (time > a.start) pct = clamp01((time - a.start) / Math.max(0.01, a.end - a.start)) * 100;
      actFills[i].style.width = `${pct.toFixed(2)}%`;
    });

    actKicker.textContent = curAct.label;
    if (curAct.id === 'act6' && actProg >= 0.34) {
      const fOp = smoothStepLocal(0.34, 0.46, actProg);
      finaleOverlay.style.opacity = String(fOp);
      finaleOverlay.style.transform = `translateY(${(1 - fOp) * 14}px)`;
    } else {
      finaleOverlay.style.opacity = '0';
    }

    let subText = '', subOp = 0;
    for (const s of timeline.subtitles) {
      if (time >= s.start && time <= s.end) {
        subText = s.text;
        subOp = Math.min(clamp01((time - s.start) / 0.04), clamp01((s.end - time) / 0.03));
        break;
      }
    }
    if (subText) {
      subtitlePill.textContent = subText;
      subtitlePill.style.opacity = String(subOp);
      subtitlePill.style.transform = `translateY(${(1 - subOp) * 4}px)`;
      subtitlePill.style.fontSize = subText.length > 13 ? '34px' : '38px';
    } else {
      subtitlePill.style.opacity = '0';
    }

    const extra = choreographer.update(time, curAct, actProg);
    hud2d.render(time, curAct, actProg, extra);
    studio.render();
  }

  window.renderAtTime = renderAtTime;
  window.renderFrame = (idx) => renderAtTime(idx / timeline.fps);
  window.__TIMELINE__ = timeline;
  window.__TOTAL_FRAMES__ = timeline.totalFrames;
  window.__ENG__ = { studio, evlHalf, evlFull, b36Tool, heroTool, choreographer };

  renderAtTime(0);
  if (document.fonts && document.fonts.ready) await document.fonts.ready;
  renderAtTime(0);
  window.__READY__ = true;
}

boot().catch((err) => {
  console.error('Boot failed:', err);
  window.__BOOT_ERROR__ = String(err);
});

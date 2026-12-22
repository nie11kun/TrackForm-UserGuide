// Minimalist pure-vector 2D geometry overlays (no heavy boxes, no dense tables, no UI screenshots).

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function easeOutCubic(x) {
  const t = clamp01(x);
  return 1 - Math.pow(1 - t, 3);
}

function drawPillTag(ctx, x, y, text, borderCol = 'rgba(56, 189, 248, 0.42)', textCol = '#e0f2fe') {
  ctx.save();
  ctx.font = '700 23px "NotoSansSC", "Bahnschrift", sans-serif';
  const tw = ctx.measureText(text).width;
  ctx.beginPath();
  ctx.roundRect(x, y, tw + 36, 46, 23);
  ctx.fillStyle = 'rgba(6, 13, 26, 0.72)';
  ctx.fill();
  ctx.lineWidth = 1.4;
  ctx.strokeStyle = borderCol;
  ctx.stroke();
  ctx.fillStyle = textCol;
  ctx.textBaseline = 'middle';
  ctx.fillText(text, x + 18, y + 24);
  ctx.restore();
}

export function createHud2D(canvas, curvesData) {
  const ctx = canvas.getContext('2d');

  // Act 1: Clean frameless 2μm visual hook floating cleanly below the 3s cutting macro (zero heavy boxes)
  function drawAct1(t, actProg, act) {
    const tAct = t - act.start;
    if (tAct > 2.95) return;
    // Already 0.88 visible on Frame 0 for strong feed first-frame anchor, smooth exit before 3.2s cut
    const enter = 0.88 + 0.12 * easeOutCubic(clamp01(tAct / 0.18));
    const exit = 1 - easeOutCubic(clamp01((tAct - 2.30) / 0.60));
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cx = 540;
    const yNum = 1212;
    const slideY = (1 - exit) * -10;

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';

    // Subtle dark shadow for optical clarity (no bloom box, no glare)
    ctx.shadowColor = 'rgba(2, 6, 23, 0.88)';
    ctx.shadowBlur = 18;
    ctx.shadowOffsetY = 4;

    // Crisp hero metric: "2 μm"
    ctx.fillStyle = '#f8fafc';
    ctx.font = '800 94px "Bahnschrift", "NotoSansSC", sans-serif';
    ctx.fillText('2 μm', cx, yNum + slideY);

    // Thin cyan-amber precision hairline
    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = 0;
    const barW = 240 * (0.45 + 0.55 * easeOutCubic(clamp01(tAct / 0.35)));
    const grad = ctx.createLinearGradient(cx - barW / 2, 0, cx + barW / 2, 0);
    grad.addColorStop(0, 'rgba(56, 189, 248, 0.0)');
    grad.addColorStop(0.25, 'rgba(56, 189, 248, 0.92)');
    grad.addColorStop(0.75, 'rgba(251, 191, 36, 0.92)');
    grad.addColorStop(1, 'rgba(251, 191, 36, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(cx - barW / 2, yNum + 18 + slideY, barW, 3);

    // Concise sub-line well above #subtitleWrap (top: 1432px)
    ctx.shadowColor = 'rgba(2, 6, 23, 0.90)';
    ctx.shadowBlur = 12;
    ctx.shadowOffsetY = 2;
    ctx.fillStyle = '#bae6fd';
    ctx.font = '700 34px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('刃口误差决定整套寿命', cx, yNum + 76 + slideY);

    ctx.restore();
  }

  // Act 2: Minimal floating 2D exact cutter axial profile meridian (no box)
  function drawAct2(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.65));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cx = 540;
    const cy = 1230;
    const scale = 22.0; // mm -> px
    const mapX = (r) => cx + r * scale;
    const mapY = (z) => cy - z * scale;

    const prof = curvesData.ac3300.profile;
    const drawProg = easeOutCubic(clamp01((actProg - 0.14) / 0.56));
    const maxN = Math.max(2, Math.floor(prof.r.length * drawProg));

    ctx.save();
    ctx.globalAlpha = alpha;

    // Subtle centerline & 36 deg setting line
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.30)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([6, 6]);
    ctx.beginPath();
    ctx.moveTo(cx, cy - 230);
    ctx.lineTo(cx, cy + 120);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.strokeStyle = 'rgba(56, 189, 248, 0.45)';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(cx - 260, cy);
    ctx.lineTo(cx + 260, cy);
    ctx.stroke();

    // Tip max allowed envelope (subtle dashed)
    if (drawProg > 0.25) {
      ctx.save();
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.55)';
      ctx.lineWidth = 2.0;
      ctx.setLineDash([6, 5]);
      for (const sgn of [1, -1]) {
        ctx.beginPath();
        prof.tip_r.forEach((rv, i) => {
          const sx = mapX(sgn * rv);
          const sy = mapY(prof.tip_z[i]);
          if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
        });
        ctx.stroke();
      }
      ctx.restore();
    }

    // Crisp coral-red exact cutter meridian
    ctx.save();
    ctx.strokeStyle = '#fb7185';
    ctx.lineWidth = 4.0;
    ctx.shadowColor = '#f43f5e';
    ctx.shadowBlur = 4;
    for (const sgn of [1, -1]) {
      ctx.beginPath();
      for (let i = 0; i < maxN; i++) {
        const sx = mapX(sgn * prof.r[i]);
        const sy = mapY(prof.z[i]);
        if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
      }
      ctx.stroke();
    }
    ctx.restore();

    // Minimalist single-line vector readout
    ctx.fillStyle = '#93c5fd';
    ctx.font = '700 22px "Bahnschrift", "NotoSansSC"';
    ctx.textAlign = 'center';
    ctx.fillText('高精度成型刃口   ·   零过切校验 ✓', cx, cy + 148);
    ctx.textAlign = 'left';

    ctx.restore();
  }

  // Act 3: Whisper-light single telemetry pill in bottom-left
  function drawAct3(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.45));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    ctx.save();
    ctx.globalAlpha = alpha;
    if (actProg < 0.54) {
      const phiDeg = ((extra?.sCur ?? 0) * 180 / Math.PI).toFixed(1);
      const pct = Math.round(clamp01(actProg / 0.50) * 100);
      drawPillTag(ctx, 52, 1330, `刀头摆角 φ = ${phiDeg}°   ·   切削 ${pct}%`, 'rgba(56, 189, 248, 0.45)', '#e0f2fe');
    } else {
      drawPillTag(ctx, 52, 1330, `6 球道错相往复   ·   防碰间隙检测 ✓`, 'rgba(250, 204, 21, 0.48)', '#fef08a');
    }
    ctx.restore();
  }

  // Act 4: Pure open-stage 2D Gothic Double-Arc + Seated Ball + 2 big numbers (no heavy boxes)
  function drawAct4(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.55));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const ac10 = curvesData.ac10000;
    const evN = ac10.arc1_naive;
    const evM = ac10.arc3_multi;

    const isPass = actProg >= 0.52;
    const morphT = easeOutCubic(clamp01((actProg - 0.48) / 0.14));

    ctx.save();
    ctx.globalAlpha = alpha;

    // Left: Pure 2D Gothic groove + seated ball
    const cx = 310;
    const cy = 1095;
    const scale = 18.2;
    const mapX = (y) => cx + y * scale;
    const mapY = (u) => cy - u * scale;

    // Design Gothic groove
    ctx.strokeStyle = 'rgba(56, 189, 248, 0.85)';
    ctx.lineWidth = 3.0;
    ctx.beginPath();
    evM.y.forEach((yv, i) => {
      const sx = mapX(yv);
      const sy = mapY(evM.u_des[i]);
      if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke();

    // Morphing cut groove
    const rCol = Math.round(248 * (1 - morphT) + 74 * morphT);
    const gCol = Math.round(113 * (1 - morphT) + 222 * morphT);
    const bCol = Math.round(113 * (1 - morphT) + 128 * morphT);
    ctx.save();
    ctx.strokeStyle = `rgb(${rCol},${gCol},${bCol})`;
    ctx.shadowColor = isPass ? '#22c55e' : '#ef4444';
    ctx.shadowBlur = 3;
    ctx.lineWidth = 3.8;
    ctx.setLineDash([8, 4]);
    ctx.beginPath();
    evM.y.forEach((yv, i) => {
      const uVal = evN.u_gen[i] * (1 - morphT) + evM.u_gen[i] * morphT;
      const sx = mapX(yv);
      const sy = mapY(uVal);
      if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke();
    ctx.restore();

    // Seated golden steel ball + contact angle rays
    const ballCu = evN.ball_center_u * (1 - morphT) + evM.ball_center_u * morphT;
    const ballRpx = evM.ball_r * scale;
    const alphaDeg = evN.alpha_deg * (1 - morphT) + evM.alpha_deg * morphT;
    const ar = (alphaDeg * Math.PI) / 180;
    const bx = mapX(0);
    const by = mapY(ballCu);

    ctx.strokeStyle = 'rgba(250, 204, 21, 0.90)';
    ctx.fillStyle = 'rgba(250, 204, 21, 0.08)';
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.arc(bx, by, ballRpx, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.strokeStyle = '#e879f9';
    ctx.lineWidth = 2.4;
    for (const sgn of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.lineTo(bx + sgn * ballRpx * Math.sin(ar), by + ballRpx * Math.cos(ar));
      ctx.stroke();
    }

    // Right: Minimalist 2 hero numbers (zero dense card borders)
    const rx = 560;
    const curDev = evN.max_dev_um * (1 - morphT) + evM.max_dev_um * morphT;
    const curSpan = evN.span * (1 - morphT) + evM.span * morphT;
    const curClr = evN.clearance * (1 - morphT) + evM.clearance * morphT;

    ctx.fillStyle = '#94a3b8';
    ctx.font = '700 22px "NotoSansSC"';
    ctx.fillText(isPass ? '多弧精修方案' : '传统单弧方案', rx, 1020);

    ctx.save();
    ctx.fillStyle = isPass ? '#4ade80' : '#f87171';
    ctx.shadowColor = isPass ? 'rgba(74, 222, 128, 0.35)' : 'rgba(248, 113, 113, 0.35)';
    ctx.shadowBlur = 4;
    ctx.font = '900 72px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`${curDev.toFixed(1)} μm`, rx, 1100);
    ctx.restore();

    ctx.fillStyle = isPass ? '#86efac' : '#fca5a5';
    ctx.font = '700 32px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`接触角 ${alphaDeg.toFixed(2)}°  ${isPass ? '✓' : '✗'}`, rx, 1175);

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '600 23px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`跨距 ${curSpan.toFixed(2)}   ·   顶隙 ${curClr.toFixed(3)}`, rx, 1232);

    ctx.restore();
  }

  // Act 5: Minimal single pill for VL Skewed Housing clearance
  function drawAct5(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.45));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const clMin = extra?.evlClearance?.min_diam ?? 19.0;
    ctx.save();
    ctx.globalAlpha = alpha;
    drawPillTag(ctx, 52, 1330, `8 槽交替斜球道 γ=11°   ·   刀颈安全 Ø${clMin.toFixed(1)} mm ✓`, 'rgba(34, 211, 238, 0.50)', '#67e8f9');
    ctx.restore();
  }

  // Act 6: Minimal glowing 1:1 CAD arc-tool profile vector lines (zero screenshots/tables)
  function drawAct6(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.50));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const arc1 = curvesData.ac3300.arc1;
    const cx = 420;
    const cy = 1190;
    const scale = 15.5;
    const mapX = (r) => cx + r * scale;
    const mapY = (z) => cy - z * scale;

    const pDraw = easeOutCubic(clamp01(actProg / 0.72));

    ctx.save();
    ctx.globalAlpha = alpha;

    // Axis centerline
    ctx.strokeStyle = 'rgba(248, 113, 113, 0.48)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.moveTo(cx, cy - 165);
    ctx.lineTo(cx, cy + 125);
    ctx.stroke();
    ctx.setLineDash([]);

    // Virtual steel ball circle (subtle)
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.28)';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(cx, cy, 9.922 * scale, 0, Math.PI * 2);
    ctx.stroke();

    // Glowing emerald CAD arc profile (left & right symmetric)
    const R = arc1.R;
    const rc = arc1.rc;
    const zc = -arc1.zc; // in arc1 export zc was negated -> restore tool-local zc
    const zTip = 6.068;
    const zShank = -2.2;
    const cylR = arc1.cyl_d * 0.5;
    const tipR = arc1.tip_d * 0.5;

    ctx.save();
    ctx.strokeStyle = '#4ade80';
    ctx.shadowColor = '#22c55e';
    ctx.shadowBlur = 4;
    ctx.lineWidth = 3.6;

    for (const sgn of [1, -1]) {
      ctx.beginPath();
      const steps = Math.max(2, Math.floor(36 * pDraw));
      // Shank cylinder -> zc
      ctx.moveTo(mapX(sgn * cylR), mapY(zShank));
      ctx.lineTo(mapX(sgn * cylR), mapY(zc));
      for (let i = 1; i <= steps; i++) {
        const z = zc + (zTip - zc) * (i / 36);
        const r = Math.max(0, Math.sqrt(Math.max(0, R * R - (z - zc) * (z - zc))) + rc);
        ctx.lineTo(mapX(sgn * r), mapY(z));
      }
      if (pDraw > 0.92) {
        ctx.lineTo(mapX(0), mapY(zTip));
      }
      ctx.stroke();
    }
    ctx.restore();

    // Clean CAD dimension callouts on right
    if (pDraw > 0.35) {
      const dimOp = clamp01((pDraw - 0.35) / 0.45);
      ctx.globalAlpha = alpha * dimOp;
      const rx = 640;
      ctx.fillStyle = '#4ade80';
      ctx.font = '800 38px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`R ${arc1.R.toFixed(3)}`, rx, 1085);
      ctx.fillStyle = '#e2e8f0';
      ctx.font = '700 25px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`圆柱 Ø${arc1.cyl_d.toFixed(3)} mm`, rx, 1140);
      ctx.fillText(`刀尖 Ø${arc1.tip_d.toFixed(3)} mm`, rx, 1185);
      ctx.fillStyle = '#7dd3fc';
      ctx.font = '600 22px "NotoSansSC"';
      ctx.fillText(`1:1 标准工程图 · 直连数控磨刀`, rx, 1245);
    }

    ctx.restore();
  }

  function render(t, currentAct, actProg, extra) {
    ctx.clearRect(0, 0, 1080, 1920);
    if (!currentAct) return;
    switch (currentAct.id) {
      case 'act1':
        drawAct1(t, actProg, currentAct);
        break;
      case 'act2':
        drawAct2(t, actProg, currentAct);
        break;
      case 'act3':
        drawAct3(t, actProg, currentAct, extra);
        break;
      case 'act4':
        drawAct4(t, actProg, currentAct);
        break;
      case 'act5':
        drawAct5(t, actProg, currentAct, extra);
        break;
      case 'act6':
        drawAct6(t, actProg, currentAct);
        break;
      default:
        break;
    }
  }

  return { render };
}

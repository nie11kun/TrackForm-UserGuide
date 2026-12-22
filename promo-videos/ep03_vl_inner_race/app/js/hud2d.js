// Douyin-safe pure-vector 2D HUD overlays for Ep 03: VL10000A Skewed Star Race.
// ALL cards strictly within x = 48..884px (w = 836px), clearing right icon bar (x >= 905px).

function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function easeOutCubic(x) { const t = clamp01(x); return 1 - Math.pow(1 - t, 3); }

function drawPillTag(ctx, x, y, text, borderCol = 'rgba(186, 230, 253, 0.50)', textCol = '#f0f9ff', bgCol = 'rgba(15, 28, 46, 0.78)') {
  ctx.save();
  ctx.font = '700 22px "NotoSansSC", "Bahnschrift", sans-serif';
  const tw = ctx.measureText(text).width;
  ctx.beginPath();
  ctx.roundRect(x, y, tw + 34, 46, 23);
  ctx.fillStyle = bgCol;
  ctx.fill();
  ctx.lineWidth = 1.6;
  ctx.strokeStyle = borderCol;
  ctx.stroke();
  ctx.fillStyle = textCol;
  ctx.textBaseline = 'middle';
  ctx.fillText(text, x + 17, y + 24);
  ctx.restore();
}

export function createHud2D(canvas, curvesData) {
  const ctx = canvas.getContext('2d');
  const vl = curvesData.vl10000a;
  const CARD_X = 48;
  const CARD_W = 836;

  // Act 1 (0..3.2s): Bold Counter-Intuitive Chopped-Blade Mystery Hook
  function drawAct1(t, actProg, act) {
    const tAct = t - act.start;
    if (tAct > 3.25) return;
    const enter = 0.92 + 0.08 * easeOutCubic(clamp01(tAct / 0.14));
    const exit = 1 - easeOutCubic(clamp01((tAct - 2.75) / 0.45));
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cx = 466;
    const yNum = 1190;
    const slideY = (1 - exit) * -10;

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.textAlign = 'center';

    ctx.beginPath();
    ctx.roundRect(cx - 134, yNum - 126 + slideY, 268, 42, 21);
    ctx.fillStyle = 'rgba(225, 29, 72, 0.88)';
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.font = '800 22px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('✂  理论刃口截断悬念', cx, yNum - 97 + slideY);

    ctx.shadowColor = 'rgba(12, 24, 42, 0.72)';
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 4;
    ctx.fillStyle = '#ffffff';
    ctx.font = '900 78px "Bahnschrift", "NotoSansSC", sans-serif';
    ctx.fillText('砍掉 20mm!', cx, yNum + slideY);

    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    const barW = 300 * (0.45 + 0.55 * easeOutCubic(clamp01(tAct / 0.25)));
    const grad = ctx.createLinearGradient(cx - barW / 2, 0, cx + barW / 2, 0);
    grad.addColorStop(0, 'rgba(244, 63, 94, 0.0)');
    grad.addColorStop(0.22, 'rgba(244, 63, 94, 0.98)');
    grad.addColorStop(0.78, 'rgba(251, 191, 36, 0.98)');
    grad.addColorStop(1, 'rgba(251, 191, 36, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(cx - barW / 2, yNum + 18 + slideY, barW, 4);

    ctx.shadowColor = 'rgba(12, 24, 42, 0.72)';
    ctx.shadowBlur = 12;
    ctx.fillStyle = '#fde68a';
    ctx.font = '800 31px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('这把成型刀还能用吗？', cx, yNum + 70 + slideY);
    ctx.restore();
  }

  // Act 2: Compact ±16° Alternating Skew & 30.82 -> 10.5 mm Truncation Card
  function drawAct2(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.32));
    const exit = 1 - clamp01((t - (act.end - 0.28)) / 0.28);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.beginPath();
    ctx.roundRect(CARD_X, 1020, CARD_W, 286, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.74)';
    ctx.fill();
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = 'rgba(186, 230, 253, 0.42)';
    ctx.stroke();

    // Left: Mini schematic of 30.82 mm theoretical spear truncated at 10.5 mm
    const ox = 228;
    const baseY = 1254;
    const sY = 5.4; // mm -> px
    const sX = 7.6;

    ctx.strokeStyle = 'rgba(203, 213, 225, 0.42)';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([5, 4]);
    ctx.beginPath(); ctx.moveTo(ox, baseY + 18); ctx.lineTo(ox, baseY - 210); ctx.stroke();
    ctx.setLineDash([]);

    // Crimson dotted truncated needle (10.5 -> 30.82)
    ctx.strokeStyle = '#fb7185';
    ctx.lineWidth = 2.6;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(ox - 7.4 * sX, baseY - 10.5 * sY);
    ctx.quadraticCurveTo(ox - 2.0 * sX, baseY - 22 * sY, ox, baseY - 30.8 * sY);
    ctx.quadraticCurveTo(ox + 2.0 * sX, baseY - 22 * sY, ox + 7.4 * sX, baseY - 10.5 * sY);
    ctx.stroke();
    ctx.setLineDash([]);

    // Real emerald retained blade (0.77 -> 10.5)
    ctx.strokeStyle = '#34d399';
    ctx.lineWidth = 3.8;
    for (const sgn of [-1, 1]) {
      ctx.beginPath();
      ctx.moveTo(ox + sgn * 10.5 * sX, baseY - 0.8 * sY);
      ctx.quadraticCurveTo(ox + sgn * 10.0 * sX, baseY - 5.5 * sY, ox + sgn * 7.4 * sX, baseY - 10.5 * sY);
      ctx.stroke();
    }
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 3.0;
    ctx.beginPath();
    ctx.moveTo(ox - 8.6 * sX, baseY - 10.5 * sY);
    ctx.lineTo(ox + 8.6 * sX, baseY - 10.5 * sY);
    ctx.stroke();

    ctx.textAlign = 'center';
    ctx.fillStyle = '#fda4af'; ctx.font = '700 18px "Bahnschrift", "NotoSansSC"';
    ctx.fillText('z = 30.82 mm', ox, baseY - 32.5 * sY);
    ctx.fillStyle = '#fef08a';
    ctx.fillText('截断 z = 10.5', ox + 74, baseY - 11.4 * sY);
    ctx.textAlign = 'left';

    // Right: crisp callouts
    const rx = 406;
    ctx.fillStyle = '#bae6fd';
    ctx.font = '700 22px "NotoSansSC"';
    ctx.fillText('VL10000A · 6 槽交替斜球道', rx, 1080);

    ctx.fillStyle = '#ffffff';
    ctx.font = '900 50px "Bahnschrift", "NotoSansSC"';
    ctx.fillText('±16°  /  β=20°', rx, 1142);

    ctx.fillStyle = '#fda4af';
    ctx.font = '700 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`截掉 ${vl.trunc_tail.removed_mm.toFixed(1)} mm 尖端窄条`, rx, 1196);

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '600 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`双圆弧 R${vl.gothic_r} · 钢球 Ø${vl.ball_d} · PCD Ø${vl.pcd}`, rx, 1248);
    ctx.restore();
  }

  // Act 3: Animated Gothic Double-Arc Groove + Seated Ø21 Ball (387.1 μm FAIL -> 7 μm / 0.077 OK)
  function drawAct3(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.30));
    const exit = 1 - clamp01((t - (act.end - 0.28)) / 0.28);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const evN = vl.arc1_naive;
    const evM = vl.arc3_multi;
    const isPass = actProg >= 0.48;
    const morphT = easeOutCubic(clamp01((actProg - 0.44) / 0.16));

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.beginPath();
    ctx.roundRect(CARD_X, 995, CARD_W, 315, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.76)';
    ctx.fill();
    ctx.lineWidth = 2.0;
    ctx.strokeStyle = isPass ? 'rgba(52, 211, 153, 0.68)' : 'rgba(251, 113, 133, 0.75)';
    ctx.stroke();

    // Left: Gothic groove + seated Ø21 ball
    const cx = 248;
    const cy = 1132;
    const scale = 12.6;
    const mapX = (y) => cx + y * scale;
    const mapY = (u) => cy - u * scale;

    ctx.strokeStyle = 'rgba(125, 211, 252, 0.90)';
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    evM.y.forEach((yv, i) => {
      const sx = mapX(yv), sy = mapY(evM.u_des[i]);
      if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke();

    ctx.strokeStyle = isPass ? '#34d399' : '#fb7185';
    ctx.lineWidth = 3.2;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    evM.y.forEach((yv, i) => {
      const uv = evN.u_gen[i] * (1 - morphT) + evM.u_gen[i] * morphT;
      const sx = mapX(yv), sy = mapY(uv);
      if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke();
    ctx.setLineDash([]);

    const ballCu = evN.ball_center_u * (1 - morphT) + evM.ball_center_u * morphT;
    const br = evM.ball_r * scale;
    const alphaDeg = evN.alpha_deg * (1 - morphT) + evM.alpha_deg * morphT;
    const ar = (alphaDeg * Math.PI) / 180;
    const bx = mapX(0), by = mapY(ballCu);

    ctx.strokeStyle = 'rgba(253, 224, 71, 0.90)';
    ctx.fillStyle = 'rgba(253, 224, 71, 0.10)';
    ctx.lineWidth = 2.2;
    ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

    ctx.strokeStyle = '#e879f9';
    ctx.lineWidth = 2.2;
    for (const sgn of [-1, 1]) {
      ctx.beginPath(); ctx.moveTo(bx, by);
      ctx.lineTo(bx + sgn * br * Math.sin(ar), by + br * Math.cos(ar));
      ctx.stroke();
    }

    // Right: crisp truth readout
    const rx = 436;
    if (!isPass) {
      ctx.fillStyle = '#fda4af';
      ctx.font = '700 22px "NotoSansSC"';
      ctx.fillText(`单圆弧硬凑（R ${evN.R.toFixed(1)}）`, rx, 1054);
      ctx.fillStyle = '#fb7185';
      ctx.font = '900 62px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`${evN.max_dev_um.toFixed(1)} μm`, rx, 1130);
      ctx.fillStyle = '#fda4af';
      ctx.font = '700 25px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`顶隙 ${evN.clearance.toFixed(3)} mm（超上限 0.1）✗`, rx, 1192);
      ctx.fillStyle = '#cbd5e1';
      ctx.font = '600 21px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`PCD ${evN.pcd_actual.toFixed(3)} 超差 · 接触角 ${evN.alpha_deg.toFixed(1)}°`, rx, 1244);
    } else {
      ctx.fillStyle = '#6ee7b7';
      ctx.font = '700 22px "NotoSansSC"';
      ctx.fillText('截断真相 · 仅影响非工作槽底', rx, 1054);
      ctx.fillStyle = '#34d399';
      ctx.font = '900 58px "Bahnschrift", "NotoSansSC"';
      ctx.fillText('欠切 7.0 μm', rx, 1128);
      ctx.fillStyle = '#a7f3d0';
      ctx.font = '700 26px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`实际顶隙 ${evM.clearance.toFixed(4)} mm  OK ✓`, rx, 1192);
      ctx.fillStyle = '#e2e8f0';
      ctx.font = '600 21px "Bahnschrift", "NotoSansSC"';
      ctx.fillText('区间 0.02~0.10 居中 · 工作区无损', rx, 1244);
    }
    ctx.restore();
  }

  // Act 4: Dedicated 1:1 3-Arc Computed Cutter Blueprint + 55× Error Drop!
  function drawAct4(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.32));
    const exit = 1 - clamp01((t - (act.end - 0.28)) / 0.28);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const m3 = vl.arc3_multi;
    const ev1 = vl.arc1_naive;
    const isPass = actProg >= 0.48;
    const morphT = easeOutCubic(clamp01((actProg - 0.42) / 0.18));
    const pDraw = easeOutCubic(clamp01(actProg / 0.50));

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.beginPath();
    ctx.roundRect(CARD_X, 995, CARD_W, 315, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.78)';
    ctx.fill();
    ctx.lineWidth = 1.8;
    ctx.strokeStyle = isPass ? 'rgba(52, 211, 153, 0.65)' : 'rgba(125, 211, 252, 0.48)';
    ctx.stroke();

    // Left: 1:1 3-Arc Cutter Profile + flat tip face Ø14.87
    const cx = 236;
    const cy = 1236;
    const scale = 12.8;
    const mapX = (r) => cx + r * scale;
    const mapY = (z) => cy - z * scale;

    ctx.strokeStyle = 'rgba(251, 113, 133, 0.62)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath(); ctx.moveTo(cx, 1028); ctx.lineTo(cx, 1280); ctx.stroke();
    ctx.setLineDash([]);

    const pr = m3.prof_r, pz = m3.prof_z;
    const nPts = Math.max(2, Math.floor(pr.length * pDraw));
    const segCols = ['#34d399', '#38bdf8', '#fbbf24'];

    ctx.lineWidth = 4.2;
    for (const sgn of [1, -1]) {
      for (let i = 1; i < nPts; i++) {
        const zVal = pz[i];
        let col = segCols[0];
        if (zVal >= m3.arcs[1].z1) col = segCols[2];
        else if (zVal >= m3.arcs[0].z1) col = segCols[1];
        ctx.strokeStyle = col;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * pr[i - 1]), mapY(pz[i - 1]));
        ctx.lineTo(mapX(sgn * pr[i]), mapY(pz[i]));
        ctx.stroke();
      }
      if (pDraw > 0.08) {
        ctx.strokeStyle = '#94a3b8'; ctx.lineWidth = 2.6;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * pr[0]), mapY(pz[0] - 2.4));
        ctx.lineTo(mapX(sgn * pr[0]), mapY(pz[0]));
        ctx.stroke();
        ctx.lineWidth = 4.2;
      }
    }
    if (pDraw > 0.78) {
      const rTip = pr[pr.length - 1], zTip = pz[pz.length - 1];
      ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 3.5;
      ctx.beginPath(); ctx.moveTo(mapX(-rTip), mapY(zTip)); ctx.lineTo(mapX(rTip), mapY(zTip)); ctx.stroke();
      ctx.fillStyle = '#e2e8f0'; ctx.font = '700 18px "Bahnschrift", "NotoSansSC"'; ctx.textAlign = 'center';
      ctx.fillText(`刀尖 Ø${m3.tip_d.toFixed(2)}`, cx, mapY(zTip) - 12);
      ctx.textAlign = 'left';
    }

    // Right: R1/R2/R3 + Hero 55× Error Drop (387.1 -> 7.08 μm)
    const rx = 418;
    const curDev = ev1.max_dev_um * (1 - morphT) + m3.max_dev_um * morphT;

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '700 21px "NotoSansSC"';
    ctx.fillText(isPass ? '三段相切圆弧 · 精度暴涨 55×' : '传统单圆弧误差（R72.235）', rx, 1044);

    ctx.fillStyle = isPass ? '#34d399' : '#fb7185';
    ctx.font = '900 66px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`${curDev.toFixed(curDev > 99 ? 1 : 2)} μm`, rx, 1118);

    const arcLabels = ['R1', 'R2', 'R3'];
    m3.arcs.forEach((a, idx) => {
      ctx.fillStyle = segCols[idx];
      ctx.font = '800 25px "Bahnschrift", "NotoSansSC"';
      const rTxt = a.R > 999 ? a.R.toFixed(1) : a.R.toFixed(3);
      ctx.fillText(`${arcLabels[idx]}  ${rTxt}`, rx, 1168 + idx * 34);
    });

    ctx.fillStyle = '#e2e8f0';
    ctx.font = '700 21px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`圆柱 Ø${m3.cyl_d.toFixed(3)}`, rx + 196, 1168);
    ctx.fillText(`刀尖 Ø${m3.tip_d.toFixed(3)}`, rx + 196, 1202);
    ctx.fillStyle = '#a7f3d0';
    ctx.fillText(`接触角 ${m3.alpha_deg.toFixed(2)}° ✓`, rx + 196, 1236);

    ctx.fillStyle = '#7dd3fc';
    ctx.font = '600 20px "NotoSansSC"';
    ctx.fillText('1:1 真实计算刃口 · G1 相切连续', rx, 1280);
    ctx.restore();
  }

  // Act 5: Skewed Linear Cutting Telemetry -> 6-Ball Anti-Collision Strip
  function drawAct5(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.28));
    const exit = 1 - clamp01((t - (act.end - 0.25)) / 0.25);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    ctx.save();
    ctx.globalAlpha = alpha;
    if (actProg < 0.52) {
      const sMm = (extra?.sCur ?? 0).toFixed(1);
      const pct = Math.round(clamp01(actProg / 0.50) * 100);
      drawPillTag(ctx, CARD_X, 1288, `16° 斜槽行程 s = ${sMm} mm  ·  切削 ${pct}%`, 'rgba(125, 211, 252, 0.62)', '#f0f9ff');
    } else {
      const m3 = vl.arc3_multi;
      ctx.beginPath();
      ctx.roundRect(CARD_X, 1196, CARD_W, 112, 22);
      ctx.fillStyle = 'rgba(15, 28, 46, 0.78)';
      ctx.fill();
      ctx.lineWidth = 1.6;
      ctx.strokeStyle = 'rgba(253, 224, 71, 0.58)';
      ctx.stroke();
      ctx.fillStyle = '#fde68a';
      ctx.font = '800 31px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`6 球错向零碰撞  ·  接触角 ${m3.alpha_deg.toFixed(2)}° ✓`, CARD_X + 34, 1244);
      ctx.fillStyle = '#bae6fd';
      ctx.font = '600 22px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`跨距 ${m3.span.toFixed(3)} mm   ·   顶隙 ${m3.clearance.toFixed(4)}   ·   PCD ${m3.pcd_actual.toFixed(4)}`, CARD_X + 34, 1284);
    }
    ctx.restore();
  }

  function drawAct6(t, actProg, act) {
    if (actProg > 0.36) return;
    const enter = easeOutCubic(clamp01((t - act.start) / 0.20));
    const exit = 1 - clamp01((actProg - 0.24) / 0.12);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;
    ctx.save(); ctx.globalAlpha = alpha;
    drawPillTag(ctx, CARD_X, 1278, 'DXF / 点表 CSV 一键导出 · 直连数控磨刀与检测', 'rgba(110, 231, 183, 0.65)', '#a7f3d0');
    ctx.restore();
  }

  function render(t, currentAct, actProg, extra) {
    ctx.clearRect(0, 0, 1080, 1920);
    if (!currentAct) return;
    switch (currentAct.id) {
      case 'act1': drawAct1(t, actProg, currentAct); break;
      case 'act2': drawAct2(t, actProg, currentAct); break;
      case 'act3': drawAct3(t, actProg, currentAct); break;
      case 'act4': drawAct4(t, actProg, currentAct); break;
      case 'act5': drawAct5(t, actProg, currentAct, extra); break;
      case 'act6': drawAct6(t, actProg, currentAct); break;
      default: break;
    }
  }

  return { render };
}

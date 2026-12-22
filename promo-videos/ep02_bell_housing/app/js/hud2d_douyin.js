// Douyin-safe pure-vector 2D HUD overlays: ALL cards strictly within x = 48..884px (w = 836px),
// clearing Douyin's right icon bar (x >= 905px) and bottom caption area!

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function easeOutCubic(x) {
  const t = clamp01(x);
  return 1 - Math.pow(1 - t, 3);
}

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

export function createDouyinHud2D(canvas, curvesData) {
  const ctx = canvas.getContext('2d');
  const ac = curvesData.ac2600i;

  // Strictly safe card bounds for Douyin 9:16 mobile UI
  const CARD_X = 48;
  const CARD_W = 836; // right edge = 884px (clears x >= 905px icon bar!)

  // Act 1 (0..3.0s): Aggressive Red/White Douyin Hook centered inside safe width (cx = 466)
  function drawAct1(t, actProg, act) {
    const tAct = t - act.start;
    if (tAct > 3.0) return;
    const enter = 0.92 + 0.08 * easeOutCubic(clamp01(tAct / 0.14));
    const exit = 1 - easeOutCubic(clamp01((tAct - 2.45) / 0.50));
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cx = 466;
    const yNum = 1185;
    const slideY = (1 - exit) * -10;

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';

    // Red alert kicker badge
    ctx.beginPath();
    ctx.roundRect(cx - 126, yNum - 126 + slideY, 252, 42, 21);
    ctx.fillStyle = 'rgba(225, 29, 72, 0.88)';
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.font = '800 22px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('⚠  盲端撞刀警告', cx, yNum - 97 + slideY);

    ctx.shadowColor = 'rgba(12, 24, 42, 0.72)';
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 4;

    ctx.fillStyle = '#ffffff';
    ctx.font = '900 84px "Bahnschrift", "NotoSansSC", sans-serif';
    ctx.fillText('差 16° 撞刀!', cx, yNum + slideY);

    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = 0;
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
    ctx.fillStyle = '#fda4af';
    ctx.font = '800 32px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('20° 刀颈仅剩 Ø6.0 mm', cx, yNum + 70 + slideY);
    ctx.restore();
  }

  // Act 2: Compact Douyin-safe O' vs O datum plane card
  function drawAct2(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.35));
    const exit = 1 - clamp01((t - (act.end - 0.30)) / 0.30);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const pDraw = easeOutCubic(clamp01(actProg / 0.45));

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(CARD_X, 1020, CARD_W, 290, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.72)';
    ctx.fill();
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = 'rgba(186, 230, 253, 0.40)';
    ctx.stroke();

    // Left: Minimal schematic O' vs O
    const ox = 250;
    const oPrimeX = ox - 68;
    const oy = 1166;

    ctx.strokeStyle = 'rgba(203, 213, 225, 0.55)';
    ctx.lineWidth = 2;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.moveTo(86, oy);
    ctx.lineTo(356, oy);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(oPrimeX, oy - 96 * pDraw);
    ctx.lineTo(oPrimeX, oy + 96 * pDraw);
    ctx.stroke();

    ctx.strokeStyle = '#fb7185';
    ctx.lineWidth = 2.6;
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    ctx.moveTo(ox, oy - 86 * pDraw);
    ctx.lineTo(ox, oy + 86 * pDraw);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.fillStyle = '#38bdf8';
    ctx.beginPath(); ctx.arc(oPrimeX, oy, 6.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fb7185';
    ctx.beginPath(); ctx.arc(ox, oy, 5.5, 0, Math.PI * 2); ctx.fill();

    ctx.textAlign = 'center';
    ctx.font = '800 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillStyle = '#7dd3fc'; ctx.fillText("O' 基准", oPrimeX - 4, oy - 108);
    ctx.fillStyle = '#fda4af'; ctx.fillText('O 球心', ox + 16, oy - 98);
    ctx.fillStyle = '#fef08a'; ctx.font = '700 21px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`e = ${ac.track_offset.toFixed(1)} mm`, (oPrimeX + ox) / 2, oy + 34);

    // Right: Crisp callouts strictly within x <= 860
    ctx.textAlign = 'left';
    const rx = 388;
    ctx.fillStyle = '#bae6fd';
    ctx.font = '700 22px "NotoSansSC"';
    ctx.fillText("B-B 截面节圆（基准面 O'）", rx, 1078);

    ctx.fillStyle = '#ffffff';
    ctx.font = '800 50px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`Ø${ac.pcd.toFixed(3)} mm`, rx, 1138);

    ctx.fillStyle = '#fda4af';
    ctx.font = '700 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`误选 O 面偏差  +${ac.diff_2rp.toFixed(2)} mm ✗`, rx, 1188);

    ctx.strokeStyle = 'rgba(186, 230, 253, 0.25)';
    ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.moveTo(rx, 1212); ctx.lineTo(CARD_X + CARD_W - 28, 1212); ctx.stroke();

    ctx.fillStyle = '#6ee7b7';
    ctx.font = '700 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`倒角 ${ac.mouth_chamfer}×${ac.mouth_angle}°  ·  边缘 ${ac.t_edge_deg.toFixed(1)}° ✓`, rx, 1256);

    ctx.restore();
  }

  // Act 3: Compact Douyin-safe β=20° (Ø6.0) vs β=36° (Ø19.0) clearance bar
  function drawAct3(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.30));
    const exit = 1 - clamp01((t - (act.end - 0.28)) / 0.28);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cl20 = extra?.clB20 ?? ac.clearance_b20;
    const cl36 = extra?.clB36 ?? ac.clearance_b36;
    const isSafe = actProg >= 0.48;
    const morphT = easeOutCubic(clamp01((actProg - 0.46) / 0.14));

    const curBeta = isSafe ? 36 : 20;
    const curMinD = cl20.min_diam * (1 - morphT) + cl36.min_diam * morphT;
    const headD = cl36.head_diam;

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(CARD_X, 1025, CARD_W, 276, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.76)';
    ctx.fill();
    ctx.lineWidth = 2.0;
    ctx.strokeStyle = isSafe ? 'rgba(52, 211, 153, 0.72)' : 'rgba(251, 113, 133, 0.78)';
    ctx.stroke();

    ctx.fillStyle = isSafe ? '#6ee7b7' : '#fda4af';
    ctx.font = '700 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`切入角 β = ${curBeta}°  ·  盲端刀颈允许直径`, CARD_X + 34, 1082);

    ctx.fillStyle = isSafe ? '#34d399' : '#fb7185';
    ctx.font = '900 66px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`Ø${curMinD.toFixed(1)} mm`, CARD_X + 34, 1160);

    ctx.font = '800 30px "NotoSansSC"';
    ctx.textAlign = 'right';
    ctx.fillText(isSafe ? '全行程安全 ✓' : '严重干涉 ✗', CARD_X + CARD_W - 34, 1152);
    ctx.textAlign = 'left';

    const barX = CARD_X + 34;
    const barY = 1202;
    const barW = CARD_W - 68;
    const barH = 28;
    const maxD = 26.0;

    ctx.beginPath();
    ctx.roundRect(barX, barY, barW, barH, 14);
    ctx.fillStyle = 'rgba(226, 232, 240, 0.18)';
    ctx.fill();

    const fillW = Math.max(24, (curMinD / maxD) * barW);
    ctx.beginPath();
    ctx.roundRect(barX, barY, fillW, barH, 14);
    ctx.fillStyle = isSafe ? '#34d399' : '#fb7185';
    ctx.fill();

    const threshX = barX + (headD / maxD) * barW;
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(threshX, barY - 10);
    ctx.lineTo(threshX, barY + barH + 10);
    ctx.stroke();

    ctx.fillStyle = '#fef08a';
    ctx.font = '700 21px "Bahnschrift", "NotoSansSC"';
    ctx.textAlign = 'center';
    ctx.fillText(`刀头 Ø${headD.toFixed(2)} mm`, threshX, barY + barH + 34);
    ctx.textAlign = 'left';

    ctx.restore();
  }

  // Act 4: Dedicated Computed 3D Cutter Blueprint + 10× Error Drop Card (Douyin-safe)
  function drawAct4(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.35));
    const exit = 1 - clamp01((t - (act.end - 0.30)) / 0.30);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const m3 = ac.arc3_multi;
    const ev1 = ac.arc1_naive;
    const isPass = actProg >= 0.50;
    const morphT = easeOutCubic(clamp01((actProg - 0.44) / 0.18));
    const pDraw = easeOutCubic(clamp01(actProg / 0.52));

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(CARD_X, 995, CARD_W, 315, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.78)';
    ctx.fill();
    ctx.lineWidth = 1.8;
    ctx.strokeStyle = isPass ? 'rgba(52, 211, 153, 0.62)' : 'rgba(125, 211, 252, 0.48)';
    ctx.stroke();

    // Left: 1:1 3-Arc Cutter Profile + flat tip face (matches 3D cutter ribs directly above!)
    const cx = 248;
    const cy = 1200;
    const scale = 15.8;
    const mapX = (r) => cx + r * scale;
    const mapY = (z) => cy - z * scale;

    ctx.strokeStyle = 'rgba(251, 113, 133, 0.65)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath(); ctx.moveTo(cx, 1028); ctx.lineTo(cx, 1280); ctx.stroke();
    ctx.setLineDash([]);

    const pr = m3.prof_r;
    const pz = m3.prof_z;
    const nPts = Math.max(2, Math.floor(pr.length * pDraw));
    const segColors = ['#34d399', '#38bdf8', '#fbbf24'];

    ctx.lineWidth = 4.2;
    for (const sgn of [1, -1]) {
      for (let i = 1; i < nPts; i++) {
        const zVal = pz[i];
        let col = segColors[0];
        if (zVal >= m3.arcs[1].z1) col = segColors[2];
        else if (zVal >= m3.arcs[0].z1) col = segColors[1];
        ctx.strokeStyle = col;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * pr[i - 1]), mapY(pz[i - 1]));
        ctx.lineTo(mapX(sgn * pr[i]), mapY(pz[i]));
        ctx.stroke();
      }
      if (pDraw > 0.08) {
        ctx.strokeStyle = '#94a3b8';
        ctx.lineWidth = 2.8;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * pr[0]), mapY(pz[0] - 3.0));
        ctx.lineTo(mapX(sgn * pr[0]), mapY(pz[0]));
        ctx.stroke();
        ctx.lineWidth = 4.2;
      }
    }
    if (pDraw > 0.80) {
      const rTip = pr[pr.length - 1];
      const zTip = pz[pz.length - 1];
      ctx.strokeStyle = '#f8fafc';
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(mapX(-rTip), mapY(zTip));
      ctx.lineTo(mapX(rTip), mapY(zTip));
      ctx.stroke();
      ctx.fillStyle = '#e2e8f0';
      ctx.font = '700 18px "Bahnschrift", "NotoSansSC"';
      ctx.textAlign = 'center';
      ctx.fillText(`刀尖 Ø${m3.tip_d.toFixed(2)}`, cx, mapY(zTip) - 12);
      ctx.textAlign = 'left';
    }

    // Right: Computed R1/R2/R3 + Hero 10× Error Drop (8.37 -> 0.82 μm)
    const rx = 446;
    const curDev = ev1.max_dev_um * (1 - morphT) + m3.max_dev_um * morphT;

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '700 21px "NotoSansSC"';
    ctx.fillText(isPass ? '三段相切圆弧 · 精度提升 10×' : '传统单圆弧近似（R11.664）', rx, 1044);

    ctx.fillStyle = isPass ? '#34d399' : '#fbbf24';
    ctx.font = '900 66px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`${curDev.toFixed(2)} μm`, rx, 1118);

    m3.arcs.forEach((a, idx) => {
      ctx.fillStyle = segColors[idx];
      ctx.font = '800 26px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`R${idx + 1}  ${a.R.toFixed(3)}`, rx + (idx === 2 ? 0 : 0), 1168 + idx * 34);
    });

    ctx.fillStyle = '#e2e8f0';
    ctx.font = '700 21px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`圆柱 Ø${m3.cyl_d.toFixed(3)}`, rx + 188, 1168);
    ctx.fillText(`刀尖 Ø${m3.tip_d.toFixed(3)}`, rx + 188, 1202);
    ctx.fillStyle = '#a7f3d0';
    ctx.font = '700 21px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`接触角 ${m3.alpha_deg.toFixed(2)}° ✓`, rx + 188, 1236);

    ctx.fillStyle = '#7dd3fc';
    ctx.font = '600 20px "NotoSansSC"';
    ctx.fillText('1:1 真实计算刃口 · G1 相切连续', rx, 1280);

    ctx.restore();
  }

  // Act 5: Cutting telemetry pill -> Seated-ball verification strip (Douyin-safe)
  function drawAct5(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.30));
    const exit = 1 - clamp01((t - (act.end - 0.25)) / 0.25);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    ctx.save();
    ctx.globalAlpha = alpha;
    if (actProg < 0.54) {
      const phiDeg = ((extra?.sCur ?? 0) * 180 / Math.PI).toFixed(1);
      const pct = Math.round(clamp01(actProg / 0.52) * 100);
      drawPillTag(ctx, CARD_X, 1288, `刀头摆角 φ = ${phiDeg}°  ·  深腔切削 ${pct}%`, 'rgba(125, 211, 252, 0.62)', '#f0f9ff');
    } else {
      const m3 = ac.arc3_multi;
      ctx.beginPath();
      ctx.roundRect(CARD_X, 1196, CARD_W, 112, 22);
      ctx.fillStyle = 'rgba(15, 28, 46, 0.78)';
      ctx.fill();
      ctx.lineWidth = 1.6;
      ctx.strokeStyle = 'rgba(253, 224, 71, 0.58)';
      ctx.stroke();

      ctx.fillStyle = '#fde68a';
      ctx.font = '800 32px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`6 球道错相往复  ·  接触角 ${m3.alpha_deg.toFixed(2)}° ✓`, CARD_X + 34, 1244);

      ctx.fillStyle = '#bae6fd';
      ctx.font = '600 22px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`顶隙 ${m3.clearance.toFixed(4)} mm   ·   实际 PCD Ø${m3.pcd_actual.toFixed(4)} mm   ·   一次达标`, CARD_X + 34, 1284);
    }
    ctx.restore();
  }

  // Act 6: Short CAD export pill before #finaleOverlay takes over
  function drawAct6(t, actProg, act) {
    if (actProg > 0.36) return;
    const enter = easeOutCubic(clamp01((t - act.start) / 0.20));
    const exit = 1 - clamp01((actProg - 0.24) / 0.12);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    drawPillTag(ctx, CARD_X, 1278, 'DXF / 点表 CSV 一键导出 · 直连数控磨刀与检测', 'rgba(110, 231, 183, 0.65)', '#a7f3d0');
    ctx.restore();
  }

  function render(t, currentAct, actProg, extra) {
    ctx.clearRect(0, 0, 1080, 1920);
    if (!currentAct) return;
    switch (currentAct.id) {
      case 'act1': drawAct1(t, actProg, currentAct); break;
      case 'act2': drawAct2(t, actProg, currentAct); break;
      case 'act3': drawAct3(t, actProg, currentAct, extra); break;
      case 'act4': drawAct4(t, actProg, currentAct); break;
      case 'act5': drawAct5(t, actProg, currentAct, extra); break;
      case 'act6': drawAct6(t, actProg, currentAct); break;
      default: break;
    }
  }

  return { render };
}

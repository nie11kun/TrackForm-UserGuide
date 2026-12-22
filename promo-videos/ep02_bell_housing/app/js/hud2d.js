// Minimalist high-contrast pure-vector 2D overlays tuned for the bright slate studio backdrop.

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function easeOutCubic(x) {
  const t = clamp01(x);
  return 1 - Math.pow(1 - t, 3);
}

function drawPillTag(ctx, x, y, text, borderCol = 'rgba(186, 230, 253, 0.48)', textCol = '#f0f9ff', bgCol = 'rgba(15, 28, 46, 0.76)') {
  ctx.save();
  ctx.font = '700 23px "NotoSansSC", "Bahnschrift", sans-serif';
  const tw = ctx.measureText(text).width;
  ctx.beginPath();
  ctx.roundRect(x, y, tw + 38, 48, 24);
  ctx.fillStyle = bgCol;
  ctx.fill();
  ctx.lineWidth = 1.6;
  ctx.strokeStyle = borderCol;
  ctx.stroke();
  ctx.fillStyle = textCol;
  ctx.textBaseline = 'middle';
  ctx.fillText(text, x + 19, y + 25);
  ctx.restore();
}

export function createHud2D(canvas, curvesData) {
  const ctx = canvas.getContext('2d');
  const ac = curvesData.ac2600i;

  // Act 1: Frameless "36°" hero hook floating cleanly beneath cutting macro (0..2.95s)
  function drawAct1(t, actProg, act) {
    const tAct = t - act.start;
    if (tAct > 2.95) return;
    const enter = 0.90 + 0.10 * easeOutCubic(clamp01(tAct / 0.18));
    const exit = 1 - easeOutCubic(clamp01((tAct - 2.30) / 0.60));
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cx = 540;
    const yNum = 1205;
    const slideY = (1 - exit) * -10;

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';

    ctx.shadowColor = 'rgba(12, 24, 42, 0.62)';
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 4;

    ctx.fillStyle = '#ffffff';
    ctx.font = '800 92px "Bahnschrift", "NotoSansSC", sans-serif';
    ctx.fillText('36° 切入角', cx, yNum + slideY);

    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = 0;
    const barW = 280 * (0.45 + 0.55 * easeOutCubic(clamp01(tAct / 0.35)));
    const grad = ctx.createLinearGradient(cx - barW / 2, 0, cx + barW / 2, 0);
    grad.addColorStop(0, 'rgba(125, 211, 252, 0.0)');
    grad.addColorStop(0.22, 'rgba(125, 211, 252, 0.95)');
    grad.addColorStop(0.78, 'rgba(251, 191, 36, 0.95)');
    grad.addColorStop(1, 'rgba(251, 191, 36, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(cx - barW / 2, yNum + 18 + slideY, barW, 3.5);

    ctx.shadowColor = 'rgba(12, 24, 42, 0.68)';
    ctx.shadowBlur = 12;
    ctx.shadowOffsetY = 2;
    ctx.fillStyle = '#e0f2fe';
    ctx.font = '700 34px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('深腔盲端 · 零撞刀成型', cx, yNum + 76 + slideY);
    ctx.restore();
  }

  // Act 2: Clean axial O' vs O datum plane comparison + mouth chamfer badge
  function drawAct2(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.55));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const pDraw = easeOutCubic(clamp01(actProg / 0.55));
    const showChamfer = smoothstepSimple(0.45, 0.72, actProg);

    ctx.save();
    ctx.globalAlpha = alpha;

    // Frosted floating backdrop strip for crisp vector legibility over bright studio floor
    ctx.beginPath();
    ctx.roundRect(74, 1020, 932, 330, 26);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.66)';
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = 'rgba(186, 230, 253, 0.36)';
    ctx.stroke();

    // Left: Minimal schematic of O' (track center) vs O (sphere center), offset e = 4.0 mm
    const ox = 285;
    const oPrimeX = ox - 72;
    const oy = 1185;

    // Axis line
    ctx.strokeStyle = 'rgba(203, 213, 225, 0.55)';
    ctx.lineWidth = 2;
    ctx.setLineDash([8, 6]);
    ctx.beginPath();
    ctx.moveTo(118, oy);
    ctx.lineTo(432, oy);
    ctx.stroke();
    ctx.setLineDash([]);

    // O' vertical datum plane (correct, emerald/cyan)
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(oPrimeX, oy - 108 * pDraw);
    ctx.lineTo(oPrimeX, oy + 108 * pDraw);
    ctx.stroke();

    // O vertical plane (wrong, coral dashed)
    ctx.strokeStyle = '#fb7185';
    ctx.lineWidth = 2.8;
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    ctx.moveTo(ox, oy - 96 * pDraw);
    ctx.lineTo(ox, oy + 96 * pDraw);
    ctx.stroke();
    ctx.setLineDash([]);

    // Offset arc arrows & e = 4 mm label
    ctx.fillStyle = '#38bdf8';
    ctx.beginPath();
    ctx.arc(oPrimeX, oy, 7, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#fb7185';
    ctx.beginPath();
    ctx.arc(ox, oy, 6, 0, Math.PI * 2);
    ctx.fill();

    // Small arc groove sketch centered at O'
    ctx.strokeStyle = 'rgba(253, 224, 71, 0.88)';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(oPrimeX, oy, 118, -0.58 * Math.PI, -0.42 * Math.PI);
    ctx.stroke();

    // Dimension text on diagram
    ctx.textAlign = 'center';
    ctx.font = '800 26px "Bahnschrift", "NotoSansSC"';
    ctx.fillStyle = '#7dd3fc';
    ctx.fillText("O' 基准", oPrimeX, oy - 122);
    ctx.fillStyle = '#fda4af';
    ctx.fillText('O 球心', ox + 28, oy - 110);
    ctx.fillStyle = '#fef08a';
    ctx.font = '700 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`e = ${ac.track_offset.toFixed(1)} mm`, (oPrimeX + ox) / 2, oy + 36);

    // Right: Crisp numeric callouts
    ctx.textAlign = 'left';
    const rx = 492;
    ctx.fillStyle = '#bae6fd';
    ctx.font = '700 23px "NotoSansSC"';
    ctx.fillText("B-B 截面节圆（基准面 O'）", rx, 1082);

    ctx.fillStyle = '#ffffff';
    ctx.font = '800 54px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`Ø${ac.pcd.toFixed(3)} mm`, rx, 1144);

    ctx.fillStyle = '#fda4af';
    ctx.font = '700 26px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`误选 O 面偏差  +${ac.diff_2rp.toFixed(2)} mm ✗`, rx, 1196);

    if (showChamfer > 0.02) {
      ctx.globalAlpha = alpha * showChamfer;
      ctx.strokeStyle = 'rgba(186, 230, 253, 0.28)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(rx, 1222);
      ctx.lineTo(960, 1222);
      ctx.stroke();

      ctx.fillStyle = '#6ee7b7';
      ctx.font = '700 25px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`开口倒角 ${ac.mouth_chamfer}×${ac.mouth_angle}°  ·  边缘 ${ac.t_edge_deg.toFixed(1)}° ✓`, rx, 1268);
      ctx.fillStyle = '#cbd5e1';
      ctx.font = '600 22px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`理论轮廓误差 ${ac.exact_sim_max_um.toFixed(3)} μm  ·  零过切`, rx, 1310);
    }

    ctx.restore();
  }

  // Act 3: Dramatic β=20° (Ø6.0 collision) -> β=36° (Ø19.0 safe) clearance comparison
  function drawAct3(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.45));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cl20 = extra?.clB20 ?? ac.clearance_b20;
    const cl36 = extra?.clB36 ?? ac.clearance_b36;
    const isSafe = actProg >= 0.50;
    const morphT = easeOutCubic(clamp01((actProg - 0.48) / 0.14));

    const curBeta = isSafe ? 36 : 20;
    const curMinD = cl20.min_diam * (1 - morphT) + cl36.min_diam * morphT;
    const headD = cl36.head_diam; // 18.78 mm

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(74, 1045, 932, 290, 26);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.72)';
    ctx.fill();
    ctx.lineWidth = 2.0;
    ctx.strokeStyle = isSafe ? 'rgba(52, 211, 153, 0.65)' : 'rgba(251, 113, 133, 0.72)';
    ctx.stroke();

    // Top row: Beta tag + Hero Min Diameter
    ctx.fillStyle = isSafe ? '#6ee7b7' : '#fda4af';
    ctx.font = '700 26px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`切入角 β = ${curBeta}°   ·   盲端刀颈允许最窄直径`, 118, 1106);

    ctx.fillStyle = isSafe ? '#34d399' : '#fb7185';
    ctx.font = '900 72px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`Ø${curMinD.toFixed(1)} mm`, 118, 1192);

    ctx.font = '800 32px "NotoSansSC"';
    ctx.textAlign = 'right';
    ctx.fillText(isSafe ? '全行程安全 ✓' : '严重干涉 ✗', 962, 1182);
    ctx.textAlign = 'left';

    // Horizontal gauge bar (0..26 mm) comparing curMinD against headD (18.78 mm)
    const barX = 118;
    const barY = 1236;
    const barW = 844;
    const barH = 30;
    const maxD = 26.0;

    ctx.beginPath();
    ctx.roundRect(barX, barY, barW, barH, 15);
    ctx.fillStyle = 'rgba(226, 232, 240, 0.18)';
    ctx.fill();

    const fillW = Math.max(24, (curMinD / maxD) * barW);
    ctx.beginPath();
    ctx.roundRect(barX, barY, fillW, barH, 15);
    ctx.fillStyle = isSafe ? '#34d399' : '#fb7185';
    ctx.fill();

    // Tool head threshold marker
    const threshX = barX + (headD / maxD) * barW;
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(threshX, barY - 12);
    ctx.lineTo(threshX, barY + barH + 12);
    ctx.stroke();

    ctx.fillStyle = '#fef08a';
    ctx.font = '700 22px "Bahnschrift", "NotoSansSC"';
    ctx.textAlign = 'center';
    ctx.fillText(`刀头 Ø${headD.toFixed(2)} mm`, threshX, barY + barH + 38);
    ctx.textAlign = 'left';

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '600 21px "Bahnschrift", "NotoSansSC"';
    ctx.fillText('0', barX, barY + barH + 38);

    ctx.restore();
  }

  // Act 4: Whisper-light bottom-left telemetry pill
  function drawAct4(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.45));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    ctx.save();
    ctx.globalAlpha = alpha;
    if (actProg < 0.54) {
      const phiDeg = ((extra?.sCur ?? 0) * 180 / Math.PI).toFixed(1);
      const pct = Math.round(clamp01(actProg / 0.50) * 100);
      drawPillTag(ctx, 52, 1326, `刀头摆角 φ = ${phiDeg}°   ·   深腔切削 ${pct}%`, 'rgba(125, 211, 252, 0.58)', '#f0f9ff');
    } else {
      drawPillTag(ctx, 52, 1326, `6 球道错相往复   ·   盲端安全间隙 ✓`, 'rgba(253, 224, 71, 0.62)', '#fef9c3');
    }
    ctx.restore();
  }

  // Act 5: Pure 2D elliptical groove + seated Ø18.256 ball + 8.37 μm -> 0.82 μm morph
  function drawAct5(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.50));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const ev1 = ac.arc1_naive;
    const ev3 = ac.arc3_multi;
    const isPass = actProg >= 0.50;
    const morphT = easeOutCubic(clamp01((actProg - 0.44) / 0.16));

    ctx.save();
    ctx.globalAlpha = alpha;

    // Subtle frosted panel for razor clarity against bright studio floor
    ctx.beginPath();
    ctx.roundRect(74, 985, 932, 345, 26);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.68)';
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = isPass ? 'rgba(52, 211, 153, 0.52)' : 'rgba(251, 191, 36, 0.45)';
    ctx.stroke();

    // Left: Real AC2600i groove section + seated steel ball
    const cx = 295;
    const cy = 1130;
    const scale = 15.6;
    const mapX = (y) => cx + y * scale;
    const mapY = (u) => cy - u * scale;

    // Design groove
    ctx.strokeStyle = 'rgba(125, 211, 252, 0.90)';
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ev3.y.forEach((yv, i) => {
      const sx = mapX(yv);
      const sy = mapY(ev3.u_des[i]);
      if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke();

    // Generated cut groove (amber -> emerald)
    const rCol = Math.round(251 * (1 - morphT) + 52 * morphT);
    const gCol = Math.round(191 * (1 - morphT) + 211 * morphT);
    const bCol = Math.round(36 * (1 - morphT) + 153 * morphT);
    ctx.save();
    ctx.strokeStyle = `rgb(${rCol},${gCol},${bCol})`;
    ctx.lineWidth = 3.6;
    ctx.setLineDash([7, 4]);
    ctx.beginPath();
    ev3.y.forEach((yv, i) => {
      const uVal = ev1.u_gen[i] * (1 - morphT) + ev3.u_gen[i] * morphT;
      const sx = mapX(yv);
      const sy = mapY(uVal);
      if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    });
    ctx.stroke();
    ctx.restore();

    // Seated champagne-gold steel ball + contact angle rays
    const ballCu = ev1.ball_center_u * (1 - morphT) + ev3.ball_center_u * morphT;
    const ballRpx = ev3.ball_r * scale;
    const alphaDeg = ev1.alpha_deg * (1 - morphT) + ev3.alpha_deg * morphT;
    const ar = (alphaDeg * Math.PI) / 180;
    const bx = mapX(0);
    const by = mapY(ballCu);

    ctx.strokeStyle = 'rgba(253, 224, 71, 0.92)';
    ctx.fillStyle = 'rgba(253, 224, 71, 0.12)';
    ctx.lineWidth = 2.5;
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

    // Right: Hero metrics (10x reduction 8.37 -> 0.82 μm)
    const rx = 515;
    const curDev = ev1.max_dev_um * (1 - morphT) + ev3.max_dev_um * morphT;
    const curClr = ev1.clearance * (1 - morphT) + ev3.clearance * morphT;
    const curPcd = ev1.pcd_actual * (1 - morphT) + ev3.pcd_actual * morphT;

    ctx.fillStyle = '#cbd5e1';
    ctx.font = '700 24px "NotoSansSC"';
    ctx.fillText(isPass ? '三段相切圆弧精修（提升 10×）' : '传统单圆弧近似（R 11.664）', rx, 1054);

    ctx.fillStyle = isPass ? '#34d399' : '#fbbf24';
    ctx.font = '900 78px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`${curDev.toFixed(2)} μm`, rx, 1142);

    ctx.fillStyle = isPass ? '#a7f3d0' : '#fde68a';
    ctx.font = '700 32px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`接触角 ${alphaDeg.toFixed(2)}°  ✓`, rx, 1208);

    ctx.fillStyle = '#e2e8f0';
    ctx.font = '600 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`顶隙 ${curClr.toFixed(4)}   ·   PCD ${curPcd.toFixed(4)}`, rx, 1266);

    ctx.restore();
  }

  // Act 6: Crisp 1:1 3-Arc CAD profile vector drawing (R12.324 / R11.526 / R10.915)
  function drawAct6(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.45));
    const exit = 1 - clamp01((t - (act.end - 0.45)) / 0.45);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const m3 = ac.arc3_multi;
    const cx = 330;
    const cy = 1208;
    const scale = 18.0;
    const mapX = (r) => cx + r * scale;
    const mapY = (z) => cy - z * scale;
    const pDraw = easeOutCubic(clamp01(actProg / 0.65));

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(74, 995, 932, 330, 26);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.74)';
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = 'rgba(110, 231, 183, 0.48)';
    ctx.stroke();

    // Axis centerline
    ctx.strokeStyle = 'rgba(251, 113, 133, 0.65)';
    ctx.lineWidth = 1.8;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.moveTo(cx, 1025);
    ctx.lineTo(cx, 1295);
    ctx.stroke();
    ctx.setLineDash([]);

    // Draw real 3-arc profile meridian symmetrically + close flat tip face!
    const pr = m3.prof_r;
    const pz = m3.prof_z;
    const nPts = Math.max(2, Math.floor(pr.length * pDraw));
    const segColors = ['#34d399', '#38bdf8', '#fbbf24'];

    ctx.lineWidth = 4.5;
    for (const sgn of [1, -1]) {
      for (let i = 1; i < nPts; i++) {
        const zVal = pz[i];
        let col = '#34d399';
        if (m3.arcs && m3.arcs.length >= 3) {
          if (zVal < m3.arcs[0].z1) col = segColors[0];
          else if (zVal < m3.arcs[1].z1) col = segColors[1];
          else col = segColors[2];
        }
        ctx.strokeStyle = col;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * pr[i - 1]), mapY(pz[i - 1]));
        ctx.lineTo(mapX(sgn * pr[i]), mapY(pz[i]));
        ctx.stroke();
      }
      // Shank cylinder lead-in
      if (pDraw > 0.08) {
        const rCyl = pr[0];
        ctx.strokeStyle = '#94a3b8';
        ctx.lineWidth = 3.0;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * rCyl), mapY(pz[0] - 3.2));
        ctx.lineTo(mapX(sgn * rCyl), mapY(pz[0]));
        ctx.stroke();
        ctx.lineWidth = 4.5;
      }
    }
    // Close flat tool tip face (r = -tip_r .. +tip_r)
    if (pDraw > 0.85) {
      const tipOp = clamp01((pDraw - 0.85) / 0.15);
      const rTip = pr[pr.length - 1];
      const zTip = pz[pz.length - 1];
      ctx.save();
      ctx.globalAlpha = alpha * tipOp;
      ctx.strokeStyle = '#f8fafc';
      ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.moveTo(mapX(-rTip), mapY(zTip));
      ctx.lineTo(mapX(rTip), mapY(zTip));
      ctx.stroke();
      ctx.fillStyle = '#cbd5e1';
      ctx.font = '700 18px "Bahnschrift", "NotoSansSC"';
      ctx.textAlign = 'center';
      ctx.fillText(`刀尖 Ø${m3.tip_d.toFixed(2)}`, cx, mapY(zTip) - 14);
      ctx.restore();
    }

    // CAD dimension callouts on right
    const rx = 568;
    const dimOp = clamp01((pDraw - 0.18) / 0.42);
    ctx.globalAlpha = alpha * dimOp;

    ctx.fillStyle = '#a7f3d0';
    ctx.font = '700 22px "NotoSansSC"';
    ctx.fillText('三段 G1 相切圆弧 · 1:1 工程图直出', rx, 1054);

    if (m3.arcs && m3.arcs.length >= 3) {
      m3.arcs.forEach((a, idx) => {
        ctx.fillStyle = segColors[idx];
        ctx.font = '800 32px "Bahnschrift", "NotoSansSC"';
        ctx.fillText(`R${idx + 1}  ${a.R.toFixed(3)} mm`, rx, 1106 + idx * 42);
      });
    }

    ctx.fillStyle = '#f1f5f9';
    ctx.font = '700 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`圆柱 Ø${m3.cyl_d.toFixed(3)}   ·   刀尖 Ø${m3.tip_d.toFixed(3)}`, rx, 1246);

    ctx.fillStyle = '#7dd3fc';
    ctx.font = '600 22px "NotoSansSC"';
    ctx.fillText('DXF / 点表 CSV 直连数控磨刀与三坐标检测', rx, 1290);

    ctx.restore();
  }

  function smoothstepSimple(a, b, x) {
    const u = clamp01((x - a) / (b - a));
    return u * u * (3 - 2 * u);
  }

  function render(t, currentAct, actProg, extra) {
    ctx.clearRect(0, 0, 1080, 1920);
    if (!currentAct) return;
    switch (currentAct.id) {
      case 'act1': drawAct1(t, actProg, currentAct); break;
      case 'act2': drawAct2(t, actProg, currentAct); break;
      case 'act3': drawAct3(t, actProg, currentAct, extra); break;
      case 'act4': drawAct4(t, actProg, currentAct, extra); break;
      case 'act5': drawAct5(t, actProg, currentAct); break;
      case 'act6': drawAct6(t, actProg, currentAct); break;
      default: break;
    }
  }

  return { render };
}

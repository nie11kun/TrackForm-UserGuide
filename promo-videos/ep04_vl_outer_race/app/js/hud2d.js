// Douyin-safe pure-vector 2D HUD overlays for Ep 04 EVL12508M Skewed Outer Race.
// ALL cards strictly within x = 48..884px (w = 836px), clearing right icon bar (x >= 905px)!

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
  const ev = curvesData.evl12508m;
  const CARD_X = 48;
  const CARD_W = 836; // right edge = 884px (clears x >= 905px!)

  // Act 1 (0..2.65s): High-contrast Bottoming-Failure Hook synced to Shot 1A
  function drawAct1(t, actProg, act) {
    const tAct = t - act.start;
    if (tAct > 2.65) return;
    const enter = 0.92 + 0.08 * easeOutCubic(clamp01(tAct / 0.14));
    const exit = 1 - easeOutCubic(clamp01((tAct - 2.15) / 0.45));
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const cx = 466;
    const yNum = 1150;
    const slideY = (1 - exit) * -10;

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';

    ctx.beginPath();
    ctx.roundRect(cx - 134, yNum - 126 + slideY, 268, 42, 21);
    ctx.fillStyle = 'rgba(225, 29, 72, 0.90)';
    ctx.fill();
    ctx.fillStyle = '#ffffff';
    ctx.font = '800 22px "NotoSansSC", "Bahnschrift", sans-serif';
    ctx.fillText('⚠  盲端顶底咬死', cx, yNum - 97 + slideY);

    ctx.shadowColor = 'rgba(12, 24, 42, 0.72)';
    ctx.shadowBlur = 16;
    ctx.shadowOffsetY = 4;

    ctx.fillStyle = '#ffffff';
    ctx.font = '900 80px "Bahnschrift", "NotoSansSC", sans-serif';
    ctx.fillText('套用 36° 咬死!', cx, yNum + slideY);

    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = 0;
    const barW = 320 * (0.45 + 0.55 * easeOutCubic(clamp01(tAct / 0.25)));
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
    ctx.fillText(`误差 ${ev.beta36_bad.max_dev_um.toFixed(1)} μm · α 崩至 ${ev.beta36_bad.alpha_deg.toFixed(1)}°`, cx, yNum + 70 + slideY);
    ctx.restore();
  }

  // Act 2: Elliptic Section + 8-Slot ±11° Alternating Skewed Outer Track Geometry Card
  function drawAct2(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.35));
    const exit = 1 - clamp01((t - (act.end - 0.30)) / 0.30);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const pDraw = easeOutCubic(clamp01(actProg / 0.50));
    const b36 = ev.beta36_bad;

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(CARD_X, 1020, CARD_W, 290, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.74)';
    ctx.fill();
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = 'rgba(186, 230, 253, 0.42)';
    ctx.stroke();

    // Left: Mini schematic showing elliptic groove + ±11° skew axis
    const sx = 204;
    const sy = 1172;
    ctx.strokeStyle = 'rgba(203, 213, 225, 0.35)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath(); ctx.moveTo(sx - 96, sy); ctx.lineTo(sx + 96, sy); ctx.stroke();
    ctx.setLineDash([]);

    // Elliptic cross-section arc
    ctx.strokeStyle = '#38bdf8';
    ctx.lineWidth = 3.8;
    ctx.beginPath();
    ctx.ellipse(sx, sy + 18, 66, 56, 0, Math.PI * 1.12, Math.PI * 1.88 + (1 - pDraw) * 0);
    ctx.stroke();

    // Steel ball silhouette inside groove
    ctx.strokeStyle = '#fbbf24';
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.arc(sx, sy + 12, 42, 0, Math.PI * 2);
    ctx.stroke();

    // ±11° diagonal skew lines
    ctx.strokeStyle = '#a7f3d0';
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(sx - 80, sy - 64);
    ctx.lineTo(sx + 80, sy - 34);
    ctx.stroke();

    ctx.textAlign = 'center';
    ctx.fillStyle = '#a7f3d0';
    ctx.font = '800 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`γ = ±${ev.skew_angle.toFixed(0)}° × ${ev.n_tracks} 槽`, sx, sy - 82);
    ctx.fillStyle = '#fde68a';
    ctx.font = '700 20px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`Dw Ø${ev.ball_d.toFixed(2)}`, sx, sy + 106);

    // Right: Key specs + progressive sub-shot highlights (0..0.33 overhang -> 0.33..0.67 truncation -> 0.67..1.00 alpha drop)
    const stage = actProg < 0.33 ? 0 : (actProg < 0.67 ? 1 : 2);
    ctx.textAlign = 'left';
    const rx = 342;
    ctx.fillStyle = '#bae6fd';
    ctx.font = '700 22px "NotoSansSC"';
    ctx.fillText('EVL12508M · 椭圆法向截面（给定顶隙）', rx, 1072);

    ctx.fillStyle = stage === 0 ? '#7dd3fc' : '#ffffff';
    ctx.font = '800 44px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`PCD Ø${ev.pcd.toFixed(1)} · 悬伸 ${ev.gauge_length.toFixed(0)}mm`, rx, 1128);

    ctx.fillStyle = stage === 0 ? '#e0f2fe' : '#cbd5e1';
    ctx.font = '700 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`a = ${ev.ellipse_a.toFixed(3)}   b = ${ev.ellipse_b.toFixed(3)}   顶隙 ${ev.clearance_nom.toFixed(4)}`, rx, 1172);

    ctx.strokeStyle = 'rgba(186, 230, 253, 0.25)';
    ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.moveTo(rx, 1198); ctx.lineTo(CARD_X + CARD_W - 28, 1198); ctx.stroke();

    if (stage === 1) {
      ctx.fillStyle = 'rgba(244, 63, 94, 0.22)';
      ctx.beginPath(); ctx.roundRect(rx - 10, 1212, 464, 34, 8); ctx.fill();
    } else if (stage === 2) {
      ctx.fillStyle = 'rgba(245, 158, 11, 0.24)';
      ctx.beginPath(); ctx.roundRect(rx - 10, 1250, 396, 34, 8); ctx.fill();
    }

    ctx.fillStyle = stage === 1 ? '#ffffff' : '#fda4af';
    ctx.font = '800 24px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`套用 β=36° 理论刃 ${b36.z_theo_max.toFixed(2)}→${b36.z_cut.toFixed(1)}mm 硬截平 ✗`, rx, 1238);
    ctx.fillStyle = stage === 2 ? '#fef08a' : '#fbbf24';
    ctx.font = stage === 2 ? '800 23px "Bahnschrift", "NotoSansSC"' : '700 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`接触角崩跌：40.0° → ${b36.alpha_deg.toFixed(1)}°`, rx, 1276);

    ctx.restore();
  }

  // Act 3: Red/Green Dual-State Card (β=36° bottoming vs β=20° 74mm neck-clearance curve)
  function drawAct3(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.30));
    const exit = 1 - clamp01((t - (act.end - 0.28)) / 0.28);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const isSafe = actProg >= 0.46;
    const b36 = ev.beta36_bad;
    const cl20 = extra?.clB20 ?? ev.clearance_b20;

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(CARD_X, 1020, CARD_W, 290, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.78)';
    ctx.fill();
    ctx.lineWidth = 2.0;
    ctx.strokeStyle = isSafe ? 'rgba(52, 211, 153, 0.75)' : 'rgba(251, 113, 133, 0.80)';
    ctx.stroke();

    if (!isSafe) {
      // RED STATE: β=36° bottoming schematic + failure stats
      const gx = 200;
      const gy = 1170;
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 3.2;
      ctx.beginPath();
      ctx.arc(gx, gy - 12, 62, Math.PI * 0.22, Math.PI * 0.78);
      ctx.stroke();

      // Truncated wrong profile (too shallow / flat bottom)
      ctx.strokeStyle = '#fb7185';
      ctx.lineWidth = 3.8;
      ctx.beginPath();
      ctx.moveTo(gx - 54, gy + 12);
      ctx.quadraticCurveTo(gx, gy + 58, gx + 54, gy + 12);
      ctx.stroke();

      // Bottomed ball kissing the bottom directly
      ctx.fillStyle = 'rgba(251, 191, 36, 0.24)';
      ctx.strokeStyle = '#fbbf24';
      ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.arc(gx, gy + 4, 42, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

      // Red alert dot at bottom contact
      ctx.fillStyle = '#f43f5e';
      ctx.beginPath(); ctx.arc(gx, gy + 46, 6.5, 0, Math.PI * 2); ctx.fill();

      ctx.textAlign = 'left';
      const rx = 312;
      ctx.fillStyle = '#fda4af';
      ctx.font = '700 23px "NotoSansSC"';
      ctx.fillText('错误方案 · β = 36°（刀尖被硬截平）', rx, 1072);

      ctx.fillStyle = '#fb7185';
      ctx.font = '900 60px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`${b36.max_dev_um.toFixed(1)} μm ✗`, rx, 1142);

      ctx.fillStyle = '#fecdd3';
      ctx.font = '700 24px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`接触角 ${b36.alpha_deg.toFixed(2)}°  ·  跨距 ${b36.span.toFixed(3)} mm`, rx, 1196);
      ctx.fillText(`顶隙 ${b36.clearance.toFixed(4)} mm (顶底咬死)`, rx, 1236);
      ctx.fillText(`实测 PCD Ø${b36.pcd_actual.toFixed(3)} (${b36.shift_um > 0 ? '-' : '+'}${Math.abs(b36.shift_um * 2).toFixed(0)} μm)`, rx, 1276);
    } else {
      // GREEN STATE: β=20° 74mm neck-clearance curve (allowable diam rises Ø19 → Ø50 mm!)
      const pProg = easeOutCubic(clamp01((actProg - 0.46) / 0.40));
      const x0 = CARD_X + 46;
      const y0 = 1266;
      const pw = 360;
      const ph = 152;

      ctx.strokeStyle = 'rgba(203, 213, 225, 0.35)';
      ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(x0, y0 - ph); ctx.lineTo(x0, y0); ctx.lineTo(x0 + pw, y0); ctx.stroke();

      // Head-diameter threshold line (Ø18.98 mm)
      const mapX = (w) => x0 + (Math.min(74, Math.max(0, w)) / 74) * pw;
      const mapY = (d) => y0 - ((Math.min(56, Math.max(8, d)) - 8) / 48) * ph;

      const yThresh = mapY(cl20.head_diam);
      ctx.strokeStyle = '#fde047';
      ctx.lineWidth = 2.0;
      ctx.setLineDash([6, 4]);
      ctx.beginPath(); ctx.moveTo(x0, yThresh); ctx.lineTo(x0 + pw, yThresh); ctx.stroke();
      ctx.setLineDash([]);

      const cw = cl20.curve_w;
      const cd = cl20.curve_diam;
      const nPts = Math.max(2, Math.floor(cw.length * pProg));
      ctx.strokeStyle = '#34d399';
      ctx.lineWidth = 4.0;
      ctx.beginPath();
      for (let i = 0; i < nPts; i++) {
        const px = mapX(cw[i]);
        const py = mapY(cd[i]);
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();

      ctx.fillStyle = '#fef08a';
      ctx.font = '700 18px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`刀头 Ø${cl20.head_diam.toFixed(2)}`, x0 + 6, yThresh + 24);
      ctx.fillStyle = '#cbd5e1';
      ctx.fillText('0', x0 - 4, y0 + 22);
      ctx.fillText('74mm 悬伸', x0 + pw - 74, y0 + 22);
      ctx.fillStyle = '#6ee7b7';
      ctx.fillText('Ø50mm', x0 + pw - 58, mapY(50) - 8);

      const rx = 486;
      ctx.fillStyle = '#6ee7b7';
      ctx.font = '700 23px "NotoSansSC"';
      ctx.fillText('正解方案 · 切回 β = 20°', rx, 1076);

      ctx.fillStyle = '#34d399';
      ctx.font = '900 58px "Bahnschrift", "NotoSansSC"';
      ctx.fillText('零截断 ✓', rx, 1146);

      ctx.fillStyle = '#e2e8f0';
      ctx.font = '700 23px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`刃高 ${ev.beta20_arc1.z_tip.toFixed(2)} < ${ev.tip_z_limit.toFixed(1)} mm`, rx, 1196);
      ctx.fillStyle = '#a7f3d0';
      ctx.fillText(`刀颈最小 Ø${cl20.min_diam.toFixed(2)} mm`, rx, 1236);
      ctx.fillText('74 mm 深腔零撞腔 ✓', rx, 1276);
    }

    ctx.restore();
  }

  // Act 4: Dedicated Standalone Single-Arc Form Cutter CAD Blueprint + 116× Error Drop Card
  function drawAct4(t, actProg, act) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.35));
    const exit = 1 - clamp01((t - (act.end - 0.30)) / 0.30);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    const a1 = ev.beta20_arc1;
    const b36 = ev.beta36_bad;
    const isPass = actProg >= 0.50;
    const morphT = easeOutCubic(clamp01((actProg - 0.44) / 0.18));
    const pDraw = easeOutCubic(clamp01(actProg / 0.52));

    ctx.save();
    ctx.globalAlpha = alpha;

    ctx.beginPath();
    ctx.roundRect(CARD_X, 995, CARD_W, 315, 24);
    ctx.fillStyle = 'rgba(15, 28, 46, 0.80)';
    ctx.fill();
    ctx.lineWidth = 1.8;
    ctx.strokeStyle = isPass ? 'rgba(52, 211, 153, 0.65)' : 'rgba(125, 211, 252, 0.48)';
    ctx.stroke();

    // Left: 1:1 Single-Arc Cutter CAD Profile (matches 3D cutter & emerald ribs directly above!)
    const cx = 236;
    const cy = 1172;
    const scale = 14.5;
    const mapX = (r) => cx + r * scale;
    const mapY = (z) => cy - z * scale;

    // Axis centerline
    ctx.strokeStyle = 'rgba(251, 113, 133, 0.65)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath(); ctx.moveTo(cx, 1028); ctx.lineTo(cx, 1280); ctx.stroke();
    ctx.setLineDash([]);

    const pr = a1.prof_r;
    const pz = a1.prof_z;
    const nPts = Math.max(2, Math.floor(pr.length * pDraw));

    ctx.lineWidth = 4.5;
    for (const sgn of [1, -1]) {
      ctx.strokeStyle = '#34d399';
      ctx.beginPath();
      for (let i = 0; i < nPts; i++) {
        const px = mapX(sgn * pr[i]);
        const py = mapY(pz[i]);
        if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.stroke();

      if (pDraw > 0.08) {
        ctx.strokeStyle = '#94a3b8';
        ctx.lineWidth = 2.8;
        ctx.beginPath();
        ctx.moveTo(mapX(sgn * pr[0]), mapY(pz[0] - 4.0));
        ctx.lineTo(mapX(sgn * pr[0]), mapY(pz[0]));
        ctx.stroke();
        ctx.lineWidth = 4.5;
      }
    }

    // Cyan tangent joint marker & crisp white flat tip face
    if (pDraw > 0.80) {
      const rTip = pr[pr.length - 1];
      const zTip = pz[pz.length - 1];
      ctx.strokeStyle = '#f8fafc';
      ctx.lineWidth = 3.6;
      ctx.beginPath();
      ctx.moveTo(mapX(-rTip), mapY(zTip));
      ctx.lineTo(mapX(rTip), mapY(zTip));
      ctx.stroke();

      // Dimension callouts
      ctx.fillStyle = '#e2e8f0';
      ctx.font = '700 18px "Bahnschrift", "NotoSansSC"';
      ctx.textAlign = 'center';
      ctx.fillText(`刀尖 Ø${a1.tip_d.toFixed(2)}`, cx, mapY(zTip) - 12);
      ctx.fillStyle = '#38bdf8';
      ctx.fillText(`圆柱 Ø${a1.cyl_d.toFixed(2)}`, cx, 1266);
      ctx.textAlign = 'left';
    }

    // Right: Single-Arc R15.569 + Hero 116× Error Drop (174.7 -> 1.51 μm)
    const rx = 434;
    const curDev = b36.max_dev_um * (1 - morphT) + a1.max_dev_um * morphT;

    ctx.fillStyle = isPass ? '#6ee7b7' : '#cbd5e1';
    ctx.font = '700 22px "NotoSansSC"';
    ctx.fillText(isPass ? `单圆弧一把搞定 · 精度提升 ${ev.improvement_ratio}×` : 'β = 36° 截断刀尖误差', rx, 1044);

    ctx.fillStyle = isPass ? '#34d399' : '#fb7185';
    ctx.font = '900 66px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`${curDev.toFixed(2)} μm`, rx, 1118);

    ctx.fillStyle = '#34d399';
    ctx.font = '800 32px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`R = ${a1.R.toFixed(3)} mm`, rx, 1172);

    ctx.fillStyle = '#e2e8f0';
    ctx.font = '700 22px "Bahnschrift", "NotoSansSC"';
    ctx.fillText(`圆柱 Ø${a1.cyl_d.toFixed(3)}  ·  刀尖 Ø${a1.tip_d.toFixed(3)}`, rx, 1214);
    ctx.fillStyle = '#a7f3d0';
    ctx.fillText(`刃高 ${a1.z_tip.toFixed(3)} mm  ·  零截断 ✓`, rx, 1250);

    ctx.fillStyle = '#7dd3fc';
    ctx.font = '600 20px "NotoSansSC"';
    ctx.fillText('1:1 真实计算刃口 · 免复杂多段修磨', rx, 1286);

    ctx.restore();
  }

  // Act 5: Oblique cutting telemetry -> 4-item seated-ball verification strip
  function drawAct5(t, actProg, act, extra) {
    const enter = easeOutCubic(clamp01((t - act.start) / 0.30));
    const exit = 1 - clamp01((t - (act.end - 0.25)) / 0.25);
    const alpha = enter * exit;
    if (alpha <= 0.01) return;

    ctx.save();
    ctx.globalAlpha = alpha;
    if (actProg < 0.40) {
      const sVal = (extra?.sCur ?? 0).toFixed(1);
      const pct = Math.round(clamp01(actProg / 0.38) * 100);
      drawPillTag(ctx, CARD_X, 1288, `11° 斜槽行程 s = ${sVal} mm  ·  切削 ${pct}%`, 'rgba(125, 211, 252, 0.62)', '#f0f9ff');
    } else {
      const a1 = ev.beta20_arc1;
      ctx.beginPath();
      ctx.roundRect(CARD_X, 1196, CARD_W, 114, 22);
      ctx.fillStyle = 'rgba(15, 28, 46, 0.80)';
      ctx.fill();
      ctx.lineWidth = 1.6;
      ctx.strokeStyle = 'rgba(52, 211, 153, 0.65)';
      ctx.stroke();

      ctx.fillStyle = '#6ee7b7';
      ctx.font = '800 30px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`α ${a1.alpha_deg.toFixed(2)}° ✓   ·   跨距 ${a1.span.toFixed(3)} mm ✓`, CARD_X + 34, 1244);

      ctx.fillStyle = '#bae6fd';
      ctx.font = '600 22px "Bahnschrift", "NotoSansSC"';
      ctx.fillText(`顶隙 ${a1.clearance.toFixed(4)} mm ✓   ·   PCD Ø${a1.pcd_actual.toFixed(4)} mm ✓   ·   四项达标`, CARD_X + 34, 1286);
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
    drawPillTag(ctx, CARD_X, 1278, 'DXF / 刀廓点表 / Table 1 一键导出 · 直连数控磨削', 'rgba(110, 231, 183, 0.65)', '#a7f3d0');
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

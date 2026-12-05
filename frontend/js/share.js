/**
 * Social Sharing & Viral Growth Studio (Canvas 2D High-DPI Exporter)
 * Supports:
 * 1. Victory/Defeat Report Poster (with real scannable QR code)
 * 2. Standalone Quote Cards (Square 1:1 / Vertical 9:16 / Landscape 16:9)
 * 3. Multi-Panel Anime Conversation Comic
 * 4. Selectable Conversation Long Image
 * 5. Privacy Redaction Toggle & Valid Challenge Link Generation
 */

import { drawQrToCanvas } from "./qrcode.js";

function loadImage(src) {
  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function redactText(text, redact, customNames = []) {
  if (!redact || !text) return text || "";
  let out = String(text);
  // Mask phone/email/company-like identifiers & custom names
  out = out.replace(/1[3-9]\d{9}/g, "138****0000");
  out = out.replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, "***@***.com");
  for (const name of customNames) {
    if (name && name.length >= 2) {
      out = out.split(name).join("[某虚构角色]");
    }
  }
  return out;
}

function wrapLines(ctx, text, maxWidth, maxLines = 10) {
  const lines = [];
  let cur = "";
  for (const ch of String(text || "")) {
    if (ch === "\n") {
      lines.push(cur);
      cur = "";
      continue;
    }
    const test = cur + ch;
    if (ctx.measureText(test).width > maxWidth && cur.length > 0) {
      lines.push(cur);
      cur = ch;
      if (lines.length >= maxLines - 1) break;
    } else {
      cur = test;
    }
  }
  if (cur) lines.push(cur);
  if (lines.length > maxLines) {
    lines.length = maxLines;
    lines[maxLines - 1] = lines[maxLines - 1].slice(0, -1) + "…";
  }
  return lines;
}

function drawRoundedRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

export function buildChallengeLink(scenarioId, difficulty, rank, rounds) {
  // Custom characters remain private; challenge links always reference a valid built-in scenario
  const validScenario = scenarioId.startsWith("custom:") ? "salary" : scenarioId;
  const url = new URL(window.location.origin + "/");
  url.searchParams.set("challenge", validScenario);
  url.searchParams.set("difficulty", difficulty || "normal");
  if (rank) url.searchParams.set("rank", rank);
  if (rounds) url.searchParams.set("rounds", String(rounds));
  return url.toString();
}

export function buildChallengeShareText(session, scenario, redact = false) {
  const oppName = redact && scenario.is_custom ? "神秘职场对手" : scenario.opponent.nickname;
  const link = buildChallengeLink(session.scenario_id, session.difficulty, session.rank, session.current_round);
  if (session.status === "VICTORY") {
    return `我在《职场反杀局》仅用 ${session.current_round} 回合打崩了「${oppName}」，拿下 ${session.rank} 级战绩（对手破防 ${session.breakdown_meter}%）！你敢来挑战吗？👉 ${link}`;
  }
  return `我在《职场反杀局》硬刚「${oppName}」撑了 ${session.current_round} 回合，差点完成反杀！谁能替我赢下这一局？👉 ${link}`;
}

/** 1. Victory / Defeat Report Poster (900 x 1360) */
export async function renderVictoryPoster(canvas, { session, scenario, playerName, redact }) {
  const W = 900;
  const H = 1360;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  const customNames = scenario.is_custom ? [scenario.opponent.name, playerName] : [playerName];
  const bgImg = await loadImage(scenario.background);
  const charExpr = session.status === "VICTORY" ? "defeated" : "confident";
  const charImg = await loadImage(`${scenario.opponent.avatar_prefix}_${charExpr}.png`);

  // Background
  ctx.fillStyle = "#090c16";
  ctx.fillRect(0, 0, W, H);
  if (bgImg) {
    ctx.save();
    ctx.globalAlpha = 0.34;
    const scale = Math.max(W / bgImg.width, 620 / bgImg.height);
    const dw = bgImg.width * scale;
    const dh = bgImg.height * scale;
    ctx.drawImage(bgImg, (W - dw) / 2, 0, dw, dh);
    ctx.restore();
  }

  const grad = ctx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, "rgba(9,12,22,0.45)");
  grad.addColorStop(0.42, "rgba(11,15,28,0.88)");
  grad.addColorStop(1, "#070912");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  // Top Header Strip
  ctx.fillStyle = scenario.theme_color || "#f59e0b";
  ctx.fillRect(0, 0, W, 10);

  ctx.fillStyle = "#fde68a";
  ctx.font = "900 22px 'PingFang SC', sans-serif";
  ctx.fillText("职场反杀局 · WORKPLACE COUNTERATTACK", 48, 62);

  ctx.fillStyle = "rgba(255,255,255,0.65)";
  ctx.font = "700 18px 'PingFang SC', sans-serif";
  ctx.fillText(scenario.code || "BATTLE REPORT", 48, 92);

  // Character Artwork on Right
  if (charImg) {
    const targetH = 540;
    const targetW = (charImg.width / charImg.height) * targetH;
    ctx.save();
    ctx.shadowColor = "rgba(0,0,0,0.65)";
    ctx.shadowBlur = 24;
    ctx.drawImage(charImg, W - targetW - 24, 58, targetW, targetH);
    ctx.restore();
  }

  // Left Title + Rank Medal
  const titleText = redact && scenario.is_custom ? "自定义职场对决" : scenario.title;
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 50px 'PingFang SC', sans-serif";
  ctx.fillText(titleText, 48, 178);

  const oppDisp = redact && scenario.is_custom ? "神秘对手" : scenario.opponent.nickname;
  ctx.fillStyle = "#cbd5e1";
  ctx.font = "700 22px 'PingFang SC', sans-serif";
  ctx.fillText(`对手：${oppDisp}`, 48, 220);

  // Outcome Stamp
  const isWin = session.status === "VICTORY";
  ctx.save();
  drawRoundedRect(ctx, 48, 250, 220, 56, 12);
  ctx.fillStyle = isWin ? "rgba(16, 185, 129, 0.25)" : "rgba(244, 63, 94, 0.25)";
  ctx.fill();
  ctx.lineWidth = 2.5;
  ctx.strokeStyle = isWin ? "#34d399" : "#fb7185";
  ctx.stroke();
  ctx.fillStyle = isWin ? "#6ee7b7" : "#fda4af";
  ctx.font = "900 26px 'PingFang SC', sans-serif";
  ctx.fillText(isWin ? "反杀胜利 VICTORY" : "惜败收场 DEFEAT", 66, 288);
  ctx.restore();

  // Giant Rank Medal
  ctx.save();
  drawRoundedRect(ctx, 48, 336, 152, 152, 26);
  const rGrad = ctx.createLinearGradient(48, 336, 200, 488);
  rGrad.addColorStop(0, isWin ? "#f59e0b" : "#64748b");
  rGrad.addColorStop(1, isWin ? "#f43f5e" : "#334155");
  ctx.fillStyle = rGrad;
  ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 94px 'PingFang SC', sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(session.rank || "B", 124, 444);
  ctx.restore();

  // Player Name
  const safePlayer = redact ? "匿名反杀选手" : playerName || "职场挑战者";
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 18px 'PingFang SC', sans-serif";
  ctx.fillText("挑战者", 224, 386);
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 28px 'PingFang SC', sans-serif";
  ctx.fillText(safePlayer, 224, 424);
  ctx.fillStyle = "#fde68a";
  ctx.font = "700 19px 'PingFang SC', sans-serif";
  ctx.fillText(`难度：${session.difficulty.toUpperCase()} · ${session.current_round} 回合`, 224, 464);

  // 4 Key Stats Grid
  const stats = [
    { k: "对手破防度", v: `${session.breakdown_meter}%`, c: "#fb7185" },
    { k: "玩家压力值", v: `${session.stress_meter}%`, c: "#38bdf8" },
    { k: scenario.objective.label, v: `${session.objective_value}${scenario.objective.unit}`, c: "#34d399" },
    { k: "高光暴击数", v: `${session.meta?.critical_hits || 0} 次`, c: "#fbbf24" },
  ];
  const gy = 550;
  stats.forEach((st, i) => {
    const sx = 48 + i * 204;
    drawRoundedRect(ctx, sx, gy, 190, 108, 16);
    ctx.fillStyle = "rgba(255,255,255,0.06)";
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.14)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.fillStyle = "#94a3b8";
    ctx.font = "700 17px 'PingFang SC', sans-serif";
    ctx.fillText(st.k, sx + 18, gy + 38);
    ctx.fillStyle = st.c;
    ctx.font = "900 32px 'PingFang SC', sans-serif";
    ctx.fillText(st.v, sx + 18, gy + 84);
  });

  // Best Dialogue Response Quote Card
  const bestText = redactText(
    session.meta?.best_turn?.text || "用数据说话，用边界护航，绝不为无理画饼买单！",
    redact,
    customNames
  );
  drawRoundedRect(ctx, 48, 690, W - 96, 210, 20);
  ctx.fillStyle = "rgba(245, 158, 11, 0.11)";
  ctx.fill();
  ctx.strokeStyle = "rgba(245, 158, 11, 0.45)";
  ctx.lineWidth = 2;
  ctx.stroke();

  ctx.fillStyle = "#fde68a";
  ctx.font = "800 20px 'PingFang SC', sans-serif";
  ctx.fillText("★ 本局最佳反杀金句", 76, 732);

  ctx.fillStyle = "#ffffff";
  ctx.font = "700 25px 'PingFang SC', sans-serif";
  const qLines = wrapLines(ctx, `“${bestText}”`, W - 156, 4);
  qLines.forEach((line, idx) => {
    ctx.fillText(line, 76, 778 + idx * 36);
  });

  // AI Commentary Box
  const comment = redactText(session.ai_commentary || "精彩绝伦的职场博弈！", redact, customNames);
  drawRoundedRect(ctx, 48, 926, W - 96, 156, 18);
  ctx.fillStyle = "rgba(255, 255, 255, 0.05)";
  ctx.fill();
  ctx.fillStyle = "#7dd3fc";
  ctx.font = "800 18px 'PingFang SC', sans-serif";
  ctx.fillText("AI 战局总评", 74, 964);
  ctx.fillStyle = "#e2e8f0";
  ctx.font = "600 21px 'PingFang SC', sans-serif";
  const cLines = wrapLines(ctx, comment, W - 148, 3);
  cLines.forEach((line, idx) => {
    ctx.fillText(line, 74, 1002 + idx * 32);
  });

  // Footer with REAL SCANNABLE QR CODE
  const challengeUrl = buildChallengeLink(
    session.scenario_id,
    session.difficulty,
    session.rank,
    session.current_round
  );
  drawRoundedRect(ctx, 48, 1114, W - 96, 198, 20);
  ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
  ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,0.16)";
  ctx.stroke();

  drawQrToCanvas(ctx, challengeUrl, 74, 1134, 158, "#0f172a", "#ffffff");

  ctx.fillStyle = "#ffffff";
  ctx.font = "900 28px 'PingFang SC', sans-serif";
  ctx.fillText("扫码迎战同款职场修罗场", 262, 1180);
  ctx.fillStyle = "#cbd5e1";
  ctx.font = "600 19px 'PingFang SC', sans-serif";
  ctx.fillText("独立 AI 策略互动视觉小说 · PAYATHON 2026", 262, 1218);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "500 15px monospace";
  const shortUrl = challengeUrl.length > 52 ? challengeUrl.slice(0, 52) + "…" : challengeUrl;
  ctx.fillText(shortUrl, 262, 1256);
  ctx.fillStyle = "#64748b";
  ctx.font = "600 15px 'PingFang SC', sans-serif";
  ctx.fillText("虚构娱乐情景模拟 · 隐私安全保护已启用", 262, 1288);
}

/** 2. Standalone Quote Cards (Square 1080x1080 | Vertical 1080x1920 | Landscape 1600x900) */
export async function renderQuoteCard(canvas, { session, scenario, quoteText, format = "square", playerName, redact }) {
  const dims = {
    square: [1080, 1080],
    vertical: [1080, 1920],
    landscape: [1600, 900],
  }[format] || [1080, 1080];
  const [W, H] = dims;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  const customNames = scenario.is_custom ? [scenario.opponent.name, playerName] : [playerName];
  const safeQuote = redactText(quoteText, redact, customNames);
  const bgImg = await loadImage(scenario.background);
  const charImg = await loadImage(`${scenario.opponent.avatar_prefix}_shocked.png`);

  ctx.fillStyle = "#080b14";
  ctx.fillRect(0, 0, W, H);
  if (bgImg) {
    ctx.save();
    ctx.globalAlpha = 0.25;
    const sc = Math.max(W / bgImg.width, H / bgImg.height);
    ctx.drawImage(bgImg, (W - bgImg.width * sc) / 2, (H - bgImg.height * sc) / 2, bgImg.width * sc, bgImg.height * sc);
    ctx.restore();
  }

  // Stylized diagonal accent band
  ctx.save();
  const g = ctx.createLinearGradient(0, 0, W, H);
  g.addColorStop(0, "rgba(245, 158, 11, 0.22)");
  g.addColorStop(0.5, "rgba(9, 12, 24, 0.88)");
  g.addColorStop(1, "rgba(244, 63, 94, 0.22)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  ctx.restore();

  if (charImg) {
    ctx.save();
    ctx.globalAlpha = format === "landscape" ? 0.92 : 0.32;
    const th = format === "landscape" ? H * 0.92 : H * 0.56;
    const tw = (charImg.width / charImg.height) * th;
    ctx.drawImage(charImg, W - tw - 24, H - th, tw, th);
    ctx.restore();
  }

  const pad = format === "landscape" ? 80 : 76;
  const textAreaW = format === "landscape" ? W * 0.56 : W - pad * 2;

  // Big decorative quotation mark
  ctx.fillStyle = scenario.theme_color || "#f59e0b";
  ctx.font = "900 130px Georgia, serif";
  ctx.fillText("“", pad - 14, format === "vertical" ? 360 : 210);

  // Quote body
  const fontSize = format === "vertical" ? 48 : format === "landscape" ? 42 : 44;
  ctx.fillStyle = "#ffffff";
  ctx.font = `900 ${fontSize}px 'PingFang SC', sans-serif`;
  const lines = wrapLines(ctx, safeQuote, textAreaW, 7);
  const startY = format === "vertical" ? 460 : 285;
  lines.forEach((line, idx) => {
    ctx.fillText(line, pad, startY + idx * (fontSize * 1.48));
  });

  // Attribution + QR
  const footY = H - 210;
  ctx.fillStyle = "#fde68a";
  ctx.font = "800 28px 'PingFang SC', sans-serif";
  ctx.fillText(`—— ${redact ? "职场反杀玩家" : playerName || "职场挑战者"}`, pad, footY);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "700 22px 'PingFang SC', sans-serif";
  ctx.fillText(`出自《职场反杀局》· ${redact && scenario.is_custom ? "自定义剧本" : scenario.title}`, pad, footY + 42);

  const challengeUrl = buildChallengeLink(session.scenario_id, session.difficulty, session.rank, session.current_round);
  drawQrToCanvas(ctx, challengeUrl, pad, footY + 66, 112, "#0f172a", "#ffffff");
  ctx.fillStyle = "#cbd5e1";
  ctx.font = "700 20px 'PingFang SC', sans-serif";
  ctx.fillText("扫码体验高情商反杀对局", pad + 132, footY + 132);
}

/** 3. Multi-Panel Anime Conversation Comic (960 x 1440) */
export async function renderConversationComic(canvas, { session, scenario, turns, playerName, redact }) {
  const W = 960;
  const H = 1440;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  const customNames = scenario.is_custom ? [scenario.opponent.name, playerName] : [playerName];
  // Pick up to 4 dramatic beats (pairs of player/opponent or highlights)
  const dialogueTurns = turns.filter((t) => t.speaker !== "system");
  const selected = [];
  if (dialogueTurns.length <= 4) {
    selected.push(...dialogueTurns);
  } else {
    selected.push(dialogueTurns[0]);
    // Include highest quality exchange + finale
    let bestIdx = 1;
    let bestQ = -1;
    dialogueTurns.forEach((t, i) => {
      const q = t.evaluation?.argument_quality ?? -1;
      if (q > bestQ && i > 0) {
        bestQ = q;
        bestIdx = i;
      }
    });
    if (bestIdx > 1) selected.push(dialogueTurns[bestIdx - 1]);
    selected.push(dialogueTurns[bestIdx]);
    if (selected.length < 4) selected.push(dialogueTurns[dialogueTurns.length - 1]);
  }
  const panels = selected.slice(0, 4);

  // Manga page parchment/dark comic grid background
  ctx.fillStyle = "#0e1322";
  ctx.fillRect(0, 0, W, H);

  // Comic Masthead
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(36, 30, W - 72, 76);
  ctx.fillStyle = "#090c16";
  ctx.font = "900 38px 'PingFang SC', sans-serif";
  ctx.fillText(`职场反杀四格剧场 · ${redact && scenario.is_custom ? "自定义对决" : scenario.title}`, 58, 82);

  const bgImg = await loadImage(scenario.background);
  const panelH = 294;
  const gap = 22;

  for (let i = 0; i < panels.length; i++) {
    const turn = panels[i];
    const py = 128 + i * (panelH + gap);
    const px = 36;
    const pw = W - 72;

    ctx.save();
    // Clip to manga panel box
    ctx.beginPath();
    ctx.rect(px, py, pw, panelH);
    ctx.clip();

    // Panel backdrop
    ctx.fillStyle = turn.speaker === "player" ? "#172554" : "#1f1229";
    ctx.fillRect(px, py, pw, panelH);
    if (bgImg) {
      ctx.globalAlpha = 0.35;
      ctx.drawImage(bgImg, px, py - 40, pw, panelH + 80);
      ctx.globalAlpha = 1;
    }

    // Manga speed lines for critical / shock moments
    const isCrit = turn.evaluation?.is_critical_hit || turn.emotion === "shocked" || turn.emotion === "defeated";
    if (isCrit) {
      ctx.strokeStyle = "rgba(255,255,255,0.18)";
      ctx.lineWidth = 2;
      for (let a = 0; a < 28; a++) {
        const ang = (a / 28) * Math.PI * 2;
        ctx.beginPath();
        ctx.moveTo(px + pw * 0.72 + Math.cos(ang) * 90, py + panelH * 0.5 + Math.sin(ang) * 90);
        ctx.lineTo(px + pw * 0.72 + Math.cos(ang) * 520, py + panelH * 0.5 + Math.sin(ang) * 520);
        ctx.stroke();
      }
    }

    // Opponent sprite on right for opponent panels (or darkened reaction on player panels)
    const expr = turn.emotion || (turn.speaker === "player" ? "shocked" : "confident");
    const cImg = await loadImage(`${scenario.opponent.avatar_prefix}_${expr}.png`);
    if (cImg) {
      const ch = panelH * 1.48;
      const cw = (cImg.width / cImg.height) * ch;
      ctx.save();
      if (turn.speaker === "player") ctx.globalAlpha = 0.55;
      ctx.drawImage(cImg, px + pw - cw - 12, py + 8, cw, ch);
      ctx.restore();
    }

    // Speech Bubble
    const bx = px + 24;
    const by = py + 24;
    const bw = pw - 330;
    const bh = panelH - 52;
    drawRoundedRect(ctx, bx, by, bw, bh, 22);
    ctx.fillStyle = turn.speaker === "player" ? "#fef3c7" : "#ffffff";
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.strokeStyle = "#090c16";
    ctx.stroke();

    // Speaker header inside bubble
    const spLabel =
      turn.speaker === "player"
        ? `${redact ? "我方反杀" : playerName || "你"} · ${turn.evaluation?.tactic_name || "战略反击"}`
        : `${redact && scenario.is_custom ? "对手" : scenario.opponent.name}`;
    ctx.fillStyle = turn.speaker === "player" ? "#b45309" : "#be123c";
    ctx.font = "900 19px 'PingFang SC', sans-serif";
    ctx.fillText(spLabel, bx + 22, by + 36);

    ctx.fillStyle = "#0f172a";
    ctx.font = "700 22px 'PingFang SC', sans-serif";
    const lines = wrapLines(ctx, redactText(turn.text, redact, customNames), bw - 44, 5);
    lines.forEach((l, li) => {
      ctx.fillText(l, bx + 22, by + 72 + li * 32);
    });

    // Dramatic Comic Impact Stamp
    if (isCrit) {
      ctx.save();
      ctx.translate(px + pw - 190, py + 56);
      ctx.rotate(-0.14);
      ctx.fillStyle = "#f43f5e";
      ctx.fillRect(-10, -34, 172, 46);
      ctx.fillStyle = "#ffffff";
      ctx.font = "900 30px 'PingFang SC', sans-serif";
      ctx.fillText(turn.emotion === "defeated" ? "彻底破防!!" : "暴击反杀!", 0, 0);
      ctx.restore();
    }

    ctx.restore();
    // Crisp thick manga panel border
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 4;
    ctx.strokeRect(px, py, pw, panelH);
  }

  // Footer Bar
  ctx.fillStyle = "#94a3b8";
  ctx.font = "700 20px 'PingFang SC', sans-serif";
  ctx.fillText(`《职场反杀局》高能四格漫画 · 最终评级 ${session.rank || "B"} · 扫码来战`, 36, H - 30);
}

/** 4. Selectable Conversation Long Image */
export async function renderLongTranscript(canvas, { session, scenario, selectedTurns, playerName, redact }) {
  const W = 860;
  const customNames = scenario.is_custom ? [scenario.opponent.name, playerName] : [playerName];
  const turns = selectedTurns.length ? selectedTurns : [];

  // Measure height dynamically
  const tmp = document.createElement("canvas").getContext("2d");
  tmp.font = "600 22px 'PingFang SC', sans-serif";
  let totalH = 210;
  const measured = turns.map((t) => {
    const safe = redactText(t.text, redact, customNames);
    const lines = wrapLines(tmp, safe, W - 180, 12);
    const boxH = 56 + lines.length * 32 + 24;
    totalH += boxH + 18;
    return { turn: t, lines, boxH };
  });
  totalH += 180;

  canvas.width = W;
  canvas.height = Math.max(520, totalH);
  const ctx = canvas.getContext("2d");

  ctx.fillStyle = "#0a0e1a";
  ctx.fillRect(0, 0, W, canvas.height);

  // Header
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(0, 0, W, 8);
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 34px 'PingFang SC', sans-serif";
  ctx.fillText(`《职场反杀局》实录长图`, 44, 68);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "700 20px 'PingFang SC', sans-serif";
  ctx.fillText(
    `${redact && scenario.is_custom ? "自定义剧本" : scenario.title} · 评级 ${session.rank || "-"} · 已选 ${turns.length} 条精华对话`,
    44,
    108
  );

  let y = 148;
  for (const item of measured) {
    const isPlayer = item.turn.speaker === "player";
    const bx = isPlayer ? 92 : 44;
    const bw = W - 136;
    drawRoundedRect(ctx, bx, y, bw, item.boxH, 16);
    ctx.fillStyle = isPlayer ? "rgba(245, 158, 11, 0.16)" : "rgba(30, 41, 59, 0.9)";
    ctx.fill();
    ctx.strokeStyle = isPlayer ? "rgba(245, 158, 11, 0.5)" : "rgba(255,255,255,0.14)";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.fillStyle = isPlayer ? "#fde68a" : "#7dd3fc";
    ctx.font = "800 18px 'PingFang SC', sans-serif";
    const head = isPlayer
      ? `${redact ? "我方" : playerName || "你"} [R${item.turn.round_number}]`
      : `${redact && scenario.is_custom ? "对手" : scenario.opponent.name} [R${item.turn.round_number}]`;
    ctx.fillText(head, bx + 20, y + 34);

    ctx.fillStyle = "#f8fafc";
    ctx.font = "600 22px 'PingFang SC', sans-serif";
    item.lines.forEach((line, idx) => {
      ctx.fillText(line, bx + 20, y + 70 + idx * 32);
    });
    y += item.boxH + 18;
  }

  // Footer QR
  const url = buildChallengeLink(session.scenario_id, session.difficulty, session.rank, session.current_round);
  drawQrToCanvas(ctx, url, 44, y + 18, 112, "#0f172a", "#ffffff");
  ctx.fillStyle = "#ffffff";
  ctx.font = "800 22px 'PingFang SC', sans-serif";
  ctx.fillText("职场反杀局 · 扫码挑战同款剧本", 176, y + 66);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 17px 'PingFang SC', sans-serif";
  ctx.fillText(redact ? "已开启隐私脱敏保护" : "虚构娱乐对话实录", 176, y + 102);
}

export function downloadCanvasPng(canvas, filename) {
  const link = document.createElement("a");
  link.download = filename;
  link.href = canvas.toDataURL("image/png");
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

// ============================================================================
// v2.0 Personalized AI Character Social Sharing Renderers
// (Uses saved character portrait assets — ZERO extra image-generation calls!)
// ============================================================================

const BG_BY_ATMOS = {
  office: "/assets/backgrounds/bg_office.jpg",
  interview: "/assets/backgrounds/bg_interview.jpg",
  workspace: "/assets/backgrounds/bg_workspace.jpg",
  meeting: "/assets/backgrounds/bg_meeting.jpg",
};

export function buildCharacterChallengeLink(shareCode) {
  const url = new URL(window.location.origin + "/");
  url.searchParams.set("import_char", shareCode);
  return url.toString();
}

/** A. Character Introduction Card (900 x 1280) */
export async function renderCharacterIntroCard(canvas, { character, shareCode, redact }) {
  const W = 900;
  const H = 1280;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  const bgPath = BG_BY_ATMOS[character.appearance?.background_atmosphere] || BG_BY_ATMOS.office;
  const expr = character.appearance?.default_expression || "confident";
  const portraitUrl =
    character.appearance?.portrait_urls?.[expr] ||
    character.appearance?.master_portrait_url ||
    "/assets/characters/boss_zhou_confident.png";

  const [bgImg, charImg] = await Promise.all([loadImage(bgPath), loadImage(portraitUrl)]);

  ctx.fillStyle = "#080b14";
  ctx.fillRect(0, 0, W, H);
  if (bgImg) {
    ctx.save();
    ctx.globalAlpha = 0.36;
    const sc = Math.max(W / bgImg.width, 640 / bgImg.height);
    ctx.drawImage(bgImg, (W - bgImg.width * sc) / 2, 0, bgImg.width * sc, bgImg.height * sc);
    ctx.restore();
  }
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, "rgba(8,11,20,0.35)");
  grad.addColorStop(0.45, "rgba(10,14,26,0.92)");
  grad.addColorStop(1, "#06080f");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(0, 0, W, 10);

  if (charImg) {
    const th = 560;
    const tw = (charImg.width / charImg.height) * th;
    ctx.save();
    ctx.shadowColor = "rgba(0,0,0,0.72)";
    ctx.shadowBlur = 28;
    ctx.drawImage(charImg, W - tw - 18, 42, tw, th);
    ctx.restore();
  }

  ctx.fillStyle = "#fde68a";
  ctx.font = "900 20px 'PingFang SC', sans-serif";
  ctx.fillText("职场反杀局 · 原创 AI 角色档案卡", 48, 62);

  const safeNick = redact ? "神秘虚构职场对手" : character.nickname;
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 46px 'PingFang SC', sans-serif";
  const nameLines = wrapLines(ctx, safeNick, 420, 2);
  nameLines.forEach((l, i) => ctx.fillText(l, 48, 138 + i * 54));

  ctx.fillStyle = "#38bdf8";
  ctx.font = "800 22px 'PingFang SC', sans-serif";
  ctx.fillText(character.role || "虚构职场角色", 48, 152 + nameLines.length * 54);

  // Personality Bars (top 6 traits)
  const p = character.personality || {};
  const traits = [
    ["自信", p.confidence ?? 55, "#f59e0b"],
    ["固执", p.stubbornness ?? 50, "#f43f5e"],
    ["幽默", p.humor ?? 50, "#a855f7"],
    ["共情", p.empathy ?? 50, "#10b981"],
    ["强势", p.assertiveness ?? 55, "#fb7185"],
    ["妥协", p.compromise ?? 50, "#38bdf8"],
  ];
  const barTop = 315;
  traits.forEach(([label, val, color], i) => {
    const y = barTop + i * 42;
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "700 18px 'PingFang SC', sans-serif";
    ctx.fillText(label, 48, y + 16);
    drawRoundedRect(ctx, 108, y + 3, 250, 16, 8);
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    ctx.fill();
    drawRoundedRect(ctx, 108, y + 3, Math.max(14, (250 * val) / 100), 16, 8);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.fillStyle = "#e2e8f0";
    ctx.font = "800 16px monospace";
    ctx.fillText(String(val), 368, y + 16);
  });

  // Character Bio
  drawRoundedRect(ctx, 48, 600, W - 96, 175, 18);
  ctx.fillStyle = "rgba(255,255,255,0.06)";
  ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,0.14)";
  ctx.stroke();
  ctx.fillStyle = "#7dd3fc";
  ctx.font = "800 18px 'PingFang SC', sans-serif";
  ctx.fillText("角色设定档案", 74, 636);
  ctx.fillStyle = "#f1f5f9";
  ctx.font = "600 21px 'PingFang SC', sans-serif";
  const bioLines = wrapLines(ctx, redactText(character.fictional_background || character.intro_dialogue, redact, [character.nickname]), W - 150, 4);
  bioLines.forEach((l, i) => ctx.fillText(l, 74, 672 + i * 31));

  // Humorous Typical Quote
  const quote = (p.typical_phrases && p.typical_phrases[0]) || character.intro_dialogue || "聊聊你的真实想法吧！";
  drawRoundedRect(ctx, 48, 800, W - 96, 175, 18);
  ctx.fillStyle = "rgba(245,158,11,0.12)";
  ctx.fill();
  ctx.strokeStyle = "rgba(245,158,11,0.45)";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fillStyle = "#fde68a";
  ctx.font = "800 18px 'PingFang SC', sans-serif";
  ctx.fillText("★ 标志性口头禅", 74, 836);
  ctx.fillStyle = "#ffffff";
  ctx.font = "800 26px 'PingFang SC', sans-serif";
  const qLines = wrapLines(ctx, `“${redactText(quote, redact, [character.nickname])}”`, W - 150, 3);
  qLines.forEach((l, i) => ctx.fillText(l, 74, 880 + i * 36));

  // Footer with Real QR Code
  const link = shareCode ? buildCharacterChallengeLink(shareCode) : window.location.origin + "/";
  drawRoundedRect(ctx, 48, 1005, W - 96, 220, 20);
  ctx.fillStyle = "rgba(15,23,42,0.92)";
  ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,0.16)";
  ctx.stroke();

  drawQrToCanvas(ctx, link, 74, 1028, 172, "#0f172a", "#ffffff");
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 28px 'PingFang SC', sans-serif";
  ctx.fillText("扫码复制同款虚构对手开聊", 274, 1084);
  ctx.fillStyle = "#cbd5e1";
  ctx.font = "600 19px 'PingFang SC', sans-serif";
  ctx.fillText("已自动剥离原作者私密记忆与对话历史", 274, 1126);
  ctx.fillStyle = "#fde68a";
  ctx.font = "700 18px monospace";
  ctx.fillText(shareCode ? `挑战导入码：${shareCode}` : "Workplace Counterattack v2.0", 274, 1168);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 16px 'PingFang SC', sans-serif";
  ctx.fillText("纯虚构职场沟通模拟 · 创造属于你的活态 AI 对手", 274, 1204);
}

/** B. Relationship Development Report (900 x 1220) */
export async function renderRelationshipReport(canvas, { character, messages, playerName, shareCode, redact }) {
  const W = 900;
  const H = 1220;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  const rel = character.relationship || {};
  const portraitUrl = character.appearance?.master_portrait_url || "/assets/characters/boss_zhou_neutral.png";
  const charImg = await loadImage(portraitUrl);

  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, "#11162a");
  grad.addColorStop(1, "#070912");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  ctx.fillStyle = "#10b981";
  ctx.fillRect(0, 0, W, 10);

  if (charImg) {
    ctx.save();
    ctx.globalAlpha = 0.85;
    const th = 400;
    const tw = (charImg.width / charImg.height) * th;
    ctx.drawImage(charImg, W - tw - 24, 34, tw, th);
    ctx.restore();
  }

  ctx.fillStyle = "#6ee7b7";
  ctx.font = "900 20px 'PingFang SC', sans-serif";
  ctx.fillText("职场反杀局 · 人物关系演变报告", 48, 62);

  const safeNick = redact ? "虚构职场对手" : character.nickname;
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 42px 'PingFang SC', sans-serif";
  ctx.fillText(safeNick, 48, 126);

  drawRoundedRect(ctx, 48, 160, 480, 96, 16);
  ctx.fillStyle = "rgba(16,185,129,0.16)";
  ctx.fill();
  ctx.strokeStyle = "rgba(16,185,129,0.5)";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fillStyle = "#a7f3d0";
  ctx.font = "700 16px 'PingFang SC', sans-serif";
  ctx.fillText("当前关系定格", 70, 192);
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 24px 'PingFang SC', sans-serif";
  ctx.fillText(rel.status_label || "正在深入了解彼此", 70, 232);

  // Visual non-cluttered aura gauges
  const gauges = [
    ["熟悉度", rel.familiarity ?? 20, "#38bdf8"],
    ["信任感", rel.trust ?? 40, "#10b981"],
    ["合作意愿", rel.cooperation ?? 40, "#fbbf24"],
    ["紧张张力", rel.tension ?? 35, "#f43f5e"],
  ];
  gauges.forEach(([lbl, val, col], idx) => {
    const gx = 48 + (idx % 2) * 246;
    const gy = 282 + Math.floor(idx / 2) * 76;
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "700 18px 'PingFang SC', sans-serif";
    ctx.fillText(lbl, gx, gy + 18);
    drawRoundedRect(ctx, gx, gy + 30, 224, 16, 8);
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    ctx.fill();
    drawRoundedRect(ctx, gx, gy + 30, Math.max(12, (224 * val) / 100), 16, 8);
    ctx.fillStyle = col;
    ctx.fill();
  });

  // Remembered Key Moments
  drawRoundedRect(ctx, 48, 468, W - 96, 250, 18);
  ctx.fillStyle = "rgba(255,255,255,0.05)";
  ctx.fill();
  ctx.strokeStyle = "rgba(255,255,255,0.14)";
  ctx.stroke();
  ctx.fillStyle = "#fde68a";
  ctx.font = "800 20px 'PingFang SC', sans-serif";
  ctx.fillText("🧠 TA 记住的对话瞬间", 74, 506);

  const mems = (character.memory_facts || []).slice(-4);
  if (mems.length) {
    ctx.fillStyle = "#e2e8f0";
    ctx.font = "600 20px 'PingFang SC', sans-serif";
    mems.forEach((m, i) => {
      const txt = redactText(`• ${m}`, redact, [character.nickname, playerName]);
      ctx.fillText(txt.slice(0, 38) + (txt.length > 38 ? "…" : ""), 74, 548 + i * 40);
    });
  } else {
    ctx.fillStyle = "#94a3b8";
    ctx.font = "600 20px 'PingFang SC', sans-serif";
    ctx.fillText("• 你们刚刚开启第一段深度对话，更多记忆正在形成。", 74, 556);
  }

  // Latest Dramatic Exchange
  const lastPair = (messages || []).filter((m) => m.speaker !== "system").slice(-2);
  drawRoundedRect(ctx, 48, 744, W - 96, 220, 18);
  ctx.fillStyle = "rgba(56,189,248,0.08)";
  ctx.fill();
  ctx.strokeStyle = "rgba(56,189,248,0.35)";
  ctx.stroke();
  ctx.fillStyle = "#7dd3fc";
  ctx.font = "800 18px 'PingFang SC', sans-serif";
  ctx.fillText("💬 最近交锋片段", 74, 780);

  let yy = 816;
  lastPair.forEach((m) => {
    const sp = m.speaker === "player" ? (redact ? "我方" : playerName || "你") : safeNick;
    ctx.fillStyle = m.speaker === "player" ? "#fde68a" : "#ffffff";
    ctx.font = "700 19px 'PingFang SC', sans-serif";
    const lines = wrapLines(ctx, `${sp}：${redactText(m.text, redact, [character.nickname, playerName])}`, W - 150, 2);
    lines.forEach((l) => {
      ctx.fillText(l, 74, yy);
      yy += 29;
    });
    yy += 10;
  });

  // Footer QR
  const link = shareCode ? buildCharacterChallengeLink(shareCode) : window.location.origin + "/";
  drawQrToCanvas(ctx, link, 48, 1000, 165, "#0f172a", "#ffffff");
  ctx.fillStyle = "#ffffff";
  ctx.font = "900 26px 'PingFang SC', sans-serif";
  ctx.fillText(`共经历 ${character.conversation_count || 1} 场交锋 · 扫码挑战 TA`, 240, 1068);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 18px 'PingFang SC', sans-serif";
  ctx.fillText("职场反杀局 v2.0 · 活态 AI 角色关系模拟", 240, 1110);
}

/** C. Dramatic Conversation Highlight Card (1280 x 720) */
export async function renderLivingHighlight(canvas, { character, exchangeMessages, playerName, shareCode, redact }) {
  const W = 1280;
  const H = 720;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");

  const charMsg = exchangeMessages.find((m) => m.speaker === "character") || exchangeMessages[exchangeMessages.length - 1];
  const playerMsg = exchangeMessages.find((m) => m.speaker === "player");
  const expr = charMsg?.emotion || "surprised";
  const bgPath = BG_BY_ATMOS[character.appearance?.background_atmosphere] || BG_BY_ATMOS.office;
  const portraitUrl =
    character.appearance?.portrait_urls?.[expr] ||
    character.appearance?.master_portrait_url ||
    "/assets/characters/boss_zhou_surprised.png";

  const [bgImg, charImg] = await Promise.all([loadImage(bgPath), loadImage(portraitUrl)]);
  ctx.fillStyle = "#080b14";
  ctx.fillRect(0, 0, W, H);
  if (bgImg) {
    ctx.save();
    ctx.globalAlpha = 0.52;
    ctx.drawImage(bgImg, 0, 0, W, H);
    ctx.restore();
  }
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, "rgba(7,10,20,0.88)");
  grad.addColorStop(0.65, "rgba(7,10,20,0.52)");
  grad.addColorStop(1, "rgba(7,10,20,0.85)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);

  if (charImg) {
    const th = 640;
    const tw = (charImg.width / charImg.height) * th;
    ctx.drawImage(charImg, W - tw - 26, H - th + 30, tw, th);
  }

  ctx.fillStyle = "#fde68a";
  ctx.font = "900 22px 'PingFang SC', sans-serif";
  ctx.fillText("职场反杀局 · 高能对话名场面", 54, 62);

  const safeNick = redact ? "虚构对手" : character.nickname;
  if (playerMsg) {
    drawRoundedRect(ctx, 54, 102, 740, 170, 18);
    ctx.fillStyle = "rgba(245,158,11,0.16)";
    ctx.fill();
    ctx.strokeStyle = "rgba(245,158,11,0.55)";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.fillStyle = "#fde68a";
    ctx.font = "800 18px 'PingFang SC', sans-serif";
    ctx.fillText(`⚡ ${redact ? "挑战者" : playerName || "我方"} 出招`, 78, 138);
    ctx.fillStyle = "#ffffff";
    ctx.font = "700 24px 'PingFang SC', sans-serif";
    const pl = wrapLines(ctx, redactText(playerMsg.text, redact, [character.nickname, playerName]), 690, 3);
    pl.forEach((l, i) => ctx.fillText(l, 78, 178 + i * 34));
  }

  if (charMsg) {
    drawRoundedRect(ctx, 54, 298, 740, 236, 18);
    ctx.fillStyle = "rgba(15,23,42,0.92)";
    ctx.fill();
    ctx.strokeStyle = "rgba(56,189,248,0.55)";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.fillStyle = "#7dd3fc";
    ctx.font = "900 20px 'PingFang SC', sans-serif";
    ctx.fillText(`${safeNick} · [${charMsg.reaction?.reaction_caption || expr}]`, 78, 336);
    ctx.fillStyle = "#f8fafc";
    ctx.font = "700 25px 'PingFang SC', sans-serif";
    const cl = wrapLines(ctx, redactText(charMsg.text, redact, [character.nickname, playerName]), 690, 4);
    cl.forEach((l, i) => ctx.fillText(l, 78, 378 + i * 36));
  }

  const link = shareCode ? buildCharacterChallengeLink(shareCode) : window.location.origin + "/";
  drawQrToCanvas(ctx, link, 54, 560, 120, "#0f172a", "#ffffff");
  ctx.fillStyle = "#ffffff";
  ctx.font = "800 24px 'PingFang SC', sans-serif";
  ctx.fillText("扫码亲自与 TA 过招", 196, 612);
  ctx.fillStyle = "#94a3b8";
  ctx.font = "600 17px 'PingFang SC', sans-serif";
  ctx.fillText("每一句话都触发真实性格与情绪演变", 196, 648);
}

/** D. Living AI Conversation Comic (Zero extra image-gen cost — reuses saved expressions!) */
export async function renderLivingComic(canvas, { character, messages, playerName, redact }) {
  const pseudoScenario = {
    title: character.nickname,
    is_custom: true,
    background: BG_BY_ATMOS[character.appearance?.background_atmosphere] || BG_BY_ATMOS.office,
    opponent: {
      name: character.nickname.split("·")[0].trim(),
      avatar_prefix: `/assets/characters/${character.appearance?.portrait_template || "boss_zhou"}`,
    },
  };
  const pseudoTurns = (messages || []).map((m) => ({
    speaker: m.speaker === "character" ? "opponent" : m.speaker,
    text: m.text,
    emotion: m.emotion === "surprised" ? "surprised" : m.emotion || "neutral",
    round_number: m.turn_index,
    evaluation: {
      is_critical_hit: m.emotion === "surprised" || m.emotion === "angry" || m.emotion === "defeated" || m.emotion === "embarrassed",
      tactic_name: m.player_intent || "自由交锋",
    },
  }));
  return renderConversationComic(canvas, {
    session: { rank: "AI", difficulty: "open" },
    scenario: pseudoScenario,
    turns: pseudoTurns,
    playerName,
    redact,
  });
}

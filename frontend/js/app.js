/**
 * 《职场反杀局》 (Workplace Counterattack) — Main Interactive Frontend Controller
 */

import { api } from "./api.js";
import { audio } from "./audio.js";
import { LivingUIController } from "./living_ui.js";
import {
  buildChallengeLink,
  buildChallengeShareText,
  downloadCanvasPng,
  renderConversationComic,
  renderLongTranscript,
  renderQuoteCard,
  renderVictoryPoster,
} from "./share.js";
import { CustomStudioController } from "./studio.js";

const EMOTION_META = {
  neutral: { label: "😐 冷静观望", fx: "" },
  confident: {
    label: "😏 自信拿捏",
    fx: `<g fill="#fbbf24" opacity="0.9"><path d="M88 18 L92 30 L104 34 L92 38 L88 50 L84 38 L72 34 L84 30 Z"/><circle cx="62" cy="24" r="4"/></g>`,
  },
  amused: {
    label: "😆 戏谑轻笑",
    fx: `<g stroke="#f472b6" stroke-width="3" fill="none" stroke-linecap="round"><path d="M72 28 Q84 12 96 28"/><path d="M54 38 Q62 28 70 38"/></g>`,
  },
  annoyed: {
    label: "😠 愠怒施压",
    fx: `<g stroke="#f43f5e" stroke-width="4" fill="none" stroke-linecap="round"><path d="M74 22 L84 32 L74 42"/><path d="M98 22 L88 32 L98 42"/><path d="M78 16 L86 24 L94 16"/><path d="M78 48 L86 40 L94 48"/></g>`,
  },
  shocked: {
    label: "😱 当场破防",
    fx: `<g><path d="M86 14 C86 14 102 38 102 48 A16 16 0 1 1 70 48 C70 38 86 14 86 14 Z" fill="#38bdf8" stroke="#fff" stroke-width="2.5"/><path d="M46 18 L60 36 M32 34 L52 44 M58 10 L66 28" stroke="#fde047" stroke-width="4" stroke-linecap="round"/></g>`,
  },
  defeated: {
    label: "😵 彻底哑火",
    fx: `<g stroke="#64748b" stroke-width="3.5" stroke-linecap="round" opacity="0.85"><line x1="36" y1="10" x2="36" y2="54"/><line x1="52" y1="6" x2="52" y2="58"/><line x1="68" y1="12" x2="68" y2="52"/><line x1="84" y1="8" x2="84" y2="56"/><line x1="100" y1="14" x2="100" y2="48"/></g>`,
  },
};

const PREFS_KEY = "wc_ui_prefs_v1";

const state = {
  bootstrap: null,
  selectedScenarioId: "salary",
  selectedDifficulty: "normal",
  activeSession: null, // { session, scenario, turns, ai_status }
  selectedTactic: "data_evidence",
  armedEvidenceId: null,
  isSubmitting: false,
  typewriterTimer: null,
  typewriterFullText: "",
  activeCheckoutOrder: null,
  lastSignedMockEvent: null,
  shareMode: "poster",
  shareQuoteFormat: "square",
  shareSelectedQuote: "",
  shareSelectedTurnIds: new Set(),
  prefs: { animScale: 1, reducedMotion: false },
};

// === Helpers ===
const $ = (id) => document.getElementById(id);

function showToast(message, type = "info") {
  const box = $("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  box.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(-8px)";
    el.style.transition = "all 0.25s ease";
    setTimeout(() => el.remove(), 260);
  }, 3400);
}

function loadUiPrefs() {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (raw) state.prefs = { ...state.prefs, ...JSON.parse(raw) };
  } catch (_) {}
  applyUiPrefs();
}

function saveUiPrefs() {
  localStorage.setItem(PREFS_KEY, JSON.stringify(state.prefs));
  applyUiPrefs();
}

function applyUiPrefs() {
  document.documentElement.style.setProperty("--anim-scale", String(state.prefs.animScale));
  document.body.classList.toggle("reduced-motion", Boolean(state.prefs.reducedMotion));
}

function openModal(id) {
  audio.playSfx("click");
  $(id)?.classList.add("open");
}

function closeModal(id) {
  audio.playSfx("click");
  $(id)?.classList.remove("open");
}

async function switchScreen(targetId, curtainText = "") {
  const curtain = $("scene-curtain");
  if (curtainText && !state.prefs.reducedMotion && state.prefs.animScale > 0.1) {
    $("curtain-label").textContent = curtainText;
    curtain.classList.add("show");
    await sleep(Math.round(280 * state.prefs.animScale));
  }
  document.querySelectorAll(".screen").forEach((s) => s.classList.remove("active"));
  $(targetId)?.classList.add("active");
  if (curtain.classList.contains("show")) {
    await sleep(Math.round(160 * state.prefs.animScale));
    curtain.classList.remove("show");
  }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// === Ambient Menu Particles ===
function startMenuParticles() {
  const canvas = $("menu-particles");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const resize = () => {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  };
  resize();
  window.addEventListener("resize", resize);

  const dots = Array.from({ length: 42 }, () => ({
    x: Math.random() * window.innerWidth,
    y: Math.random() * window.innerHeight,
    r: 1.2 + Math.random() * 2.8,
    vx: (Math.random() - 0.5) * 0.28,
    vy: -0.18 - Math.random() * 0.35,
    alpha: 0.2 + Math.random() * 0.55,
  }));

  const tick = () => {
    if (!state.prefs.reducedMotion && ($("screen-home")?.classList.contains("active") || $("screen-menu")?.classList.contains("active"))) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const d of dots) {
        d.x += d.vx;
        d.y += d.vy;
        if (d.y < -10) {
          d.y = canvas.height + 10;
          d.x = Math.random() * canvas.width;
        }
        ctx.beginPath();
        ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(253, 230, 138, ${d.alpha})`;
        ctx.fill();
      }
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

// === Bootstrap & Menu Rendering ===
async function refreshBootstrap() {
  const data = await api.bootstrap();
  state.bootstrap = data;
  renderEnvRibbon();
  renderAccountStatusBar();
  livingCtrl.renderHome();
  renderMenuScenarios();
  renderStoreModal();
  renderStatsModal();
  syncSettingsPanel();
  studioCtrl.init(data.personality_presets, data.entitlements.has_char_expansion);
  $("menu-player-greeting").textContent = `挑战者：${data.user.display_name} · 胜率 ${data.stats.win_rate}%`;
}

function renderAccountStatusBar() {
  const user = state.bootstrap?.user;
  if (!user) return;
  const pill = $("home-account-pill");
  const label = $("home-account-label");
  const isReg = !user.is_guest && Boolean(user.username);

  if (pill) pill.classList.toggle("registered", isReg);
  if (label) {
    label.textContent = isReg
      ? `已登录账号：${user.username}（${user.display_name}）`
      : `游客试玩档案：${user.display_name}（无需登录即可游玩与购买）`;
  }
  $("btn-open-login")?.classList.toggle("hidden", isReg);
  $("btn-open-register")?.classList.toggle("hidden", isReg);
  $("btn-open-recover")?.classList.toggle("hidden", isReg);
  $("btn-account-manage")?.classList.toggle("hidden", !isReg);
  $("btn-home-logout")?.classList.toggle("hidden", !isReg);

  // Sync Account Portal header & register callout
  const curBox = $("account-modal-current");
  if (curBox) {
    curBox.innerHTML = isReg
      ? `✅ 当前已登录正式游戏账号：<strong>${user.username}</strong>（昵称：${user.display_name}）。您可随时退出登录或更换恢复码。`
      : `👤 当前为<strong>游客试玩档案</strong>（${user.display_name}）。无需登录即可直接游玩和下单；注册将完整保留现有角色、对话、订单与已解锁剧本。`;
  }
  $("register-guest-keep-banner")?.classList.toggle("hidden", isReg);
  $("store-guest-guard")?.classList.toggle("hidden", isReg);
}

function openAccountPortal(tab = "login") {
  renderAccountStatusBar();
  switchAccountTab(tab);
  openModal("modal-account");
}

function switchAccountTab(tab) {
  document.querySelectorAll("[data-auth-tab]").forEach((b) =>
    b.classList.toggle("active", b.dataset.authTab === tab)
  );
  $("form-auth-login")?.classList.toggle("hidden", tab !== "login");
  $("form-auth-register")?.classList.toggle("hidden", tab !== "register");
  $("panel-auth-recover")?.classList.toggle("hidden", tab !== "recover");
}

function renderEnvRibbon() {
  const { ai_status, payment_status } = state.bootstrap;
  const aiPill = $("ribbon-ai-pill");
  const payPill = $("ribbon-pay-pill");
  aiPill.className = `env-pill ${ai_status.mode === "live" ? "live" : "demo"}`;
  aiPill.textContent =
    ai_status.mode === "live"
      ? `🤖 ${ai_status.provider_display} (${ai_status.model})`
      : `🤖 演示引擎模式 (Demo Mode · 非实时LLM)`;
  aiPill.title = ai_status.notice;

  payPill.className = `env-pill ${payment_status.is_mock ? "mock" : "live"}`;
  payPill.textContent = payment_status.is_mock
    ? `💳 本地模拟支付 (LOCAL MOCK)`
    : `💳 Alipay Vibe Pay (${payment_status.environment.toUpperCase()})`;
  payPill.title = payment_status.notice;
}

function getAllSelectableScenarios() {
  const builtIns = state.bootstrap.scenarios || [];
  const customs = (state.bootstrap.custom_characters || []).map((c) => ({
    id: `custom:${c.id}`,
    code: "PRIVATE CUSTOM",
    title: `自定义 · ${c.name}`,
    english_title: `CUSTOM OPPONENT: ${c.name}`,
    tagline: `${c.role} · ${(c.config.personality_traits || []).slice(0, 3).join(" / ")}`,
    is_premium: false,
    is_custom: true,
    custom_id: c.id,
    unlocked: true,
    difficulty_stars: c.config.difficulty === "nightmare" ? 5 : c.config.difficulty === "hard" ? 4 : 2,
    theme_color: c.config.accent_color || "#ec4899",
    background: {
      office: "/assets/backgrounds/bg_office.jpg",
      interview: "/assets/backgrounds/bg_interview.jpg",
      workspace: "/assets/backgrounds/bg_workspace.jpg",
      meeting: "/assets/backgrounds/bg_meeting.jpg",
    }[c.config.background] || "/assets/backgrounds/bg_office.jpg",
    opponent: {
      name: c.name,
      nickname: `${c.role} · ${c.name}`,
      role: c.role,
      avatar_prefix: `/assets/characters/${c.config.appearance_template || "boss_zhou"}`,
      tags: c.config.personality_traits || ["自定义"],
    },
  }));
  return { builtIns, customs, all: [...builtIns, ...customs] };
}

function renderMenuScenarios() {
  const { builtIns, customs, all } = getAllSelectableScenarios();
  const bestRanks = state.bootstrap.stats?.best_ranks || {};

  if (!all.some((s) => s.id === state.selectedScenarioId)) {
    state.selectedScenarioId = "salary";
  }

  const renderCard = (sc) => {
    const selected = sc.id === state.selectedScenarioId ? "selected" : "";
    const rank = bestRanks[sc.id];
    const badge = sc.is_custom
      ? `<span style="color:#f472b6">私密</span>`
      : !sc.is_premium
      ? `<span style="color:#6ee7b7">免费</span>`
      : sc.unlocked
      ? `<span style="color:#7dd3fc">已解锁</span>`
      : `<span style="color:#fde68a">🔒 ¥1.99</span>`;
    return `
      <button class="scenario-card ${selected}" data-scenario-id="${sc.id}" style="--card-accent:${sc.theme_color}">
        <div class="card-top-row">
          <span style="color:var(--text-muted);font-family:var(--font-mono)">${sc.code.split(" ")[1] || "★"}</span>
          ${badge}
        </div>
        <div class="card-title">${sc.title}</div>
        <div class="card-opp">${sc.opponent.nickname}</div>
        ${rank ? `<span class="card-rank-badge">${rank}</span>` : ""}
      </button>`;
  };

  $("scenario-deck").innerHTML = builtIns.map(renderCard).join("");
  if (customs.length > 0) {
    $("custom-deck-row").classList.remove("hidden");
    $("custom-scenario-deck").innerHTML = customs.map(renderCard).join("");
  } else {
    $("custom-deck-row").classList.add("hidden");
  }

  document.querySelectorAll(".scenario-card").forEach((card) => {
    card.addEventListener("mouseenter", () => {
      audio.playSfx("hover", { pitch: 1.05 });
    });
    card.addEventListener("click", () => {
      const sid = card.dataset.scenarioId;
      if (sid !== state.selectedScenarioId) {
        state.selectedScenarioId = sid;
        audio.playSfx("click");
        renderMenuScenarios();
      }
    });
  });

  updateSpotlight(all.find((s) => s.id === state.selectedScenarioId) || builtIns[0]);
}

function updateSpotlight(sc) {
  if (!sc) return;
  $("spot-code").textContent = sc.code;
  $("spot-title").textContent = sc.title;
  $("spot-en").textContent = sc.english_title;
  $("spot-tagline").textContent = sc.tagline;
  $("spot-diff-stars").textContent = "★".repeat(sc.difficulty_stars) + "☆".repeat(5 - sc.difficulty_stars);

  const badge = $("spot-access-badge");
  const startBtn = $("btn-start-battle");
  const startLabel = $("btn-start-label");

  if (!sc.is_premium || sc.unlocked) {
    badge.className = sc.is_premium ? "badge-unlocked" : "badge-free";
    badge.textContent = sc.is_custom ? "🔒 私密自定义剧本" : sc.is_premium ? "✓ 付费剧本已解锁" : "免费畅玩";
    startBtn.classList.remove("locked-cta");
    startLabel.textContent = "⚡ 开始反杀对决";
  } else {
    badge.className = "badge-premium";
    badge.textContent = "🔒 付费剧本 · ¥1.99 试行价";
    startBtn.classList.add("locked-cta");
    startLabel.textContent = "🔓 前往解锁剧本 (¥1.99)";
  }

  $("spot-tags").innerHTML = (sc.opponent.tags || [])
    .map((t) => `<span class="persona-tag"># ${t}</span>`)
    .join("");

  // Smooth animated character preview transition
  const sprite = $("menu-char-sprite");
  const nextSrc = `${sc.opponent.avatar_prefix}_confident.png`;
  if (!sprite.src.endsWith(nextSrc)) {
    sprite.classList.add("switching");
    setTimeout(() => {
      sprite.src = nextSrc;
      sprite.onload = () => sprite.classList.remove("switching");
      setTimeout(() => sprite.classList.remove("switching"), 120);
    }, 140);
  }

  $("preview-opp-nick").textContent = sc.opponent.nickname;
  $("preview-opp-role").textContent = sc.opponent.role;
  $("menu-char-nameplate").style.borderLeftColor = sc.theme_color;
  $("menu-char-aura").style.setProperty("--preview-accent", sc.theme_color + "55");
  $("menu-bg-layer").style.backgroundImage = `url('${sc.background}')`;
}

// === Start Battle & VN Stage Choreography ===
async function startSelectedBattle() {
  const { all } = getAllSelectableScenarios();
  const sc = all.find((s) => s.id === state.selectedScenarioId);
  if (!sc) return;

  if (sc.is_premium && !sc.unlocked) {
    audio.playSfx("click");
    openModal("modal-store");
    if (sc.product_id) {
      showToast(`请先解锁《${sc.title}》或在商店选择全剧本通行证`, "info");
    }
    return;
  }

  audio.playSfx("entrance");
  try {
    const data = await api.startSession(sc.id, state.selectedDifficulty);
    state.activeSession = data;
    state.armedEvidenceId = null;
    state.selectedTactic = "data_evidence";
    await enterBattleScreen(data);
  } catch (err) {
    if (err.status === 402) {
      openModal("modal-store");
    }
    showToast(err.message, "error");
  }
}

async function enterBattleScreen(data) {
  const { session, scenario, turns } = data;
  await switchScreen("screen-battle", scenario.english_title);
  audio.playBgm(scenario.bgm || "bgm_salary", 0.9);
  audio.playSfx("entrance");

  $("battle-bg").style.backgroundImage = `url('${scenario.background}')`;
  $("hud-scenario-title").textContent = scenario.title;
  $("high-eq-drawer").classList.add("hidden");
  $("vn-feedback-bar").classList.add("hidden");

  // Character entrance animation
  const anchor = $("char-anchor");
  anchor.classList.remove("entering", "recoil", "defeated-slump", "speaking");
  void anchor.offsetWidth;
  anchor.classList.add("entering");

  renderBattleHud(session, scenario, null);
  renderStrategyWheel();
  renderEvidenceCards(scenario, session.used_evidence);
  renderQuickPrompts(scenario);
  updateHighEqCount();

  setCharacterEmotion(scenario, session.emotion || "confident");

  const openingOpp = [...turns].reverse().find((t) => t.speaker === "opponent") || turns[0];
  const openingSys = turns.find((t) => t.speaker === "system");
  $("vn-speaker-name").textContent = scenario.opponent.name;
  $("vn-opp-tactic").textContent = "开场压制";

  if (openingSys) {
    $("vn-feedback-bar").classList.remove("hidden");
    $("vn-feedback-text").textContent = `🎬 ${openingSys.text}`;
    $("vn-quality-badge").textContent = "";
  }
  typewriterReveal(openingOpp ? openingOpp.text : "");
  $("battle-input").value = "";
  $("battle-input").focus();
}

function setCharacterEmotion(scenario, emotion) {
  const safeExpr = EMOTION_META[emotion] ? emotion : "neutral";
  const img = $("battle-char-img");
  const nextSrc = `${scenario.opponent.avatar_prefix}_${safeExpr}.png`;
  if (!img.src.endsWith(nextSrc)) {
    img.style.opacity = "0.4";
    setTimeout(() => {
      img.src = nextSrc;
      img.style.opacity = "1";
    }, 90);
  }
  const meta = EMOTION_META[safeExpr];
  $("emotion-badge-chip").textContent = meta.label;
  $("emotion-fx-svg").innerHTML = meta.fx;

  const anchor = $("char-anchor");
  anchor.classList.toggle("defeated-slump", safeExpr === "defeated");
}

function typewriterReveal(fullText) {
  if (state.typewriterTimer) {
    clearInterval(state.typewriterTimer);
    state.typewriterTimer = null;
  }
  state.typewriterFullText = fullText || "";
  const el = $("vn-dialogue-text");
  const anchor = $("char-anchor");

  if (state.prefs.reducedMotion || state.prefs.animScale <= 0.1) {
    el.textContent = state.typewriterFullText;
    anchor.classList.remove("speaking");
    return;
  }

  el.textContent = "";
  anchor.classList.add("speaking");
  let idx = 0;
  const intervalMs = Math.max(12, Math.round(24 * state.prefs.animScale));
  state.typewriterTimer = setInterval(() => {
    idx += 2;
    el.textContent = state.typewriterFullText.slice(0, idx);
    if (idx % 6 === 0) audio.playSfx("type_blip", { volume: 0.35, pitch: 0.95 + Math.random() * 0.15 });
    if (idx >= state.typewriterFullText.length) {
      finishTypewriter();
    }
  }, intervalMs);
}

function finishTypewriter() {
  if (state.typewriterTimer) {
    clearInterval(state.typewriterTimer);
    state.typewriterTimer = null;
  }
  $("vn-dialogue-text").textContent = state.typewriterFullText;
  $("char-anchor").classList.remove("speaking");
}

function renderBattleHud(session, scenario, evalInfo) {
  $("hud-round-num").textContent = `R${session.current_round} / ${session.max_rounds}`;
  $("val-breakdown").textContent = `${session.breakdown_meter}%`;
  $("bar-breakdown").style.width = `${session.breakdown_meter}%`;

  $("val-stress").textContent = `${session.stress_meter}%`;
  $("bar-stress").style.width = `${session.stress_meter}%`;
  $("meter-box-stress").classList.toggle("danger", session.stress_meter >= 75);

  $("label-objective").textContent = `🎯 ${scenario.objective.label}`;
  $("val-objective").textContent = `${session.objective_value}${scenario.objective.unit} / ${session.objective_target}${scenario.objective.unit}`;
  $("bar-objective").style.width = `${session.objective_progress_pct}%`;

  const comboEl = $("hud-combo");
  if (session.combo_streak >= 2) {
    comboEl.classList.remove("hidden");
    comboEl.textContent = `🔥 连击气场 ×${session.combo_streak}`;
  } else {
    comboEl.classList.add("hidden");
  }

  if (evalInfo) {
    if (evalInfo.breakdown_delta) {
      spawnDeltaFloat("meter-box-breakdown", `${evalInfo.breakdown_delta > 0 ? "+" : ""}${evalInfo.breakdown_delta}%`, evalInfo.breakdown_delta > 0);
    }
    if (evalInfo.stress_delta) {
      spawnDeltaFloat("meter-box-stress", `${evalInfo.stress_delta > 0 ? "+" : ""}${evalInfo.stress_delta}%`, evalInfo.stress_delta < 0);
    }
    if (evalInfo.objective_delta) {
      spawnDeltaFloat(
        "meter-box-objective",
        `${evalInfo.objective_delta > 0 ? "+" : ""}${evalInfo.objective_delta}${scenario.objective.unit}`,
        evalInfo.objective_delta > 0
      );
    }
  }
}

function spawnDeltaFloat(boxId, text, isGood) {
  const box = $(boxId);
  if (!box) return;
  const tag = document.createElement("span");
  tag.className = `meter-delta-float ${isGood ? "good" : "bad"}`;
  tag.textContent = text;
  box.appendChild(tag);
  setTimeout(() => tag.remove(), 1250);
}

function renderStrategyWheel() {
  const tactics = state.bootstrap.tactics || [];
  const host = $("strategy-pills");
  host.innerHTML = tactics
    .map(
      (t) => `
    <button type="button" class="strategy-btn ${t.id === state.selectedTactic ? "active" : ""}"
      data-tactic="${t.id}" style="--st-color:${t.color}" title="${t.desc}">
      <span>${t.icon}</span><span>${t.name}</span>
    </button>`
    )
    .join("");
  host.querySelectorAll(".strategy-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedTactic = btn.dataset.tactic;
      audio.playSfx("click", { pitch: 1.08 });
      renderStrategyWheel();
    });
  });
}

function renderEvidenceCards(scenario, usedIds = []) {
  const used = new Set(usedIds || []);
  const grid = $("evidence-grid");
  grid.innerHTML = (scenario.evidence_cards || [])
    .map((c) => {
      const isUsed = used.has(c.id);
      const isArmed = state.armedEvidenceId === c.id && !isUsed;
      return `
      <button type="button" class="evidence-card-btn ${isUsed ? "used" : ""} ${isArmed ? "armed" : ""}"
        data-ev-id="${c.id}" ${isUsed ? "disabled" : ""} title="${c.summary}">
        <div class="ev-tag">${isUsed ? "已出示" : c.tag}</div>
        <div class="ev-title">${c.title}</div>
      </button>`;
    })
    .join("");

  const armedCard = (scenario.evidence_cards || []).find((c) => c.id === state.armedEvidenceId);
  $("armed-evidence-label").textContent = armedCard ? `⚡ 已亮牌：${armedCard.title}` : "点击选择证据亮牌";
  $("armed-evidence-label").style.color = armedCard ? "#fde68a" : "#94a3b8";

  grid.querySelectorAll(".evidence-card-btn:not(:disabled)").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.evId;
      state.armedEvidenceId = state.armedEvidenceId === id ? null : id;
      audio.playSfx("evidence", { volume: 0.7 });
      renderEvidenceCards(scenario, usedIds);
    });
  });
}

function renderQuickPrompts(scenario) {
  const row = $("quick-prompts-row");
  row.innerHTML = (scenario.quick_actions || [])
    .map(
      (q, i) => `
    <button type="button" class="quick-chip" data-qidx="${i}">⚡ ${q.label}</button>`
    )
    .join("");
  row.querySelectorAll(".quick-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = scenario.quick_actions[Number(btn.dataset.qidx)];
      if (!q) return;
      audio.playSfx("click");
      state.selectedTactic = q.tactic || state.selectedTactic;
      renderStrategyWheel();
      $("battle-input").value = q.prompt;
      $("battle-input").focus();
    });
  });
}

function updateHighEqCount() {
  const n = state.bootstrap?.entitlements?.high_eq_hints ?? 0;
  $("high-eq-count").textContent = String(n);
}

async function triggerCutIn(title, sub, styleClass = "") {
  if (state.prefs.reducedMotion) return;
  const overlay = $("cutin-overlay");
  const banner = $("cutin-banner");
  const cam = $("battle-camera");

  $("cutin-title").textContent = title;
  $("cutin-sub").textContent = sub;
  banner.className = `cutin-banner ${styleClass}`;

  // Brief suspense silence + background dim before impact!
  audio.duckBgm(360);
  cam.classList.add("dimmed", "cam-critical");
  await sleep(Math.round(140 * state.prefs.animScale));

  overlay.classList.add("show");
  await sleep(Math.round(780 * state.prefs.animScale));

  overlay.classList.remove("show");
  cam.classList.remove("dimmed", "cam-critical");
}

async function handleTurnSubmit(e) {
  e.preventDefault();
  if (state.isSubmitting || !state.activeSession) return;
  const input = $("battle-input");
  const msg = input.value.trim();
  if (msg.length < 2) {
    showToast("请输入至少 2 个字的职场回应！", "error");
    return;
  }

  state.isSubmitting = true;
  $("btn-send-turn").disabled = true;
  $("btn-send-turn").textContent = "交锋中...";
  $("high-eq-drawer").classList.add("hidden");

  const sessionId = state.activeSession.session.id;
  const evId = state.armedEvidenceId;

  if (evId) {
    const card = state.activeSession.scenario.evidence_cards.find((c) => c.id === evId);
    audio.playSfx("evidence");
    if (card) await triggerCutIn(`出示证据！${card.title}`, "PRESENTING HARD EVIDENCE", "evidence");
  } else {
    audio.playSfx("click");
  }

  try {
    const updated = await api.submitTurn(sessionId, msg, state.selectedTactic, evId);
    state.activeSession = updated;
    state.armedEvidenceId = null;
    input.value = "";

    const { session, scenario, turns, last_evaluation } = updated;
    const latestOpp = [...turns].reverse().find((t) => t.speaker === "opponent");

    // Cinematic reaction choreography
    const cam = $("battle-camera");
    const anchor = $("char-anchor");

    if (last_evaluation.camera_cue === "breakdown_victory") {
      audio.playSfx("breakdown");
      await triggerCutIn("对手彻底破防！", "OPPONENT BREAKDOWN · VICTORY", "breakdown");
    } else if (last_evaluation.camera_cue === "critical_closeup") {
      audio.playSfx("critical");
      await triggerCutIn("破防暴击！", `CRITICAL COUNTER · ${last_evaluation.strategy_label_cn}`, "");
      anchor.classList.remove("recoil");
      void anchor.offsetWidth;
      anchor.classList.add("recoil");
    } else if (last_evaluation.camera_cue === "pressure_shake") {
      audio.playSfx("bad_move");
      cam.classList.add("cam-pressure");
      setTimeout(() => cam.classList.remove("cam-pressure"), 420);
    } else if (last_evaluation.argument_quality >= 62) {
      audio.playSfx("strong_arg");
      cam.classList.add("cam-closeup");
      setTimeout(() => cam.classList.remove("cam-closeup"), 550);
    } else {
      audio.playSfx("round_next");
    }

    // Emotion-matched stinger & sprite transition
    setCharacterEmotion(scenario, session.emotion);
    if (session.emotion === "shocked") audio.playSfx("emotion_shock");
    else if (session.emotion === "annoyed") audio.playSfx("emotion_annoyed");
    else if (session.emotion === "amused") audio.playSfx("emotion_smug");

    // Meter SFX
    if (last_evaluation.breakdown_delta >= 12) audio.playSfx("meter_up", { volume: 0.7 });
    else if (last_evaluation.stress_delta >= 10) audio.playSfx("meter_down", { volume: 0.75 });

    // Adaptive BGM escalation in high-stakes climax!
    if (session.status === "ACTIVE" && (session.breakdown_meter >= 70 || session.stress_meter >= 75)) {
      audio.playBgm("bgm_critical", 0.7);
    }

    renderBattleHud(session, scenario, last_evaluation);
    renderEvidenceCards(scenario, session.used_evidence);

    $("vn-speaker-name").textContent = scenario.opponent.name;
    $("vn-opp-tactic").textContent = last_evaluation.opponent_tactic_used || "职场反制";
    $("vn-feedback-bar").classList.remove("hidden");
    $("vn-feedback-text").textContent = `💡 ${last_evaluation.tactical_feedback}`;
    $("vn-quality-badge").textContent = `论点评分 ${last_evaluation.argument_quality}/100`;

    typewriterReveal(latestOpp ? latestOpp.text : "");

    // Handle Victory or Defeat Finale
    if (session.status !== "ACTIVE") {
      await sleep(Math.round(1450 * Math.max(0.3, state.prefs.animScale)));
      await openResultScreen(updated);
      await refreshBootstrap();
    }
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    state.isSubmitting = false;
    $("btn-send-turn").disabled = false;
    $("btn-send-turn").textContent = "反击发言 ↵";
    if (state.activeSession?.session?.status === "ACTIVE") {
      input.focus();
    }
  }
}

async function handleRequestHighEQ() {
  if (!state.activeSession) return;
  try {
    audio.playSfx("item_use");
    const res = await api.requestHighEQ(state.activeSession.session.id);
    state.bootstrap.entitlements.high_eq_hints = res.remaining_hints;
    updateHighEqCount();

    const drawer = $("high-eq-drawer");
    drawer.classList.remove("hidden");
    drawer.innerHTML = res.options
      .map(
        (opt, i) => `
      <button type="button" class="high-eq-card" data-heq="${i}">
        <div style="font-size:12px;font-weight:900;color:#f5d0fe;margin-bottom:4px">${opt.style}</div>
        <div style="font-size:12.5px;color:#fff;line-height:1.45;margin-bottom:4px">${opt.text}</div>
        <div style="font-size:11px;color:#94a3b8">${opt.why}</div>
      </button>`
      )
      .join("");
    drawer.querySelectorAll(".high-eq-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        const opt = res.options[Number(btn.dataset.heq)];
        audio.playSfx("click");
        state.selectedTactic = opt.tactic || state.selectedTactic;
        renderStrategyWheel();
        $("battle-input").value = opt.text;
        drawer.classList.add("hidden");
        $("battle-input").focus();
      });
    });
    showToast(`高情商军师已生成 3 套反击方案（剩余 ${res.remaining_hints} 次）`, "success");
  } catch (err) {
    if (err.status === 402) {
      openModal("modal-store");
    }
    showToast(err.message, "error");
  }
}

// === Result Screen & Social Sharing Studio ===
async function openResultScreen(data) {
  const { session, scenario, turns } = data;
  const isWin = session.status === "VICTORY";

  audio.playSfx(isWin ? "victory" : "defeat");
  audio.playBgm(isWin ? "bgm_victory" : "bgm_defeat", 0.9);
  await switchScreen("screen-result", isWin ? "VICTORY · 反杀成功" : "DEFEAT · 惜败收场");

  const medal = $("res-rank-medal");
  medal.textContent = session.rank || "B";
  medal.classList.toggle("defeat", !isWin);

  const badge = $("res-outcome-badge");
  badge.className = isWin ? "badge-free" : "badge-premium";
  badge.textContent = isWin ? "🏆 反杀胜利 VICTORY" : "💔 惜败收场 DEFEAT";

  $("res-scenario-title").textContent = scenario.title;
  $("res-opp-name").textContent = `对手：${scenario.opponent.nickname} · 难度 ${session.difficulty.toUpperCase()}`;
  $("res-commentary").textContent = session.ai_commentary || "";

  $("res-stats-grid").innerHTML = `
    <div class="stat-tile"><div class="k">使用回合</div><div class="v">${session.current_round} / ${session.max_rounds}</div></div>
    <div class="stat-tile"><div class="k">对手破防度</div><div class="v" style="color:#fda4af">${session.breakdown_meter}%</div></div>
    <div class="stat-tile"><div class="k">我方压力值</div><div class="v" style="color:#7dd3fc">${session.stress_meter}%</div></div>
    <div class="stat-tile"><div class="k">${scenario.objective.label}</div><div class="v" style="color:#6ee7b7">${session.objective_value}${scenario.objective.unit}</div></div>
  `;

  const ach = session.meta?.achievements || [];
  $("res-achievements").innerHTML = ach.length
    ? ach.map((a) => `<span class="badge-unlocked">🏅 成就：${a}</span>`).join("")
    : `<span class="persona-tag">完成对局解锁更多成就</span>`;

  // Initialize sharing studio state
  const playerTurns = turns.filter((t) => t.speaker === "player");
  state.shareMode = "poster";
  state.shareSelectedQuote =
    session.meta?.best_turn?.text || (playerTurns[0]?.text ?? "用逻辑和证据说话，不吃职场画饼！");
  state.shareSelectedTurnIds = new Set(turns.filter((t) => t.speaker !== "system").map((t) => t.id));

  document.querySelectorAll(".share-tab").forEach((b) =>
    b.classList.toggle("active", b.dataset.shareMode === "poster")
  );
  renderShareSubcontrols();
  await renderActiveShareCanvas();
}

function renderShareSubcontrols() {
  const host = $("share-subcontrols");
  const { turns } = state.activeSession;

  if (state.shareMode === "quote") {
    const playerTurns = turns.filter((t) => t.speaker === "player");
    host.innerHTML = `
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <select class="field-select" id="share-quote-select" style="flex:1;min-width:220px">
          ${playerTurns
            .map(
              (t) =>
                `<option value="${t.text.replace(/"/g, "&quot;")}" ${t.text === state.shareSelectedQuote ? "selected" : ""}>R${t.round_number}: ${t.text.slice(0, 34)}${t.text.length > 34 ? "…" : ""}</option>`
            )
            .join("")}
        </select>
        <div class="diff-selector">
          <button type="button" class="diff-pill ${state.shareQuoteFormat === "square" ? "active" : ""}" data-qfmt="square">1:1 方形</button>
          <button type="button" class="diff-pill ${state.shareQuoteFormat === "vertical" ? "active" : ""}" data-qfmt="vertical">9:16 竖屏</button>
          <button type="button" class="diff-pill ${state.shareQuoteFormat === "landscape" ? "active" : ""}" data-qfmt="landscape">16:9 横屏</button>
        </div>
      </div>`;
    $("share-quote-select")?.addEventListener("change", (e) => {
      state.shareSelectedQuote = e.target.value;
      renderActiveShareCanvas();
    });
    host.querySelectorAll("[data-qfmt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.shareQuoteFormat = btn.dataset.qfmt;
        renderShareSubcontrols();
        renderActiveShareCanvas();
      });
    });
  } else if (state.shareMode === "long") {
    const dlg = turns.filter((t) => t.speaker !== "system");
    host.innerHTML = `
      <div style="max-height:110px;overflow-y:auto;padding:8px;border-radius:10px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.1);display:flex;flex-direction:column;gap:4px">
        ${dlg
          .map(
            (t) => `
          <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer">
            <input type="checkbox" class="long-turn-chk" value="${t.id}" ${state.shareSelectedTurnIds.has(t.id) ? "checked" : ""} />
            <span style="color:${t.speaker === "player" ? "#fde68a" : "#7dd3fc"}">[${t.speaker === "player" ? "我" : "对方"} R${t.round_number}]</span>
            <span style="color:#cbd5e1">${t.text.slice(0, 48)}${t.text.length > 48 ? "…" : ""}</span>
          </label>`
          )
          .join("")}
      </div>`;
    host.querySelectorAll(".long-turn-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        if (chk.checked) state.shareSelectedTurnIds.add(chk.value);
        else state.shareSelectedTurnIds.delete(chk.value);
        renderActiveShareCanvas();
      });
    });
  } else {
    host.innerHTML = "";
  }
}

async function renderActiveShareCanvas() {
  if (!state.activeSession) return;
  const canvas = $("share-preview-canvas");
  const { session, scenario, turns } = state.activeSession;
  const playerName = state.bootstrap?.user?.display_name || "职场挑战者";
  const redact = Boolean($("share-redact-toggle")?.checked);

  if (state.shareMode === "poster") {
    await renderVictoryPoster(canvas, { session, scenario, playerName, redact });
  } else if (state.shareMode === "quote") {
    await renderQuoteCard(canvas, {
      session,
      scenario,
      quoteText: state.shareSelectedQuote,
      format: state.shareQuoteFormat,
      playerName,
      redact,
    });
  } else if (state.shareMode === "comic") {
    await renderConversationComic(canvas, { session, scenario, turns, playerName, redact });
  } else if (state.shareMode === "long") {
    const selectedTurns = turns.filter((t) => state.shareSelectedTurnIds.has(t.id));
    await renderLongTranscript(canvas, { session, scenario, selectedTurns, playerName, redact });
  }
}

// === Store & Alipay Vibe Pay Checkout ===
function renderStoreModal() {
  const { products, entitlements, payment_status } = state.bootstrap;
  $("store-env-notice").innerHTML = `
    <strong>支付环境：${payment_status.environment.toUpperCase()} (${payment_status.provider_name})</strong><br/>
    ${payment_status.notice}
  `;

  const grid = $("store-products-grid");
  grid.innerHTML = products
    .map((p) => {
      const allPerm = p.grants.every((g) => g.grant_type === "permanent");
      const owned = allPerm && p.grants.every((g) => entitlements.permanent.includes(g.entitlement_key));
      return `
      <div class="product-card ${p.is_primary_validation_target ? "primary-target" : ""}">
        <div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:6px">
            <span class="badge-premium">${p.badge || "官方商品"}</span>
            <span style="font-size:11px;color:#94a3b8">${p.is_provisional_price ? "试行价" : ""}</span>
          </div>
          <h4 style="font-size:16px;font-weight:900;margin-bottom:4px">${p.name}</h4>
          <p style="font-size:12px;color:#94a3b8;line-height:1.5">${p.description}</p>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:8px">
          <div class="price-tag">${p.price_display}</div>
          <button class="btn-primary btn-buy-product" data-product-id="${p.product_id}" ${owned ? "disabled" : ""}>
            ${owned ? "✓ 已永久拥有" : "创建订单购买"}
          </button>
        </div>
      </div>`;
    })
    .join("");

  grid.querySelectorAll(".btn-buy-product:not(:disabled)").forEach((btn) => {
    btn.addEventListener("click", () => handleCreateOrder(btn.dataset.productId));
  });
  refreshOrderHistory();
}

async function handleCreateOrder(productId) {
  audio.playSfx("click");
  try {
    const res = await api.createOrder(productId);
    const order = res.order;
    state.activeCheckoutOrder = order;
    state.lastSignedMockEvent = null;

    $("checkout-drawer").classList.remove("hidden");
    $("checkout-env-tag").textContent = order.is_mock ? "LOCAL MOCK" : order.environment.toUpperCase();
    $("checkout-title").textContent = `${order.product_name} · ${order.amount_display}`;
    $("checkout-order-no").textContent = `订单号: ${order.out_trade_no}`;
    $("checkout-desc").textContent = order.environment_notice || "";
    $("checkout-audit-log").textContent = JSON.stringify(
      { step: "ORDER_CREATED_SERVER_SIDE", out_trade_no: order.out_trade_no, amount_fen: order.amount_fen, status: order.status },
      null,
      2
    );

    $("mock-cashier-controls").classList.toggle("hidden", !order.is_mock);
    $("live-cashier-controls").classList.toggle("hidden", order.is_mock);
    $("btn-mock-replay-dup").classList.add("hidden");

    if (order.reused_pending) {
      showToast(`已复用未支付的待支付订单 ${order.out_trade_no}，避免重复下单。`, "info");
    }

    if (!order.is_mock && order.checkout_url) {
      $("live-checkout-link").href = order.checkout_url;
    }
    await refreshOrderHistory();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleReconcileOrder(outTradeNo, showReturnBanner = false) {
  const banner = $("payment-return-banner");
  if (showReturnBanner && banner) {
    banner.classList.remove("hidden");
    $("payment-return-title").textContent = "🔄 已从收银台返回，正在向服务端查单确认……";
    $("payment-return-desc").textContent = `正在核验订单 ${outTradeNo} 的真实支付状态（绝不凭页面跳转直接解锁）。`;
    $("payment-return-actions").innerHTML = "";
  }
  try {
    const res = await api.reconcileOrder(outTradeNo);
    const ord = res.order;
    $("checkout-audit-log").textContent = JSON.stringify(res, null, 2);
    await refreshBootstrap();

    if (showReturnBanner && banner) {
      banner.classList.remove("hidden");
      if (res.unlocked) {
        $("payment-return-title").textContent = `✅ 服务端已确认支付！已解锁：${ord.product_name}`;
        $("payment-return-desc").textContent = "对应权益已永久绑定至您当前的游戏档案，您可以直接返回游戏体验！";
        $("payment-return-actions").innerHTML = `
          <button class="btn-primary" id="btn-ret-play-now">🎮 返回游戏开始体验</button>
          <button class="btn-secondary" id="btn-ret-save-rec">🛟 生成游客恢复码保护存档</button>`;
        $("btn-ret-play-now")?.addEventListener("click", () => {
          closeModal("modal-store");
          if (ord.product_id === "scenario_blame") {
            state.selectedScenarioId = "blame";
            renderMenuScenarios();
            switchScreen("screen-menu", "UNLOCKED SCENARIO");
          } else if (ord.product_id === "scenario_client") {
            state.selectedScenarioId = "client";
            renderMenuScenarios();
            switchScreen("screen-menu", "UNLOCKED SCENARIO");
          }
        });
        $("btn-ret-save-rec")?.addEventListener("click", () => handleRotateRecoveryInStore());
      } else {
        $("payment-return-title").textContent = `⏳ 订单状态：${ord.status}（尚未扣款 / 未发放权益）`;
        $("payment-return-desc").textContent = res.message || "如您已在支付宝完成付款但状态尚未同步，请点击重新查单；如已放弃付款可取消此待支付订单。";
        $("payment-return-actions").innerHTML = `
          <button class="btn-primary" id="btn-ret-recheck">🔄 重新服务端查单</button>
          ${ord.checkout_url ? `<a class="btn-secondary" href="${ord.checkout_url}" target="_blank" rel="noopener" style="text-decoration:none">💳 继续前往收银台</a>` : ""}
          ${ord.status === "PENDING" ? `<button class="mini-btn danger" id="btn-ret-cancel">取消待支付订单</button>` : ""}
          <button class="btn-secondary" id="btn-ret-back-game">← 返回游戏继续试玩</button>`;
        $("btn-ret-recheck")?.addEventListener("click", () => handleReconcileOrder(outTradeNo, true));
        $("btn-ret-cancel")?.addEventListener("click", () => handleCancelPendingOrder(outTradeNo));
        $("btn-ret-back-game")?.addEventListener("click", () => closeModal("modal-store"));
      }
    } else {
      showToast(res.message, res.unlocked ? "success" : "info");
    }
    if (res.unlocked) {
      audio.playSfx("payment_success");
    }
  } catch (err) {
    if (showReturnBanner && banner) {
      $("payment-return-title").textContent = "⚠️ 支付核验未通过";
      $("payment-return-desc").textContent = err.message;
    }
    showToast(err.message, "error");
  }
}

async function handleCancelPendingOrder(outTradeNo) {
  try {
    await api.cancelOrder(outTradeNo);
    audio.playSfx("bad_move");
    showToast("待支付订单已取消，未发放任何权益。", "info");
    $("payment-return-banner")?.classList.add("hidden");
    await refreshBootstrap();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleRotateRecoveryInStore() {
  try {
    const res = await api.rotateRecoveryCode();
    $("store-recovery-display")?.classList.remove("hidden");
    $("store-recovery-code-val").textContent = res.recovery_code;
    showToast("已生成新私密恢复码（仅展示本次），请立即复制保存！", "success");
    await refreshBootstrap();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function runMockAction(action) {
  if (!state.activeCheckoutOrder) return;
  const outNo = state.activeCheckoutOrder.out_trade_no;
  try {
    const res = await api.simulateMockPayment(outNo, action);
    state.lastSignedMockEvent = res.mock_event;
    $("checkout-audit-log").textContent = JSON.stringify(res.webhook_result, null, 2);

    if (action === "success") {
      $("btn-mock-replay-dup").classList.remove("hidden");
      audio.playSfx("payment_success");
      await refreshBootstrap();
      showUnlockCelebration(state.activeCheckoutOrder.product_name);
    } else {
      audio.playSfx("bad_move");
      await refreshOrderHistory();
      showToast(res.webhook_result.message || "已处理模拟状态", "info");
    }
  } catch (err) {
    audio.playSfx("bad_move");
    $("checkout-audit-log").textContent = JSON.stringify(
      { rejected: true, status: err.status, error: err.code, message: err.message },
      null,
      2
    );
    showToast(`安全拦截成功：${err.message}`, "success");
    await refreshOrderHistory();
  }
}

async function runDuplicateReplay() {
  if (!state.lastSignedMockEvent) return;
  try {
    const res = await api.replayWebhook(state.lastSignedMockEvent);
    $("checkout-audit-log").textContent = JSON.stringify({ replay_test: true, ...res }, null, 2);
    showToast("幂等验证通过：重复回调未重复发放权益！", "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function showUnlockCelebration(productName) {
  audio.playSfx("unlock");
  $("unlock-title").textContent = `🎉 已解锁：${productName}`;
  $("unlock-desc").textContent = "服务端已完成签名与金额校验，权益已持久写入账号数据库！";
  $("unlock-celebration").classList.remove("hidden");
}

async function refreshOrderHistory() {
  try {
    const { orders } = await api.listOrders();
    const list = $("store-orders-list");
    if (!orders.length) {
      list.innerHTML = `<div style="color:#64748b">暂无订单记录。推荐点击上方「付费剧本：甩锅风暴眼 (¥1.99)」体验完整支付与安全验证闭环。</div>`;
      return;
    }
    list.innerHTML = orders
      .map(
        (o) => `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;padding:10px 12px;border-radius:11px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.09)">
        <div>
          <strong>${o.product_name}</strong> · <span style="color:#fde68a">${o.amount_display}</span>
          <span style="margin-left:6px;font-family:var(--font-mono);color:#94a3b8">${o.out_trade_no}</span>
          <span class="env-pill ${o.status === "PAID" ? "live" : "demo"}" style="margin-left:6px">${o.status}</span>
          <span style="font-size:11px;color:#94a3b8;margin-left:6px">[${o.environment}]</span>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${
            o.status === "PENDING"
              ? `<button class="btn-secondary btn-reconcile-order" data-order-no="${o.out_trade_no}" style="padding:4px 10px;font-size:11.5px">🔄 核验状态</button>
                 <button class="mini-btn danger btn-cancel-order" data-order-no="${o.out_trade_no}" style="padding:4px 10px;font-size:11.5px">取消订单</button>`
              : ""
          }
          ${
            o.status === "PAID"
              ? `<button class="btn-secondary btn-refund-order" data-order-no="${o.out_trade_no}" style="padding:4px 10px;font-size:11.5px">退款并回收权益</button>`
              : ""
          }
        </div>
      </div>`
      )
      .join("");
    list.querySelectorAll(".btn-reconcile-order").forEach((btn) => {
      btn.addEventListener("click", () => handleReconcileOrder(btn.dataset.orderNo, true));
    });
    list.querySelectorAll(".btn-cancel-order").forEach((btn) => {
      btn.addEventListener("click", () => handleCancelPendingOrder(btn.dataset.orderNo));
    });
    list.querySelectorAll(".btn-refund-order").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const r = await api.refundOrder(btn.dataset.orderNo);
          showToast(`退款完成：已回收 ${r.refund_result.revoked_entitlements} 项对应权益`, "info");
          await refreshBootstrap();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  } catch (_) {}
}

// === Stats, History & Settings ===
function renderStatsModal() {
  const { stats, entitlements } = state.bootstrap;
  $("stats-content").innerHTML = `
    <div class="result-stats-grid" style="margin-top:0">
      <div class="stat-tile"><div class="k">总交锋场次</div><div class="v">${stats.total_games}</div></div>
      <div class="stat-tile"><div class="k">反杀胜场</div><div class="v" style="color:#6ee7b7">${stats.victories}</div></div>
      <div class="stat-tile"><div class="k">综合胜率</div><div class="v" style="color:#fde68a">${stats.win_rate}%</div></div>
      <div class="stat-tile"><div class="k">高情商锦囊余量</div><div class="v" style="color:#f5d0fe">${entitlements.high_eq_hints} 次</div></div>
    </div>
    <h3 style="font-size:14px;font-weight:800;margin:12px 0 8px">最近对局记录</h3>
    <div style="display:flex;flex-direction:column;gap:6px">
      ${
        stats.recent_sessions.length
          ? stats.recent_sessions
              .map(
                (s) => `
        <div style="padding:8px 12px;border-radius:10px;background:rgba(255,255,255,0.04);display:flex;justify-content:space-between;font-size:13px">
          <span>剧本：${s.scenario_id}</span>
          <span>${s.status} · 评级 ${s.rank || "-"} · 破防 ${s.breakdown_meter}%</span>
        </div>`
              )
              .join("")
          : `<div style="color:#64748b;font-size:13px">还没有对局记录，快去挑战画饼周总吧！</div>`
      }
    </div>
  `;
}

function renderHistoryModal() {
  if (!state.activeSession) return;
  const { turns, scenario } = state.activeSession;
  $("history-list").innerHTML = turns
    .map((t) => {
      const isP = t.speaker === "player";
      const isS = t.speaker === "system";
      const bg = isS
        ? "rgba(255,255,255,0.04)"
        : isP
        ? "rgba(245,158,11,0.14)"
        : "rgba(56,189,248,0.12)";
      const label = isS ? "🎬 旁白" : isP ? `我方 [R${t.round_number}]` : `${scenario.opponent.name} [R${t.round_number}]`;
      return `
      <div style="padding:10px 13px;border-radius:12px;background:${bg};border:1px solid rgba(255,255,255,0.08)">
        <div style="font-size:11.5px;font-weight:800;color:#fde68a;margin-bottom:4px">${label}</div>
        <div style="font-size:13.5px;line-height:1.55">${t.text}</div>
      </div>`;
    })
    .join("");
  openModal("modal-history");
}

function syncSettingsPanel() {
  $("set-bgm-vol").value = String(Math.round(audio.bgmVolume * 100));
  $("set-sfx-vol").value = String(Math.round(audio.sfxVolume * 100));
  $("set-muted").checked = audio.muted;
  $("btn-quick-mute").textContent = audio.muted ? "🔇" : "🔊";
  if ($("btn-home-mute")) $("btn-home-mute").textContent = audio.muted ? "🔇" : "🔊";
  $("set-anim-speed").value = String(state.prefs.animScale);
  $("set-reduced-motion").checked = Boolean(state.prefs.reducedMotion);
  $("set-display-name").value = state.bootstrap?.user?.display_name || "职场挑战者";
  const u = state.bootstrap?.user;
  if ($("set-identity-summary") && u) {
    $("set-identity-summary").textContent = !u.is_guest && u.username
      ? `当前身份：正式注册账号「${u.username}」（已支持跨设备密码登录）`
      : `当前身份：游客档案「${u.display_name}」（可随时生成恢复码或升级注册保留存档）`;
  }
}

async function handleUrlShortcuts() {
  const params = new URLSearchParams(window.location.search);
  const storeParam = params.get("store");
  const authParam = params.get("auth");
  const payReturn = params.get("payment_return");
  const outTradeNo = params.get("out_trade_no");

  if (payReturn === "1") {
    renderStoreModal();
    openModal("modal-store");
    if (outTradeNo) {
      await handleReconcileOrder(outTradeNo, true);
    } else {
      const { orders } = await api.listOrders().catch(() => ({ orders: [] }));
      const latestPending = (orders || []).find((o) => o.status === "PENDING") || orders?.[0];
      if (latestPending) {
        await handleReconcileOrder(latestPending.out_trade_no, true);
      }
    }
    return;
  }
  if (storeParam === "1") {
    renderStoreModal();
    openModal("modal-store");
    return;
  }
  if (authParam && ["login", "register", "recover"].includes(authParam)) {
    openAccountPortal(authParam);
  }
}

function handleChallengeUrlParams() {
  const params = new URLSearchParams(window.location.search);
  const ch = params.get("challenge");
  if (!ch) return;
  const diff = params.get("difficulty") || "normal";
  const rank = params.get("rank");
  const rounds = params.get("rounds");
  const { builtIns } = getAllSelectableScenarios();
  const target = builtIns.find((s) => s.id === ch);
  if (target) {
    state.selectedScenarioId = target.id;
    if (["normal", "hard", "nightmare"].includes(diff)) state.selectedDifficulty = diff;
    document.querySelectorAll(".diff-pill").forEach((b) =>
      b.classList.toggle("active", b.dataset.diff === state.selectedDifficulty)
    );
    renderMenuScenarios();
    switchScreen("screen-menu", "CHALLENGE INVITATION");
    $("challenge-banner").classList.remove("hidden");
    $("challenge-banner-text").textContent = `⚔️ 好友向你发起《${target.title}》挑战${rank ? `（战绩 ${rank} 级 / ${rounds || "?"} 回合）` : ""}，你敢迎战吗？`;
  }
}

// === v2.0 Living AI Characters Controller ===
const livingCtrl = new LivingUIController({
  getState: () => state,
  refreshBootstrap,
  switchScreen,
  openModal,
  closeModal,
  showToast,
  launchChallengeScenario: async (scenarioId) => {
    state.selectedScenarioId = scenarioId;
    renderMenuScenarios();
    await switchScreen("screen-menu", "CHALLENGE MODE");
  },
});

// === Custom Studio Controller (legacy challenge modal preserved) ===
const studioCtrl = new CustomStudioController({
  api,
  audio,
  showToast,
  onCreated: async (char) => {
    closeModal("modal-studio");
    state.selectedScenarioId = `custom:${char.id}`;
    await refreshBootstrap();
  },
});

// === Bind All Global UI Events ===
function bindEvents() {
  $("btn-home-store")?.addEventListener("click", () => {
    renderStoreModal();
    openModal("modal-store");
  });
  $("btn-home-stats")?.addEventListener("click", () => {
    renderStatsModal();
    openModal("modal-stats");
  });
  $("btn-home-settings")?.addEventListener("click", () => openModal("modal-settings"));
  $("btn-chat-settings")?.addEventListener("click", () => openModal("modal-settings"));
  $("btn-home-mute")?.addEventListener("click", () => {
    const m = audio.toggleMute();
    $("btn-home-mute").textContent = m ? "🔇" : "🔊";
    $("btn-quick-mute").textContent = m ? "🔇" : "🔊";
    $("set-muted").checked = m;
  });
  $("btn-hero-challenge-mode")?.addEventListener("click", () => {
    audio.playSfx("click");
    switchScreen("screen-menu", "CHALLENGE MODES");
  });
  $("btn-menu-to-home")?.addEventListener("click", () => {
    audio.playSfx("click");
    switchScreen("screen-home", "HOME");
  });

  $("btn-open-store").addEventListener("click", () => {
    renderStoreModal();
    openModal("modal-store");
  });
  $("btn-open-studio").addEventListener("click", () => openModal("modal-studio"));
  $("btn-open-stats").addEventListener("click", () => {
    renderStatsModal();
    openModal("modal-stats");
  });
  $("btn-open-settings").addEventListener("click", () => openModal("modal-settings"));
  $("btn-battle-settings").addEventListener("click", () => openModal("modal-settings"));
  $("btn-open-history").addEventListener("click", renderHistoryModal);
  $("btn-close-unlock").addEventListener("click", () => $("unlock-celebration").classList.add("hidden"));
  $("btn-dismiss-challenge").addEventListener("click", () => $("challenge-banner").classList.add("hidden"));

  $("btn-quick-mute").addEventListener("click", () => {
    const m = audio.toggleMute();
    $("btn-quick-mute").textContent = m ? "🔇" : "🔊";
    $("set-muted").checked = m;
  });

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });
  document.querySelectorAll(".modal-backdrop").forEach((bd) => {
    bd.addEventListener("click", (e) => {
      if (e.target === bd) closeModal(bd.id);
    });
  });

  document.querySelectorAll(".diff-pill[data-diff]").forEach((btn) => {
    btn.addEventListener("click", () => {
      audio.playSfx("click");
      state.selectedDifficulty = btn.dataset.diff;
      document.querySelectorAll(".diff-pill[data-diff]").forEach((b) =>
        b.classList.toggle("active", b === btn)
      );
    });
  });

  $("btn-start-battle").addEventListener("click", startSelectedBattle);
  $("btn-back-menu").addEventListener("click", async () => {
    audio.playSfx("click");
    audio.playBgm("bgm_menu", 0.8);
    await switchScreen("screen-menu", "MAIN MENU");
    await refreshBootstrap();
  });

  $("vn-dialogue-panel").addEventListener("click", () => {
    if (state.typewriterTimer) finishTypewriter();
  });

  $("battle-form").addEventListener("submit", handleTurnSubmit);
  $("btn-use-high-eq").addEventListener("click", handleRequestHighEQ);

  // Result & Sharing controls
  $("btn-replay-scenario").addEventListener("click", startSelectedBattle);
  $("btn-result-menu").addEventListener("click", async () => {
    audio.playSfx("click");
    audio.playBgm("bgm_menu", 0.8);
    await switchScreen("screen-menu", "MAIN MENU");
  });

  document.querySelectorAll(".share-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      audio.playSfx("click");
      state.shareMode = tab.dataset.shareMode;
      document.querySelectorAll(".share-tab").forEach((t) => t.classList.toggle("active", t === tab));
      renderShareSubcontrols();
      renderActiveShareCanvas();
    });
  });

  $("share-redact-toggle").addEventListener("change", () => renderActiveShareCanvas());

  $("btn-download-png").addEventListener("click", () => {
    audio.playSfx("click");
    const canvas = $("share-preview-canvas");
    downloadCanvasPng(canvas, `workplace-counterattack-${state.shareMode}-${Date.now()}.png`);
    showToast("高清 PNG 图片已开始下载！", "success");
  });

  $("btn-copy-share-text").addEventListener("click", async () => {
    if (!state.activeSession) return;
    const txt = buildChallengeShareText(
      state.activeSession.session,
      state.activeSession.scenario,
      Boolean($("share-redact-toggle")?.checked)
    );
    try {
      await navigator.clipboard.writeText(txt);
      showToast("战绩挑战文案已复制到剪贴板！", "success");
    } catch (_) {
      showToast(txt, "info");
    }
  });

  $("btn-copy-challenge-link").addEventListener("click", async () => {
    if (!state.activeSession) return;
    const { session } = state.activeSession;
    const link = buildChallengeLink(session.scenario_id, session.difficulty, session.rank, session.current_round);
    try {
      await navigator.clipboard.writeText(link);
      showToast("有效挑战链接已复制！", "success");
    } catch (_) {
      showToast(link, "info");
    }
  });

  $("btn-native-share").addEventListener("click", async () => {
    if (!state.activeSession) return;
    const { session, scenario } = state.activeSession;
    const url = buildChallengeLink(session.scenario_id, session.difficulty, session.rank, session.current_round);
    const text = buildChallengeShareText(session, scenario, Boolean($("share-redact-toggle")?.checked));
    if (navigator.share) {
      try {
        await navigator.share({ title: "职场反杀局挑战书", text, url });
      } catch (_) {}
    } else {
      showToast("当前浏览器不支持原生分享，请直接下载 PNG 或复制挑战链接。", "info");
    }
  });

  // Prominent Account Portal & Logout buttons
  $("btn-open-login")?.addEventListener("click", () => openAccountPortal("login"));
  $("btn-open-register")?.addEventListener("click", () => openAccountPortal("register"));
  $("btn-open-recover")?.addEventListener("click", () => openAccountPortal("recover"));
  $("btn-account-manage")?.addEventListener("click", () => openAccountPortal("recover"));
  $("btn-settings-open-account")?.addEventListener("click", () => {
    closeModal("modal-settings");
    openAccountPortal("login");
  });

  $("btn-home-logout")?.addEventListener("click", async () => {
    try {
      await api.logout();
      await api.initSession();
      await refreshBootstrap();
      showToast("已退出登录，当前切换为全新游客试玩档案。", "info");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.querySelectorAll("[data-auth-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      audio.playSfx("click");
      switchAccountTab(btn.dataset.authTab);
    });
  });

  $("form-auth-login")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const u = $("auth-login-user").value.trim();
    const p = $("auth-login-pass").value;
    try {
      await api.loginAccount(u, p);
      $("auth-login-pass").value = "";
      closeModal("modal-account");
      await refreshBootstrap();
      audio.playSfx("unlock");
      showToast(`欢迎回来，${u}！已载入您的全部角色、对局与权益。`, "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("form-auth-register")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const u = $("auth-reg-user").value.trim();
    const p1 = $("auth-reg-pass").value;
    const p2 = $("auth-reg-pass2").value;
    if (p1 !== p2) {
      showToast("两次输入的密码不一致，请核对。", "error");
      return;
    }
    try {
      const res = await api.registerAccount(u, p1, u);
      $("auth-reg-pass").value = "";
      $("auth-reg-pass2").value = "";
      closeModal("modal-account");
      await refreshBootstrap();
      audio.playSfx("unlock");
      showToast(
        res.upgraded_from_guest
          ? `注册成功！原游客档案中的角色、对局与订单已全部保留至账号「${u}」！`
          : `账号「${u}」注册成功并已自动登录！`,
        "success"
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("form-auth-recover")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = $("auth-recover-code").value.trim();
    if (!code) return;
    try {
      const res = await api.recoverAccount(code);
      $("auth-recover-code").value = "";
      $("account-new-recovery-box")?.classList.remove("hidden");
      $("account-new-recovery-msg").textContent = "✅ 档案已找回！旧会话已注销、旧码已失效，请立即保存这枚新恢复码：";
      $("account-new-recovery-val").textContent = res.new_recovery_code;
      await refreshBootstrap();
      audio.playSfx("unlock");
      showToast("原游客档案、角色、订单与权益已找回！请保存新恢复码。", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("btn-account-gen-recovery")?.addEventListener("click", async () => {
    try {
      const res = await api.rotateRecoveryCode();
      $("account-new-recovery-box")?.classList.remove("hidden");
      $("account-new-recovery-msg").textContent = "🔑 新私密恢复码已签发（仅展示本次，旧码已作废）：";
      $("account-new-recovery-val").textContent = res.recovery_code;
      showToast("已生成新恢复码，请立即复制保存！", "success");
      await refreshBootstrap();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("btn-copy-account-recovery")?.addEventListener("click", async () => {
    const val = $("account-new-recovery-val")?.textContent?.trim();
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      showToast("新恢复码已复制到剪贴板，请粘到备忘录妥善保存！", "success");
    } catch (_) {
      showToast("请手动选中上方恢复码复制保存。", "info");
    }
  });

  // Store Guest Recovery & Live Checkout Controls
  $("btn-store-gen-recovery")?.addEventListener("click", handleRotateRecoveryInStore);
  $("btn-store-upgrade-reg")?.addEventListener("click", () => {
    closeModal("modal-store");
    openAccountPortal("register");
  });
  $("btn-store-open-recover")?.addEventListener("click", () => {
    closeModal("modal-store");
    openAccountPortal("recover");
  });
  $("btn-copy-store-recovery")?.addEventListener("click", async () => {
    const val = $("store-recovery-code-val")?.textContent?.trim();
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      showToast("私密恢复码已复制！", "success");
    } catch (_) {
      showToast("请手动复制上方恢复码。", "info");
    }
  });
  $("btn-hide-store-recovery")?.addEventListener("click", () => {
    $("store-recovery-display")?.classList.add("hidden");
    $("store-recovery-code-val").textContent = "";
  });
  $("btn-live-reconcile")?.addEventListener("click", () => {
    if (state.activeCheckoutOrder) handleReconcileOrder(state.activeCheckoutOrder.out_trade_no, true);
  });
  $("btn-live-cancel")?.addEventListener("click", () => {
    if (state.activeCheckoutOrder) handleCancelPendingOrder(state.activeCheckoutOrder.out_trade_no);
  });

  // Mock Cashier Security Test Actions
  $("btn-mock-pay-ok").addEventListener("click", () => runMockAction("success"));
  $("btn-mock-pay-fail").addEventListener("click", () => runMockAction("fail"));
  $("btn-mock-pay-cancel").addEventListener("click", () => runMockAction("cancel"));
  $("btn-mock-tamper-amt").addEventListener("click", () => runMockAction("tampered_amount"));
  $("btn-mock-tamper-sig").addEventListener("click", () => runMockAction("tampered_signature"));
  $("btn-mock-replay-dup").addEventListener("click", runDuplicateReplay);
  $("btn-refresh-orders").addEventListener("click", refreshOrderHistory);

  // Settings controls
  $("set-bgm-vol").addEventListener("input", (e) => audio.setBgmVolume(Number(e.target.value) / 100));
  $("set-sfx-vol").addEventListener("input", (e) => audio.setSfxVolume(Number(e.target.value) / 100));
  $("set-muted").addEventListener("change", (e) => {
    audio.setMuted(e.target.checked);
    $("btn-quick-mute").textContent = e.target.checked ? "🔇" : "🔊";
    if ($("btn-home-mute")) $("btn-home-mute").textContent = e.target.checked ? "🔇" : "🔊";
  });
  $("set-anim-speed").addEventListener("change", (e) => {
    state.prefs.animScale = Number(e.target.value);
    saveUiPrefs();
  });
  $("set-reduced-motion").addEventListener("change", (e) => {
    state.prefs.reducedMotion = e.target.checked;
    saveUiPrefs();
  });

  $("btn-save-name").addEventListener("click", async () => {
    const name = $("set-display-name").value.trim();
    if (!name) return;
    try {
      await api.updateProfile(name);
      showToast("玩家昵称已更新！", "success");
      await refreshBootstrap();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("btn-settings-rotate-code")?.addEventListener("click", async () => {
    try {
      const res = await api.rotateRecoveryCode();
      $("settings-recovery-box")?.classList.remove("hidden");
      $("set-recovery-code").textContent = res.recovery_code;
      showToast("新恢复码已签发，旧恢复码立即失效，请保存！", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  $("btn-copy-set-recovery")?.addEventListener("click", async () => {
    const val = $("set-recovery-code")?.textContent?.trim();
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      showToast("恢复码已复制到剪贴板！", "success");
    } catch (_) {}
  });
}

// === App Initialization ===
async function boot() {
  loadUiPrefs();
  bindEvents();
  livingCtrl.init();
  startMenuParticles();
  try {
    await api.initSession();
    await refreshBootstrap();
    handleChallengeUrlParams();
    await handleUrlShortcuts();
    await livingCtrl.checkImportCharParam();
  } catch (err) {
    showToast(`初始化失败: ${err.message}`, "error");
  }
}

boot();

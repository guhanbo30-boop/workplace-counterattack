/**
 * v2.0 Living AI Characters Controller (`living_ui.js`)
 * Powers:
 * 1. Character-Centered Homepage ("创造你的专属对手") + Animated Showcase + My Characters + Continue Conversations
 * 2. Immersive Character Creator (Natural Language Parser, Decoupled Appearance vs 8-Axis Personality)
 * 3. Cinematic Skippable "Character Awakening" Reveal Sequence (never fakes AI image generation!)
 * 4. Living Open-Ended Conversation Stage (8 Expressions, 5 Animation Personalities, 7 Postures,
 *    6 Emotional Lighting States, 8-State Adaptive Music, Relationship & Memory Visualization)
 * 5. Upgraded Social Sharing Studio (Character Intro Card, Relationship Report, Highlight, Comic, Sanitized Challenge Import)
 */

import { api } from "./api.js";
import { audio } from "./audio.js";
import {
  buildCharacterChallengeLink,
  downloadCanvasPng,
  renderCharacterIntroCard,
  renderLivingComic,
  renderLivingHighlight,
  renderRelationshipReport,
} from "./share.js";

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const BG_BY_ATMOS = {
  office: "/assets/backgrounds/bg_office.jpg",
  interview: "/assets/backgrounds/bg_interview.jpg",
  workspace: "/assets/backgrounds/bg_workspace.jpg",
  meeting: "/assets/backgrounds/bg_meeting.jpg",
};

const EMOTION_META_8 = {
  neutral: { label: "😐 平静观望", fx: "" },
  confident: {
    label: "😏 自信掌控",
    fx: `<g fill="#fbbf24" opacity="0.9"><path d="M88 18 L92 30 L104 34 L92 38 L88 50 L84 38 L72 34 L84 30 Z"/></g>`,
  },
  amused: {
    label: "😄 兴味轻笑",
    fx: `<g stroke="#f472b6" stroke-width="3" fill="none" stroke-linecap="round"><path d="M72 28 Q84 12 96 28"/><path d="M54 38 Q62 28 70 38"/></g>`,
  },
  annoyed: {
    label: "🤨 警惕不悦",
    fx: `<g stroke="#fb923c" stroke-width="3.5" fill="none" stroke-linecap="round"><path d="M74 22 L84 32 L74 42"/><path d="M98 22 L88 32 L98 42"/></g>`,
  },
  angry: {
    label: "😠 锋利动怒",
    fx: `<g stroke="#f43f5e" stroke-width="4.5" fill="none" stroke-linecap="round"><path d="M72 18 L84 30 L72 42"/><path d="M100 18 L88 30 L100 42"/><path d="M78 12 L86 22 L94 12"/><path d="M78 48 L86 38 L94 48"/></g>`,
  },
  surprised: {
    label: "😮 意外吃惊",
    fx: `<g><path d="M86 14 C86 14 100 36 100 46 A14 14 0 1 1 72 46 C72 36 86 14 86 14 Z" fill="#38bdf8" stroke="#fff" stroke-width="2"/><path d="M46 18 L60 36 M32 34 L52 44" stroke="#fde047" stroke-width="4" stroke-linecap="round"/></g>`,
  },
  embarrassed: {
    label: "😳 局促尴尬",
    fx: `<g><path d="M92 22 C92 22 102 38 102 45 A10 10 0 1 1 82 45 C82 38 92 22 92 22 Z" fill="#7dd3fc" stroke="#fff" stroke-width="1.8"/><circle cx="62" cy="48" r="7" fill="#fb7185" opacity="0.45"/></g>`,
  },
  defeated: {
    label: "😵 防线瓦解",
    fx: `<g stroke="#64748b" stroke-width="3.5" stroke-linecap="round" opacity="0.85"><line x1="36" y1="10" x2="36" y2="54"/><line x1="54" y1="6" x2="54" y2="58"/><line x1="72" y1="12" x2="72" y2="52"/><line x1="90" y1="8" x2="90" y2="56"/></g>`,
  },
};

const MOOD_LABELS = {
  neutral_talk: "🎵 都市交锋",
  calm_discuss: "🎵 沉静深谈",
  growing_tension: "🎵 张力升级",
  suspicion: "🎵 克制试探",
  conflict: "🎵 高压对峙",
  breakthrough: "🎵 关键突破",
  friendly_resolution: "🎵 信任回暖",
  ending: "🎵 余韵收束",
};

const PERSONALITY_AXES = [
  ["confidence", "自信度", 55],
  ["patience", "耐心值", 55],
  ["stubbornness", "固执度", 50],
  ["humor", "幽默感", 50],
  ["empathy", "共情力", 50],
  ["assertiveness", "强势度", 55],
  ["compromise", "妥协意愿", 50],
  ["sensitivity", "情绪敏感度", 50],
];

export class LivingUIController {
  constructor({ getState, refreshBootstrap, switchScreen, openModal, closeModal, showToast, launchChallengeScenario }) {
    this.getState = getState;
    this.refreshBootstrap = refreshBootstrap;
    this.switchScreen = switchScreen;
    this.openModal = openModal;
    this.closeModal = closeModal;
    this.showToast = showToast;
    this.launchChallengeScenario = launchChallengeScenario;

    this.showcaseIdx = 0;
    this.showcaseTimer = null;
    this.editingCharId = null;
    this.previewExpr = "confident";
    this.awakeningSkipped = false;
    this.pendingAwakenedChar = null;

    this.activeConvo = null; // { conversation, character, messages, ai_status }
    this.chatSending = false;
    this.chatTypeTimer = null;
    this.chatFullText = "";

    this.shareChar = null;
    this.shareMessages = [];
    this.shareMode = "intro";
    this.shareCode = null;
    this.pendingImportCode = null;
  }

  init() {
    this._buildPersonalitySliders();
    this._bindEvents();
    this._startShowcaseCarousel();
  }

  _buildPersonalitySliders() {
    const host = $("creator-sliders-grid");
    if (!host) return;
    host.innerHTML = PERSONALITY_AXES.map(
      ([key, label, def]) => `
      <div class="slider-item">
        <div class="slider-item-head">
          <label for="cr-p-${key}">${label}</label>
          <span id="cr-p-val-${key}" style="color:#fde68a;font-family:var(--font-mono)">${def}</span>
        </div>
        <input type="range" id="cr-p-${key}" min="0" max="100" value="${def}" />
      </div>`
    ).join("");
    PERSONALITY_AXES.forEach(([key]) => {
      $(`cr-p-${key}`)?.addEventListener("input", (e) => {
        $(`cr-p-val-${key}`).textContent = e.target.value;
      });
    });

    const exprStrip = $("creator-expr-strip");
    if (exprStrip) {
      exprStrip.innerHTML = Object.entries(EMOTION_META_8)
        .map(
          ([k, m]) =>
            `<button type="button" class="expr-chip ${k === this.previewExpr ? "active" : ""}" data-preview-expr="${k}">${m.label}</button>`
        )
        .join("");
      exprStrip.querySelectorAll("[data-preview-expr]").forEach((btn) => {
        btn.addEventListener("click", () => {
          this.previewExpr = btn.dataset.previewExpr;
          audio.playSfx("hover");
          exprStrip.querySelectorAll("[data-preview-expr]").forEach((b) => b.classList.toggle("active", b === btn));
          this.updateCreatorPreview();
        });
      });
    }
  }

  renderHome() {
    const boot = this.getState().bootstrap;
    if (!boot) return;

    // 1. Update Image Provider pill on ribbon
    const imgPill = $("ribbon-img-pill");
    if (imgPill && boot.image_status) {
      imgPill.className = `env-pill ${boot.image_status.mode === "live" ? "live" : "demo"}`;
      imgPill.textContent =
        boot.image_status.mode === "live"
          ? `🎨 ${boot.image_status.model} (实时生图)`
          : `🎨 原创预设立绘库 (未接云端生图Key)`;
      imgPill.title = boot.image_status.notice;
    }

    // 2. Continue Previous Conversation section
    const convos = boot.open_conversations || [];
    const contSec = $("home-continue-section");
    if (convos.length > 0) {
      contSec.classList.remove("hidden");
      $("home-continue-grid").innerHTML = convos
        .slice(0, 4)
        .map(
          (cv) => `
        <button class="continue-card" data-resume-convo="${cv.id}">
          <img class="avatar-thumb" src="${cv.char_portrait}" alt="${cv.char_nickname}" />
          <div style="min-width:0;flex:1">
            <div style="font-weight:900;font-size:15px;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${cv.char_nickname}</div>
            <div style="font-size:11.5px;color:#a7f3d0;margin:2px 0">${cv.relationship_status}</div>
            <div style="font-size:11px;color:#94a3b8">已聊 ${cv.turn_count} 轮 · 点击继续上次对话 →</div>
          </div>
        </button>`
        )
        .join("");
      $("home-continue-grid").querySelectorAll("[data-resume-convo]").forEach((btn) => {
        btn.addEventListener("click", () => this.openConversationById(btn.dataset.resumeConvo));
      });
    } else {
      contSec.classList.add("hidden");
    }

    // 3. My Characters Collection
    const chars = boot.characters || [];
    $("my-chars-count").textContent = `${chars.length} / ${boot.max_character_slots || 5} 收藏位（默认仅本人私密可见）`;
    const charGrid = $("home-my-characters");
    if (chars.length === 0) {
      charGrid.innerHTML = `
        <div style="grid-column:1/-1;padding:24px;border-radius:16px;background:rgba(255,255,255,0.04);border:1px dashed rgba(245,158,11,0.4);text-align:center">
          <div style="font-size:16px;font-weight:800;margin-bottom:6px">你还没有创建自己的专属 AI 对手</div>
          <div style="font-size:13px;color:#94a3b8;margin-bottom:12px">点击上方「创造你的专属对手」用自然语言捏一个活态角色，或从下方推荐人格中一键领养！</div>
          <button class="btn-primary" id="btn-empty-create">✨ 立即创造第一个角色</button>
        </div>`;
      $("btn-empty-create")?.addEventListener("click", () => this.openCreator());
    } else {
      charGrid.innerHTML = chars
        .map((c) => {
          const p = c.personality || {};
          const topTraits = [
            p.stubbornness >= 70 ? "固执" : null,
            p.humor >= 70 ? "幽默" : null,
            p.empathy >= 70 ? "高共情" : null,
            p.assertiveness >= 75 ? "强势" : null,
            p.patience <= 40 ? "急躁" : null,
            p.compromise >= 65 ? "善协商" : null,
          ]
            .filter(Boolean)
            .slice(0, 3)
            .join(" · ") || "多维独立人格";
          const lastDate = c.last_conversation_at ? c.last_conversation_at.slice(0, 10) : "尚未对话";
          return `
          <div class="char-card" data-char-id="${c.id}">
            <div class="char-card-top">
              <img class="char-card-portrait" src="${c.appearance?.master_portrait_url || "/assets/characters/boss_zhou_neutral.png"}" alt="${c.nickname}" />
              <div style="min-width:0;flex:1">
                <div style="font-size:16px;font-weight:900;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${c.nickname}</div>
                <div style="font-size:12px;color:#94a3b8;margin:2px 0 6px">${c.role} · ${topTraits}</div>
                <span class="rel-status-pill">${c.relationship?.status_label || "初次交锋"}</span>
              </div>
            </div>
            <div style="font-size:11.5px;color:#94a3b8;display:flex;justify-content:space-between">
              <span>对话次数：${c.conversation_count || 0} 次</span>
              <span>最近：${lastDate}</span>
            </div>
            <div class="char-card-actions">
              <button class="btn-primary" style="padding:8px 12px;font-size:12.5px;flex:1 0 100%;white-space:nowrap" data-act="continue" data-cid="${c.id}">💬 继续对话</button>
              <button class="mini-btn" data-act="fresh" data-cid="${c.id}" title="开启全新对话">新对话</button>
              <button class="mini-btn" data-act="edit" data-cid="${c.id}">编辑</button>
              <button class="mini-btn" data-act="dup" data-cid="${c.id}">复制</button>
              <button class="mini-btn" data-act="share" data-cid="${c.id}">分享卡</button>
              <button class="mini-btn danger" data-act="del" data-cid="${c.id}">删</button>
            </div>
          </div>`;
        })
        .join("");

      charGrid.querySelectorAll("[data-act]").forEach((btn) => {
        btn.addEventListener("click", () => this._handleCharacterCardAction(btn.dataset.act, btn.dataset.cid));
      });
    }

    // 4. Recommended Fictional Personalities
    const recs = boot.recommended_characters || [];
    $("home-recommended-grid").innerHTML = recs
      .map((r, i) => {
        const tpl = r.appearance?.portrait_template || "boss_zhou";
        const expr = r.appearance?.default_expression || "confident";
        return `
        <div class="rec-card">
          <div style="display:flex;gap:10px;align-items:center">
            <img class="avatar-thumb" src="/assets/characters/${tpl}_${expr}.png" alt="${r.nickname}" />
            <div style="min-width:0">
              <div style="font-weight:900;font-size:14px;color:#fff">${r.nickname}</div>
              <div style="font-size:11.5px;color:#94a3b8">${r.role}</div>
            </div>
          </div>
          <p style="font-size:12px;color:#cbd5e1;line-height:1.5">${r.fictional_background.slice(0, 58)}…</p>
          <div style="display:flex;gap:6px">
            <button class="btn-primary" style="padding:6px 10px;font-size:12px;flex:1" data-adopt-rec="${i}">⚡ 领养并开聊</button>
            <button class="mini-btn" data-customize-rec="${i}">二创</button>
          </div>
        </div>`;
      })
      .join("");

    $("home-recommended-grid").querySelectorAll("[data-adopt-rec]").forEach((btn) => {
      btn.addEventListener("click", () => this.adoptRecommended(recs[Number(btn.dataset.adoptRec)], true));
    });
    $("home-recommended-grid").querySelectorAll("[data-customize-rec]").forEach((btn) => {
      btn.addEventListener("click", () => this.openCreatorFromTemplate(recs[Number(btn.dataset.customizeRec)]));
    });

    // 5. Optional Challenge & Tutorial Scenarios (preserved v1.0!)
    const scenarios = boot.scenarios || [];
    const ranks = boot.stats?.best_ranks || {};
    $("home-challenges-grid").innerHTML = scenarios
      .map((sc) => {
        const tag = !sc.is_premium
          ? `<span class="badge-free">免费教程/挑战</span>`
          : sc.unlocked
          ? `<span class="badge-unlocked">✓ 已解锁</span>`
          : `<span class="badge-premium">🔒 ¥1.99</span>`;
        return `
        <button class="scenario-card" style="--card-accent:${sc.theme_color}" data-launch-challenge="${sc.id}">
          <div class="card-top-row">
            <span style="color:var(--text-muted)">${sc.difficulty_label}</span>
            ${tag}
          </div>
          <div class="card-title">${sc.title}</div>
          <div class="card-opp">${sc.opponent.nickname}</div>
          ${ranks[sc.id] ? `<span class="card-rank-badge">${ranks[sc.id]}</span>` : ""}
        </button>`;
      })
      .join("");

    $("home-challenges-grid").querySelectorAll("[data-launch-challenge]").forEach((btn) => {
      btn.addEventListener("click", () => {
        audio.playSfx("char_select");
        this.launchChallengeScenario(btn.dataset.launchChallenge);
      });
    });

    // 6. Recent Gameplay Highlights
    const recentSessions = boot.stats?.recent_sessions || [];
    const hiHost = $("home-highlights-strip");
    if (hiHost) {
      const items = [
        ...convos.slice(0, 2).map((c) => `💬 与「${c.char_nickname}」聊了 ${c.turn_count} 轮 · ${c.relationship_status}`),
        ...recentSessions.slice(0, 2).map((s) => `🏆 挑战模式 [${s.scenario_id}] ${s.status} · 评级 ${s.rank || "-"}`),
      ];
      hiHost.innerHTML = items.length
        ? items.map((t) => `<span class="persona-tag">${t}</span>`).join("")
        : `<span class="persona-tag">✨ 创造你的第一位虚构对手，留下精彩职场交锋记忆！</span>`;
    }
  }

  _startShowcaseCarousel() {
    const cast = [
      { img: "/assets/characters/boss_zhou_confident.png", name: "周明轩 · 温润画饼总监", quote: "“谈钱太伤感情，不如咱们聊聊你明年的大格局？”" },
      { img: "/assets/characters/mentor_su_amused.png", name: "苏婉晴 · 毒舌知性总监", quote: "“把 PPT 套话收起来，说说你心里的真实想法。”" },
      { img: "/assets/characters/founder_kai_confident.png", name: "陆凯 · 极客创业老板", quote: "“先别管行业惯例，咱们能不能一步到位做出爆款？”" },
      { img: "/assets/characters/manager_chen_annoyed.png", name: "陈美琳 · 高压完美主管", quote: "“别绕弯子，三句话给我核心结论和铁证。”" },
      { img: "/assets/characters/client_gu_amused.png", name: "顾霆锋 · 戏精霸总甲方", quote: "“我要低调中带着张扬的五彩斑斓黑，预算好商量！”" },
    ];
    const apply = () => {
      const item = cast[this.showcaseIdx % cast.length];
      const img = $("home-showcase-img");
      if (img && $("screen-home")?.classList.contains("active")) {
        img.style.opacity = "0";
        setTimeout(() => {
          img.src = item.img;
          img.style.opacity = "1";
          $("home-showcase-name").textContent = item.name;
          $("home-showcase-quote").textContent = item.quote;
        }, 200);
      }
      this.showcaseIdx++;
    };
    this.showcaseTimer = setInterval(apply, 4600);
  }

  async _handleCharacterCardAction(act, cid) {
    const boot = this.getState().bootstrap;
    const ch = (boot.characters || []).find((x) => x.id === cid);
    if (!ch) return;
    audio.playSfx("char_select");

    if (act === "continue") {
      await this.startChatWithCharacter(cid, false);
    } else if (act === "fresh") {
      await this.startChatWithCharacter(cid, true);
    } else if (act === "edit") {
      this.openCreatorForEdit(ch);
    } else if (act === "dup") {
      try {
        await api.duplicateCharacter(cid);
        this.showToast(`已复制角色「${ch.nickname}」`, "success");
        await this.refreshBootstrap();
      } catch (err) {
        if (err.status === 402) this.openModal("modal-store");
        this.showToast(err.message, "error");
      }
    } else if (act === "share") {
      await this.openLivingShareModal(ch, []);
    } else if (act === "del") {
      if (!confirm(`确定要删除私密角色「${ch.nickname}」及其对话记录吗？`)) return;
      try {
        await api.deleteCharacter(cid);
        this.showToast("角色已删除。", "info");
        await this.refreshBootstrap();
      } catch (err) {
        this.showToast(err.message, "error");
      }
    }
  }

  async adoptRecommended(rec, startImmediately = true) {
    audio.playSfx("click");
    try {
      const res = await api.createCharacter({ ...rec, use_live_portrait: false });
      await this.refreshBootstrap();
      if (startImmediately) {
        await this.playAwakeningSequence(res.character);
      } else {
        this.showToast(`已领养「${res.character.nickname}」到我的角色！`, "success");
      }
    } catch (err) {
      if (err.status === 402) this.openModal("modal-store");
      this.showToast(err.message, "error");
    }
  }

  // === Character Creator ===

  async openCreator(prefillDesc = "") {
    this.editingCharId = null;
    $("creator-title").textContent = "✨ 创造你的专属 AI 对手";
    $("btn-creator-submit").textContent = "🌟 唤醒并保存角色";
    $("cr-description").value = prefillDesc || "";
    this._populateCreatorFields({
      nickname: "沉稳精明·周总",
      role: "产品研发经理",
      fictional_background: "在大型科技公司带队多年的部门经理，习惯在谈回报时保持冷静礼貌，但内心极具原则与成本意识。",
      appearance: {
        portrait_template: "boss_zhou",
        hairstyle: "利落梳理的黑发",
        hair_color: "深炭黑",
        clothing: "深色剪裁商务西装",
        accessories: "精致银丝眼镜",
        age_appearance: "38岁左右成熟气质",
        art_style: "现代商业日系视觉小说风",
        default_expression: "confident",
        background_atmosphere: "office",
      },
      personality: {
        confidence: 78,
        patience: 60,
        stubbornness: 76,
        humor: 42,
        empathy: 40,
        assertiveness: 72,
        compromise: 34,
        sensitivity: 48,
        communication_habits: "温和试探，注重逻辑与事实依据",
        emotional_tendencies: "平常冷静克制，面对确凿证据会明显惊讶",
        typical_phrases: ["先看长远格局，不要只盯眼前", "预算确实卡得很紧，我们再沟通"],
        animation_personality: "deliberate_exec",
      },
      initial_relationship: "初次职场博弈，彼此保持礼貌试探",
      intro_dialogue: "你好，请坐。今天特意约我聊聊，是关于近期工作还是未来的发展规划？",
    });

    const imgStatus = this.getState().bootstrap?.image_status;
    $("creator-image-status-note").textContent = imgStatus?.notice || "";
    $("cr-live-portrait-wrap").classList.toggle("hidden", imgStatus?.mode !== "live");

    await this.switchScreen("screen-creator", "CHARACTER STUDIO");
    if (prefillDesc && prefillDesc.trim().length >= 4) {
      await this.runConceptParser();
    }
  }

  async openCreatorFromTemplate(rec) {
    await this.openCreator("");
    this._populateCreatorFields(rec);
  }

  async openCreatorForEdit(ch) {
    this.editingCharId = ch.id;
    $("creator-title").textContent = `✏️ 编辑角色 · ${ch.nickname}`;
    $("btn-creator-submit").textContent = "💾 保存角色修改";
    $("cr-description").value = ch.natural_description || "";
    this._populateCreatorFields(ch);
    await this.switchScreen("screen-creator", "EDIT CHARACTER");
  }

  _populateCreatorFields(data) {
    $("cr-nickname").value = data.nickname || "";
    $("cr-role").value = data.role || "";
    $("cr-background").value = data.fictional_background || "";
    $("cr-init-rel").value = data.initial_relationship || "";
    $("cr-intro").value = data.intro_dialogue || "";

    const app = data.appearance || {};
    $("cr-template").value = app.portrait_template || "boss_zhou";
    $("cr-hairstyle").value = app.hairstyle || "";
    $("cr-hair-color").value = app.hair_color || "";
    $("cr-clothing").value = app.clothing || "";
    $("cr-accessories").value = app.accessories || "";
    $("cr-age").value = app.age_appearance || "";
    $("cr-art-style").value = app.art_style || "现代商业日系视觉小说风";
    $("cr-default-expr").value = app.default_expression || "confident";
    $("cr-bg-atmos").value = app.background_atmosphere || "office";
    this.previewExpr = app.default_expression || "confident";

    const p = data.personality || {};
    PERSONALITY_AXES.forEach(([key, , def]) => {
      const val = p[key] ?? def;
      if ($(`cr-p-${key}`)) $(`cr-p-${key}`).value = String(val);
      if ($(`cr-p-val-${key}`)) $(`cr-p-val-${key}`).textContent = String(val);
    });
    $("cr-habits").value = p.communication_habits || "";
    $("cr-tendencies").value = p.emotional_tendencies || "";
    $("cr-phrases").value = (p.typical_phrases || []).join("\n");
    $("cr-anim-personality").value = p.animation_personality || "deliberate_exec";

    this.updateCreatorPreview();
  }

  updateCreatorPreview() {
    const tpl = $("cr-template")?.value || "boss_zhou";
    const bg = $("cr-bg-atmos")?.value || "office";
    const stage = $("creator-stage");
    const img = $("creator-preview-img");
    if (stage) stage.style.backgroundImage = `url('${BG_BY_ATMOS[bg] || BG_BY_ATMOS.office}')`;
    if (img) img.src = `/assets/characters/${tpl}_${this.previewExpr}.png`;
    $("creator-preview-caption").textContent = `${$("cr-nickname")?.value || "未命名角色"} · ${$("cr-role")?.value || "虚构角色"}`;
  }

  async runConceptParser() {
    const desc = ($("cr-description")?.value || "").trim();
    if (desc.length < 4) {
      this.showToast("请先输入一段角色描述（如外观特征与性格习惯）。", "error");
      return;
    }
    audio.playSfx("click");
    $("btn-parse-concept").disabled = true;
    $("btn-parse-concept").textContent = "🧠 解析中...";
    try {
      const { concept } = await api.parseCharacterConcept(desc);
      this._populateCreatorFields(concept);
      audio.playSfx("item_use");
      this.showToast("已将描述转化为外观与独立 8 维性格设定，可继续微调！", "success");
    } catch (err) {
      this.showToast(err.message, "error");
    } finally {
      $("btn-parse-concept").disabled = false;
      $("btn-parse-concept").textContent = "🧠 从自然语言解析设定";
    }
  }

  _collectCreatorPayload() {
    const personality = {
      communication_habits: $("cr-habits").value.trim(),
      emotional_tendencies: $("cr-tendencies").value.trim(),
      typical_phrases: $("cr-phrases")
        .value.split("\n")
        .map((s) => s.trim())
        .filter(Boolean),
      animation_personality: $("cr-anim-personality").value,
    };
    PERSONALITY_AXES.forEach(([key]) => {
      personality[key] = Number($(`cr-p-${key}`).value);
    });
    return {
      nickname: $("cr-nickname").value.trim(),
      role: $("cr-role").value.trim(),
      fictional_background: $("cr-background").value.trim(),
      natural_description: $("cr-description").value.trim(),
      initial_relationship: $("cr-init-rel").value.trim(),
      intro_dialogue: $("cr-intro").value.trim(),
      appearance: {
        portrait_template: $("cr-template").value,
        hairstyle: $("cr-hairstyle").value.trim(),
        hair_color: $("cr-hair-color").value.trim(),
        clothing: $("cr-clothing").value.trim(),
        accessories: $("cr-accessories").value.trim(),
        age_appearance: $("cr-age").value.trim(),
        art_style: $("cr-art-style").value.trim(),
        default_expression: $("cr-default-expr").value,
        background_atmosphere: $("cr-bg-atmos").value,
      },
      personality,
      use_live_portrait: Boolean($("cr-use-live-portrait")?.checked),
    };
  }

  async submitCreatorForm(e) {
    e.preventDefault();
    const payload = this._collectCreatorPayload();
    if (!payload.nickname || !payload.role) {
      this.showToast("请填写虚构角色昵称和职位身份。", "error");
      return;
    }
    try {
      if (this.editingCharId) {
        const { character } = await api.updateCharacter(this.editingCharId, payload);
        audio.playSfx("unlock");
        this.showToast(`已保存对「${character.nickname}」的修改！`, "success");
        await this.refreshBootstrap();
        await this.switchScreen("screen-home", "MY CHARACTERS");
      } else {
        const { character } = await api.createCharacter(payload);
        await this.refreshBootstrap();
        await this.playAwakeningSequence(character);
      }
    } catch (err) {
      if (err.status === 402) this.openModal("modal-store");
      this.showToast(err.message, "error");
    }
  }

  /** Cinematic Skippable "Character Awakening" Reveal Sequence (Honest — Never Fakes Image Gen!) */
  async playAwakeningSequence(character) {
    this.pendingAwakenedChar = character;
    this.awakeningSkipped = false;
    const overlay = $("awakening-overlay");
    const portrait = $("awaken-portrait");
    const reduced = this.getState().prefs.reducedMotion;

    const expr = character.appearance?.default_expression || "confident";
    portrait.src = character.appearance?.portrait_urls?.[expr] || character.appearance?.master_portrait_url;
    portrait.className = reduced ? "revealed" : "silhouette";

    $("awaken-status").textContent = character.appearance?.is_live_generated_portrait
      ? "✨ 已载入实时生成的原创立绘 · 正在唤醒人格..."
      : "✨ 已载入原创预设立绘 · 正在注入独立人格维度...";
    $("awaken-name").textContent = character.nickname;
    $("awaken-role").textContent = `${character.role} · ${character.initial_relationship}`;
    $("awaken-intro").textContent = "";
    $("awaken-actions").classList.add("hidden");

    const p = character.personality || {};
    const bars = [
      ["自信", p.confidence ?? 55],
      ["固执", p.stubbornness ?? 50],
      ["幽默", p.humor ?? 50],
      ["共情", p.empathy ?? 50],
      ["强势", p.assertiveness ?? 55],
      ["妥协", p.compromise ?? 50],
    ];
    $("awaken-traits").innerHTML = bars
      .map(
        ([lbl, val], i) => `
      <div style="margin-bottom:6px">
        <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:2px">
          <span>${lbl}</span><span style="color:#fde68a">${val}</span>
        </div>
        <div class="awaken-trait-bar"><div class="awaken-trait-fill" id="aw-bar-${i}" style="width:${reduced ? val : 0}%"></div></div>
      </div>`
      )
      .join("");

    overlay.classList.remove("hidden");
    audio.playSfx("char_awaken");

    if (!reduced) {
      await sleep(550);
      if (!this.awakeningSkipped) {
        portrait.className = "revealed";
        $("awaken-status").textContent = "🎭 角色人格已苏醒！";
        bars.forEach(([, val], i) => {
          const b = $(`aw-bar-${i}`);
          if (b) b.style.width = `${val}%`;
        });
      }
      await sleep(650);
    }

    $("awaken-intro").textContent = `“${character.intro_dialogue}”`;
    $("awaken-actions").classList.remove("hidden");
  }

  skipAwakening() {
    this.awakeningSkipped = true;
    const ch = this.pendingAwakenedChar;
    if (!ch) return;
    $("awaken-portrait").className = "revealed";
    $("awaken-status").textContent = "🎭 角色人格已苏醒！";
    const p = ch.personality || {};
    [p.confidence, p.stubbornness, p.humor, p.empathy, p.assertiveness, p.compromise].forEach((val, i) => {
      const b = $(`aw-bar-${i}`);
      if (b) b.style.width = `${val ?? 50}%`;
    });
    $("awaken-intro").textContent = `“${ch.intro_dialogue}”`;
    $("awaken-actions").classList.remove("hidden");
  }

  // === Living Open-Ended Conversation Stage ===

  async startChatWithCharacter(charId, fresh = false) {
    try {
      const data = await api.startOrResumeConversation(charId, fresh);
      await this.enterChatStage(data);
    } catch (err) {
      this.showToast(err.message, "error");
    }
  }

  async openConversationById(convoId) {
    try {
      const data = await api.getConversation(convoId);
      await this.enterChatStage(data);
    } catch (err) {
      this.showToast(err.message, "error");
    }
  }

  async enterChatStage(data) {
    this.activeConvo = data;
    const { conversation, character, messages } = data;
    await this.switchScreen("screen-chat", character.nickname);

    const bgPath = BG_BY_ATMOS[character.appearance?.background_atmosphere] || BG_BY_ATMOS.office;
    $("chat-bg").style.backgroundImage = `url('${bgPath}')`;
    $("chat-char-title").textContent = character.nickname;
    $("chat-char-role-sub").textContent = character.role;
    $("chat-memory-drawer").classList.add("hidden");

    // Set character's unique Animation Personality!
    const anchor = $("chat-char-anchor");
    const animP = character.personality?.animation_personality || "deliberate_exec";
    anchor.className = `char-anchor anim-${animP} entering`;
    setTimeout(() => anchor.classList.remove("entering"), 680);

    audio.playSfx("entrance");
    audio.transitionEmotionalMood(conversation.audio_mood || "neutral_talk", { force: true });

    this._renderChatRelationship(character, conversation);
    this._applyChatReaction(character, conversation.current_emotion || "neutral", {
      posture: "steady",
      camera: "normal",
      lighting: "neutral",
      delivery_rhythm: "measured",
      audio_mood: conversation.audio_mood || "neutral_talk",
    });

    const latestCharMsg = [...messages].reverse().find((m) => m.speaker === "character") || messages[0];
    $("chat-speaker-name").textContent = character.nickname.split("·")[0].trim();
    $("chat-reaction-caption").textContent = latestCharMsg?.reaction?.reaction_caption || character.relationship?.status_label || "开放对话中";
    this._chatTypewriter(latestCharMsg ? latestCharMsg.text : character.intro_dialogue, "measured");

    $("chat-input").value = "";
    $("chat-evidence-input").value = "";
    $("chat-input").focus();
  }

  _applyChatReaction(character, emotion, reaction) {
    const safeExpr = EMOTION_META_8[emotion] ? emotion : "neutral";
    const portraitUrl =
      character.appearance?.portrait_urls?.[safeExpr] ||
      `/assets/characters/${character.appearance?.portrait_template || "boss_zhou"}_${safeExpr}.png`;

    const img = $("chat-char-img");
    if (!img.src.endsWith(portraitUrl)) {
      img.style.opacity = "0.42";
      setTimeout(() => {
        img.src = portraitUrl;
        img.style.opacity = "1";
      }, 95);
    }
    img.className = `posture-${reaction.posture || "steady"}`;

    const meta = EMOTION_META_8[safeExpr];
    $("chat-emotion-chip").textContent = meta.label;
    $("chat-emotion-fx").innerHTML = meta.fx;

    const cam = $("chat-camera");
    cam.className = `battle-camera cam-${reaction.camera || "normal"}`;
    if (reaction.camera === "closeup_evidence") {
      setTimeout(() => {
        if (cam.classList.contains("cam-closeup_evidence")) cam.className = "battle-camera cam-normal";
      }, 2400);
    }

    const light = $("chat-lighting-layer");
    light.className = `chat-lighting-layer light-${reaction.lighting || "neutral"}`;

    if (reaction.audio_mood) {
      audio.transitionEmotionalMood(reaction.audio_mood);
      $("chat-audio-mood-chip").textContent = MOOD_LABELS[reaction.audio_mood] || "🎵 动态配乐";
    }
    if (reaction.sfx_cue) {
      audio.playSfx(reaction.sfx_cue);
    }
  }

  _renderChatRelationship(character, conversation) {
    const rel = character.relationship || {};
    $("chat-rel-status").textContent = rel.status_label || "保持职业试探";
    $("chat-turn-count").textContent = `自由对话 · 第 ${conversation.turn_count} 轮`;

    const dot = $("chat-rel-dot");
    const tension = rel.tension ?? 35;
    const trust = rel.trust ?? 40;
    dot.style.background = tension >= 60 ? "#f43f5e" : trust >= 62 ? "#10b981" : "#38bdf8";

    // Memory Drawer content
    $("mem-toggle-chk").checked = Boolean(character.memory_enabled);
    const barHost = $("mem-rel-bars");
    const items = [
      ["熟悉感", rel.familiarity ?? 15, "#38bdf8"],
      ["信任感", rel.trust ?? 40, "#10b981"],
      ["合作度", rel.cooperation ?? 40, "#fbbf24"],
      ["紧张度", rel.tension ?? 35, "#f43f5e"],
    ];
    barHost.innerHTML = items
      .map(
        ([lbl, val, col]) => `
      <div style="margin-bottom:6px">
        <div style="display:flex;justify-content:space-between;font-size:11.5px;color:#cbd5e1;margin-bottom:2px">
          <span>${lbl}</span><span>${val >= 70 ? "很高" : val >= 45 ? "中等" : "偏低"}</span>
        </div>
        <div class="meter-track" style="height:6px"><div class="meter-fill" style="width:${val}%;background:${col}"></div></div>
      </div>`
      )
      .join("");

    const dis = rel.unresolved_disagreements || [];
    $("mem-disagreements").innerHTML = dis.length
      ? dis.map((d) => `<span class="persona-tag" style="border-color:rgba(244,63,94,0.45);color:#fecdd3">⚠️ ${d}</span>`).join("")
      : `<span style="font-size:12px;color:#64748b">当前暂无未解分歧</span>`;

    const facts = character.memory_facts || [];
    $("mem-facts-list").innerHTML = facts.length
      ? facts.map((f) => `<div class="memory-fact-item">${f}</div>`).join("")
      : `<div style="font-size:12px;color:#64748b">对话中你提到的重要事实、证据或承诺将自动记入 TA 的长期记忆。</div>`;
  }

  _chatTypewriter(text, rhythm = "measured") {
    if (this.chatTypeTimer) {
      clearInterval(this.chatTypeTimer);
      this.chatTypeTimer = null;
    }
    this.chatFullText = text || "";
    const el = $("chat-dialogue-text");
    const anchor = $("chat-char-anchor");
    const prefs = this.getState().prefs;

    if (prefs.reducedMotion || prefs.animScale <= 0.1) {
      el.textContent = this.chatFullText;
      anchor.classList.remove("speaking");
      return;
    }

    const baseMs = {
      slow_suspicious: 40,
      hesitant: 36,
      measured: 24,
      warm: 26,
      playful: 20,
      sharp_fast: 15,
    }[rhythm] || 24;

    el.textContent = "";
    anchor.classList.add("speaking");
    let idx = 0;
    this.chatTypeTimer = setInterval(() => {
      idx += 2;
      el.textContent = this.chatFullText.slice(0, idx);
      if (idx % 8 === 0) audio.playSfx("type_blip", { volume: 0.28, pitch: rhythm === "sharp_fast" ? 1.12 : 0.95 });
      if (idx >= this.chatFullText.length) {
        this._finishChatTypewriter();
      }
    }, Math.max(10, Math.round(baseMs * prefs.animScale)));
  }

  _finishChatTypewriter() {
    if (this.chatTypeTimer) {
      clearInterval(this.chatTypeTimer);
      this.chatTypeTimer = null;
    }
    $("chat-dialogue-text").textContent = this.chatFullText;
    $("chat-char-anchor").classList.remove("speaking");
  }

  async handleSendOpenMessage(e) {
    e.preventDefault();
    if (this.chatSending || !this.activeConvo) return;
    const msg = $("chat-input").value.trim();
    const evNote = $("chat-evidence-input").value.trim();
    if (!msg) return;

    this.chatSending = true;
    $("btn-chat-send").disabled = true;
    $("btn-chat-send").textContent = "思考回应中...";
    if (evNote) audio.playSfx("evidence");
    else audio.playSfx("click");

    try {
      const updated = await api.sendOpenMessage(this.activeConvo.conversation.id, msg, evNote);
      this.activeConvo = updated;
      $("chat-input").value = "";
      $("chat-evidence-input").value = "";

      const { conversation, character, messages, last_reaction } = updated;
      const latestChar = [...messages].reverse().find((m) => m.speaker === "character");

      this._renderChatRelationship(character, conversation);
      this._applyChatReaction(character, last_reaction.emotion, last_reaction);
      $("chat-reaction-caption").textContent = last_reaction.reaction_caption || character.relationship?.status_label;
      if (last_reaction.memory_added) {
        this.showToast(`🧠 TA 记住了：${last_reaction.memory_added.slice(0, 32)}`, "info");
      }
      this._chatTypewriter(latestChar ? latestChar.text : "", last_reaction.delivery_rhythm);
    } catch (err) {
      this.showToast(err.message, "error");
    } finally {
      this.chatSending = false;
      $("btn-chat-send").disabled = false;
      $("btn-chat-send").textContent = "发送对话 ↵";
      $("chat-input").focus();
    }
  }

  // === Upgraded Living Character Sharing Studio ===

  async openLivingShareModal(character, messages = []) {
    this.shareChar = character;
    this.shareMessages = messages;
    this.shareMode = "intro";
    this.shareCode = null;

    document.querySelectorAll("[data-lshare-mode]").forEach((b) =>
      b.classList.toggle("active", b.dataset.lshareMode === "intro")
    );
    $("lshare-code-box").textContent = "点击「生成好友挑战分享码」可创建一个不含你私密记忆与对话记录的安全角色副本链接";
    this.openModal("modal-living-share");
    await this.renderLivingShareCanvas();
  }

  async renderLivingShareCanvas() {
    if (!this.shareChar) return;
    const canvas = $("lshare-canvas");
    const redact = Boolean($("lshare-redact")?.checked);
    const playerName = this.getState().bootstrap?.user?.display_name || "职场挑战者";

    if (this.shareMode === "intro") {
      await renderCharacterIntroCard(canvas, { character: this.shareChar, shareCode: this.shareCode, redact });
    } else if (this.shareMode === "relationship") {
      await renderRelationshipReport(canvas, {
        character: this.shareChar,
        messages: this.shareMessages,
        playerName,
        shareCode: this.shareCode,
        redact,
      });
    } else if (this.shareMode === "highlight") {
      const exchange = (this.shareMessages || []).filter((m) => m.speaker !== "system").slice(-2);
      await renderLivingHighlight(canvas, {
        character: this.shareChar,
        exchangeMessages: exchange,
        playerName,
        shareCode: this.shareCode,
        redact,
      });
    } else if (this.shareMode === "comic") {
      await renderLivingComic(canvas, {
        character: this.shareChar,
        messages: this.shareMessages,
        playerName,
        redact,
      });
    }
  }

  async generateSanitizedShareCode() {
    if (!this.shareChar) return;
    try {
      const res = await api.createShareTemplate(this.shareChar.id);
      this.shareCode = res.share_code;
      const link = buildCharacterChallengeLink(this.shareCode);
      $("lshare-code-box").innerHTML = `✅ 已生成安全角色挑战码 <strong>${this.shareCode}</strong>（已剥离全部私密记忆与对话）<br/><span style="font-family:var(--font-mono);color:#7dd3fc">${link}</span>`;
      audio.playSfx("unlock");
      await this.renderLivingShareCanvas();
    } catch (err) {
      this.showToast(err.message, "error");
    }
  }

  async checkImportCharParam() {
    const code = new URLSearchParams(window.location.search).get("import_char");
    if (!code) return;
    try {
      const data = await api.getShareTemplate(code);
      this.pendingImportCode = data.share_code;
      const tpl = data.character_template;
      $("import-char-preview").innerHTML = `
        <div style="display:flex;gap:14px;align-items:center;margin-bottom:12px">
          <img class="char-card-portrait" src="/assets/characters/${tpl.appearance?.portrait_template || "boss_zhou"}_confident.png" alt="${tpl.nickname}" />
          <div>
            <h3 style="font-size:18px;font-weight:900">${tpl.nickname}</h3>
            <div style="font-size:13px;color:#7dd3fc">${tpl.role}</div>
            <p style="font-size:12.5px;color:#cbd5e1;margin-top:4px">${tpl.fictional_background || ""}</p>
          </div>
        </div>
        <div style="padding:8px 12px;border-radius:10px;background:rgba(16,185,129,0.14);border:1px solid rgba(16,185,129,0.4);font-size:12px;color:#a7f3d0">
          🔒 ${data.privacy_guarantee}
        </div>`;
      this.openModal("modal-import-char");
    } catch (_) {}
  }

  _bindEvents() {
    // Homepage Hero CTAs
    $("btn-hero-create")?.addEventListener("click", () => this.openCreator($("hero-quick-desc")?.value || ""));
    $("btn-hero-quick-go")?.addEventListener("click", () => this.openCreator($("hero-quick-desc")?.value || ""));
    $("btn-open-creator-nav")?.addEventListener("click", () => this.openCreator(""));
    $("btn-open-challenges-nav")?.addEventListener("click", () => {
      audio.playSfx("click");
      this.switchScreen("screen-menu", "CHALLENGE MODES");
    });

    // Creator events
    $("btn-creator-back")?.addEventListener("click", async () => {
      audio.playSfx("click");
      await this.switchScreen("screen-home", "HOME");
    });
    $("btn-parse-concept")?.addEventListener("click", () => this.runConceptParser());
    $("creator-form")?.addEventListener("submit", (e) => this.submitCreatorForm(e));
    ["cr-template", "cr-bg-atmos", "cr-nickname", "cr-role", "cr-default-expr"].forEach((id) => {
      $(id)?.addEventListener("change", () => {
        if (id === "cr-default-expr") this.previewExpr = $(id).value;
        this.updateCreatorPreview();
      });
      $(id)?.addEventListener("input", () => this.updateCreatorPreview());
    });

    // Awakening overlay actions
    $("btn-skip-awakening")?.addEventListener("click", () => this.skipAwakening());
    $("btn-awaken-chat")?.addEventListener("click", async () => {
      $("awakening-overlay").classList.add("hidden");
      if (this.pendingAwakenedChar) await this.startChatWithCharacter(this.pendingAwakenedChar.id, false);
    });
    $("btn-awaken-edit")?.addEventListener("click", () => {
      $("awakening-overlay").classList.add("hidden");
      if (this.pendingAwakenedChar) this.openCreatorForEdit(this.pendingAwakenedChar);
    });

    // Open Chat stage events
    $("btn-chat-back")?.addEventListener("click", async () => {
      audio.playSfx("click");
      audio.playBgm("bgm_menu", 0.9);
      await this.refreshBootstrap();
      await this.switchScreen("screen-home", "HOME");
    });
    $("btn-chat-memory")?.addEventListener("click", () => {
      audio.playSfx("click");
      $("chat-memory-drawer").classList.toggle("hidden");
    });
    $("btn-chat-share")?.addEventListener("click", () => {
      if (this.activeConvo) this.openLivingShareModal(this.activeConvo.character, this.activeConvo.messages);
    });
    $("btn-chat-history")?.addEventListener("click", () => {
      if (!this.activeConvo) return;
      const { messages, character } = this.activeConvo;
      $("history-list").innerHTML = messages
        .map(
          (m) => `
        <div style="padding:10px 13px;border-radius:12px;background:${m.speaker === "player" ? "rgba(245,158,11,0.14)" : "rgba(56,189,248,0.12)"}">
          <div style="font-size:11.5px;font-weight:800;color:#fde68a;margin-bottom:4px">
            ${m.speaker === "player" ? `我方 [第${m.turn_index}轮]` : `${character.nickname} [${m.emotion || "neutral"}]`}
          </div>
          <div style="font-size:13.5px;line-height:1.55">${m.text}</div>
        </div>`
        )
        .join("");
      this.openModal("modal-history");
    });
    $("chat-dialogue-panel")?.addEventListener("click", () => {
      if (this.chatTypeTimer) this._finishChatTypewriter();
    });
    $("chat-form")?.addEventListener("submit", (e) => this.handleSendOpenMessage(e));

    // Quick mood/strategy starter chips in Open Chat (helpful but totally free-form!)
    document.querySelectorAll("[data-chat-nudge]").forEach((btn) => {
      btn.addEventListener("click", () => {
        audio.playSfx("click");
        $("chat-input").value = btn.dataset.chatNudge;
        $("chat-input").focus();
      });
    });

    // Memory persistence controls
    $("mem-toggle-chk")?.addEventListener("change", async (e) => {
      if (!this.activeConvo) return;
      try {
        const { character } = await api.updateCharacter(this.activeConvo.character.id, { memory_enabled: e.target.checked });
        this.activeConvo.character = character;
        this.showToast(e.target.checked ? "已开启角色持久记忆" : "已暂停记录新记忆", "info");
      } catch (err) {
        this.showToast(err.message, "error");
      }
    });
    $("btn-clear-memory")?.addEventListener("click", async () => {
      if (!this.activeConvo) return;
      try {
        const res = await api.clearCharacterMemory(this.activeConvo.character.id);
        this.activeConvo.character = res.character;
        this._renderChatRelationship(res.character, this.activeConvo.conversation);
        this.showToast("已清空该角色记忆并重置关系状态。", "success");
      } catch (err) {
        this.showToast(err.message, "error");
      }
    });

    // Living Share Studio events
    document.querySelectorAll("[data-lshare-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        audio.playSfx("click");
        this.shareMode = btn.dataset.lshareMode;
        document.querySelectorAll("[data-lshare-mode]").forEach((b) => b.classList.toggle("active", b === btn));
        this.renderLivingShareCanvas();
      });
    });
    $("lshare-redact")?.addEventListener("change", () => this.renderLivingShareCanvas());
    $("btn-lshare-gen-code")?.addEventListener("click", () => this.generateSanitizedShareCode());
    $("btn-lshare-download")?.addEventListener("click", () => {
      audio.playSfx("click");
      downloadCanvasPng($("lshare-canvas"), `workplace-counterattack-${this.shareMode}-${Date.now()}.png`);
      this.showToast("高清分享图 PNG 已开始下载！", "success");
    });
    $("btn-lshare-copy-link")?.addEventListener("click", async () => {
      if (!this.shareCode) await this.generateSanitizedShareCode();
      if (!this.shareCode) return;
      const link = buildCharacterChallengeLink(this.shareCode);
      try {
        await navigator.clipboard.writeText(link);
        this.showToast("角色挑战分享链接已复制！", "success");
      } catch (_) {
        this.showToast(link, "info");
      }
    });
    $("btn-lshare-native")?.addEventListener("click", async () => {
      if (!this.shareCode) await this.generateSanitizedShareCode();
      const link = this.shareCode ? buildCharacterChallengeLink(this.shareCode) : window.location.href;
      if (navigator.share) {
        try {
          await navigator.share({ title: `来挑战我的 AI 对手：${this.shareChar?.nickname}`, url: link });
        } catch (_) {}
      } else {
        this.showToast("请使用下载 PNG 或复制挑战链接分享。", "info");
      }
    });

    // Import shared friend character
    $("btn-confirm-import-char")?.addEventListener("click", async () => {
      if (!this.pendingImportCode) return;
      try {
        const res = await api.importShareTemplate(this.pendingImportCode);
        this.closeModal("modal-import-char");
        await this.refreshBootstrap();
        this.showToast(`已导入好友分享的虚构角色「${res.character.nickname}」！`, "success");
        await this.playAwakeningSequence(res.character);
      } catch (err) {
        this.showToast(err.message, "error");
      }
    });
  }
}

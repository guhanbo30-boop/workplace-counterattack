/**
 * Interactive Custom Character Creator Studio (Section 9)
 * Live visual preview + combinable personality presets + gameplay-affecting configuration.
 * Private by default; strictly fictional workplace communication simulation.
 */

const HAIR_TINTS = {
  obsidian: { label: "深曜黑", filter: "none" },
  silver: { label: "冷银灰", filter: "saturate(0.55) brightness(1.06)" },
  amber: { label: "焦糖棕", filter: "sepia(0.28) saturate(1.18)" },
  crimson: { label: "暗酒红", filter: "hue-rotate(-26deg) saturate(1.22)" },
  cobalt: { label: "极光蓝", filter: "hue-rotate(185deg) saturate(1.12)" },
};

const BG_MAP = {
  office: "/assets/backgrounds/bg_office.jpg",
  interview: "/assets/backgrounds/bg_interview.jpg",
  workspace: "/assets/backgrounds/bg_workspace.jpg",
  meeting: "/assets/backgrounds/bg_meeting.jpg",
};

const ACCESSORY_SVG = {
  none: "",
  aura_gold: `<circle cx="155" cy="115" r="78" fill="none" stroke="#f59e0b" stroke-width="3" stroke-dasharray="10 8" opacity="0.75"/>`,
  monocle: `<circle cx="174" cy="112" r="14" fill="rgba(56,189,248,0.18)" stroke="#fde68a" stroke-width="2.5"/><line x1="188" y1="112" x2="195" y2="155" stroke="#fde68a" stroke-width="1.8"/>`,
  crown: `<path d="M126 42 L138 22 L155 36 L172 22 L184 42 Z" fill="#fbbf24" stroke="#78350f" stroke-width="2"/>`,
  dark_aura: `<path d="M40 370 Q70 280 52 210 M270 370 Q245 270 264 200" stroke="#f43f5e" stroke-width="5" stroke-linecap="round" fill="none" opacity="0.65"/>`,
};

export class CustomStudioController {
  constructor({ api, audio, onCreated, showToast }) {
    this.api = api;
    this.audio = audio;
    this.onCreated = onCreated;
    this.showToast = showToast;
    this.selectedTraits = new Set(["未来期权画饼", "强调大格局"]);
    this.presets = [];
    this.hasExpansion = false;
  }

  init(presets, hasExpansion) {
    this.presets = presets || [];
    this.hasExpansion = Boolean(hasExpansion);
    this._renderPresets();
    this._bindEvents();
    this.updatePreview();
  }

  _renderPresets() {
    const host = document.getElementById("studio-presets");
    if (!host) return;
    host.innerHTML = this.presets
      .map(
        (p) => `
      <button type="button" class="quick-chip studio-preset-btn" data-preset="${p.id}">
        + ${p.name}
      </button>`
      )
      .join("");
    host.querySelectorAll(".studio-preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const p = this.presets.find((x) => x.id === btn.dataset.preset);
        if (!p) return;
        this.audio.playSfx("click");
        p.traits.forEach((t) => this.selectedTraits.add(t));
        const styleEl = document.getElementById("studio-style");
        const catchEl = document.getElementById("studio-catchphrases");
        const tplEl = document.getElementById("studio-template");
        if (styleEl) styleEl.value = p.style;
        if (catchEl) {
          const existing = catchEl.value
            .split("\n")
            .map((s) => s.trim())
            .filter(Boolean);
          const merged = Array.from(new Set([...existing, ...p.catchphrases])).slice(0, 6);
          catchEl.value = merged.join("\n");
        }
        if (tplEl && p.avatar_base) tplEl.value = p.avatar_base;
        this._renderSelectedTraits();
        this.updatePreview();
      });
    });
    this._renderSelectedTraits();
  }

  _renderSelectedTraits() {
    const box = document.getElementById("studio-traits-list");
    if (!box) return;
    box.innerHTML = Array.from(this.selectedTraits)
      .map(
        (t) => `
      <span class="persona-tag" style="cursor:pointer" data-remove-trait="${t}">${t} ×</span>`
      )
      .join("");
    box.querySelectorAll("[data-remove-trait]").forEach((el) => {
      el.addEventListener("click", () => {
        this.selectedTraits.delete(el.dataset.removeTrait);
        this._renderSelectedTraits();
        this.updatePreview();
      });
    });
  }

  _bindEvents() {
    if (this._bound) return;
    this._bound = true;

    const watchIds = [
      "studio-name",
      "studio-role",
      "studio-template",
      "studio-hair-color",
      "studio-accessory",
      "studio-bg",
      "studio-accent",
      "studio-difficulty",
    ];
    watchIds.forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("input", () => this.updatePreview());
      if (el) el.addEventListener("change", () => this.updatePreview());
    });

    const addTraitBtn = document.getElementById("btn-add-trait");
    if (addTraitBtn) {
      addTraitBtn.addEventListener("click", () => {
        const inp = document.getElementById("studio-custom-trait");
        const val = (inp?.value || "").trim().slice(0, 14);
        if (val) {
          this.selectedTraits.add(val);
          inp.value = "";
          this._renderSelectedTraits();
          this.updatePreview();
        }
      });
    }

    const form = document.getElementById("studio-form");
    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        await this.submitCreate();
      });
    }
  }

  updatePreview() {
    const previewBox = document.getElementById("studio-preview-box");
    const sprite = document.getElementById("studio-preview-sprite");
    const svg = document.getElementById("studio-preview-svg");
    const badge = document.getElementById("studio-preview-badge");
    if (!previewBox || !sprite) return;

    const name = (document.getElementById("studio-name")?.value || "").trim() || "虚构对手";
    const role = (document.getElementById("studio-role")?.value || "").trim() || "部门负责人";
    const tpl = document.getElementById("studio-template")?.value || "boss_zhou";
    const hairKey = document.getElementById("studio-hair-color")?.value || "obsidian";
    const accKey = document.getElementById("studio-accessory")?.value || "none";
    const bgKey = document.getElementById("studio-bg")?.value || "office";
    const accent = document.getElementById("studio-accent")?.value || "#f59e0b";

    previewBox.style.backgroundImage = `linear-gradient(180deg, rgba(6,9,18,0.2), rgba(6,9,18,0.85)), url('${BG_MAP[bgKey] || BG_MAP.office}')`;
    previewBox.style.borderColor = accent;
    sprite.src = `/assets/characters/${tpl}_neutral.png`;
    sprite.style.filter = `drop-shadow(0 12px 24px rgba(0,0,0,0.7)) ${HAIR_TINTS[hairKey]?.filter || "none"}`;
    if (svg) svg.innerHTML = ACCESSORY_SVG[accKey] || "";
    if (badge) {
      badge.innerHTML = `<div style="font-weight:900;font-size:16px;color:#fff">${name}</div><div style="font-size:11.5px;color:#cbd5e1">${role} · ${Array.from(this.selectedTraits).slice(0, 2).join(" / ") || "自定义风格"}</div>`;
      badge.style.borderLeftColor = accent;
    }
  }

  async submitCreate() {
    const name = (document.getElementById("studio-name")?.value || "").trim();
    const role = (document.getElementById("studio-role")?.value || "").trim();
    if (!name || !role) {
      this.showToast("请填写虚构角色昵称和职位。", "error");
      return;
    }
    const difficulty = document.getElementById("studio-difficulty")?.value || "normal";
    if (difficulty === "nightmare" && !this.hasExpansion) {
      this.showToast("噩梦难度属于「自定义角色扩展包」权益，已自动切换为高压进阶难度。", "info");
    }

    const catchphrases = (document.getElementById("studio-catchphrases")?.value || "")
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);

    const config = {
      appearance_template: document.getElementById("studio-template")?.value || "boss_zhou",
      hairstyle: document.getElementById("studio-hairstyle")?.value || "利落精英",
      hair_color: document.getElementById("studio-hair-color")?.value || "obsidian",
      clothing: document.getElementById("studio-clothing")?.value || "定制商务西装",
      accessories: document.getElementById("studio-accessory")?.value || "none",
      personality_traits: Array.from(this.selectedTraits),
      speaking_style: (document.getElementById("studio-style")?.value || "强势圆滑").trim(),
      catchphrases,
      background: document.getElementById("studio-bg")?.value || "office",
      challenge_objective: (
        document.getElementById("studio-objective")?.value || "守住职场底线，用逻辑与专业让对方心服口服"
      ).trim(),
      difficulty,
      accent_color: document.getElementById("studio-accent")?.value || "#f59e0b",
    };

    try {
      const res = await this.api.createCustomChar(name, role, config);
      this.audio.playSfx("unlock");
      this.showToast(`虚构角色「${name}」已私密创建！可直接开战！`, "success");
      if (this.onCreated) await this.onCreated(res.character);
    } catch (err) {
      this.showToast(err.message || "创建失败", "error");
    }
  }
}

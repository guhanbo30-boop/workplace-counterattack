/**
 * v2.0 Reactive Adaptive AudioManager for 《职场反杀局》 (Workplace Counterattack)
 * - 8-state adaptive emotional BGM crossfade engine with anti-thrash cooldown
 * - Lightweight Web Audio procedural emotional transition swells
 * - 11 original looping BGM tracks + 25 original SFX assets (100% CC0 / project-owned)
 * - Dual BGM/SFX gain buses, global mute, localStorage persistence, mobile autoplay unlock
 */

const STORAGE_KEY = "wc_audio_prefs_v1";

const BGM_TRACKS = {
  bgm_menu: "/assets/audio/bgm/bgm_menu.mp3",
  bgm_salary: "/assets/audio/bgm/bgm_salary.mp3",
  bgm_interview: "/assets/audio/bgm/bgm_interview.mp3",
  bgm_blame: "/assets/audio/bgm/bgm_blame.mp3",
  bgm_client: "/assets/audio/bgm/bgm_client.mp3",
  bgm_critical: "/assets/audio/bgm/bgm_critical.mp3",
  bgm_victory: "/assets/audio/bgm/bgm_victory.mp3",
  bgm_defeat: "/assets/audio/bgm/bgm_defeat.mp3",
  bgm_calm: "/assets/audio/bgm/bgm_calm.mp3",
  bgm_suspicion: "/assets/audio/bgm/bgm_suspicion.mp3",
  bgm_warm: "/assets/audio/bgm/bgm_warm.mp3",
};

const MOOD_TO_BGM = {
  neutral_talk: "bgm_salary",
  calm_discuss: "bgm_calm",
  growing_tension: "bgm_blame",
  suspicion: "bgm_suspicion",
  conflict: "bgm_critical",
  breakthrough: "bgm_critical",
  friendly_resolution: "bgm_warm",
  ending: "bgm_victory",
};

const HIGH_PRIORITY_MOODS = new Set(["conflict", "breakthrough", "friendly_resolution", "ending"]);

const SFX_ASSETS = {
  hover: "/assets/audio/sfx/sfx_hover.mp3",
  click: "/assets/audio/sfx/sfx_click.mp3",
  type_blip: "/assets/audio/sfx/sfx_type_blip.mp3",
  entrance: "/assets/audio/sfx/sfx_entrance.mp3",
  emotion_shock: "/assets/audio/sfx/sfx_emotion_shock.mp3",
  emotion_annoyed: "/assets/audio/sfx/sfx_emotion_annoyed.mp3",
  emotion_smug: "/assets/audio/sfx/sfx_emotion_smug.mp3",
  meter_up: "/assets/audio/sfx/sfx_meter_up.mp3",
  meter_down: "/assets/audio/sfx/sfx_meter_down.mp3",
  evidence: "/assets/audio/sfx/sfx_evidence.mp3",
  strong_arg: "/assets/audio/sfx/sfx_strong_arg.mp3",
  critical: "/assets/audio/sfx/sfx_critical.mp3",
  breakdown: "/assets/audio/sfx/sfx_breakdown.mp3",
  bad_move: "/assets/audio/sfx/sfx_bad_move.mp3",
  round_next: "/assets/audio/sfx/sfx_round_next.mp3",
  item_use: "/assets/audio/sfx/sfx_item_use.mp3",
  victory: "/assets/audio/sfx/sfx_victory.mp3",
  defeat: "/assets/audio/sfx/sfx_defeat.mp3",
  unlock: "/assets/audio/sfx/sfx_unlock.mp3",
  payment_success: "/assets/audio/sfx/sfx_payment_success.mp3",
  char_awaken: "/assets/audio/sfx/sfx_char_awaken.mp3",
  trust_up: "/assets/audio/sfx/sfx_trust_up.mp3",
  suspicion: "/assets/audio/sfx/sfx_suspicion.mp3",
  embarrassed: "/assets/audio/sfx/sfx_embarrassed.mp3",
  char_select: "/assets/audio/sfx/sfx_char_select.mp3",
};

export class AudioManager {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.bgmGain = null;
    this.sfxGain = null;
    this.buffers = new Map();
    this.pendingFetches = new Map();
    this.currentBgmKey = null;
    this.currentBgmNode = null;
    this.currentBgmFadeGain = null;
    this.desiredBgmKey = "bgm_menu";
    this.currentMood = "neutral_talk";
    this.lastMoodSwitchAt = 0;
    this.moodCooldownMs = 9500;
    this.unlocked = false;
    this.lastSfxTime = new Map();

    const saved = this._loadPrefs();
    this.bgmVolume = saved.bgmVolume;
    this.sfxVolume = saved.sfxVolume;
    this.muted = saved.muted;

    this._bindUnlockGesture();
  }

  _loadPrefs() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        return {
          bgmVolume: typeof parsed.bgmVolume === "number" ? parsed.bgmVolume : 0.42,
          sfxVolume: typeof parsed.sfxVolume === "number" ? parsed.sfxVolume : 0.68,
          muted: Boolean(parsed.muted),
        };
      }
    } catch (_) {}
    return { bgmVolume: 0.42, sfxVolume: 0.68, muted: false };
  }

  _savePrefs() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          bgmVolume: this.bgmVolume,
          sfxVolume: this.sfxVolume,
          muted: this.muted,
        })
      );
    } catch (_) {}
  }

  _ensureContext() {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();
      this.masterGain = this.ctx.createGain();
      this.bgmGain = this.ctx.createGain();
      this.sfxGain = this.ctx.createGain();

      this.bgmGain.connect(this.masterGain);
      this.sfxGain.connect(this.masterGain);
      this.masterGain.connect(this.ctx.destination);
      this._applyGains();
    }
    return this.ctx;
  }

  _applyGains() {
    if (!this.ctx || !this.masterGain) return;
    const now = this.ctx.currentTime;
    this.masterGain.gain.setTargetAtTime(this.muted ? 0.0 : 1.0, now, 0.03);
    this.bgmGain.gain.setTargetAtTime(this.bgmVolume, now, 0.04);
    this.sfxGain.gain.setTargetAtTime(this.sfxVolume, now, 0.03);
  }

  _bindUnlockGesture() {
    const unlock = async () => {
      const ctx = this._ensureContext();
      if (!ctx) return;
      if (ctx.state === "suspended") {
        try {
          await ctx.resume();
        } catch (_) {}
      }
      if (!this.unlocked && ctx.state === "running") {
        this.unlocked = true;
        if (this.desiredBgmKey && this.currentBgmKey !== this.desiredBgmKey) {
          this.playBgm(this.desiredBgmKey, 1.0);
        }
        window.removeEventListener("pointerdown", unlock);
        window.removeEventListener("keydown", unlock);
      }
    };
    window.addEventListener("pointerdown", unlock, { passive: true });
    window.addEventListener("keydown", unlock, { passive: true });
  }

  async _loadBuffer(url) {
    if (this.buffers.has(url)) return this.buffers.get(url);
    if (this.pendingFetches.has(url)) return this.pendingFetches.get(url);

    const ctx = this._ensureContext();
    if (!ctx) return null;

    const p = (async () => {
      try {
        const res = await fetch(url);
        if (!res.ok) return null;
        const arr = await res.arrayBuffer();
        const decoded = await ctx.decodeAudioData(arr);
        this.buffers.set(url, decoded);
        return decoded;
      } catch (_) {
        return null;
      } finally {
        this.pendingFetches.delete(url);
      }
    })();

    this.pendingFetches.set(url, p);
    return p;
  }

  async playBgm(trackKey, fadeSec = 1.0) {
    if (!BGM_TRACKS[trackKey]) return;
    this.desiredBgmKey = trackKey;
    if (!this.unlocked) return;
    if (this.currentBgmKey === trackKey && this.currentBgmNode) return;

    const ctx = this._ensureContext();
    if (!ctx) return;
    if (ctx.state === "suspended") {
      try { await ctx.resume(); } catch (_) { return; }
    }

    const url = BGM_TRACKS[trackKey];
    const buffer = await this._loadBuffer(url);
    if (!buffer || this.desiredBgmKey !== trackKey) return;

    const now = ctx.currentTime;
    if (this.currentBgmNode && this.currentBgmFadeGain) {
      const oldNode = this.currentBgmNode;
      const oldGain = this.currentBgmFadeGain;
      try {
        oldGain.gain.cancelScheduledValues(now);
        oldGain.gain.setValueAtTime(oldGain.gain.value, now);
        oldGain.gain.linearRampToValueAtTime(0.0001, now + fadeSec);
        oldNode.stop(now + fadeSec + 0.06);
      } catch (_) {}
    }

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;

    const fadeGain = ctx.createGain();
    fadeGain.gain.setValueAtTime(0.0001, now);
    fadeGain.gain.linearRampToValueAtTime(1.0, now + fadeSec);

    src.connect(fadeGain);
    fadeGain.connect(this.bgmGain);
    src.start(now);

    this.currentBgmKey = trackKey;
    this.currentBgmNode = src;
    this.currentBgmFadeGain = fadeGain;
  }

  /**
   * Adaptive Emotional Music State Machine with cooldown & smooth crossfade.
   * Prevents jarring music whiplash on minor single-turn fluctuations.
   */
  transitionEmotionalMood(mood, { force = false } = {}) {
    const targetTrack = MOOD_TO_BGM[mood];
    if (!targetTrack) return false;
    if (mood === this.currentMood && this.currentBgmKey === targetTrack) return false;

    const nowMs = performance.now();
    const elapsed = nowMs - this.lastMoodSwitchAt;
    const isPriority = HIGH_PRIORITY_MOODS.has(mood);

    if (!force && !isPriority && elapsed < this.moodCooldownMs) {
      return false;
    }

    this.currentMood = mood;
    this.lastMoodSwitchAt = nowMs;
    this.playTransitionSwell(mood);
    this.playBgm(targetTrack, 1.35);
    return true;
  }

  /** Lightweight original procedural Web Audio transition swell for emotional shifts */
  playTransitionSwell(mood) {
    if (this.muted || !this.unlocked || !this.ctx || !this.sfxGain) return;
    const now = this.ctx.currentTime;
    const isWarm = mood === "friendly_resolution" || mood === "calm_discuss";
    const freqs = isWarm ? [349.23, 440.0, 523.25] : [164.81, 246.94];
    freqs.forEach((f, idx) => {
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = isWarm ? "sine" : "triangle";
      osc.frequency.setValueAtTime(f, now + idx * 0.04);
      g.gain.setValueAtTime(0.0001, now + idx * 0.04);
      g.gain.linearRampToValueAtTime(0.05, now + idx * 0.04 + 0.16);
      g.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.04 + 0.65);
      osc.connect(g);
      g.connect(this.sfxGain);
      osc.start(now + idx * 0.04);
      osc.stop(now + idx * 0.04 + 0.7);
    });
  }

  duckBgm(durationMs = 260) {
    if (!this.ctx || !this.currentBgmFadeGain) return;
    const now = this.ctx.currentTime;
    this.currentBgmFadeGain.gain.cancelScheduledValues(now);
    this.currentBgmFadeGain.gain.setValueAtTime(this.currentBgmFadeGain.gain.value, now);
    this.currentBgmFadeGain.gain.linearRampToValueAtTime(0.12, now + 0.04);
    this.currentBgmFadeGain.gain.linearRampToValueAtTime(1.0, now + durationMs / 1000 + 0.28);
  }

  async playSfx(name, opts = {}) {
    if (this.muted || !this.unlocked) return;
    const url = SFX_ASSETS[name];
    if (!url) return;

    const minGapMs = opts.minGapMs ?? (name === "type_blip" ? 65 : name === "hover" ? 90 : 45);
    const nowMs = performance.now();
    const last = this.lastSfxTime.get(name) || 0;
    if (nowMs - last < minGapMs) return;
    this.lastSfxTime.set(name, nowMs);

    const ctx = this._ensureContext();
    if (!ctx || ctx.state !== "running") return;

    const buffer = await this._loadBuffer(url);
    if (!buffer) return;

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    if (opts.pitch) src.playbackRate.value = opts.pitch;

    const g = ctx.createGain();
    g.gain.value = opts.volume ?? 1.0;

    src.connect(g);
    g.connect(this.sfxGain);
    src.start();
  }

  setBgmVolume(v) {
    this.bgmVolume = Math.max(0, Math.min(1, Number(v)));
    this._applyGains();
    this._savePrefs();
  }

  setSfxVolume(v) {
    this.sfxVolume = Math.max(0, Math.min(1, Number(v)));
    this._applyGains();
    this._savePrefs();
  }

  setMuted(m) {
    this.muted = Boolean(m);
    this._applyGains();
    this._savePrefs();
  }

  toggleMute() {
    this.setMuted(!this.muted);
    return this.muted;
  }
}

export const audio = new AudioManager();

/**
 * REST API client with automatic session token management.
 */

const TOKEN_KEY = "wc_session_token_v1";
const RECOVERY_KEY = "wc_recovery_code_v1";

export class ApiClient {
  constructor() {
    this.token = localStorage.getItem(TOKEN_KEY) || "";
    this.recoveryCode = localStorage.getItem(RECOVERY_KEY) || "";
  }

  setSession(token, recoveryCode = null) {
    this.token = token;
    localStorage.setItem(TOKEN_KEY, token);
    if (recoveryCode) {
      this.recoveryCode = recoveryCode;
      localStorage.setItem(RECOVERY_KEY, recoveryCode);
    }
  }

  async request(path, options = {}) {
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }
    const res = await fetch(path, {
      ...options,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.message || `请求失败 (${res.status})`);
      err.code = data.error || "HTTP_ERROR";
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async initSession() {
    const data = await this.request("/api/auth/session", {
      method: "POST",
      body: { session_token: this.token },
    });
    this.setSession(data.session_token, data.recovery_code || null);
    return data;
  }

  async recoverAccount(code) {
    const data = await this.request("/api/auth/recover", {
      method: "POST",
      body: { recovery_code: code },
    });
    this.setSession(data.session_token, code.trim().toUpperCase());
    return data;
  }

  async updateProfile(displayName) {
    return this.request("/api/auth/profile", {
      method: "PATCH",
      body: { display_name: displayName },
    });
  }

  async bootstrap() {
    return this.request("/api/bootstrap");
  }

  async startSession(scenarioId, difficulty = "normal") {
    return this.request("/api/sessions", {
      method: "POST",
      body: { scenario_id: scenarioId, difficulty },
    });
  }

  async submitTurn(sessionId, message, tactic, evidenceId = null) {
    return this.request(`/api/sessions/${sessionId}/turn`, {
      method: "POST",
      body: { message, tactic, evidence_id: evidenceId },
    });
  }

  async requestHighEQ(sessionId) {
    return this.request(`/api/sessions/${sessionId}/high-eq`, {
      method: "POST",
      body: {},
    });
  }

  async createCustomChar(name, role, config) {
    return this.request("/api/custom-characters", {
      method: "POST",
      body: { name, role, config },
    });
  }

  async deleteCustomChar(id) {
    return this.request(`/api/custom-characters/${id}`, {
      method: "DELETE",
    });
  }

  async createOrder(productId, idempotencyKey = null) {
    return this.request("/api/payments/orders", {
      method: "POST",
      body: { product_id: productId, idempotency_key: idempotencyKey },
    });
  }

  async listOrders() {
    return this.request("/api/payments/orders");
  }

  async simulateMockPayment(outTradeNo, action = "success") {
    return this.request("/api/payments/mock/simulate", {
      method: "POST",
      body: { out_trade_no: outTradeNo, action },
    });
  }

  async replayWebhook(signedEvent) {
    return this.request("/api/payments/webhook", {
      method: "POST",
      body: signedEvent,
    });
  }

  async refundOrder(outTradeNo, reason = "玩家测试退款") {
    return this.request(`/api/payments/orders/${outTradeNo}/refund`, {
      method: "POST",
      body: { reason },
    });
  }

  // === v2.0 Living AI Characters & Open-Ended Conversations ===

  async parseCharacterConcept(description) {
    return this.request("/api/characters/parse-concept", {
      method: "POST",
      body: { description },
    });
  }

  async listCharacters() {
    return this.request("/api/characters");
  }

  async createCharacter(payload) {
    return this.request("/api/characters", {
      method: "POST",
      body: payload,
    });
  }

  async updateCharacter(charId, patch) {
    return this.request(`/api/characters/${charId}`, {
      method: "PATCH",
      body: patch,
    });
  }

  async duplicateCharacter(charId) {
    return this.request(`/api/characters/${charId}/duplicate`, {
      method: "POST",
      body: {},
    });
  }

  async deleteCharacter(charId) {
    return this.request(`/api/characters/${charId}`, {
      method: "DELETE",
    });
  }

  async clearCharacterMemory(charId) {
    return this.request(`/api/characters/${charId}/memory/clear`, {
      method: "POST",
      body: {},
    });
  }

  async generateExpressions(charId) {
    return this.request(`/api/characters/${charId}/generate-expressions`, {
      method: "POST",
      body: {},
    });
  }

  async createShareTemplate(charId) {
    return this.request(`/api/characters/${charId}/share-template`, {
      method: "POST",
      body: {},
    });
  }

  async getShareTemplate(shareCode) {
    return this.request(`/api/character-templates/${shareCode}`);
  }

  async importShareTemplate(shareCode) {
    return this.request(`/api/character-templates/${shareCode}/import`, {
      method: "POST",
      body: {},
    });
  }

  async startOrResumeConversation(characterId, fresh = false) {
    return this.request("/api/conversations", {
      method: "POST",
      body: { character_id: characterId, fresh },
    });
  }

  async getConversation(conversationId) {
    return this.request(`/api/conversations/${conversationId}`);
  }

  async sendOpenMessage(conversationId, message, evidenceNote = "") {
    return this.request(`/api/conversations/${conversationId}/message`, {
      method: "POST",
      body: { message, evidence_note: evidenceNote },
    });
  }
}

export const api = new ApiClient();

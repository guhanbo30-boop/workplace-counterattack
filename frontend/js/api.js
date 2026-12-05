/**
 * REST API client using server-issued HttpOnly Cookie (`wc_session`) authentication.
 * - Never persists session tokens or recovery codes in localStorage!
 * - Clearing browser cookies cleanly resets the guest session.
 * - Preserves full compatibility with cross-origin checkout redirects (SameSite=Lax).
 */

export class ApiClient {
  constructor() {
    // Ephemeral in-memory only (cleared on reload; never persisted to localStorage)
    this.lastOneTimeRecoveryCode = "";
  }

  async request(path, options = {}) {
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };
    const res = await fetch(path, {
      ...options,
      credentials: "same-origin",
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

  // === Auth, Guest Session, Registration & Rotating Recovery ===

  async initSession() {
    const data = await this.request("/api/auth/session", {
      method: "POST",
      body: {},
    });
    if (data.is_new && data.recovery_code) {
      this.lastOneTimeRecoveryCode = data.recovery_code;
    }
    return data;
  }

  async registerAccount(username, password, displayName = "") {
    return this.request("/api/auth/register", {
      method: "POST",
      body: { username, password, display_name: displayName },
    });
  }

  async loginAccount(username, password) {
    this.lastOneTimeRecoveryCode = "";
    return this.request("/api/auth/login", {
      method: "POST",
      body: { username, password },
    });
  }

  async logout() {
    this.lastOneTimeRecoveryCode = "";
    return this.request("/api/auth/logout", {
      method: "POST",
      body: {},
    });
  }

  async rotateRecoveryCode() {
    const data = await this.request("/api/auth/recovery-code/rotate", {
      method: "POST",
      body: {},
    });
    if (data.recovery_code) {
      this.lastOneTimeRecoveryCode = data.recovery_code;
    }
    return data;
  }

  async recoverAccount(code) {
    const data = await this.request("/api/auth/recover", {
      method: "POST",
      body: { recovery_code: code },
    });
    if (data.new_recovery_code) {
      this.lastOneTimeRecoveryCode = data.new_recovery_code;
    }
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

  // === Challenge Scenarios (v1.0 preserved) ===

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

  // === Payments & Server-Side Reconciliation ===

  async createOrder(productId, idempotencyKey = null) {
    return this.request("/api/payments/orders", {
      method: "POST",
      body: { product_id: productId, idempotency_key: idempotencyKey },
    });
  }

  async listOrders() {
    return this.request("/api/payments/orders");
  }

  async reconcileOrder(outTradeNo) {
    return this.request(`/api/payments/orders/${outTradeNo}/reconcile`, {
      method: "POST",
      body: {},
    });
  }

  async cancelOrder(outTradeNo) {
    return this.request(`/api/payments/orders/${outTradeNo}/cancel`, {
      method: "POST",
      body: {},
    });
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

  async refundOrder(outTradeNo, reason = "玩家申请退款") {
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

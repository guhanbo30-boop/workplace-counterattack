-- Workplace Counterattack (职场反杀局) SQLite Database Schema
-- Designed for transactional integrity, idempotent payments, and server-authoritative game state.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    session_token_hash TEXT UNIQUE NOT NULL,
    recovery_code_hash TEXT UNIQUE,
    username TEXT UNIQUE,
    password_hash TEXT,
    display_name TEXT NOT NULL DEFAULT '职场挑战者',
    is_guest INTEGER NOT NULL DEFAULT 1,
    has_recovery_code INTEGER NOT NULL DEFAULT 0,
    recovery_rotated_at TEXT,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_user_sessions_user ON user_sessions(user_id, revoked);

CREATE TABLE IF NOT EXISTS entitlements (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    entitlement_key TEXT NOT NULL,
    grant_type TEXT NOT NULL CHECK (grant_type IN ('permanent', 'consumable')),
    remaining_uses INTEGER NOT NULL DEFAULT 0,
    source_order_id TEXT,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked', 'consumed')),
    granted_at TEXT NOT NULL,
    revoked_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_entitlements_user ON entitlements(user_id, entitlement_key, status);

CREATE TABLE IF NOT EXISTS payment_orders (
    out_trade_no TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    amount_fen INTEGER NOT NULL CHECK (amount_fen > 0),
    currency TEXT NOT NULL DEFAULT 'CNY',
    environment TEXT NOT NULL CHECK (environment IN ('mock', 'sandbox', 'production')),
    provider_name TEXT NOT NULL,
    provider_trade_no TEXT,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'REFUNDED')),
    idempotency_key TEXT UNIQUE,
    checkout_payload_json TEXT NOT NULL DEFAULT '{}',
    failure_reason TEXT,
    created_at TEXT NOT NULL,
    paid_at TEXT,
    refunded_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_orders_user ON payment_orders(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS payment_events (
    id TEXT PRIMARY KEY,
    out_trade_no TEXT NOT NULL,
    provider_trade_no TEXT NOT NULL,
    event_type TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL,
    received_at TEXT NOT NULL,
    UNIQUE(provider_trade_no, event_type),
    FOREIGN KEY (out_trade_no) REFERENCES payment_orders(out_trade_no) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS custom_characters (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    config_json TEXT NOT NULL,
    is_private INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_custom_chars_user ON custom_characters(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS game_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    custom_char_id TEXT,
    difficulty TEXT NOT NULL DEFAULT 'normal',
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'VICTORY', 'DEFEAT')),
    current_round INTEGER NOT NULL DEFAULT 1,
    max_rounds INTEGER NOT NULL DEFAULT 8,
    breakdown_meter INTEGER NOT NULL DEFAULT 0,
    stress_meter INTEGER NOT NULL DEFAULT 15,
    objective_value REAL NOT NULL DEFAULT 0,
    objective_target REAL NOT NULL DEFAULT 100,
    combo_streak INTEGER NOT NULL DEFAULT 0,
    emotion TEXT NOT NULL DEFAULT 'neutral',
    used_evidence_json TEXT NOT NULL DEFAULT '[]',
    state_json TEXT NOT NULL DEFAULT '{}',
    rank TEXT,
    ai_commentary TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON game_sessions(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS dialogue_turns (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    round_number INTEGER NOT NULL,
    speaker TEXT NOT NULL CHECK (speaker IN ('player', 'opponent', 'system')),
    text TEXT NOT NULL,
    tactic TEXT,
    evidence_id TEXT,
    emotion TEXT,
    evaluation_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES game_sessions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_turns_session ON dialogue_turns(session_id, id);

CREATE TABLE IF NOT EXISTS ai_usage_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    estimated_cost_cny REAL NOT NULL DEFAULT 0.0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ai_usage_date ON ai_usage_logs(created_at);

CREATE TABLE IF NOT EXISTS rate_limits (
    bucket_key TEXT PRIMARY KEY,
    window_start INTEGER NOT NULL,
    request_count INTEGER NOT NULL DEFAULT 0
);

-- ============================================================================
-- v2.0 Living AI Characters, Open-Ended Conversations, Memory & Sharing
-- ============================================================================

CREATE TABLE IF NOT EXISTS characters (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    nickname TEXT NOT NULL,
    role TEXT NOT NULL,
    fictional_background TEXT NOT NULL DEFAULT '',
    natural_description TEXT NOT NULL DEFAULT '',
    appearance_json TEXT NOT NULL DEFAULT '{}',
    personality_json TEXT NOT NULL DEFAULT '{}',
    relationship_json TEXT NOT NULL DEFAULT '{}',
    memory_enabled INTEGER NOT NULL DEFAULT 1,
    memory_summary TEXT NOT NULL DEFAULT '',
    memory_facts_json TEXT NOT NULL DEFAULT '[]',
    initial_relationship TEXT NOT NULL DEFAULT '初次职场交锋，彼此尚在试探',
    intro_dialogue TEXT NOT NULL DEFAULT '',
    conversation_count INTEGER NOT NULL DEFAULT 0,
    last_conversation_at TEXT,
    is_private INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_characters_user ON characters(user_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS open_conversations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    character_id TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '自由对话',
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'ARCHIVED')),
    current_emotion TEXT NOT NULL DEFAULT 'neutral',
    audio_mood TEXT NOT NULL DEFAULT 'neutral_talk',
    turn_count INTEGER NOT NULL DEFAULT 0,
    state_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_open_convos_user ON open_conversations(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_open_convos_char ON open_conversations(character_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS open_messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL,
    speaker TEXT NOT NULL CHECK (speaker IN ('player', 'character', 'system')),
    text TEXT NOT NULL,
    player_intent TEXT,
    evidence_note TEXT,
    emotion TEXT,
    reaction_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES open_conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_open_msgs_convo ON open_messages(conversation_id, turn_index ASC, id ASC);

CREATE TABLE IF NOT EXISTS character_share_templates (
    share_code TEXT PRIMARY KEY,
    creator_user_id TEXT NOT NULL,
    sanitized_payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (creator_user_id) REFERENCES users(id) ON DELETE CASCADE
);

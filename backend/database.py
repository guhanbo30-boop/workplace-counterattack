"""SQLite persistence layer with transactional helpers and recoverable user identity."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_secret(value: str, salt: str) -> str:
    return hmac.new(salt.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


class Database:
    def __init__(self, db_path: str | Path, server_secret: str = ""):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.server_secret = server_secret or os.environ.get(
            "APP_SERVER_SECRET", "workplace-counterattack-dev-secret-change-me"
        )
        self._lock = threading.RLock()
        self.init_db()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def init_db(self) -> None:
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        with self._lock:
            conn = self.connect()
            try:
                conn.executescript(schema_sql)
            finally:
                conn.close()

    @contextmanager
    def transaction(self):
        with self._lock:
            conn = self.connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    @contextmanager
    def read(self):
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    # === User Identity Management (Guest + Recoverable Account Identity) ===

    def create_user(self, display_name: str = "职场挑战者") -> Dict[str, Any]:
        user_id = f"usr_{secrets.token_hex(10)}"
        session_token = secrets.token_urlsafe(32)
        recovery_code = f"WC-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
        token_hash = hash_secret(session_token, self.server_secret)
        recovery_hash = hash_secret(recovery_code, self.server_secret)
        now = utc_now()

        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO users (id, session_token_hash, recovery_code_hash, display_name, is_guest, created_at, last_seen_at)
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (user_id, token_hash, recovery_hash, display_name, now, now),
            )
            # Grant 1 complimentary High-EQ trial hint so players can experience the mechanic transparently
            conn.execute(
                """
                INSERT INTO entitlements (id, user_id, entitlement_key, grant_type, remaining_uses, source_order_id, status, granted_at)
                VALUES (?, ?, 'high_eq_hint', 'consumable', 1, 'WELCOME_TRIAL', 'active', ?)
                """,
                (f"ent_{secrets.token_hex(8)}", user_id, now),
            )

        return {
            "user_id": user_id,
            "session_token": session_token,
            "recovery_code": recovery_code,
            "display_name": display_name,
            "is_guest": True,
        }

    def get_user_by_token(self, session_token: str) -> Optional[Dict[str, Any]]:
        if not session_token:
            return None
        token_hash = hash_secret(session_token, self.server_secret)
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT id, display_name, is_guest, created_at, last_seen_at FROM users WHERE session_token_hash = ?",
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            conn.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (utc_now(), row["id"]))
            return dict(row)

    def recover_user_by_code(self, recovery_code: str) -> Optional[Dict[str, Any]]:
        cleaned = recovery_code.strip().upper()
        if not cleaned:
            return None
        rec_hash = hash_secret(cleaned, self.server_secret)
        new_token = secrets.token_urlsafe(32)
        new_token_hash = hash_secret(new_token, self.server_secret)
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT id, display_name, is_guest FROM users WHERE recovery_code_hash = ?",
                (rec_hash,),
            ).fetchone()
            if not row:
                return None
            conn.execute(
                "UPDATE users SET session_token_hash = ?, is_guest = 0, last_seen_at = ? WHERE id = ?",
                (new_token_hash, utc_now(), row["id"]),
            )
            return {
                "user_id": row["id"],
                "session_token": new_token,
                "display_name": row["display_name"],
                "is_guest": False,
            }

    def update_display_name(self, user_id: str, display_name: str) -> str:
        safe = display_name.strip()[:24] or "职场挑战者"
        with self.transaction() as conn:
            conn.execute(
                "UPDATE users SET display_name = ?, is_guest = 0, last_seen_at = ? WHERE id = ?",
                (safe, utc_now(), user_id),
            )
        return safe

    def check_rate_limit(self, bucket_key: str, max_requests: int, window_seconds: int) -> bool:
        import time
        now_ts = int(time.time())
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT window_start, request_count FROM rate_limits WHERE bucket_key = ?",
                (bucket_key,),
            ).fetchone()
            if not row or now_ts - row["window_start"] >= window_seconds:
                conn.execute(
                    """
                    INSERT INTO rate_limits (bucket_key, window_start, request_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(bucket_key) DO UPDATE SET window_start = excluded.window_start, request_count = 1
                    """,
                    (bucket_key, now_ts),
                )
                return True
            if row["request_count"] >= max_requests:
                return False
            conn.execute(
                "UPDATE rate_limits SET request_count = request_count + 1 WHERE bucket_key = ?",
                (bucket_key,),
            )
            return True

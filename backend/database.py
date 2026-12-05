"""
SQLite persistence layer with transactional helpers, HttpOnly session management,
guest-to-registered upgrade, PBKDF2 password hashing, and single-use rotating guest recovery codes.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{3,24}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_secret(value: str, salt: str) -> str:
    return hmac.new(salt.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    iterations = 200_000
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not stored or not stored.startswith("pbkdf2_sha256$"):
        return False
    parts = stored.split("$")
    if len(parts) != 4:
        return False
    _, iter_s, salt_hex, expected_hex = parts
    try:
        iterations = int(iter_s)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _generate_recovery_code() -> str:
    # 64-bit random code formatted as WC-XXXX-XXXX-XXXX-XXXX
    return (
        f"WC-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
        f"-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}"
    )


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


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
                self._migrate_existing_schema(conn)
            finally:
                conn.close()

    @staticmethod
    def _migrate_existing_schema(conn: sqlite3.Connection) -> None:
        """Additive non-destructive migrations for pre-existing local SQLite databases."""
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "username" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(LOWER(username)) WHERE username IS NOT NULL")
        if "password_hash" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        if "has_recovery_code" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN has_recovery_code INTEGER NOT NULL DEFAULT 0")
        if "recovery_rotated_at" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN recovery_rotated_at TEXT")
        # Backfill user_sessions for legacy users so existing tokens stay valid seamlessly
        conn.execute(
            """
            INSERT OR IGNORE INTO user_sessions (token_hash, user_id, created_at, last_seen_at, revoked)
            SELECT session_token_hash, id, created_at, last_seen_at, 0 FROM users
            """
        )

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

    @staticmethod
    def _public_user_dict(row: sqlite3.Row | Dict[str, Any]) -> Dict[str, Any]:
        d = dict(row)
        return {
            "id": d["id"],
            "username": d.get("username"),
            "display_name": d["display_name"],
            "is_guest": bool(d["is_guest"]),
            "has_recovery_code": bool(d.get("has_recovery_code", 0) or d.get("recovery_code_hash")),
            "recovery_rotated_at": d.get("recovery_rotated_at"),
            "created_at": d.get("created_at"),
            "last_seen_at": d.get("last_seen_at"),
        }

    # === User Identity Management (Guest + Registered Account + Rotating Recovery) ===

    def create_user(self, display_name: str = "职场挑战者") -> Dict[str, Any]:
        user_id = f"usr_{secrets.token_hex(10)}"
        session_token = secrets.token_urlsafe(32)
        recovery_code = _generate_recovery_code()
        token_hash = hash_secret(session_token, self.server_secret)
        recovery_hash = hash_secret(recovery_code, self.server_secret)
        now = utc_now()

        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    id, session_token_hash, recovery_code_hash, display_name,
                    is_guest, has_recovery_code, recovery_rotated_at, created_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, 1, 1, ?, ?, ?)
                """,
                (user_id, token_hash, recovery_hash, display_name, now, now, now),
            )
            conn.execute(
                """
                INSERT INTO user_sessions (token_hash, user_id, created_at, last_seen_at, revoked)
                VALUES (?, ?, ?, ?, 0)
                """,
                (token_hash, user_id, now, now),
            )
            # Grant 1 complimentary High-EQ trial hint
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
            "username": None,
            "display_name": display_name,
            "is_guest": True,
        }

    def get_user_by_token(self, session_token: str) -> Optional[Dict[str, Any]]:
        if not session_token:
            return None
        token_hash = hash_secret(session_token, self.server_secret)
        now = utc_now()
        with self.transaction() as conn:
            row = conn.execute(
                """
                SELECT u.id, u.username, u.display_name, u.is_guest,
                       u.has_recovery_code, u.recovery_code_hash, u.recovery_rotated_at,
                       u.created_at, u.last_seen_at
                FROM user_sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.revoked = 0
                """,
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            conn.execute("UPDATE user_sessions SET last_seen_at = ? WHERE token_hash = ?", (now, token_hash))
            conn.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (now, row["id"]))
            return self._public_user_dict(row)

    def register_account(
        self,
        *,
        username: str,
        password: str,
        display_name: Optional[str] = None,
        upgrade_guest_user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        uname = (username or "").strip()
        if not USERNAME_RE.match(uname):
            raise AuthError(
                "INVALID_USERNAME",
                "用户名需为 3–24 位中英文、数字、下划线或短横线。",
                400,
            )
        if not password or len(password) < 6 or len(password) > 128:
            raise AuthError("INVALID_PASSWORD", "密码长度需在 6–128 位之间。", 400)

        pw_hash = hash_password(password)
        now = utc_now()

        with self.transaction() as conn:
            dup = conn.execute(
                "SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (uname,)
            ).fetchone()
            if dup:
                raise AuthError("USERNAME_TAKEN", "该用户名已被占用，请更换一个。", 409)

            # In-place upgrade from current guest identity (preserves ALL characters, convos, orders & entitlements!)
            if upgrade_guest_user_id:
                guest_row = conn.execute(
                    "SELECT id, is_guest, username, display_name FROM users WHERE id = ?",
                    (upgrade_guest_user_id,),
                ).fetchone()
                if not guest_row:
                    raise AuthError("SESSION_INVALID", "当前游客会话无效，请刷新页面重试。", 401)
                if not guest_row["is_guest"] or guest_row["username"]:
                    raise AuthError("ALREADY_REGISTERED", "当前账号已经是正式注册账号，无需重复注册。", 409)

                final_display = (display_name or "").strip()[:24] or uname
                new_token = secrets.token_urlsafe(32)
                new_token_hash = hash_secret(new_token, self.server_secret)
                conn.execute(
                    """
                    UPDATE users
                    SET username = ?, password_hash = ?, display_name = ?, is_guest = 0,
                        session_token_hash = ?, last_seen_at = ?
                    WHERE id = ?
                    """,
                    (uname, pw_hash, final_display, new_token_hash, now, upgrade_guest_user_id),
                )
                conn.execute(
                    "INSERT INTO user_sessions (token_hash, user_id, created_at, last_seen_at, revoked) VALUES (?, ?, ?, ?, 0)",
                    (new_token_hash, upgrade_guest_user_id, now, now),
                )
                return {
                    "user_id": upgrade_guest_user_id,
                    "session_token": new_token,
                    "username": uname,
                    "display_name": final_display,
                    "is_guest": False,
                    "upgraded_from_guest": True,
                }

            # Create brand-new registered account
            user_id = f"usr_{secrets.token_hex(10)}"
            new_token = secrets.token_urlsafe(32)
            new_token_hash = hash_secret(new_token, self.server_secret)
            final_display = (display_name or "").strip()[:24] or uname
            conn.execute(
                """
                INSERT INTO users (
                    id, session_token_hash, username, password_hash, display_name,
                    is_guest, has_recovery_code, created_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, 0, 0, ?, ?)
                """,
                (user_id, new_token_hash, uname, pw_hash, final_display, now, now),
            )
            conn.execute(
                "INSERT INTO user_sessions (token_hash, user_id, created_at, last_seen_at, revoked) VALUES (?, ?, ?, ?, 0)",
                (new_token_hash, user_id, now, now),
            )
            conn.execute(
                """
                INSERT INTO entitlements (id, user_id, entitlement_key, grant_type, remaining_uses, source_order_id, status, granted_at)
                VALUES (?, ?, 'high_eq_hint', 'consumable', 1, 'WELCOME_TRIAL', 'active', ?)
                """,
                (f"ent_{secrets.token_hex(8)}", user_id, now),
            )
            return {
                "user_id": user_id,
                "session_token": new_token,
                "username": uname,
                "display_name": final_display,
                "is_guest": False,
                "upgraded_from_guest": False,
            }

    def login_account(self, *, username: str, password: str) -> Dict[str, Any]:
        uname = (username or "").strip()
        if not uname or not password:
            raise AuthError("INVALID_CREDENTIALS", "请输入用户名和密码。", 400)

        if not self.check_rate_limit(f"login:{uname.lower()}", 12, 300):
            raise AuthError("TOO_MANY_ATTEMPTS", "登录尝试过于频繁，请 5 分钟后再试。", 429)

        now = utc_now()
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT id, username, password_hash, display_name, is_guest FROM users WHERE LOWER(username) = LOWER(?)",
                (uname,),
            ).fetchone()
            if not row or not verify_password(password, row["password_hash"] or ""):
                raise AuthError("INVALID_CREDENTIALS", "用户名或密码错误。", 401)

            new_token = secrets.token_urlsafe(32)
            new_token_hash = hash_secret(new_token, self.server_secret)
            conn.execute(
                "INSERT INTO user_sessions (token_hash, user_id, created_at, last_seen_at, revoked) VALUES (?, ?, ?, ?, 0)",
                (new_token_hash, row["id"], now, now),
            )
            conn.execute(
                "UPDATE users SET session_token_hash = ?, last_seen_at = ? WHERE id = ?",
                (new_token_hash, now, row["id"]),
            )
            return {
                "user_id": row["id"],
                "session_token": new_token,
                "username": row["username"],
                "display_name": row["display_name"],
                "is_guest": False,
            }

    def logout_session(self, session_token: str) -> None:
        if not session_token:
            return
        token_hash = hash_secret(session_token, self.server_secret)
        with self.transaction() as conn:
            conn.execute("UPDATE user_sessions SET revoked = 1 WHERE token_hash = ?", (token_hash,))

    def rotate_recovery_code(self, user_id: str) -> Dict[str, Any]:
        """Generates a fresh recovery code, stores ONLY its hash, and returns plaintext ONCE."""
        new_code = _generate_recovery_code()
        new_hash = hash_secret(new_code, self.server_secret)
        now = utc_now()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE users
                SET recovery_code_hash = ?, has_recovery_code = 1, recovery_rotated_at = ?, last_seen_at = ?
                WHERE id = ?
                """,
                (new_hash, now, now, user_id),
            )
            if cur.rowcount == 0:
                raise AuthError("USER_NOT_FOUND", "账号不存在。", 404)
        return {
            "recovery_code": new_code,
            "rotated_at": now,
            "notice": "新恢复码仅显示这一次，旧恢复码已立即失效。请立即复制到备忘录或密码管理器妥善保存。",
        }

    def recover_user_by_code(self, recovery_code: str) -> Optional[Dict[str, Any]]:
        """
        Recovers a profile by recovery code:
        1. Verifies HMAC hash.
        2. Revokes ALL previous sessions for that user (preventing hijacked/stale cookie reuse).
        3. Issues a fresh session token.
        4. Rotates the recovery code (single-use rotation) and returns the new code ONCE.
        """
        cleaned = (recovery_code or "").strip().upper()
        if not cleaned or len(cleaned) < 10:
            return None
        if not self.check_rate_limit(f"recover:{cleaned[:8]}", 10, 300):
            raise AuthError("TOO_MANY_ATTEMPTS", "找回尝试过于频繁，请稍后再试。", 429)

        rec_hash = hash_secret(cleaned, self.server_secret)
        new_token = secrets.token_urlsafe(32)
        new_token_hash = hash_secret(new_token, self.server_secret)
        new_recovery_code = _generate_recovery_code()
        new_recovery_hash = hash_secret(new_recovery_code, self.server_secret)
        now = utc_now()

        with self.transaction() as conn:
            row = conn.execute(
                "SELECT id, username, display_name, is_guest FROM users WHERE recovery_code_hash = ?",
                (rec_hash,),
            ).fetchone()
            if not row:
                return None

            # Revoke ALL prior sessions of this user
            conn.execute("UPDATE user_sessions SET revoked = 1 WHERE user_id = ?", (row["id"],))
            # Rotate recovery code + issue new session
            conn.execute(
                """
                UPDATE users
                SET session_token_hash = ?, recovery_code_hash = ?, has_recovery_code = 1,
                    recovery_rotated_at = ?, last_seen_at = ?
                WHERE id = ?
                """,
                (new_token_hash, new_recovery_hash, now, now, row["id"]),
            )
            conn.execute(
                "INSERT INTO user_sessions (token_hash, user_id, created_at, last_seen_at, revoked) VALUES (?, ?, ?, ?, 0)",
                (new_token_hash, row["id"], now, now),
            )
            return {
                "user_id": row["id"],
                "session_token": new_token,
                "new_recovery_code": new_recovery_code,
                "username": row["username"],
                "display_name": row["display_name"],
                "is_guest": bool(row["is_guest"]),
                "old_sessions_revoked": True,
                "notice": "原档案、角色、订单与权益已找回！旧会话已全部注销，旧恢复码已失效，请保存本次签发的新恢复码。",
            }

    def update_display_name(self, user_id: str, display_name: str) -> str:
        safe = (display_name or "").strip()[:24] or "职场挑战者"
        with self.transaction() as conn:
            conn.execute(
                "UPDATE users SET display_name = ?, last_seen_at = ? WHERE id = ?",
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

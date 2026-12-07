"""
HTTP + REST API + Static Asset Server for 《职场反杀局》 (Workplace Counterattack).
Zero heavy runtime dependencies; thread-safe SQLite backend; strict security boundaries.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import secrets
import sys
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

from ai_module import AIModelManager, AIQuotaExceededError
from backend.database import AuthError, Database, utc_now
from game_engine import (
    ANIMATION_PERSONALITIES,
    GameStateMachine,
    LivingCharacterService,
    PERSONALITY_PRESETS,
    RECOMMENDED_CHARACTERS,
    TACTIC_CATALOG,
    demo_generate_suggestions,
    list_builtin_scenarios,
    parse_character_concept,
)
from image_module import PORTRAIT_STORAGE_DIR, PRESET_TEMPLATES, build_image_provider
from payment_module import PaymentEnvironment, PaymentError, build_payment_system
from payment_module.providers import MockPaymentProvider

FRONTEND_DIR = BASE_DIR / "frontend"

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("image/png", ".png")
mimetypes.add_type("image/jpeg", ".jpg")
mimetypes.add_type("image/svg+xml", ".svg")


def _validate_deployment_secrets(payment_env: PaymentEnvironment) -> None:
    """Reject missing or placeholder secrets when PUBLIC_BASE_URL or production payment is active."""
    public_url = os.environ.get("PUBLIC_BASE_URL", "").strip()
    is_public_or_prod = bool(public_url) or payment_env == PaymentEnvironment.PRODUCTION
    if not is_public_or_prod:
        return
    app_secret = os.environ.get("APP_SERVER_SECRET", "").strip()
    if len(app_secret) < 16 or app_secret.startswith("replace-with-") or app_secret.startswith("dev-"):
        raise RuntimeError(
            "Public/Production deployment requires a strong random APP_SERVER_SECRET (>= 16 chars)."
        )
    if payment_env == PaymentEnvironment.MOCK:
        mock_secret = os.environ.get("MOCK_PAYMENT_WEBHOOK_SECRET", "").strip()
        if len(mock_secret) < 16 or mock_secret.startswith("replace-with-") or mock_secret.startswith("local-"):
            raise RuntimeError(
                "Public deployment with PAYMENT_ENV=mock requires a strong random MOCK_PAYMENT_WEBHOOK_SECRET (>= 16 chars)."
            )


def _resolve_writable_db_path(explicit: Optional[str | Path]) -> Path:
    if explicit:
        return Path(explicit)
    env_db = os.environ.get("DATABASE_PATH", "").strip()
    if env_db:
        return Path(env_db)
    preferred = BASE_DIR / "data" / "workplace_counterattack.db"
    try:
        preferred.parent.mkdir(parents=True, exist_ok=True)
        probe = preferred.parent / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return preferred
    except OSError:
        fallback = Path("/tmp/workplace_counterattack/workplace_counterattack.db")
        fallback.parent.mkdir(parents=True, exist_ok=True)
        return fallback


class AppContext:
    def __init__(self, db_path: Optional[str | Path] = None, payment_env: Optional[str] = None):
        resolved_db = _resolve_writable_db_path(db_path)
        self.db = Database(resolved_db)
        self.ai = AIModelManager(self.db)
        self.images = build_image_provider(self.db)
        self.payments = build_payment_system(self.db, payment_env_str=payment_env)
        _validate_deployment_secrets(self.payments["environment"])
        self.game = GameStateMachine(self.db, self.ai)
        self.living = LivingCharacterService(self.db, self.ai, self.images)


def make_handler(ctx: AppContext):
    class GameRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            if os.environ.get("QUIET_SERVER_LOGS") != "1":
                sys.stderr.write(f"[Server] {self.address_string()} - {format % args}\n")

        def _is_secure_request(self) -> bool:
            cookie_secure_cfg = os.environ.get("COOKIE_SECURE", "auto").strip().lower()
            if cookie_secure_cfg in ("1", "true", "yes", "on"):
                return True
            if cookie_secure_cfg in ("0", "false", "no", "off"):
                return False
            public_url = os.environ.get("PUBLIC_BASE_URL", "").strip().lower()
            if public_url.startswith("https://"):
                return True
            xfp = (self.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
            return xfp == "https"

        def _send_json(
            self,
            status: int,
            data: Dict[str, Any],
            *,
            session_cookie: Optional[str] = None,
            clear_cookie: bool = False,
        ) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if os.environ.get("ALLOW_IFRAME", "0").strip().lower() not in ("1", "true", "yes"):
                self.send_header("X-Frame-Options", "SAMEORIGIN")
            is_secure = self._is_secure_request()
            samesite = os.environ.get("COOKIE_SAMESITE", "Lax").strip() or "Lax"
            if samesite.lower() == "none" and is_secure:
                samesite_val = "None"
            else:
                samesite_val = "Lax"
            secure_attr = "; Secure" if is_secure else ""
            if clear_cookie:
                self.send_header(
                    "Set-Cookie",
                    f"wc_session=; Path=/; HttpOnly; SameSite={samesite_val}{secure_attr}; Max-Age=0",
                )
            elif session_cookie:
                self.send_header(
                    "Set-Cookie",
                    f"wc_session={session_cookie}; Path=/; HttpOnly; SameSite={samesite_val}{secure_attr}; Max-Age=2592000",
                )
            self.end_headers()
            self.wfile.write(raw)

        def _read_body_dict(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            if length > 256 * 1024:
                raise ValueError("请求体过大。")
            body = self.rfile.read(length)
            ctype = (self.headers.get("Content-Type") or "").lower()
            if "application/x-www-form-urlencoded" in ctype:
                qs = parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True)
                return {k: v[0] if len(v) == 1 else v for k, v in qs.items()}
            try:
                parsed = json.loads(body.decode("utf-8"))
                if not isinstance(parsed, dict):
                    raise ValueError("JSON 根节点必须为对象。")
                return parsed
            except json.JSONDecodeError as exc:
                raise ValueError(f"无效 JSON 格式: {exc}")

        def _read_json(self) -> Dict[str, Any]:
            return self._read_body_dict()

        def _get_token(self) -> str:
            auth = self.headers.get("Authorization", "")
            if auth.lower().startswith("bearer "):
                return auth[7:].strip()
            hdr = self.headers.get("X-Session-Token", "").strip()
            if hdr:
                return hdr
            cookie_hdr = self.headers.get("Cookie", "")
            if cookie_hdr:
                # Parse manually rather than SimpleCookie.load(), which aborts if ANY
                # sibling cookie on the parent domain contains brackets or non-RFC2109 chars.
                for part in cookie_hdr.split(";"):
                    name, sep, val = part.strip().partition("=")
                    if sep and name.strip() == "wc_session":
                        cleaned = val.strip().strip('"')
                        if cleaned:
                            return cleaned
            return ""

        def _require_user(self) -> Optional[Dict[str, Any]]:
            token = self._get_token()
            user = ctx.db.get_user_by_token(token)
            if not user:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "UNAUTHORIZED", "message": "无效或已过期的玩家会话，请刷新重新初始化。"})
                return None
            return user

        def _origin_base(self) -> str:
            public_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
            if public_url:
                return public_url
            xfp = (self.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
            scheme = "https" if xfp == "https" else "http"
            xfh = (self.headers.get("X-Forwarded-Host") or "").split(",")[0].strip()
            host = xfh or self.headers.get("Host", "127.0.0.1:8765")
            return f"{scheme}://{host}"

        # === Routing ===

        def do_OPTIONS(self) -> None:
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Session-Token")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/health":
                env: PaymentEnvironment = ctx.payments["environment"]
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "app": "Workplace Counterattack (职场反杀局)",
                        "payment_environment": env.value,
                        "payment_provider": ctx.payments["provider"].provider_name,
                        "payment_configured": ctx.payments["provider"].is_configured(),
                        "mock_endpoints_enabled": env == PaymentEnvironment.MOCK,
                        "public_base_url_configured": bool(os.environ.get("PUBLIC_BASE_URL", "").strip()),
                        "ai": ctx.ai.get_status(),
                        "image_provider": ctx.images.get_status(),
                    },
                )
                return

            if path == "/api/bootstrap":
                user = self._require_user()
                if not user:
                    return
                ent = ctx.payments["entitlements"].get_user_entitlements(user["id"])
                scenarios = []
                for sc in list_builtin_scenarios():
                    sc_copy = dict(sc)
                    req = sc.get("required_entitlement")
                    sc_copy["unlocked"] = (not sc["is_premium"]) or (req in ent["permanent"])
                    scenarios.append(sc_copy)

                with ctx.db.read() as conn:
                    crows = conn.execute(
                        "SELECT id, name, role, config_json, is_private, created_at FROM custom_characters WHERE user_id = ? ORDER BY created_at DESC",
                        (user["id"],),
                    ).fetchall()
                custom_chars = [
                    {
                        "id": r["id"],
                        "name": r["name"],
                        "role": r["role"],
                        "config": json.loads(r["config_json"]),
                        "is_private": bool(r["is_private"]),
                        "created_at": r["created_at"],
                    }
                    for r in crows
                ]
                env: PaymentEnvironment = ctx.payments["environment"]
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "user": user,
                        "entitlements": ent,
                        "characters": ctx.living.list_characters(user["id"]),
                        "max_character_slots": ctx.living.get_max_slots(user["id"]),
                        "open_conversations": ctx.living.list_open_conversations(user["id"]),
                        "recommended_characters": RECOMMENDED_CHARACTERS,
                        "preset_portraits": list(PRESET_TEMPLATES.values()),
                        "animation_personalities": list(ANIMATION_PERSONALITIES.values()),
                        "image_status": ctx.images.get_status(),
                        "scenarios": scenarios,
                        "tactics": list(TACTIC_CATALOG.values()),
                        "personality_presets": list(PERSONALITY_PRESETS.values()),
                        "custom_characters": custom_chars,
                        "products": ctx.payments["catalog"](),
                        "stats": ctx.game.get_player_stats(user["id"]),
                        "ai_status": ctx.ai.get_status(),
                        "payment_status": {
                            "environment": env.value,
                            "provider_name": ctx.payments["provider"].provider_name,
                            "is_mock": env == PaymentEnvironment.MOCK,
                            "is_configured": ctx.payments["provider"].is_configured(),
                            "notice": (
                                "当前处于本地模拟支付环境 (LOCAL MOCK)，仅供开发测试，非官方支付宝沙箱或真实扣款。"
                                if env == PaymentEnvironment.MOCK
                                else f"当前支付环境：{env.value.upper()}（支付宝 Vibe Pay）"
                            ),
                        },
                    },
                )
                return

            # v2.0 Public preview of a SANITIZED shared character template (zero private data!)
            m = re.match(r"^/api/character-templates/([A-Za-z0-9_-]+)$", path)
            if m:
                try:
                    tpl = ctx.living.get_sanitized_share_template(m.group(1))
                    self._send_json(HTTPStatus.OK, tpl)
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            # v2.0 Owner-checked Living Characters & Open Conversations
            if path == "/api/characters":
                user = self._require_user()
                if not user:
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "characters": ctx.living.list_characters(user["id"]),
                        "max_character_slots": ctx.living.get_max_slots(user["id"]),
                    },
                )
                return

            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)$", path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    self._send_json(HTTPStatus.OK, {"character": ctx.living.get_character(user["id"], m.group(1))})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                return

            if path == "/api/conversations":
                user = self._require_user()
                if not user:
                    return
                self._send_json(HTTPStatus.OK, {"conversations": ctx.living.list_open_conversations(user["id"])})
                return

            m = re.match(r"^/api/conversations/([A-Za-z0-9_-]+)$", path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    self._send_json(HTTPStatus.OK, ctx.living.get_conversation_payload(user["id"], m.group(1)))
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                return

            # Secure owner-checked generated portrait delivery
            m = re.match(r"^/api/portraits/([A-Za-z0-9_-]+)/([A-Za-z0-9_.-]+\.png)$", path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    ctx.living.get_character(user["id"], m.group(1))
                    img_file = (PORTRAIT_STORAGE_DIR / user["id"] / m.group(1) / m.group(2)).resolve()
                    if not str(img_file).startswith(str(PORTRAIT_STORAGE_DIR.resolve())) or not img_file.is_file():
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": "立绘不存在。"})
                        return
                    data = img_file.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "private, max-age=3600")
                    self.end_headers()
                    self.wfile.write(data)
                except PermissionError:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": "无权访问该立绘。"})
                except LookupError:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": "角色不存在。"})
                return

            if path == "/api/payments/catalog":
                self._send_json(HTTPStatus.OK, {"products": ctx.payments["catalog"]()})
                return

            if path == "/api/payments/orders":
                user = self._require_user()
                if not user:
                    return
                orders = ctx.payments["orders"].list_orders_for_user(user["id"])
                self._send_json(HTTPStatus.OK, {"orders": orders})
                return

            m = re.match(r"^/api/payments/orders/([A-Za-z0-9_-]+)$", path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    order = ctx.payments["orders"].get_order_for_user(user["id"], m.group(1))
                    if not order:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": "订单不存在。"})
                        return
                    self._send_json(HTTPStatus.OK, {"order": order})
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                return

            m = re.match(r"^/api/sessions/([A-Za-z0-9_-]+)$", path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    payload = ctx.game.get_session_payload(user["id"], m.group(1))
                    self._send_json(HTTPStatus.OK, payload)
                except LookupError as e:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(e)})
                except PermissionError as e:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(e)})
                return

            if path == "/api/custom-characters":
                user = self._require_user()
                if not user:
                    return
                with ctx.db.read() as conn:
                    rows = conn.execute(
                        "SELECT id, name, role, config_json, is_private, created_at FROM custom_characters WHERE user_id = ? ORDER BY created_at DESC",
                        (user["id"],),
                    ).fetchall()
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "custom_characters": [
                            {
                                "id": r["id"],
                                "name": r["name"],
                                "role": r["role"],
                                "config": json.loads(r["config_json"]),
                                "is_private": bool(r["is_private"]),
                                "created_at": r["created_at"],
                            }
                            for r in rows
                        ]
                    },
                )
                return

            # Static Frontend Files
            self._serve_static(path)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json()
            except ValueError as e:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "BAD_REQUEST", "message": str(e)})
                return

            # 1. Auth Session Initialization (HttpOnly cookie-first Guest or existing session verification)
            if path == "/api/auth/session":
                token = self._get_token() or str(body.get("session_token", "")).strip()
                if token:
                    existing = ctx.db.get_user_by_token(token)
                    if existing:
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "user_id": existing["id"],
                                "session_token": token,
                                "username": existing.get("username"),
                                "display_name": existing["display_name"],
                                "is_guest": bool(existing["is_guest"]),
                                "has_recovery_code": bool(existing.get("has_recovery_code")),
                                "is_new": False,
                            },
                            session_cookie=token,
                        )
                        return
                created = ctx.db.create_user(str(body.get("display_name", "职场挑战者"))[:24] or "职场挑战者")
                created["is_new"] = True
                self._send_json(HTTPStatus.CREATED, created, session_cookie=created["session_token"])
                return

            # 1b. Game Account Registration (upgrades current guest in-place preserving all progress/orders/entitlements!)
            if path == "/api/auth/register":
                current_token = self._get_token()
                current_user = ctx.db.get_user_by_token(current_token) if current_token else None
                upgrade_id = None
                if current_user and current_user.get("is_guest") and not body.get("force_new"):
                    upgrade_id = current_user["id"]
                elif current_user and not current_user.get("is_guest") and not body.get("force_new"):
                    self._send_json(
                        HTTPStatus.CONFLICT,
                        {"error": "ALREADY_REGISTERED", "message": "当前已登录正式账号，如需注册新号请先退出登录。"},
                    )
                    return
                try:
                    reg = ctx.db.register_account(
                        username=str(body.get("username", "")),
                        password=str(body.get("password", "")),
                        display_name=body.get("display_name"),
                        upgrade_guest_user_id=upgrade_id,
                    )
                    self._send_json(HTTPStatus.CREATED, reg, session_cookie=reg["session_token"])
                except AuthError as ae:
                    self._send_json(ae.status_code, {"error": ae.code, "message": ae.message})
                return

            # 1c. Existing Game Account Sign-In (separate identity, never auto-merges unrelated guest orders)
            if path == "/api/auth/login":
                try:
                    logged = ctx.db.login_account(
                        username=str(body.get("username", "")),
                        password=str(body.get("password", "")),
                    )
                    self._send_json(HTTPStatus.OK, logged, session_cookie=logged["session_token"])
                except AuthError as ae:
                    self._send_json(ae.status_code, {"error": ae.code, "message": ae.message})
                return

            # 1d. Sign Out (revokes active session & clears HttpOnly cookie)
            if path == "/api/auth/logout":
                tok = self._get_token()
                if tok:
                    ctx.db.logout_session(tok)
                self._send_json(
                    HTTPStatus.OK,
                    {"logged_out": True, "message": "已安全退出当前会话。"},
                    clear_cookie=True,
                )
                return

            # 2. Recover Guest/Player Profile by Recovery Code (revokes old sessions + rotates recovery code!)
            if path == "/api/auth/recover":
                code = str(body.get("recovery_code", "")).strip()
                try:
                    recovered = ctx.db.recover_user_by_code(code)
                except AuthError as ae:
                    self._send_json(ae.status_code, {"error": ae.code, "message": ae.message})
                    return
                if not recovered:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "INVALID_CODE", "message": "未找到匹配的恢复码（或该恢复码已使用失效），请检查输入。"})
                    return
                self._send_json(HTTPStatus.OK, recovered, session_cookie=recovered["session_token"])
                return

            # 2b. Generate / Rotate Private Guest Recovery Code (shown ONCE, only hash persisted)
            if path == "/api/auth/recovery-code/rotate":
                user = self._require_user()
                if not user:
                    return
                try:
                    res = ctx.db.rotate_recovery_code(user["id"])
                    self._send_json(HTTPStatus.OK, res)
                except AuthError as ae:
                    self._send_json(ae.status_code, {"error": ae.code, "message": ae.message})
                return

            # 3. Payment Webhook (Server-to-Server, NO user auth header — authenticated strictly by signature!)
            if path == "/api/payments/webhook":
                try:
                    res = ctx.payments["orders"].handle_payment_notification(
                        body, headers=dict(self.headers.items())
                    )
                    self._send_json(HTTPStatus.OK, res)
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                return

            # 4. Local Mock Payment Simulator (STRICTLY BLOCKED outside PAYMENT_ENV=mock!)
            if path == "/api/payments/mock/simulate":
                if ctx.payments["environment"] != PaymentEnvironment.MOCK:
                    self._send_json(
                        HTTPStatus.FORBIDDEN,
                        {
                            "error": "MOCK_DISABLED",
                            "message": "非本地模拟环境严禁暴露或调用模拟支付接口。",
                        },
                    )
                    return
                user = self._require_user()
                if not user:
                    return
                out_trade_no = str(body.get("out_trade_no", "")).strip()
                action = str(body.get("action", "success")).strip().lower()
                try:
                    order = ctx.payments["orders"].get_order_for_user(user["id"], out_trade_no)
                    if not order:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "ORDER_NOT_FOUND", "message": "订单不存在。"})
                        return
                    provider = ctx.payments["provider"]
                    assert isinstance(provider, MockPaymentProvider)

                    if action == "success":
                        event = provider.build_signed_mock_event(
                            out_trade_no=out_trade_no,
                            paid_amount_fen=int(order["amount_fen"]),
                            event_type="TRADE_SUCCESS",
                        )
                    elif action == "fail":
                        event = provider.build_signed_mock_event(
                            out_trade_no=out_trade_no,
                            paid_amount_fen=int(order["amount_fen"]),
                            event_type="TRADE_FAILED",
                        )
                    elif action == "cancel":
                        event = provider.build_signed_mock_event(
                            out_trade_no=out_trade_no,
                            paid_amount_fen=0,
                            event_type="TRADE_CLOSED",
                        )
                    elif action == "tampered_amount":
                        event = provider.build_signed_mock_event(
                            out_trade_no=out_trade_no,
                            paid_amount_fen=1,  # Attempt ¥0.01 tampering
                            event_type="TRADE_SUCCESS",
                        )
                    elif action == "tampered_signature":
                        event = provider.build_signed_mock_event(
                            out_trade_no=out_trade_no,
                            paid_amount_fen=int(order["amount_fen"]),
                            event_type="TRADE_SUCCESS",
                        )
                        event["signature"] = "forged_invalid_signature_0000"
                    else:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "INVALID_ACTION", "message": "无效模拟动作。"})
                        return

                    result = ctx.payments["orders"].handle_payment_notification(event)
                    ent = ctx.payments["entitlements"].get_user_entitlements(user["id"])
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "mock_event": event,
                            "webhook_result": result,
                            "entitlements": ent,
                        },
                    )
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                return

            # All routes below require authenticated user session
            user = self._require_user()
            if not user:
                return

            # 5. Create Payment Order (server-authoritative price lookup)
            if path == "/api/payments/orders":
                product_id = str(body.get("product_id", "")).strip()
                idem_key = body.get("idempotency_key")
                try:
                    order = ctx.payments["orders"].create_order(
                        user_id=user["id"],
                        product_id=product_id,
                        idempotency_key=str(idem_key) if idem_key else None,
                        return_url=f"{self._origin_base()}/?payment_return=1",
                        notify_url=f"{self._origin_base()}/api/payments/webhook",
                    )
                    self._send_json(HTTPStatus.CREATED, {"order": order})
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                except RuntimeError as re_err:
                    self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "PROVIDER_NOT_CONFIGURED", "message": str(re_err)})
                return

            # 6. Refund Order
            m = re.match(r"^/api/payments/orders/([A-Za-z0-9_-]+)/refund$", path)
            if m:
                try:
                    res = ctx.payments["orders"].refund_order_for_user(
                        user["id"], m.group(1), str(body.get("reason", "玩家申请退款"))[:120]
                    )
                    ent = ctx.payments["entitlements"].get_user_entitlements(user["id"])
                    self._send_json(HTTPStatus.OK, {"refund_result": res, "entitlements": ent})
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                return

            # 6b. Server-side Reconcile Order (verifies status with provider after checkout return)
            m = re.match(r"^/api/payments/orders/([A-Za-z0-9_-]+)/reconcile$", path)
            if m:
                try:
                    res = ctx.payments["orders"].reconcile_order_for_user(user["id"], m.group(1))
                    self._send_json(HTTPStatus.OK, res)
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                except RuntimeError as re_err:
                    self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "PROVIDER_NOT_CONFIGURED", "message": str(re_err)})
                return

            # 6c. Cancel Pending Order (grants zero entitlements)
            m = re.match(r"^/api/payments/orders/([A-Za-z0-9_-]+)/cancel$", path)
            if m:
                try:
                    cancelled = ctx.payments["orders"].cancel_pending_order_for_user(user["id"], m.group(1))
                    self._send_json(HTTPStatus.OK, {"order": cancelled, "message": "待支付订单已取消，未发放任何权益。"})
                except PaymentError as pe:
                    self._send_json(pe.status_code, {"error": pe.code, "message": pe.message})
                return

            # 7. Start Game Session
            if path == "/api/sessions":
                scenario_id = str(body.get("scenario_id", "salary")).strip()
                difficulty = str(body.get("difficulty", "normal")).strip().lower()
                if difficulty == "nightmare" and scenario_id.startswith("custom:"):
                    if not ctx.payments["entitlements"].has_permanent_entitlement(user["id"], "custom_char_expansion"):
                        difficulty = "hard"
                try:
                    payload = ctx.game.start_session(
                        user_id=user["id"],
                        scenario_id=scenario_id,
                        difficulty=difficulty,
                        has_entitlement_fn=ctx.payments["entitlements"].has_permanent_entitlement,
                    )
                    self._send_json(HTTPStatus.CREATED, payload)
                except PermissionError as pe:
                    self._send_json(HTTPStatus.PAYMENT_REQUIRED, {"error": "ENTITLEMENT_REQUIRED", "message": str(pe)})
                except ValueError as ve:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "INVALID_SCENARIO", "message": str(ve)})
                return

            # 8. Execute Battle Turn
            m = re.match(r"^/api/sessions/([A-Za-z0-9_-]+)/turn$", path)
            if m:
                try:
                    updated = ctx.game.process_turn(
                        user_id=user["id"],
                        session_id=m.group(1),
                        player_message=str(body.get("message", "")),
                        tactic=str(body.get("tactic", "data_evidence")),
                        evidence_id=body.get("evidence_id"),
                    )
                    self._send_json(HTTPStatus.OK, updated)
                except AIQuotaExceededError as qe:
                    self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "RATE_LIMIT", "message": str(qe)})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                except ValueError as ve:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "BAD_TURN", "message": str(ve)})
                return

            # 9. Consume High-EQ Tactical Suggestion Card
            m = re.match(r"^/api/sessions/([A-Za-z0-9_-]+)/high-eq$", path)
            if m:
                try:
                    data = ctx.game.get_session_payload(user["id"], m.group(1))
                    if data["session"]["status"] != "ACTIVE":
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "SESSION_ENDED", "message": "对局已结束。"})
                        return
                    if not ctx.payments["entitlements"].consume_credit(user["id"], "high_eq_hint", 1):
                        self._send_json(
                            HTTPStatus.PAYMENT_REQUIRED,
                            {"error": "INSUFFICIENT_CREDITS", "message": "高情商锦囊次数不足，可在商店补充（¥0.99 / 3次）。"},
                        )
                        return
                    last_opp = ""
                    for t in reversed(data["turns"]):
                        if t["speaker"] == "opponent":
                            last_opp = t["text"]
                            break
                    options, ai_mode = ctx.ai.generate_high_eq_suggestions(
                        user_id=user["id"],
                        scenario=data["scenario"],
                        session_state=data["session"],
                        last_opponent_line=last_opp,
                        demo_suggestions_fn=demo_generate_suggestions,
                    )
                    ent = ctx.payments["entitlements"].get_user_entitlements(user["id"])
                    self._send_json(
                        HTTPStatus.OK,
                        {"options": options, "ai_mode": ai_mode, "remaining_hints": ent["high_eq_hints"]},
                    )
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                except AIQuotaExceededError as qe:
                    self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "RATE_LIMIT", "message": str(qe)})
                return

            # 10. Create Private Custom Fictional Opponent
            if path == "/api/custom-characters":
                name = str(body.get("name", "")).strip()[:20]
                role = str(body.get("role", "")).strip()[:24]
                if not name or not role:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "INVALID_INPUT", "message": "请填写虚构角色昵称与职位。"})
                    return
                config = body.get("config") if isinstance(body.get("config"), dict) else {}
                # Enforce private by default
                char_id = f"chr_{secrets.token_hex(6)}"
                now = utc_now()
                with ctx.db.transaction() as conn:
                    conn.execute(
                        """
                        INSERT INTO custom_characters (id, user_id, name, role, config_json, is_private, created_at)
                        VALUES (?, ?, ?, ?, ?, 1, ?)
                        """,
                        (char_id, user["id"], name, role, json.dumps(config, ensure_ascii=False), now),
                    )
                self._send_json(
                    HTTPStatus.CREATED,
                    {
                        "character": {
                            "id": char_id,
                            "name": name,
                            "role": role,
                            "config": config,
                            "is_private": True,
                            "created_at": now,
                        }
                    },
                )
                return

            # === v2.0 Living AI Characters & Open-Ended Conversations ===

            if path == "/api/characters/parse-concept":
                desc = str(body.get("description", "")).strip()
                if len(desc) < 4:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "INVALID_INPUT", "message": "请至少输入 4 个字来描述你构想的虚构角色。"})
                    return
                parsed_concept = parse_character_concept(desc, ai_manager=ctx.ai, user_id=user["id"])
                parsed_concept["image_status"] = ctx.images.get_status()
                self._send_json(HTTPStatus.OK, {"concept": parsed_concept})
                return

            if path == "/api/characters":
                try:
                    ch = ctx.living.create_character(
                        user_id=user["id"],
                        payload=body,
                        use_live_portrait=bool(body.get("use_live_portrait", False)),
                        consume_portrait_credit_fn=ctx.payments["entitlements"].consume_credit,
                    )
                    self._send_json(HTTPStatus.CREATED, {"character": ch})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.PAYMENT_REQUIRED, {"error": "QUOTA_OR_CREDIT", "message": str(pe)})
                except ValueError as ve:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "INVALID_INPUT", "message": str(ve)})
                return

            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)/duplicate$", path)
            if m:
                try:
                    dup = ctx.living.duplicate_character(user["id"], m.group(1))
                    self._send_json(HTTPStatus.CREATED, {"character": dup})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.PAYMENT_REQUIRED, {"error": "SLOT_LIMIT", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)/memory/clear$", path)
            if m:
                try:
                    ch = ctx.living.clear_character_memory(user["id"], m.group(1))
                    self._send_json(HTTPStatus.OK, {"character": ch, "message": "角色长期记忆已清空，关系已重置。"})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)/generate-expressions$", path)
            if m:
                try:
                    ch = ctx.living.get_character(user["id"], m.group(1))
                    if ctx.images.is_live_configured:
                        if not ctx.payments["entitlements"].consume_credit(user["id"], "expression_pack_credit", 1):
                            self._send_json(
                                HTTPStatus.PAYMENT_REQUIRED,
                                {"error": "INSUFFICIENT_CREDITS", "message": "表情一致性扩展包额度不足，可在商店补充。"},
                            )
                            return
                    res = ctx.images.generate_expression_pack(
                        user_id=user["id"],
                        character_id=ch["id"],
                        master_portrait_path=ch["appearance"].get("master_portrait_url", ""),
                        appearance=ch["appearance"],
                    )
                    updated_ch = ctx.living.update_character(
                        user["id"],
                        ch["id"],
                        {
                            "appearance": {
                                "portrait_urls": res.expression_urls,
                                "portrait_source": res.provider,
                                "is_live_generated_portrait": res.is_live_generated,
                                "portrait_notice": res.notice,
                            }
                        },
                    )
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "character": updated_ch,
                            "is_live_generated": res.is_live_generated,
                            "notice": res.notice,
                            "pending_expressions": res.pending_expressions,
                        },
                    )
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)/share-template$", path)
            if m:
                try:
                    res = ctx.living.create_sanitized_share_template(user["id"], m.group(1))
                    self._send_json(HTTPStatus.CREATED, res)
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            m = re.match(r"^/api/character-templates/([A-Za-z0-9_-]+)/import$", path)
            if m:
                try:
                    imported = ctx.living.import_shared_character(user["id"], m.group(1))
                    self._send_json(HTTPStatus.CREATED, {"character": imported})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.PAYMENT_REQUIRED, {"error": "SLOT_LIMIT", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            if path == "/api/conversations":
                char_id = str(body.get("character_id", "")).strip()
                fresh = bool(body.get("fresh", False))
                try:
                    convo = ctx.living.start_or_resume_conversation(
                        user_id=user["id"], character_id=char_id, fresh=fresh
                    )
                    self._send_json(HTTPStatus.CREATED, convo)
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return

            m = re.match(r"^/api/conversations/([A-Za-z0-9_-]+)/message$", path)
            if m:
                try:
                    updated = ctx.living.send_open_message(
                        user_id=user["id"],
                        conversation_id=m.group(1),
                        player_message=str(body.get("message", "")),
                        evidence_note=str(body.get("evidence_note", "")),
                    )
                    self._send_json(HTTPStatus.OK, updated)
                except AIQuotaExceededError as qe:
                    self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "RATE_LIMIT", "message": str(qe)})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                except ValueError as ve:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "BAD_MESSAGE", "message": str(ve)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": f"未知接口: {path}"})

        def do_PATCH(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/auth/profile":
                user = self._require_user()
                if not user:
                    return
                try:
                    body = self._read_json()
                except ValueError as e:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "BAD_REQUEST", "message": str(e)})
                    return
                new_name = ctx.db.update_display_name(user["id"], str(body.get("display_name", "")))
                self._send_json(HTTPStatus.OK, {"display_name": new_name})
                return

            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)$", parsed.path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    body = self._read_json()
                    ch = ctx.living.update_character(user["id"], m.group(1), body)
                    self._send_json(HTTPStatus.OK, {"character": ch})
                except ValueError as e:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "BAD_REQUEST", "message": str(e)})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": "未知接口"})

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            m = re.match(r"^/api/characters/([A-Za-z0-9_-]+)$", parsed.path)
            if m:
                user = self._require_user()
                if not user:
                    return
                try:
                    ctx.living.delete_character(user["id"], m.group(1))
                    self._send_json(HTTPStatus.OK, {"deleted": True})
                except PermissionError as pe:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "FORBIDDEN", "message": str(pe)})
                except LookupError as le:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": str(le)})
                return
            m = re.match(r"^/api/custom-characters/([A-Za-z0-9_-]+)$", parsed.path)
            if m:
                user = self._require_user()
                if not user:
                    return
                with ctx.db.transaction() as conn:
                    cur = conn.execute(
                        "DELETE FROM custom_characters WHERE id = ? AND user_id = ?",
                        (m.group(1), user["id"]),
                    )
                if cur.rowcount == 0:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": "角色不存在或无权删除。"})
                    return
                self._send_json(HTTPStatus.OK, {"deleted": True})
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND", "message": "未知接口"})

        def _serve_static(self, raw_path: str) -> None:
            rel = raw_path.lstrip("/") or "index.html"
            candidate = (FRONTEND_DIR / rel).resolve()
            if not str(candidate).startswith(str(FRONTEND_DIR.resolve())) or not candidate.is_file():
                candidate = FRONTEND_DIR / "index.html"
            if not candidate.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Frontend assets not found")
                return
            ctype, _ = mimetypes.guess_type(str(candidate))
            data = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            if "/assets/" in raw_path:
                self.send_header("Cache-Control", "public, max-age=3600")
            else:
                self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

    return GameRequestHandler


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    db_path: Optional[str | Path] = None,
    payment_env: Optional[str] = None,
) -> ThreadingHTTPServer:
    ctx = AppContext(db_path=db_path, payment_env=payment_env)
    server = ReusableThreadingHTTPServer((host, port), make_handler(ctx))
    server.ctx = ctx  # type: ignore[attr-defined]
    return server


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    srv = create_server(host=host, port=port)
    ctx: AppContext = srv.ctx  # type: ignore[attr-defined]
    print("=" * 64)
    print("  职场反杀局 (Workplace Counterattack) Server Ready")
    print(f"  Preview URL  : http://{host}:{port}")
    print(f"  Payment Env  : {ctx.payments['environment'].value} ({ctx.payments['provider'].provider_name})")
    print(f"  AI Engine    : {ctx.ai.get_status()['provider_display']} [{ctx.ai.get_status()['mode']}]")
    print("=" * 64)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down gracefully...")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()

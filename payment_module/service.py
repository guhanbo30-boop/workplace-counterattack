"""
Concrete SQLite OrderService, EntitlementService, and PaymentGatewayManager.
Guarantees:
- Server-authoritative product pricing (never accepts client-supplied price/amount)
- Strict environment separation (mock endpoints completely disabled in production)
- Order ownership validation (User A cannot access/refund User B's order)
- Cryptographic webhook verification + amount & order matching
- Atomic idempotent entitlement granting + duplicate notification protection
- Clean refund handling with entitlement revocation
"""

from __future__ import annotations

import json
import os
import secrets
from typing import Any, Dict, List, Optional

from backend.database import Database, utc_now
from .catalog import get_product, list_products
from .interfaces import (
    EntitlementService,
    OrderService,
    OrderStatus,
    PaymentEnvironment,
    PaymentProvider,
    ProductSpec,
)
from .providers.mock_provider import MockPaymentProvider
from .providers.vibe_pay_provider import AlipayVibePayProvider


class PaymentError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class SQLiteEntitlementService(EntitlementService):
    def __init__(self, db: Database):
        self.db = db

    def grant_for_order(
        self, conn: Any, user_id: str, out_trade_no: str, product: ProductSpec
    ) -> List[Dict[str, Any]]:
        now = utc_now()
        granted = []
        # Idempotency guard: if entitlements for this exact order already exist, never double-grant!
        existing = conn.execute(
            "SELECT id, entitlement_key, grant_type, remaining_uses, status FROM entitlements WHERE source_order_id = ?",
            (out_trade_no,),
        ).fetchall()
        if existing:
            return [dict(r) for r in existing]

        for grant in product.grants:
            ent_id = f"ent_{secrets.token_hex(8)}"
            conn.execute(
                """
                INSERT INTO entitlements (id, user_id, entitlement_key, grant_type, remaining_uses, source_order_id, status, granted_at)
                VALUES (?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    ent_id,
                    user_id,
                    grant.entitlement_key,
                    grant.grant_type,
                    grant.quantity if grant.grant_type == "consumable" else 1,
                    out_trade_no,
                    now,
                ),
            )
            granted.append(
                {
                    "id": ent_id,
                    "entitlement_key": grant.entitlement_key,
                    "grant_type": grant.grant_type,
                    "remaining_uses": grant.quantity,
                    "status": "active",
                }
            )
        return granted

    def revoke_for_order(self, conn: Any, out_trade_no: str) -> int:
        now = utc_now()
        cur = conn.execute(
            """
            UPDATE entitlements
            SET status = 'revoked', remaining_uses = 0, revoked_at = ?
            WHERE source_order_id = ? AND status = 'active'
            """,
            (now, out_trade_no),
        )
        return cur.rowcount

    def get_user_entitlements(self, user_id: str) -> Dict[str, Any]:
        with self.db.read() as conn:
            rows = conn.execute(
                """
                SELECT id, entitlement_key, grant_type, remaining_uses, source_order_id, status, granted_at
                FROM entitlements
                WHERE user_id = ? AND status = 'active'
                ORDER BY granted_at ASC
                """,
                (user_id,),
            ).fetchall()

        permanent: List[str] = []
        consumables: Dict[str, int] = {}
        for r in rows:
            if r["grant_type"] == "permanent":
                if r["entitlement_key"] not in permanent:
                    permanent.append(r["entitlement_key"])
            else:
                consumables[r["entitlement_key"]] = (
                    consumables.get(r["entitlement_key"], 0) + int(r["remaining_uses"])
                )

        return {
            "permanent": permanent,
            "consumables": consumables,
            "unlocked_scenarios": [
                k.split(":", 1)[1] for k in permanent if k.startswith("scenario:")
            ],
            "high_eq_hints": consumables.get("high_eq_hint", 0),
            "has_char_expansion": "custom_char_expansion" in permanent,
        }

    def has_permanent_entitlement(self, user_id: str, entitlement_key: str) -> bool:
        with self.db.read() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM entitlements
                WHERE user_id = ? AND entitlement_key = ? AND grant_type = 'permanent' AND status = 'active'
                LIMIT 1
                """,
                (user_id, entitlement_key),
            ).fetchone()
            return row is not None

    def consume_credit(self, user_id: str, entitlement_key: str, amount: int = 1) -> bool:
        if amount <= 0:
            return False
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT id, remaining_uses FROM entitlements
                WHERE user_id = ? AND entitlement_key = ? AND grant_type = 'consumable'
                  AND status = 'active' AND remaining_uses > 0
                ORDER BY granted_at ASC
                """,
                (user_id, entitlement_key),
            ).fetchall()
            total = sum(int(r["remaining_uses"]) for r in rows)
            if total < amount:
                return False
            needed = amount
            for r in rows:
                if needed <= 0:
                    break
                avail = int(r["remaining_uses"])
                take = min(avail, needed)
                new_rem = avail - take
                new_status = "consumed" if new_rem == 0 else "active"
                conn.execute(
                    "UPDATE entitlements SET remaining_uses = ?, status = ? WHERE id = ?",
                    (new_rem, new_status, r["id"]),
                )
                needed -= take
            return True


class SQLiteOrderService(OrderService):
    def __init__(
        self,
        *,
        db: Database,
        provider: PaymentProvider,
        entitlement_service: EntitlementService,
    ):
        self.db = db
        self.provider = provider
        self.entitlements = entitlement_service

    def create_order(
        self,
        *,
        user_id: str,
        product_id: str,
        idempotency_key: Optional[str] = None,
        return_url: str = "",
        notify_url: str = "",
    ) -> Dict[str, Any]:
        product = get_product(product_id)
        if not product:
            raise PaymentError("INVALID_PRODUCT", f"未知商品 ID: {product_id}", 400)

        # Prevent accidental repurchase of an already-owned permanent entitlement
        if all(g.grant_type == "permanent" for g in product.grants) and all(
            self.entitlements.has_permanent_entitlement(user_id, g.entitlement_key)
            for g in product.grants
        ):
            raise PaymentError("ALREADY_OWNED", "您已永久拥有该商品包含的全部权益，无需重复购买。", 409)

        # Preserve existing PENDING order for the same (user, product, env) to avoid duplicate pending orders!
        with self.db.read() as conn:
            pending_existing = conn.execute(
                """
                SELECT * FROM payment_orders
                WHERE user_id = ? AND product_id = ? AND environment = ? AND status = 'PENDING'
                ORDER BY created_at DESC LIMIT 1
                """,
                (user_id, product_id, self.provider.environment.value),
            ).fetchone()
            if pending_existing:
                formatted = self._format_order_row(dict(pending_existing))
                formatted["reused_pending"] = True
                return formatted

        if idempotency_key:
            with self.db.read() as conn:
                existing = conn.execute(
                    "SELECT * FROM payment_orders WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                if existing:
                    if existing["user_id"] != user_id:
                        raise PaymentError("FORBIDDEN", "无权访问他人订单。", 403)
                    return self._format_order_row(dict(existing))

        out_trade_no = f"WC{secrets.token_hex(8).upper()}"
        checkout = self.provider.create_checkout(
            out_trade_no=out_trade_no,
            user_id=user_id,
            product=product,
            return_url=return_url,
            notify_url=notify_url,
        )
        now = utc_now()
        checkout_dict = {
            "checkout_url": checkout.checkout_url,
            "qr_code_content": checkout.qr_code_content,
            "checkout_payload": checkout.checkout_payload,
            "is_mock": checkout.is_mock,
            "environment_notice": checkout.environment_notice,
        }

        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO payment_orders (
                    out_trade_no, user_id, product_id, product_name, amount_fen, currency,
                    environment, provider_name, status, idempotency_key, checkout_payload_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?)
                """,
                (
                    out_trade_no,
                    user_id,
                    product.product_id,
                    product.name,
                    product.price_fen,
                    product.currency,
                    self.provider.environment.value,
                    self.provider.provider_name,
                    idempotency_key,
                    json.dumps(checkout_dict, ensure_ascii=False),
                    now,
                ),
            )

        return {
            "out_trade_no": out_trade_no,
            "user_id": user_id,
            "product_id": product.product_id,
            "product_name": product.name,
            "amount_fen": product.price_fen,
            "amount_display": product.price_yuan_str,
            "currency": product.currency,
            "environment": self.provider.environment.value,
            "provider_name": self.provider.provider_name,
            "status": OrderStatus.PENDING.value,
            "created_at": now,
            **checkout_dict,
        }

    def get_order_for_user(self, user_id: str, out_trade_no: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as conn:
            row = conn.execute(
                "SELECT * FROM payment_orders WHERE out_trade_no = ?",
                (out_trade_no,),
            ).fetchone()
            if not row:
                return None
            if row["user_id"] != user_id:
                raise PaymentError("FORBIDDEN", "无权查看其他用户的订单详情。", 403)
            return self._format_order_row(dict(row))

    def list_orders_for_user(self, user_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as conn:
            rows = conn.execute(
                "SELECT * FROM payment_orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 30",
                (user_id,),
            ).fetchall()
        return [self._format_order_row(dict(r)) for r in rows]

    def handle_payment_notification(
        self,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        verification = self.provider.verify_notification(payload, headers)
        if not verification.verified:
            raise PaymentError(
                "INVALID_SIGNATURE",
                f"支付回调验签失败: {verification.reason}",
                401,
            )

        now = utc_now()
        with self.db.transaction() as conn:
            order_row = conn.execute(
                "SELECT * FROM payment_orders WHERE out_trade_no = ?",
                (verification.out_trade_no,),
            ).fetchone()
            if not order_row:
                raise PaymentError("ORDER_NOT_FOUND", "回调关联的订单不存在。", 404)

            if order_row["environment"] != self.provider.environment.value:
                raise PaymentError("ENV_MISMATCH", "回调环境与订单创建环境不匹配。", 400)

            # Duplicate webhook notification protection via UNIQUE(provider_trade_no, event_type)
            dup = conn.execute(
                "SELECT id FROM payment_events WHERE provider_trade_no = ? AND event_type = ?",
                (verification.provider_trade_no, verification.event_type),
            ).fetchone()
            if dup:
                return {
                    "accepted": True,
                    "duplicate": True,
                    "out_trade_no": order_row["out_trade_no"],
                    "status": order_row["status"],
                    "message": "重复通知已幂等忽略，未重复发放权益。",
                }

            conn.execute(
                """
                INSERT INTO payment_events (id, out_trade_no, provider_trade_no, event_type, verified, payload_json, received_at)
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    f"evt_{secrets.token_hex(8)}",
                    verification.out_trade_no,
                    verification.provider_trade_no,
                    verification.event_type,
                    json.dumps(verification.raw_payload, ensure_ascii=False),
                    now,
                ),
            )

            # Strict amount check before marking PAID
            if verification.event_type == "TRADE_SUCCESS":
                if verification.paid_amount_fen != int(order_row["amount_fen"]):
                    conn.execute(
                        "UPDATE payment_orders SET status = 'FAILED', failure_reason = ? WHERE out_trade_no = ?",
                        (
                            f"Amount mismatch: expected {order_row['amount_fen']}, got {verification.paid_amount_fen}",
                            order_row["out_trade_no"],
                        ),
                    )
                    raise PaymentError(
                        "AMOUNT_MISMATCH",
                        f"支付金额校验失败：订单金额 {order_row['amount_fen']} 分，实付 {verification.paid_amount_fen} 分。",
                        400,
                    )

                if order_row["status"] == OrderStatus.PAID.value:
                    return {
                        "accepted": True,
                        "duplicate": True,
                        "out_trade_no": order_row["out_trade_no"],
                        "status": OrderStatus.PAID.value,
                        "message": "订单已处于已支付状态。",
                    }

                if order_row["status"] != OrderStatus.PENDING.value:
                    raise PaymentError(
                        "INVALID_STATE",
                        f"订单当前状态 {order_row['status']} 不允许流转为 PAID。",
                        409,
                    )

                product = get_product(order_row["product_id"])
                if not product:
                    raise PaymentError("INVALID_PRODUCT", "商品配置异常。", 500)

                conn.execute(
                    """
                    UPDATE payment_orders
                    SET status = 'PAID', provider_trade_no = ?, paid_at = ?
                    WHERE out_trade_no = ? AND status = 'PENDING'
                    """,
                    (verification.provider_trade_no, now, order_row["out_trade_no"]),
                )
                granted = self.entitlements.grant_for_order(
                    conn, order_row["user_id"], order_row["out_trade_no"], product
                )
                return {
                    "accepted": True,
                    "duplicate": False,
                    "out_trade_no": order_row["out_trade_no"],
                    "status": OrderStatus.PAID.value,
                    "granted_entitlements": granted,
                    "message": "服务端验签与金额校验通过，权益已原子发放。",
                }

            elif verification.event_type in ("TRADE_CLOSED", "TRADE_CANCELLED"):
                if order_row["status"] == OrderStatus.PENDING.value:
                    conn.execute(
                        "UPDATE payment_orders SET status = 'CANCELLED', provider_trade_no = ?, failure_reason = ? WHERE out_trade_no = ?",
                        (verification.provider_trade_no, "用户取消或超时关闭", order_row["out_trade_no"]),
                    )
                return {
                    "accepted": True,
                    "duplicate": False,
                    "out_trade_no": order_row["out_trade_no"],
                    "status": OrderStatus.CANCELLED.value,
                    "message": "订单已关闭，未发放权益。",
                }

            else:
                if order_row["status"] == OrderStatus.PENDING.value:
                    conn.execute(
                        "UPDATE payment_orders SET status = 'FAILED', provider_trade_no = ?, failure_reason = ? WHERE out_trade_no = ?",
                        (
                            verification.provider_trade_no,
                            f"Payment failed ({verification.event_type})",
                            order_row["out_trade_no"],
                        ),
                    )
                return {
                    "accepted": True,
                    "duplicate": False,
                    "out_trade_no": order_row["out_trade_no"],
                    "status": OrderStatus.FAILED.value,
                    "message": "支付失败已记录，未发放权益。",
                }

    def cancel_pending_order_for_user(self, user_id: str, out_trade_no: str) -> Dict[str, Any]:
        """Cancels a user's own PENDING order without granting any entitlements."""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM payment_orders WHERE out_trade_no = ?", (out_trade_no,)
            ).fetchone()
            if not row:
                raise PaymentError("ORDER_NOT_FOUND", "订单不存在。", 404)
            if row["user_id"] != user_id:
                raise PaymentError("FORBIDDEN", "无权操作其他用户的订单。", 403)
            if row["status"] != OrderStatus.PENDING.value:
                raise PaymentError("INVALID_STATE", f"仅待支付订单可取消（当前状态：{row['status']}）。", 409)
            conn.execute(
                "UPDATE payment_orders SET status = 'CANCELLED', failure_reason = '用户主动取消未支付订单' WHERE out_trade_no = ?",
                (out_trade_no,),
            )
            updated = conn.execute(
                "SELECT * FROM payment_orders WHERE out_trade_no = ?", (out_trade_no,)
            ).fetchone()
        return self._format_order_row(dict(updated))

    def reconcile_order_for_user(self, user_id: str, out_trade_no: str) -> Dict[str, Any]:
        """
        Server-side payment reconciliation after user returns from checkout.
        NEVER unlocks from return_url query params alone: queries provider with signature check.
        """
        order = self.get_order_for_user(user_id, out_trade_no)
        if not order:
            raise PaymentError("ORDER_NOT_FOUND", "订单不存在。", 404)

        if order["status"] != OrderStatus.PENDING.value:
            return {
                "order": order,
                "unlocked": order["status"] == OrderStatus.PAID.value,
                "entitlements": self.entitlements.get_user_entitlements(user_id),
                "message": (
                    "订单已确认支付并解锁对应权益。"
                    if order["status"] == OrderStatus.PAID.value
                    else f"当前订单状态：{order['status']}，未发放权益。"
                ),
            }

        # Query authoritative payment provider (returns None in local mock or if buyer hasn't paid yet)
        verification = self.provider.query_order_status(out_trade_no)
        if verification is None:
            return {
                "order": order,
                "unlocked": False,
                "entitlements": self.entitlements.get_user_entitlements(user_id),
                "message": (
                    "本地模拟订单仍待支付：未收到有效验签通知，不会发放权益。"
                    if order.get("is_mock")
                    else "服务端查单确认：支付宝侧尚未完成付款（待支付），未发放权益且未扣款。"
                ),
            }

        if not verification.verified:
            raise PaymentError("INVALID_SIGNATURE", f"服务端查单验签失败：{verification.reason}", 401)

        # Apply the exact same atomic idempotent fulfillment rules as webhook notifications!
        now = utc_now()
        with self.db.transaction() as conn:
            order_row = conn.execute(
                "SELECT * FROM payment_orders WHERE out_trade_no = ?", (out_trade_no,)
            ).fetchone()
            if not order_row:
                raise PaymentError("ORDER_NOT_FOUND", "订单不存在。", 404)

            if verification.event_type == "TRADE_SUCCESS":
                if verification.paid_amount_fen != int(order_row["amount_fen"]):
                    conn.execute(
                        "UPDATE payment_orders SET status = 'FAILED', failure_reason = ? WHERE out_trade_no = ?",
                        (f"Reconcile amount mismatch: {verification.paid_amount_fen}", out_trade_no),
                    )
                    raise PaymentError("AMOUNT_MISMATCH", "查单金额与订单金额不一致，已拒绝解锁。", 400)

                if order_row["status"] == OrderStatus.PENDING.value:
                    product = get_product(order_row["product_id"])
                    if not product:
                        raise PaymentError("INVALID_PRODUCT", "商品配置异常。", 500)
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO payment_events (id, out_trade_no, provider_trade_no, event_type, verified, payload_json, received_at)
                        VALUES (?, ?, ?, 'TRADE_SUCCESS', 1, ?, ?)
                        """,
                        (
                            f"evt_{secrets.token_hex(8)}",
                            out_trade_no,
                            verification.provider_trade_no or f"QRY_{out_trade_no}",
                            json.dumps(verification.raw_payload, ensure_ascii=False),
                            now,
                        ),
                    )
                    conn.execute(
                        """
                        UPDATE payment_orders
                        SET status = 'PAID', provider_trade_no = ?, paid_at = ?
                        WHERE out_trade_no = ? AND status = 'PENDING'
                        """,
                        (verification.provider_trade_no, now, out_trade_no),
                    )
                    self.entitlements.grant_for_order(conn, user_id, out_trade_no, product)
            elif verification.event_type == "TRADE_CLOSED":
                if order_row["status"] == OrderStatus.PENDING.value:
                    conn.execute(
                        "UPDATE payment_orders SET status = 'CANCELLED', failure_reason = '支付宝交易关闭' WHERE out_trade_no = ?",
                        (out_trade_no,),
                    )

        refreshed = self.get_order_for_user(user_id, out_trade_no)
        return {
            "order": refreshed,
            "unlocked": bool(refreshed and refreshed["status"] == OrderStatus.PAID.value),
            "entitlements": self.entitlements.get_user_entitlements(user_id),
            "message": (
                "服务端查单验签通过！对应权益已解锁至当前游戏档案。"
                if refreshed and refreshed["status"] == OrderStatus.PAID.value
                else "订单未支付或已关闭，未发放权益。"
            ),
        }

    def refund_order_for_user(
        self, user_id: str, out_trade_no: str, reason: str = "用户申请退款"
    ) -> Dict[str, Any]:
        with self.db.read() as conn:
            row = conn.execute(
                "SELECT * FROM payment_orders WHERE out_trade_no = ?", (out_trade_no,)
            ).fetchone()
            if not row:
                raise PaymentError("ORDER_NOT_FOUND", "订单不存在。", 404)
            if row["user_id"] != user_id:
                raise PaymentError("FORBIDDEN", "无权操作其他用户的订单。", 403)
            if row["status"] != OrderStatus.PAID.value:
                raise PaymentError("INVALID_STATE", f"仅已支付订单支持退款（当前状态：{row['status']}）。", 409)
            order = dict(row)

        refund_res = self.provider.refund_order(
            out_trade_no=order["out_trade_no"],
            provider_trade_no=order["provider_trade_no"] or "",
            refund_amount_fen=int(order["amount_fen"]),
            reason=reason,
        )
        if not refund_res.get("success"):
            raise PaymentError("REFUND_FAILED", refund_res.get("reason", "退款调用失败"), 502)

        now = utc_now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE payment_orders SET status = 'REFUNDED', refunded_at = ?, failure_reason = ? WHERE out_trade_no = ?",
                (now, reason, out_trade_no),
            )
            revoked_count = self.entitlements.revoke_for_order(conn, out_trade_no)
            conn.execute(
                """
                INSERT OR IGNORE INTO payment_events (id, out_trade_no, provider_trade_no, event_type, verified, payload_json, received_at)
                VALUES (?, ?, ?, 'TRADE_REFUNDED', 1, ?, ?)
                """,
                (
                    f"evt_{secrets.token_hex(8)}",
                    out_trade_no,
                    order["provider_trade_no"] or f"RF_{out_trade_no}",
                    json.dumps(refund_res, ensure_ascii=False),
                    now,
                ),
            )

        return {
            "out_trade_no": out_trade_no,
            "status": OrderStatus.REFUNDED.value,
            "revoked_entitlements": revoked_count,
            "refund": refund_res,
        }

    @staticmethod
    def _format_order_row(row: Dict[str, Any]) -> Dict[str, Any]:
        payload = {}
        try:
            payload = json.loads(row.get("checkout_payload_json") or "{}")
        except json.JSONDecodeError:
            pass
        return {
            "out_trade_no": row["out_trade_no"],
            "product_id": row["product_id"],
            "product_name": row["product_name"],
            "amount_fen": row["amount_fen"],
            "amount_display": f"¥{row['amount_fen'] / 100:.2f}",
            "currency": row["currency"],
            "environment": row["environment"],
            "provider_name": row["provider_name"],
            "provider_trade_no": row["provider_trade_no"],
            "status": row["status"],
            "failure_reason": row["failure_reason"],
            "created_at": row["created_at"],
            "paid_at": row["paid_at"],
            "refunded_at": row["refunded_at"],
            **payload,
        }


def build_payment_system(db: Database, payment_env_str: Optional[str] = None) -> Dict[str, Any]:
    env_raw = (payment_env_str or os.environ.get("PAYMENT_ENV", "mock")).strip().lower()
    if env_raw not in ("mock", "sandbox", "production"):
        raise ValueError(f"Unsupported PAYMENT_ENV: {env_raw}. Must be mock, sandbox, or production.")

    env = PaymentEnvironment(env_raw)
    if env == PaymentEnvironment.MOCK:
        secret = os.environ.get("MOCK_PAYMENT_WEBHOOK_SECRET", "local-mock-webhook-signing-secret-dev")
        provider: PaymentProvider = MockPaymentProvider(environment=env, webhook_secret=secret)
    else:
        provider = AlipayVibePayProvider(environment=env)

    entitlement_service = SQLiteEntitlementService(db)
    order_service = SQLiteOrderService(
        db=db, provider=provider, entitlement_service=entitlement_service
    )
    return {
        "environment": env,
        "provider": provider,
        "entitlements": entitlement_service,
        "orders": order_service,
        "catalog": list_products,
    }

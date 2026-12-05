"""
Local Mock Payment Provider.
STRICTLY ISOLATED:
- Refuses to activate in PRODUCTION environment.
- Explicitly labeled as LOCAL_MOCK (never misrepresented as official Alipay sandbox or live payment).
- Uses HMAC-SHA256 signed webhook envelopes so webhook verification, replay protection,
  tampering rejection, failure handling, and refunds are exercised identically to production.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any, Dict, Optional

from ..interfaces import (
    CreateOrderResult,
    PaymentEnvironment,
    PaymentProvider,
    PaymentVerificationResult,
    ProductSpec,
)


class MockPaymentProvider(PaymentProvider):
    def __init__(self, *, environment: PaymentEnvironment, webhook_secret: str):
        if environment == PaymentEnvironment.PRODUCTION:
            raise RuntimeError(
                "SECURITY VIOLATION: MockPaymentProvider cannot be instantiated in PRODUCTION environment."
            )
        if environment != PaymentEnvironment.MOCK:
            raise ValueError("MockPaymentProvider requires PaymentEnvironment.MOCK.")
        self._env = environment
        self._secret = webhook_secret

    @property
    def provider_name(self) -> str:
        return "local_mock_vibe_pay"

    @property
    def environment(self) -> PaymentEnvironment:
        return self._env

    def is_configured(self) -> bool:
        return bool(self._secret)

    def sign_payload(self, payload: Dict[str, Any]) -> str:
        canonical = json.dumps(
            {k: v for k, v in sorted(payload.items()) if k != "signature"},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hmac.new(self._secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    def build_signed_mock_event(
        self,
        *,
        out_trade_no: str,
        paid_amount_fen: int,
        event_type: str = "TRADE_SUCCESS",
        provider_trade_no: Optional[str] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "provider": self.provider_name,
            "environment": "mock",
            "out_trade_no": out_trade_no,
            "provider_trade_no": provider_trade_no or f"MOCK_TX_{secrets.token_hex(8).upper()}",
            "paid_amount_fen": int(paid_amount_fen),
            "event_type": event_type,
        }
        payload["signature"] = self.sign_payload(payload)
        return payload

    def create_checkout(
        self,
        *,
        out_trade_no: str,
        user_id: str,
        product: ProductSpec,
        return_url: str,
        notify_url: str,
    ) -> CreateOrderResult:
        return CreateOrderResult(
            out_trade_no=out_trade_no,
            provider_name=self.provider_name,
            environment=self._env,
            checkout_url=None,
            qr_code_content=f"mock-vibe-pay://checkout?out_trade_no={out_trade_no}&amount_fen={product.price_fen}",
            checkout_payload={
                "mode": "LOCAL_MOCK_ONLY",
                "warning": "本地模拟支付收银台（非支付宝官方沙箱、非真实扣款）",
                "out_trade_no": out_trade_no,
                "amount_fen": product.price_fen,
                "product_name": product.name,
                "return_url": return_url,
                "notify_url": notify_url,
            },
            is_mock=True,
            environment_notice="当前为本地模拟支付环境 (LOCAL MOCK)，仅供开发与安全链路验证，非支付宝官方沙箱或真实资金交易。",
        )

    def verify_notification(
        self,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
    ) -> PaymentVerificationResult:
        provided_sig = str(payload.get("signature", ""))
        expected_sig = self.sign_payload(payload)
        out_trade_no = str(payload.get("out_trade_no", ""))
        provider_trade_no = str(payload.get("provider_trade_no", ""))
        event_type = str(payload.get("event_type", "TRADE_FAILED"))
        try:
            paid_amount_fen = int(payload.get("paid_amount_fen", 0))
        except (TypeError, ValueError):
            paid_amount_fen = -1

        if not provided_sig or not hmac.compare_digest(provided_sig, expected_sig):
            return PaymentVerificationResult(
                verified=False,
                out_trade_no=out_trade_no,
                provider_trade_no=provider_trade_no,
                paid_amount_fen=paid_amount_fen,
                event_type=event_type,
                reason="Invalid HMAC signature on mock payment notification",
                raw_payload=payload,
            )

        if not out_trade_no or not provider_trade_no:
            return PaymentVerificationResult(
                verified=False,
                out_trade_no=out_trade_no,
                provider_trade_no=provider_trade_no,
                paid_amount_fen=paid_amount_fen,
                event_type=event_type,
                reason="Missing out_trade_no or provider_trade_no",
                raw_payload=payload,
            )

        return PaymentVerificationResult(
            verified=True,
            out_trade_no=out_trade_no,
            provider_trade_no=provider_trade_no,
            paid_amount_fen=paid_amount_fen,
            event_type=event_type,
            reason="Mock HMAC signature verified",
            raw_payload=payload,
        )

    def query_order_status(self, out_trade_no: str) -> Optional[PaymentVerificationResult]:
        return None

    def refund_order(
        self,
        *,
        out_trade_no: str,
        provider_trade_no: str,
        refund_amount_fen: int,
        reason: str,
    ) -> Dict[str, Any]:
        return {
            "success": True,
            "environment": "mock",
            "out_trade_no": out_trade_no,
            "provider_trade_no": provider_trade_no,
            "refund_no": f"MOCK_RF_{secrets.token_hex(6).upper()}",
            "refund_amount_fen": refund_amount_fen,
            "reason": reason,
            "notice": "本地模拟退款已完成（无真实资金划转）",
        }

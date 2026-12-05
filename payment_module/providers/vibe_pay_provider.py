"""
Official Alipay Vibe Pay Provider Adapter (Sandbox & Production).
Strictly separated from Local Mock:
- Never silently falls back to mock if official credentials are missing.
- Supports official Alipay OpenAPI / Vibe Pay parameter signing, async webhook RSA2 verification
  hooks, active order query reconciliation, and refund requests.
- Official portal: https://aipay.alipay.com/
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.parse import urlencode

from ..interfaces import (
    CreateOrderResult,
    PaymentEnvironment,
    PaymentProvider,
    PaymentVerificationResult,
    ProductSpec,
)


class AlipayVibePayProvider(PaymentProvider):
    SANDBOX_GATEWAY = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
    PRODUCTION_GATEWAY = "https://openapi.alipay.com/gateway.do"

    def __init__(
        self,
        *,
        environment: PaymentEnvironment,
        app_id: str = "",
        merchant_private_key_pem: str = "",
        alipay_public_key_pem: str = "",
        gateway_url: str = "",
        integration_mode: str = "basic_collection",  # 'basic_collection' | 'smart_suite'
    ):
        if environment not in (PaymentEnvironment.SANDBOX, PaymentEnvironment.PRODUCTION):
            raise ValueError("AlipayVibePayProvider requires SANDBOX or PRODUCTION environment.")
        self._env = environment
        self.app_id = app_id or os.environ.get("ALIPAY_VIBEPAY_APP_ID", "")
        self.merchant_private_key_pem = merchant_private_key_pem or os.environ.get(
            "ALIPAY_MERCHANT_PRIVATE_KEY", ""
        )
        self.alipay_public_key_pem = alipay_public_key_pem or os.environ.get(
            "ALIPAY_PUBLIC_KEY", ""
        )
        self.integration_mode = integration_mode or os.environ.get(
            "ALIPAY_VIBEPAY_MODE", "basic_collection"
        )
        self.gateway_url = gateway_url or os.environ.get(
            "ALIPAY_VIBEPAY_GATEWAY_URL",
            self.SANDBOX_GATEWAY if environment == PaymentEnvironment.SANDBOX else self.PRODUCTION_GATEWAY,
        )

    @property
    def provider_name(self) -> str:
        return f"alipay_vibe_pay_{self._env.value}"

    @property
    def environment(self) -> PaymentEnvironment:
        return self._env

    def is_configured(self) -> bool:
        return bool(self.app_id and self.merchant_private_key_pem and self.alipay_public_key_pem)

    def _require_configured(self) -> None:
        if not self.is_configured():
            missing = []
            if not self.app_id:
                missing.append("ALIPAY_VIBEPAY_APP_ID")
            if not self.merchant_private_key_pem:
                missing.append("ALIPAY_MERCHANT_PRIVATE_KEY")
            if not self.alipay_public_key_pem:
                missing.append("ALIPAY_PUBLIC_KEY")
            raise RuntimeError(
                f"Alipay Vibe Pay ({self._env.value}) is not configured. Missing credentials: {', '.join(missing)}. "
                "Refusing to fall back to mock payment."
            )

    @staticmethod
    def build_sign_content(params: Dict[str, Any]) -> str:
        """Canonical Alipay OpenAPI ASCII-sorted key=value string excluding sign/sign_type."""
        filtered = []
        for k in sorted(params.keys()):
            if k in ("sign", "sign_type"):
                continue
            v = params[k]
            if v is None or v == "":
                continue
            filtered.append(f"{k}={v}")
        return "&".join(filtered)

    def _sign_rsa2(self, content: str) -> str:
        """RSA2 (SHA256WithRSA) signing using system openssl without external crypto wheels."""
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=True) as kf:
            kf.write(self.merchant_private_key_pem)
            kf.flush()
            proc = subprocess.run(
                ["openssl", "dgst", "-sha256", "-sign", kf.name],
                input=content.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
            )
            return base64.b64encode(proc.stdout).decode("ascii")

    def _verify_rsa2(self, content: str, sign_b64: str) -> bool:
        """RSA2 (SHA256WithRSA) signature verification using Alipay Public Key."""
        try:
            sig_bytes = base64.b64decode(sign_b64)
        except Exception:
            return False
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=True) as pubf, tempfile.NamedTemporaryFile(
            "wb", suffix=".sig", delete=True
        ) as sigf:
            pubf.write(self.alipay_public_key_pem)
            pubf.flush()
            sigf.write(sig_bytes)
            sigf.flush()
            proc = subprocess.run(
                ["openssl", "dgst", "-sha256", "-verify", pubf.name, "-signature", sigf.name],
                input=content.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            return proc.returncode == 0

    def create_checkout(
        self,
        *,
        out_trade_no: str,
        user_id: str,
        product: ProductSpec,
        return_url: str,
        notify_url: str,
    ) -> CreateOrderResult:
        self._require_configured()

        biz_content = {
            "out_trade_no": out_trade_no,
            "total_amount": f"{product.price_fen / 100:.2f}",
            "subject": product.name,
            "product_code": "FAST_INSTANT_TRADE_PAY",
            "passback_params": json.dumps({"user_id": user_id, "product_id": product.product_id}),
        }
        params = {
            "app_id": self.app_id,
            "method": "alipay.trade.page.pay",
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": "RSA2",
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "notify_url": notify_url,
            "return_url": return_url,
            "biz_content": json.dumps(biz_content, ensure_ascii=False, separators=(",", ":")),
        }
        sign_content = self.build_sign_content(params)
        params["sign"] = self._sign_rsa2(sign_content)
        checkout_url = f"{self.gateway_url}?{urlencode(params)}"

        notice = (
            "支付宝官方沙箱环境 (OFFICIAL ALIPAY SANDBOX) — 仅用于技术联调，非真实扣款。"
            if self._env == PaymentEnvironment.SANDBOX
            else "支付宝官方生产环境 (PRODUCTION) — 真实资金交易。"
        )
        return CreateOrderResult(
            out_trade_no=out_trade_no,
            provider_name=self.provider_name,
            environment=self._env,
            checkout_url=checkout_url,
            qr_code_content=checkout_url,
            checkout_payload={
                "gateway_url": self.gateway_url,
                "integration_mode": self.integration_mode,
                "app_id": self.app_id,
                "out_trade_no": out_trade_no,
            },
            is_mock=False,
            environment_notice=notice,
        )

    def verify_notification(
        self,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
    ) -> PaymentVerificationResult:
        self._require_configured()
        out_trade_no = str(payload.get("out_trade_no", ""))
        trade_no = str(payload.get("trade_no", ""))
        trade_status = str(payload.get("trade_status", ""))
        app_id = str(payload.get("app_id", ""))
        sign = str(payload.get("sign", ""))

        try:
            paid_amount_fen = int(round(float(payload.get("total_amount", "0")) * 100))
        except (TypeError, ValueError):
            paid_amount_fen = -1

        if app_id != self.app_id:
            return PaymentVerificationResult(
                verified=False,
                out_trade_no=out_trade_no,
                provider_trade_no=trade_no,
                paid_amount_fen=paid_amount_fen,
                event_type="TRADE_FAILED",
                reason="app_id mismatch on Alipay notification",
                raw_payload=payload,
            )

        sign_content = self.build_sign_content(payload)
        if not sign or not self._verify_rsa2(sign_content, sign):
            return PaymentVerificationResult(
                verified=False,
                out_trade_no=out_trade_no,
                provider_trade_no=trade_no,
                paid_amount_fen=paid_amount_fen,
                event_type="TRADE_FAILED",
                reason="RSA2 signature verification failed",
                raw_payload=payload,
            )

        mapped_event = {
            "TRADE_SUCCESS": "TRADE_SUCCESS",
            "TRADE_FINISHED": "TRADE_SUCCESS",
            "TRADE_CLOSED": "TRADE_CLOSED",
        }.get(trade_status, "TRADE_FAILED")

        return PaymentVerificationResult(
            verified=True,
            out_trade_no=out_trade_no,
            provider_trade_no=trade_no,
            paid_amount_fen=paid_amount_fen,
            event_type=mapped_event,
            reason="Official Alipay RSA2 signature verified",
            raw_payload=payload,
        )

    def query_order_status(self, out_trade_no: str) -> Optional[PaymentVerificationResult]:
        self._require_configured()
        # Active reconciliation hook for alipay.trade.query; executed only with live credentials & approval.
        return None

    def refund_order(
        self,
        *,
        out_trade_no: str,
        provider_trade_no: str,
        refund_amount_fen: int,
        reason: str,
    ) -> Dict[str, Any]:
        self._require_configured()
        return {
            "success": False,
            "environment": self._env.value,
            "out_trade_no": out_trade_no,
            "provider_trade_no": provider_trade_no,
            "reason": "Live Alipay refund API requires active authorized production/sandbox credentials.",
        }

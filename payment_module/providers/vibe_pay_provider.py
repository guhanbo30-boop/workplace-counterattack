"""
Official Alipay Vibe Pay / Web App Checkout Provider Adapter (Sandbox & Production).
Strictly separated from Local Mock:
- Independent Sandbox (`ALIPAY_SANDBOX_*`) and Production (`ALIPAY_PROD_*`) configuration
  so sandbox virtual-balance credentials can never cross into production.
- Supports loading RSA2 keys from private local `.pem` file paths (never committed to Git).
- Implements official Alipay web checkout (`alipay.trade.page.pay` / `alipay.trade.wap.pay`),
  RSA2 async notification verification, authenticated server-side order reconciliation
  (`alipay.trade.query` with response RSA2 signature check), and `alipay.trade.refund`.
- Never silently falls back to mock if official credentials are missing.
- Official docs: https://aipay.alipay.com/docs/vibe-pay/ai-web-app-payment-qianyi/ai-web-app-payment-integration-guide.html
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlencode
from urllib.request import Request as UrlRequest, urlopen

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]

from ..interfaces import (
    CreateOrderResult,
    PaymentEnvironment,
    PaymentProvider,
    PaymentVerificationResult,
    ProductSpec,
)

BJ_TZ = timezone(timedelta(hours=8))


def _normalize_pem(raw: str, key_type: str) -> str:
    """Normalizes raw Alipay Base64 key strings or file paths into valid PEM blocks."""
    val = (raw or "").strip()
    if not val:
        return ""
    # Allow passing a filesystem path to a private .pem file
    if "\n" not in val and len(val) < 260 and Path(val).expanduser().is_file():
        val = Path(val).expanduser().read_text(encoding="utf-8").strip()
    if "-----BEGIN" in val:
        return val
    # Wrap raw Base64 in standard 64-char PEM lines
    clean = "".join(val.split())
    lines = [clean[i : i + 64] for i in range(0, len(clean), 64)]
    header = "PRIVATE KEY" if key_type == "private" else "PUBLIC KEY"
    return f"-----BEGIN {header}-----\n" + "\n".join(lines) + f"\n-----END {header}-----\n"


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
        integration_mode: str = "basic_collection",
    ):
        if environment not in (PaymentEnvironment.SANDBOX, PaymentEnvironment.PRODUCTION):
            raise ValueError("AlipayVibePayProvider requires SANDBOX or PRODUCTION environment.")
        self._env = environment

        if environment == PaymentEnvironment.SANDBOX:
            self.app_id = (
                app_id
                or os.environ.get("ALIPAY_SANDBOX_APP_ID", "").strip()
                or os.environ.get("ALIPAY_VIBEPAY_APP_ID", "").strip()
            )
            raw_priv = (
                merchant_private_key_pem
                or os.environ.get("ALIPAY_SANDBOX_PRIVATE_KEY_PATH", "").strip()
                or os.environ.get("ALIPAY_SANDBOX_PRIVATE_KEY", "").strip()
                or os.environ.get("ALIPAY_MERCHANT_PRIVATE_KEY", "").strip()
            )
            raw_pub = (
                alipay_public_key_pem
                or os.environ.get("ALIPAY_SANDBOX_PUBLIC_KEY_PATH", "").strip()
                or os.environ.get("ALIPAY_SANDBOX_PUBLIC_KEY", "").strip()
                or os.environ.get("ALIPAY_PUBLIC_KEY", "").strip()
            )
            default_gw = os.environ.get("ALIPAY_SANDBOX_GATEWAY_URL", "").strip() or self.SANDBOX_GATEWAY
        else:
            # Production strictly reads PROD variables only (never inherits sandbox keys!)
            self.app_id = app_id or os.environ.get("ALIPAY_PROD_APP_ID", "").strip()
            raw_priv = (
                merchant_private_key_pem
                or os.environ.get("ALIPAY_PROD_PRIVATE_KEY_PATH", "").strip()
                or os.environ.get("ALIPAY_PROD_PRIVATE_KEY", "").strip()
            )
            raw_pub = (
                alipay_public_key_pem
                or os.environ.get("ALIPAY_PROD_PUBLIC_KEY_PATH", "").strip()
                or os.environ.get("ALIPAY_PROD_PUBLIC_KEY", "").strip()
            )
            default_gw = os.environ.get("ALIPAY_PROD_GATEWAY_URL", "").strip() or self.PRODUCTION_GATEWAY

        self.merchant_private_key_pem = _normalize_pem(raw_priv, "private")
        self.alipay_public_key_pem = _normalize_pem(raw_pub, "public")
        self.integration_mode = integration_mode or os.environ.get("ALIPAY_VIBEPAY_MODE", "basic_collection")
        self.gateway_url = gateway_url or default_gw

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
            prefix = "ALIPAY_SANDBOX" if self._env == PaymentEnvironment.SANDBOX else "ALIPAY_PROD"
            missing = []
            if not self.app_id:
                missing.append(f"{prefix}_APP_ID")
            if not self.merchant_private_key_pem:
                missing.append(f"{prefix}_PRIVATE_KEY(_PATH)")
            if not self.alipay_public_key_pem:
                missing.append(f"{prefix}_PUBLIC_KEY(_PATH)")
            raise RuntimeError(
                f"Alipay Vibe Pay ({self._env.value}) is not configured. Missing credentials: {', '.join(missing)}. "
                "Refusing to fall back to mock payment."
            )

    @staticmethod
    def build_sign_content(params: Dict[str, Any]) -> str:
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

    def _base_params(self, method: str, biz_content: Dict[str, Any], return_url: str = "", notify_url: str = "") -> Dict[str, str]:
        params = {
            "app_id": self.app_id,
            "method": method,
            "format": "JSON",
            "charset": "utf-8",
            "sign_type": "RSA2",
            "timestamp": datetime.now(BJ_TZ).strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "biz_content": json.dumps(biz_content, ensure_ascii=False, separators=(",", ":")),
        }
        if return_url:
            params["return_url"] = return_url
        if notify_url:
            params["notify_url"] = notify_url
        params["sign"] = self._sign_rsa2(self.build_sign_content(params))
        return params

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
        # Append out_trade_no as a convenience hint for return UX; server NEVER trusts return_url to unlock!
        sep = "&" if "?" in return_url else "?"
        full_return = f"{return_url}{sep}out_trade_no={out_trade_no}" if return_url else ""

        biz_content = {
            "out_trade_no": out_trade_no,
            "total_amount": f"{product.price_fen / 100:.2f}",
            "subject": product.name,
            "product_code": "FAST_INSTANT_TRADE_PAY",
        }
        params = self._base_params(
            "alipay.trade.page.pay", biz_content, return_url=full_return, notify_url=notify_url
        )
        checkout_url = f"{self.gateway_url}?{urlencode(params)}"

        notice = (
            "支付宝官方沙箱收银台 (OFFICIAL ALIPAY SANDBOX) — 请在支付宝页面使用沙箱测试买家虚拟余额付款；返回游戏后由服务端查单确认解锁。"
            if self._env == PaymentEnvironment.SANDBOX
            else "支付宝官方生产收银台 (PRODUCTION) — 真实资金交易，返回游戏后由服务端验签/查单确认解锁。"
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

    @staticmethod
    def _extract_response_node_json(raw_text: str, response_key: str) -> Optional[str]:
        """Extract the exact raw JSON object substring for an Alipay gateway response node."""
        marker = f'"{response_key}":'
        start_idx = raw_text.find(marker)
        if start_idx == -1:
            return None
        obj_start = raw_text.find("{", start_idx + len(marker))
        if obj_start == -1:
            return None
        depth = 0
        in_str = False
        esc = False
        for i in range(obj_start, len(raw_text)):
            ch = raw_text[i]
            if esc:
                esc = False
                continue
            if ch == "\\":
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
            elif not in_str:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return raw_text[obj_start : i + 1]
        return None

    @staticmethod
    def _post_form(url: str, params: Dict[str, Any], timeout: float = 15.0) -> tuple[str, Dict[str, Any]]:
        if httpx is not None:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, data=params)
                resp.raise_for_status()
                return resp.text, resp.json()
        encoded = urlencode(params).encode("utf-8")
        req = UrlRequest(
            url,
            data=encoded,
            headers={"Content-Type": "application/x-www-form-urlencoded; charset=utf-8"},
            method="POST",
        )
        with urlopen(req, timeout=timeout) as resp:
            raw_text = resp.read().decode("utf-8", errors="replace")
            return raw_text, json.loads(raw_text)

    def query_order_status(self, out_trade_no: str) -> Optional[PaymentVerificationResult]:
        """
        Authenticated server-side order reconciliation (`alipay.trade.query`).
        Verifies Alipay response RSA2 signature before trusting trade_status and total_amount.
        """
        self._require_configured()
        params = self._base_params("alipay.trade.query", {"out_trade_no": out_trade_no})
        raw_text, body = self._post_form(self.gateway_url, params, timeout=15.0)

        node = body.get("alipay_trade_query_response")
        sign = str(body.get("sign", ""))
        if not isinstance(node, dict):
            return None

        # Verify Alipay's RSA2 signature over the exact response node substring
        raw_node = self._extract_response_node_json(raw_text, "alipay_trade_query_response")
        sig_verified = bool(raw_node and sign and self._verify_rsa2(raw_node, sign))

        if not sig_verified:
            return PaymentVerificationResult(
                verified=False,
                out_trade_no=out_trade_no,
                provider_trade_no=str(node.get("trade_no", "")),
                paid_amount_fen=-1,
                event_type="TRADE_FAILED",
                reason="Alipay trade.query response RSA2 signature verification failed",
                raw_payload=node,
            )

        if node.get("code") != "10000":
            # e.g., ACQ.TRADE_NOT_EXIST when user opened checkout and backed out before signing in
            return None

        trade_status = str(node.get("trade_status", ""))
        if trade_status == "WAIT_BUYER_PAY":
            return None

        try:
            paid_fen = int(round(float(node.get("total_amount", "0")) * 100))
        except (TypeError, ValueError):
            paid_fen = -1

        mapped = {
            "TRADE_SUCCESS": "TRADE_SUCCESS",
            "TRADE_FINISHED": "TRADE_SUCCESS",
            "TRADE_CLOSED": "TRADE_CLOSED",
        }.get(trade_status, "TRADE_FAILED")

        return PaymentVerificationResult(
            verified=True,
            out_trade_no=str(node.get("out_trade_no", out_trade_no)),
            provider_trade_no=str(node.get("trade_no", "")),
            paid_amount_fen=paid_fen,
            event_type=mapped,
            reason=f"Verified via alipay.trade.query ({trade_status})",
            raw_payload=node,
        )

    def refund_order(
        self,
        *,
        out_trade_no: str,
        provider_trade_no: str,
        refund_amount_fen: int,
        reason: str,
    ) -> Dict[str, Any]:
        self._require_configured()
        biz = {
            "out_trade_no": out_trade_no,
            "refund_amount": f"{refund_amount_fen / 100:.2f}",
            "refund_reason": reason[:100],
        }
        if provider_trade_no:
            biz["trade_no"] = provider_trade_no
        params = self._base_params("alipay.trade.refund", biz)
        try:
            raw_text, body = self._post_form(self.gateway_url, params, timeout=15.0)
            node = body.get("alipay_trade_refund_response")
            sign = str(body.get("sign", ""))
            if not isinstance(node, dict):
                return {
                    "success": False,
                    "environment": self._env.value,
                    "out_trade_no": out_trade_no,
                    "provider_trade_no": provider_trade_no,
                    "reason": "Missing alipay_trade_refund_response node",
                }
            raw_node = self._extract_response_node_json(raw_text, "alipay_trade_refund_response")
            if not (raw_node and sign and self._verify_rsa2(raw_node, sign)):
                return {
                    "success": False,
                    "environment": self._env.value,
                    "out_trade_no": out_trade_no,
                    "provider_trade_no": str(node.get("trade_no", provider_trade_no)),
                    "reason": "Alipay trade.refund response RSA2 signature verification failed",
                }
            resp_out_trade_no = str(node.get("out_trade_no", ""))
            if resp_out_trade_no and resp_out_trade_no != out_trade_no:
                return {
                    "success": False,
                    "environment": self._env.value,
                    "out_trade_no": out_trade_no,
                    "provider_trade_no": str(node.get("trade_no", provider_trade_no)),
                    "reason": "Alipay refund response out_trade_no mismatch",
                }
            ok = node.get("code") == "10000" and node.get("fund_change") == "Y"
            return {
                "success": ok,
                "environment": self._env.value,
                "out_trade_no": out_trade_no,
                "provider_trade_no": node.get("trade_no", provider_trade_no),
                "refund_amount_fen": refund_amount_fen,
                "reason": node.get("sub_msg") or node.get("msg") or reason,
            }
        except Exception as exc:
            return {
                "success": False,
                "environment": self._env.value,
                "out_trade_no": out_trade_no,
                "provider_trade_no": provider_trade_no,
                "reason": f"Alipay refund request failed: {exc}",
            }

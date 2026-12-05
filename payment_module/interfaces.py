"""
Reusable Payment Module Interfaces.
Decoupled from Workplace Counterattack game logic so it can be reused directly
in other products (including TaskPilot AI).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class PaymentEnvironment(str, Enum):
    MOCK = "mock"
    SANDBOX = "sandbox"
    PRODUCTION = "production"


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


@dataclass(frozen=True)
class EntitlementGrantSpec:
    entitlement_key: str
    grant_type: str  # 'permanent' | 'consumable'
    quantity: int = 1


@dataclass(frozen=True)
class ProductSpec:
    product_id: str
    name: str
    english_name: str
    description: str
    price_fen: int  # integer cents (RMB fen) to prevent float drift
    currency: str = "CNY"
    grants: tuple[EntitlementGrantSpec, ...] = ()
    is_provisional_price: bool = True
    is_primary_validation_target: bool = False
    badge: str = ""

    @property
    def price_yuan_str(self) -> str:
        return f"¥{self.price_fen / 100:.2f}"


@dataclass
class CreateOrderResult:
    out_trade_no: str
    provider_name: str
    environment: PaymentEnvironment
    checkout_url: Optional[str]
    qr_code_content: Optional[str]
    checkout_payload: Dict[str, Any]
    is_mock: bool
    environment_notice: str


@dataclass
class PaymentVerificationResult:
    verified: bool
    out_trade_no: str
    provider_trade_no: str
    paid_amount_fen: int
    event_type: str  # 'TRADE_SUCCESS' | 'TRADE_CLOSED' | 'TRADE_FAILED' | 'TRADE_REFUNDED'
    reason: str = ""
    raw_payload: Dict[str, Any] = field(default_factory=dict)


class PaymentProvider(ABC):
    """Abstract payment provider adapter (Mock, Alipay Vibe Pay Sandbox, Alipay Vibe Pay Production)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @property
    @abstractmethod
    def environment(self) -> PaymentEnvironment:
        ...

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def create_checkout(
        self,
        *,
        out_trade_no: str,
        user_id: str,
        product: ProductSpec,
        return_url: str,
        notify_url: str,
    ) -> CreateOrderResult:
        ...

    @abstractmethod
    def verify_notification(
        self,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
    ) -> PaymentVerificationResult:
        ...

    @abstractmethod
    def query_order_status(self, out_trade_no: str) -> Optional[PaymentVerificationResult]:
        ...

    @abstractmethod
    def refund_order(
        self,
        *,
        out_trade_no: str,
        provider_trade_no: str,
        refund_amount_fen: int,
        reason: str,
    ) -> Dict[str, Any]:
        ...


class EntitlementService(ABC):
    @abstractmethod
    def grant_for_order(self, conn: Any, user_id: str, out_trade_no: str, product: ProductSpec) -> List[Dict[str, Any]]:
        ...

    @abstractmethod
    def revoke_for_order(self, conn: Any, out_trade_no: str) -> int:
        ...

    @abstractmethod
    def get_user_entitlements(self, user_id: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def has_permanent_entitlement(self, user_id: str, entitlement_key: str) -> bool:
        ...

    @abstractmethod
    def consume_credit(self, user_id: str, entitlement_key: str, amount: int = 1) -> bool:
        ...


class OrderService(ABC):
    @abstractmethod
    def create_order(
        self,
        *,
        user_id: str,
        product_id: str,
        idempotency_key: Optional[str] = None,
        return_url: str = "",
        notify_url: str = "",
    ) -> Dict[str, Any]:
        ...

    @abstractmethod
    def get_order_for_user(self, user_id: str, out_trade_no: str) -> Optional[Dict[str, Any]]:
        ...

    @abstractmethod
    def handle_payment_notification(
        self,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        ...

    @abstractmethod
    def refund_order_for_user(self, user_id: str, out_trade_no: str, reason: str = "用户申请退款") -> Dict[str, Any]:
        ...

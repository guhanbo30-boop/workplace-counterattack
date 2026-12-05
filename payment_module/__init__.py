"""Reusable Payment Module (Alipay Vibe Pay + Isolated Local Mock)."""

from .catalog import PRODUCT_CATALOG, get_product, list_products
from .interfaces import (
    CreateOrderResult,
    EntitlementGrantSpec,
    EntitlementService,
    OrderService,
    OrderStatus,
    PaymentEnvironment,
    PaymentProvider,
    PaymentVerificationResult,
    ProductSpec,
)
from .service import PaymentError, SQLiteEntitlementService, SQLiteOrderService, build_payment_system

__all__ = [
    "PRODUCT_CATALOG",
    "get_product",
    "list_products",
    "CreateOrderResult",
    "EntitlementGrantSpec",
    "EntitlementService",
    "OrderService",
    "OrderStatus",
    "PaymentEnvironment",
    "PaymentProvider",
    "PaymentVerificationResult",
    "ProductSpec",
    "PaymentError",
    "SQLiteEntitlementService",
    "SQLiteOrderService",
    "build_payment_system",
]

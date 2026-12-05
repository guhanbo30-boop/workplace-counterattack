# 支付安全架构与验证报告 (Payment Security Report)

> **项目**：《职场反杀局》(*Workplace Counterattack*)  
> **覆盖模块**：`payment_module/` + `backend/server.py` + `backend/schema.sql`

---

## 1. 核心安全设计原则

1. **严格环境隔离 (`PAYMENT_ENV`)**
   - 仅支持三种互斥环境枚举：`mock`、`sandbox`、`production`。
   - `MockPaymentProvider.__init__` 在收到 `PaymentEnvironment.PRODUCTION` 时**直接抛出 `RuntimeError`**。
   - `/api/payments/mock/simulate` 端点在 `PAYMENT_ENV != "mock"` 时**强制返回 HTTP 403 (`MOCK_DISABLED`)**。
   - `AlipayVibePayProvider` 在缺少官方凭据时**直接抛出 `RuntimeError`（HTTP 503）**，绝不静默回退到 Mock。
   - UI 与 API 响应均显式携带 `is_mock` 与 `environment_notice`，绝不将本地模拟交易伪装为支付宝官方沙箱或真实扣款。

2. **服务端唯一权威（零信任前端与 AI 模型）**
   - 商品价格仅存于服务端 `payment_module/catalog.py`（整型人民币“分” `price_fen` 存储，杜绝浮点精度漂移）。前端创建订单仅传 `product_id`，任何客户端附加的 `amount_fen` / `price` 参数均被完全忽略。
   - 付费剧本准入在 `POST /api/sessions` 由服务端查库校验 `entitlements` 表，未付费调用直接返回 `402 Payment Required`。
   - AI 模型与前端均无任何写 `entitlements`、`payment_orders` 或绕过付费校验的权限。

3. **可恢复玩家身份 (`users` 表)**
   - 免费游玩支持免注册访客无缝开局；同时服务端签发高熵 `session_token`（数据库仅存 HMAC-SHA256 哈希，不存明文）与个人专属 `recovery_code`（`WC-XXXX-XXXX-XXXX`），玩家可在跨设备或清缓存后凭恢复码找回全部已购权益。

4. **异步回调安全闭环**
   - **签名验证**：本地 Mock 走 HMAC-SHA256 恒定时间比对 (`hmac.compare_digest`)；官方 Vibe Pay 走 RSA2 (`SHA256WithRSA`) 公钥验签与 `app_id` 校验。
   - **金额与环境一致性核验**：校验 `paid_amount_fen == order.amount_fen` 且 `order.environment == provider.environment`，不一致立即拒绝并标记订单 `FAILED`。
   - **重复通知幂等保护**：数据库 `payment_events` 表设置 `UNIQUE(provider_trade_no, event_type)`，结合 `entitlements` 表 `source_order_id` 检查，重复回调返回 `200 OK (duplicate: true)` 且**绝不重复发放次数或权益**。
   - **原子事务**：所有订单状态流转 (`PENDING -> PAID`)、事件留痕与权益发放均在 SQLite `BEGIN IMMEDIATE` 原子事务内完成。

5. **越权访问防护与退款闭环**
   - 订单查询、退款、模拟操作全部强制校验 `order.user_id == authenticated_user.id`，跨用户访问返回 `403 Forbidden`。
   - 退款成功将订单置为 `REFUNDED` 并原子回收对应 `source_order_id` 的全部 `active` 权益（标记为 `revoked`），付费剧本立即恢复锁定状态。

---

## 2. 自动化安全测试结果（实测）

所有以下安全场景已在 `tests/test_suite.py` 中通过自动化执行验证：

| 安全测试项 | 预期行为 | 实测结果 |
|---|---|---|
| 未购付费剧本直接开局 (`scenario_blame`) | 拒绝访问 `HTTP 402` | ✅ PASS |
| 创建订单时客户端篡改价格 (`amount_fen: 1`) | 忽略客户端价格，按服务端 `199 分` 建单 | ✅ PASS |
| 伪造 Webhook 签名 (`tampered_signature`) | 验签失败拦截 `HTTP 401`，不发权益 | ✅ PASS |
| 篡改实付金额 (`¥0.01` vs `¥1.99`) | 金额校验拦截 `HTTP 400`，订单置 `FAILED`，不发权益 | ✅ PASS |
| 支付失败 (`TRADE_FAILED`) 与取消 (`TRADE_CLOSED`) | 记录状态，零权益发放 | ✅ PASS |
| 正常模拟支付成功 (`TRADE_SUCCESS`) | 验签通过，原子解锁 `scenario:blame`，成功开局 | ✅ PASS |
| 重复重放同一已签 Webhook 事件 | 幂等返回 `duplicate: true`，高情商次数严格不翻倍 | ✅ PASS |
| 跨用户查看/操作他人订单 | 返回 `HTTP 403 Forbidden` | ✅ PASS |
| 订单退款 (`POST /refund`) | 订单置 `REFUNDED`，权益回收，`scenario:blame` 重新锁定 `402` | ✅ PASS |
| 生产环境 (`PAYMENT_ENV=production`) 隔离 | MockProvider 禁实例化；`/mock/simulate` 返回 `403 MOCK_DISABLED`；无真密钥返回 `503` 不回退 Mock | ✅ PASS |

---

## 3. 因缺少官方凭据暂未执行的验证项（如实声明）

- ❌ **支付宝官方沙箱 (`PAYMENT_ENV=sandbox`) 真实网络联调**：尚未提供 `ALIPAY_VIBEPAY_APP_ID`、商户 RSA2 私钥及支付宝沙箱公钥，未发起外网沙箱交易。
- ❌ **支付宝生产环境 (`PAYMENT_ENV=production`) 实盘扣款与真实退款**：尚未获得负责人授权、白名单资格及公网备案域名，严禁发起真实资金交易。

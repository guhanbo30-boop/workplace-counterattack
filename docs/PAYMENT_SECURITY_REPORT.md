# 支付安全、身份认证与恢复架构报告 (Payment & Identity Security Report)

> **项目**：《职场反杀局》(*Workplace Counterattack* v2.1)  
> **覆盖模块**：`payment_module/` + `backend/server.py` + `backend/database.py` + `backend/schema.sql`

---

## 1. 核心安全设计原则

### 1.1 严格三环境隔离 (`PAYMENT_ENV`)
- 仅支持三种互斥环境枚举：`mock`、`sandbox`、`production`。
- **独立密钥与网关隔离**：
  - `PAYMENT_ENV=sandbox` 仅读取 `ALIPAY_SANDBOX_*` 环境变量并请求 `https://openapi-sandbox.dl.alipaydev.com/gateway.do`。
  - `PAYMENT_ENV=production` 仅读取 `ALIPAY_PROD_*` 环境变量并请求 `https://openapi.alipay.com/gateway.do`，**绝不回退读取任何 `ALIPAY_SANDBOX_*` 凭据**。
  - `MockPaymentProvider.__init__` 在收到 `PaymentEnvironment.PRODUCTION` 时直接抛出 `RuntimeError`。
  - `/api/payments/mock/simulate` 在 `PAYMENT_ENV != "mock"` 时强制返回 `HTTP 403 (MOCK_DISABLED)`。
  - `AlipayVibePayProvider` 在缺少对应环境官方凭据时直接抛出 `RuntimeError`（返回 `HTTP 503`），**绝不静默回退到 Mock**。
- UI 顶栏、商店弹窗与 API 响应均显式标注当前模式（`本地模拟支付` / `支付宝官方沙箱` / `支付宝生产环境`），绝不将本地模拟包装为官方沙箱或真实支付。

### 1.2 服务端签发身份、Cookie 优先会话与一次性轮换恢复
- **游客免注册开局 & 免注册购买**：首次访问由服务端签发 `user_id` 与高熵会话令牌，通过 `HttpOnly; SameSite=Lax; Path=/` Cookie (`wc_session`) 下发（前端 `localStorage` **绝不存储会话令牌或恢复码明文**）。
- **游客原地升级正式账号 (`POST /api/auth/register`)**：在原 `user_id` 记录上写入唯一用户名与 PBKDF2-HMAC-SHA256 密码哈希（200,000 次迭代 + 16 字节随机盐），100% 保留原有角色、对话、订单与已购权益。
- **零盲目跨身份合并 (`POST /api/auth/login`)**：账号密码登录严格切换到该正式账号自身的 `user_id` 与新会话，不会将浏览器中其他未登录游客的临时数据静默并入该账号；登录与恢复接口均内置失败速率限制。
- **一次性轮换游客恢复码 (`POST /api/auth/recovery-code/rotate` & `POST /api/auth/recover`)**：
  - 仅在用户主动请求时生成 64-bit 熵恢复码（`WC-XXXX-XXXX-XXXX-XXXX`），服务端仅存储 HMAC-SHA256 哈希，明文仅展示一次。
  - 当玩家在清 Cookie 或换浏览器后使用恢复码找回身份时，服务端原子执行三步安全操作：
    1. **吊销该 `user_id` 下全部旧 `user_sessions` 记录**（旧 Cookie 立即返回 `401`）；
    2. **立即轮换生成新的一次性恢复码**（刚用过的旧恢复码永久作废，再次提交返回 `401`）；
    3. **签发新的 `HttpOnly` 会话 Cookie**，完整恢复原有角色、对话与已购权益。
- **游戏身份与支付宝收银台账号解耦**：服务端从不依赖浏览器回跳参数、截图、前端存储或支付宝收银台登录账号推断或绑定游戏归属，订单归属严格锁定于服务端下单时签发的 `order.user_id`。

### 1.3 支付完整性、待付单保护与官方对账闭环
- **服务端唯一定价**：商品价格仅存于 `payment_module/catalog.py`（整型“分” `price_fen`），创建订单忽略一切客户端传入的金额字段；付费剧本准入在 `POST /api/sessions` 由服务端查库校验 `entitlements` 表，未解锁强制返回 `402 Payment Required`。
- **待付单保留与复用**：同一玩家对同一商品存在未过期的 `PENDING` 订单时，重复点击购买会复用原待付单（`reused_pending: true`），避免并发生成重复待付单与重复发放风险；玩家亦可显式取消待付单 (`POST /api/payments/orders/<no>/cancel`)。
- **主动服务端对账 (`POST /api/payments/orders/<no>/reconcile`)**：
  - 从支付回跳 URL (`/?payment_return=1&out_trade_no=...`) 返回游戏时，前端**绝不依据 URL 参数直接解锁**，而是提示并触发服务端权威查单对账。
  - 在 `sandbox` / `production` 模式下，服务端主动发起 RSA2 签名的 `alipay.trade.query` 请求，校验支付宝响应 RSA2 签名、校验 `out_trade_no` / `total_amount` / `trade_status`，确认实付无误后在 SQLite `BEGIN IMMEDIATE` 原子事务内发放权益。
- **异步 Webhook 验签与幂等防重放 (`POST /api/payments/webhook`)**：
  - 同时支持 `application/json`（Mock）与官方支付宝 `application/x-www-form-urlencoded` 表单回调。
  - 校验签名（Mock 为 HMAC-SHA256 恒定时间比对；官方 Vibe Pay 为 RSA2 `SHA256WithRSA` 公钥验签）、校验 `app_id`、校验实付金额分值与环境一致性。
  - 依托 `payment_events` 唯一约束 `UNIQUE(provider_trade_no, event_type)` 与 `entitlements.source_order_id` 检查，重复回调幂等返回 `duplicate: true` 且绝不重复发放次数或权益。
- **越权防护与退款回收**：订单查询、对账、取消、退款与模拟操作全部校验 `order.user_id == authenticated_user.id`，跨用户请求拦截 `HTTP 403`；退款确认后将订单置为 `REFUNDED` 并原子吊销对应 `source_order_id` 权益。

---

## 2. 自动化安全测试结果（25 / 25 项全部通过）

所有以下安全与支付测试已在 `tests/test_suite.py` 中实测通过：

| 安全测试项 | 预期行为 | 实测结果 |
|---|---|---|
| 纯 Cookie 游客免注册游玩 & 刷新持久 (`test_21`) | 仅凭 `HttpOnly` Cookie 保留角色与开放对话 | ✅ PASS |
| 重复点击待付单复用 & 单剧本精准解锁 (`test_22`) | 复用 `PENDING` 单不重复建单；购买 `blame` 仅解锁 `blame`，`client` 保持 `402` | ✅ PASS |
| 清 Cookie 丢失身份 + 一次性恢复码找回 + 游客原地升级 (`test_23`) | 恢复原存档与已购剧本；旧 Cookie 返回 `401`；旧恢复码二次使用返回 `401`；注册原地保留同一 `user_id` 与全部资产 | ✅ PASS |
| 已注册买家重登零合并 / 取消 / 失败 / 重复回调 / 退款 / 越权 (`test_24`, `test_07`–`test_11`) | 登出重登绝不静默合并新游客数据；取消/失败零发放；重放幂等；退款回收 `402`；第二账号访问订单 `403` | ✅ PASS |
| 篡改价格 / 伪造签名 / 篡改实付金额 (`test_07`, `test_08`) | 忽略前端价；假签名 `401`；假金额 `400` 且订单置 `FAILED` | ✅ PASS |
| 三环境密钥严格隔离与敏感信息零泄露 (`test_10`, `test_25`) | `production` 禁 Mock 且不读 `ALIPAY_SANDBOX_*`；响应与仓库零密钥/密码哈希/恢复码泄露 | ✅ PASS |

---

## 3. 尚未执行的外部实网验证（如实声明）

- ❌ **支付宝官方沙箱 (`PAYMENT_ENV=sandbox`) 实网交易与对账**：等待配置 `ALIPAY_SANDBOX_APP_ID`、沙箱商户私钥及沙箱支付宝公钥后即可实测。
- ❌ **支付宝生产环境 (`PAYMENT_ENV=production`) 真实收款与退款**：未经负责人明确授权、无公网备案域名及商户白名单前严禁启用。

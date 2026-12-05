# 官方支付宝 Vibe Pay 接入调研与合规验证报告

> **项目**：《职场反杀局》(*Workplace Counterattack*) — PAYATHON 2026 (Vibe Pay 赛道)  
> **调研日期**：2026-12-03  
> **官方入口**：`https://aipay.alipay.com/` · `https://aipay.alipay.com/community/events/payathon-2026`  
> **合规声明**：本报告严格区分**官方已验证信息**、**合理技术假设**与**待人工核验/授权事项**。开发过程中未发起任何真实支付签约、未提交白名单申请、未触发任何真实资金交易。

---

## 1. 调研核心结论与推荐接入模式

### 推荐模式：**官方直连 · Vibe Pay 基础收款能力 (`basic_collection`) + 服务端自管订单与权益闭环**
- **不依赖第三方应用搭建平台**：直接基于支付宝 AI 付 (`aipay.alipay.com`) 官方规范构建独立后端模块 `payment_module/`，确保订单、验签、权益和账务 100% 自主可控，且可直接复用于 **TaskPilot AI** 等后续项目。
- **官方 AI Integration Skill**：支付宝 AI 付提供官方 AI 接入技能（如 `npx -y @alipay/alipay-aipay@latest install` / `skill-alipayplus-integration`），用于快速匹配网页/移动应用收款流程并生成标准签名与异步通知代码。
- **架构落地现状**：
  - `payment_module/providers/vibe_pay_provider.py` 已实现官方沙箱 (`openapi-sandbox.dl.alipaydev.com/gateway.do`) 与生产 (`openapi.alipay.com/gateway.do`) 网关适配、标准 ASCII 排序拼接签名串、RSA2 签验接口、`notify_url` 异步通知处理与主动查单/退款接口骨架。
  - `payment_module/providers/mock_provider.py` 严格限定仅在 `PAYMENT_ENV=mock` 下可用，明确标注为**本地模拟支付（非官方沙箱、非真实扣款）**。

---

## 2. 分项核查表（明确区分“官方已验证” vs “待人工确认”）

| 核查维度 | 状态分类 | 调研内容与项目影响分析 |
|---|---|---|
| **1. 个人开发者准入资格** | ✅ 官方已验证（含前提） | 支付宝 AI 付 **Vibe Pay**（含基础收款能力与部分智能收款套件）明确面向独立开发者与个人创作者开放，支持个人支付宝账号收款；但**独立直连模式通常采用定向开放与白名单审核制**。高阶自动续费类产品（如 `Token Pay` 连续代扣）主要面向企业主体，**本项目不采用自动续费**，全部采用单次买断/次数包，完美规避企业代扣门槛。 |
| **2. 域名要求** | ⚠️ 官方原则验证 + 需人工实测 | 对外正式运营的 Web/H5 支付回调 (`notify_url`) 需要可公网 HTTPS 访问的正式域名，并在应用配置与审核中核验应用地址。**当前项目尚无独立已注册域名**，生产接入前需完成域名注册与 HTTPS 配置。 |
| **3. ICP 备案要求** | ⚠️ 官方合规要求（待确认豁免边界） | 中国大陆公网对外提供 Web 服务并申请正式支付签约通常要求域名完成 **ICP 备案**（个人或主体备案视经营类目而定）。PAYATHON 2026 赛事评审期间是否提供官方临时托管域名/合作平台通道免独立备案，需登录 `aipay.alipay.com` 赛事页人工确认。 |
| **4. 所需协议与签约** | ⏳ 待人工操作 | 需项目负责人本人登录支付宝开放平台 / `aipay.alipay.com`，阅读并在线签署《支付宝 AI 付 / Vibe Pay 服务协议》、个人收款结算协议及实名核验（严禁由 AI 自动代签）。 |
| **5. 白名单要求** | ✅ 官方已验证 | Vibe Pay 独立直连模式属于定向开放能力，提交意向与经营说明通过审核后，账号对应支付能力状态变为 `capability_status=ENABLED` 方可调用生产接口；未入白名单调用生产接口会被权限拦截。 |
| **6. 官方沙箱可用性** | ✅ 官方已验证 | 支付宝开放平台与 `aipay.alipay.com` Sandbox 模块提供标准沙箱联调环境（如 `https://openapi-sandbox.dl.alipaydev.com/gateway.do`），支持测试 API 连通性、RSA2 签名、异步通知 (`notify_url`) 与模拟付款闭环。**注意：沙箱联调通过不等于生产已开通**。 |
| **7. 测试凭证获取步骤** | ✅ 官方流程明确（需本人登录） | 负责人登录支付宝开放平台/AI付开发者中心 -> 进入 Sandbox 沙箱应用 -> 获取 `APP_ID`、生成商户 RSA2 私钥并上传商户公钥 -> 获取支付宝沙箱公钥 -> 下载沙箱买家测试账号，填入 `.env` 并将 `PAYMENT_ENV=sandbox` 即可直接启用本项目沙箱通道。 |
| **8. 生产上线步骤** | ✅ 官方流程明确（需人工审批） | ① 完成域名注册、HTTPS 与 ICP 备案 -> ② 申请 Vibe Pay 个人开发者直连白名单 -> ③ 确认最终商品定价并上架配置 -> ④ 切换正式 RSA2 密钥对 -> ⑤ 配置公网 HTTPS `notify_url` -> ⑥ 设置 `PAYMENT_ENV=production`（自动彻底禁用 mock 接口）-> ⑦ 执行 0.01 元/实价真单闭环验收。 |
| **9. 付费游戏剧本与虚拟道具合规性** | ✅ 官方已验证适用 | Vibe Pay 明确支持**线上数字化交付的虚拟商品与数字权益**，包括单次买断功能（付费剧本、全剧本通行证、角色扩展包）和次数包（高情商锦囊卡 ×3）；不支持需物流发货的实体商品。需确保应用说明清晰标注“纯虚构互动对话策略娱乐软件/无赌博抽卡随机开箱机制”。 |
| **10. PAYATHON 2026 赛事支付验证要求** | ✅ 官方已验证 | 赛事主题为 **Build & Bill**，评审重点考察真实商业化闭环：**严禁仅凭前端跳转发放权益**，必须具备“服务端下单 -> 支付唤起 -> 服务端异步通知验签 -> 金额/订单校验 -> 原子幂等发放权益 -> 异常/取消/重复回调容错”。提交截止时间为 **2026-12-09 23:59:59**。 |

---

## 3. 面向 TaskPilot AI 的支付模块复用架构

本项目将全部支付逻辑抽离至独立包 `payment_module/`，完全零耦合游戏业务代码：

- `payment_module/interfaces.py`：定义 `PaymentEnvironment`, `PaymentProvider`, `OrderService`, `EntitlementService`, `PaymentVerificationResult`, `ProductSpec`。
- `payment_module/catalog.py`：仅需替换为 TaskPilot AI 的商品目录（如任务额度包、Pro 买断权限）即可直接复用。
- `payment_module/providers/vibe_pay_provider.py`：标准支付宝 Vibe Pay 沙箱/生产适配器。
- `payment_module/providers/mock_provider.py`：开发期本地模拟适配器（生产环境强制抛 `RuntimeError` 禁用）。
- `payment_module/service.py`：原子 SQLite 订单流转、幂等权益发放、退款回收引擎。

---

## 4. 尚未消除的不确定项（需负责人人工确认）

1. **个人实名账号直连白名单审批周期**：距离 2026-12-09 截止仅剩 6 天，建议负责人**立即登录 `aipay.alipay.com`** 提交 PAYATHON 2026 参赛白名单申请。
2. **无独立 ICP 备案域名的赛事临时方案**：若无法在 6 天内完成个人 ICP 备案，需确认赛事方是否提供官方合作托管域名或内测回调通道，以便按规则完成真实支付验证。
3. **最终商业定价审批**：当前 ¥0.99 / ¥1.99 / ¥2.99 / ¥3.99 均为试行价，正式收款前需负责人确认。

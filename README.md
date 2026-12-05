# 职场反杀局 | Workplace Counterattack (v2.1)

> **PAYATHON 2026 — Vibe Pay 赛道参赛作品**  
> **核心体验**：「活态 AI 角色创造 × 开放式动态博弈 × 情感视觉小说 × 游客免注册直购与可恢复账号体系」。保留全部 v1.0 经典 4 大职场挑战剧本与 v2.0 活态角色、视听资产和分享工坊，并在 v2.1 完成 `HttpOnly` Cookie 游客免注册游玩/直购、游客原地注册升级、一次性轮换恢复码、待付单保护与 `alipay.trade.query` 服务端对账，以及 `390px` 手机端响应式打磨。

---

## 1. 快速启动与实时预览

- **本地项目路径**：`/Users/guhanbo/.gemini/antigravity/scratch/workplace-counterattack`
- **当前运行预览地址**（独立端口 `8801`，不与任何其他本地服务冲突）：
  - 游戏首页：`http://127.0.0.1:8801/`
  - 商店直达入口：`http://127.0.0.1:8801/?store=1`
  - 账号登录/注册/找回直达：`http://127.0.0.1:8801/?auth=login`
- **一键启动命令**（默认本地免费 `PAYMENT_ENV=mock` + `Demo AI` 引擎）：
  ```bash
  cd /Users/guhanbo/.gemini/antigravity/scratch/workplace-counterattack
  PORT=8801 python3 backend/server.py
  ```
- **运行全部 25 项自动化测试**：
  ```bash
  python3 tests/test_suite.py
  ```

---

## 2. 功能完成度分类清单（严格区分环境状态）

### A. 已完成并通过自动化（25/25）与实机浏览器（桌面 + 390px 手机）验证的功能
- **免注册游客开局与可选账号体系**：
  - 服务端签发 `HttpOnly; SameSite=Lax` Cookie (`wc_session`)，游客无需注册即可游玩、创建角色、对话并直购付费剧本。
  - 首页与商店内置清晰入口支持：**注册升级账号**（原地保留同一 `user_id`、角色、对话、订单与已购剧本）、**密码登录**（绝不静默合并无关游客数据）、**一次性轮换游客恢复码**（找回时立即吊销全部旧会话并作废旧恢复码）。
- **角色驱动首页 (`#screen-home`) 与沉浸式角色工坊 (`#screen-creator`)**：
  - 核心 CTA「创造你的专属对手」、自然语言速建（外观与 8 维性格严格解耦）、6 角色轮播与推荐人格、角色苏醒揭示动画（可跳过）、我的角色完整管理（继续对话/新对话/编辑/复制/分享卡/删除）。
- **开放式活态对话引擎 (`game_engine/living_engine.py`)**：
  - 无脚本回合推进，8 表情 × 5 动画性格 × 7 姿态 × 5 镜头 × 6 灯光 × 6 打字节奏 × 11 首原创循环 BGM + 25 个原创 SFX 实时联动，跨对话持久记忆与可视化关系演变。
- **社交分享工坊 (`#modal-living-share` & `#screen-result`)**：
  - 角色名片卡、关系演变报告、高能名场面、AI 对话漫画、脱敏角色挑战分享码 (`?import_char=...`) 与经典战报海报/金句卡/真可扫二维码。
- **安全支付闭环（本地 Mock 环境已全量实测）**：
  - 待付单复用防重、取消待付单、回跳服务端权威对账、验签防篡改、重复通知幂等、跨用户 `403` 越权隔离、退款回收权益；完整保留 4 大经典职场反杀剧本。

### B. 已完成代码架构与独立配置隔离、等待外部凭据/资质后即可实网联调的功能
- **支付宝官方沙箱 (`PAYMENT_ENV=sandbox`)**：独立读取 `.env` 中的 `ALIPAY_SANDBOX_*` 配置，支持官方沙箱网页收银台跳转、表单回调 RSA2 验签、`alipay.trade.query` 服务端查单对账与退款（**当前未填入沙箱密钥，未发生实网沙箱交易**）。
- **支付宝生产环境 (`PAYMENT_ENV=production`)**：独立读取 `ALIPAY_PROD_*` 配置，强制禁用一切 Mock 路径且绝不回退读取沙箱密钥（**未经明确授权，未启用生产收款与公网部署**）。
- **国产文本大模型 (`ai_module/providers.py`) & 图像生成 (`image_module/providers.py`)**：支持 Qwen / DeepSeek / GLM / Kimi 及百炼 `Qwen-Image-3.0` / `Wan2.7-Image`，未填密钥时透明运行 `demo` 引擎与原创预设立绘。

---

## 3. 完整交付文档索引
- 更新日志：[CHANGELOG.md](CHANGELOG.md)
- 25 项自动化测试与实机浏览器验收报告：[docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)
- 支付安全、身份认证与恢复架构报告：[docs/PAYMENT_SECURITY_REPORT.md](docs/PAYMENT_SECURITY_REPORT.md)
- 活态角色动画与情绪联动文档：[docs/CHARACTER_ANIMATION_AND_REACTION_SPEC.md](docs/CHARACTER_ANIMATION_AND_REACTION_SPEC.md)
- 动态对话与角色创建实测案例：[docs/DYNAMIC_CONVERSATION_EXAMPLES.md](docs/DYNAMIC_CONVERSATION_EXAMPLES.md)
- 视听素材署名与国产图像模型调研：[docs/ASSET_LICENSING.md](docs/ASSET_LICENSING.md)
- 官方支付宝 Vibe Pay 接入调研：[docs/VIBE_PAY_RESEARCH_REPORT.md](docs/VIBE_PAY_RESEARCH_REPORT.md)
- 国产大模型成本分析：[docs/AI_MODEL_COST_ANALYSIS.md](docs/AI_MODEL_COST_ANALYSIS.md)

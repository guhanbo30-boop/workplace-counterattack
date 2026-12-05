# 更新日志 (CHANGELOG)

## v2.1.0 — Guest Checkout, Cookie-First Auth, Rotating Recovery & 390px Mobile Polish (2026-12-05)

### 核心升级（保留全部 v2.0 活态角色、开放对话、视听资产、分享与经典挑战）
- **Cookie 优先游客免注册游玩与直购**：
  - 会话令牌迁移至服务端签发的 `HttpOnly; SameSite=Lax` Cookie (`wc_session`)，彻底移除前端 `localStorage` 中的令牌与恢复码明文存储，确保清除 Cookie 时身份边界清晰真实。
  - 游客与注册玩家均可在零前置注册状态下进入首页游玩、进入商店 (`/?store=1`) 购买付费剧本并开启收银台流程。
- **可选游戏账号体系（原地升级、独立重登、绝不盲目合并）**：
  - 新增 `POST /api/auth/register`、`POST /api/auth/login`、`POST /api/auth/logout` 及首页常驻账号状态栏与三合一账号弹窗（登录 / 注册并保留当前存档 / 找回游客档案，支持 `/?auth=login|register|recover` 直达）。
  - 密码采用 PBKDF2-HMAC-SHA256（200,000 次迭代 + 随机盐）存储并带登录防爆破限流；游客注册在原 `user_id` 上原地升级，完整继承既有角色、对话、订单与已购权益；登录独立账号绝不静默合并其他浏览器游客临时数据。
- **一次性轮换游客恢复码与会话吊销**：
  - 新增 `POST /api/auth/recovery-code/rotate` 与增强版 `POST /api/auth/recover`：仅在用户主动触发时生成 64-bit 熵恢复码并只展示一次（服务端仅存 HMAC 哈希）；使用恢复码找回时**原子吊销全部旧 `user_sessions` 并轮换作废旧恢复码**。
- **支付完整性与三环境严格隔离升级**：
  - 新增待付单保留/复用 (`reused_pending`)、显式取消待付单 (`POST /api/payments/orders/<no>/cancel`) 与支付回跳权威服务端对账 (`POST /api/payments/orders/<no>/reconcile`，支持 `/?payment_return=1&out_trade_no=...` 自动引导核验，绝不信任回跳参数直接解锁)。
  - `AlipayVibePayProvider` 新增独立 `ALIPAY_SANDBOX_*` / `ALIPAY_PROD_*` 密钥与网关隔离、RSA2 签名的 `alipay.trade.query` 查单与响应验签、以及 `application/x-www-form-urlencoded` 官方回调解析。
- **桌面端与 ~390px 移动端布局打磨与实机验证**：
  - 新增 `@media (max-width: 560px)` 移动端专项样式，修复顶部环境提示栏与角色卡片操作按钮在小屏的挤压问题；在真实浏览器完成 `1280×800` 与 `390×844` 全流程实测（`0` JS 报错、`0px` 横向溢出）。
- **自动化测试扩展至 25 项**：新增 `test_21`–`test_25`，25/25 全量通过。

## v2.0.0 — Living AI Characters & Immersive Interaction Upgrade (2026-12-03)

### 重大方向升级（以活态 AI 角色与开放式对话为核心体验）
- **全新角色驱动首页 (`#screen-home`)**：以 **「创造你的专属对手」** 为核心入口，内置自然语言一句话快速解析栏、6 角色动态立绘轮播、**继续上次对话**、**我的角色收藏 (My Characters)**、**5 套推荐虚构性格模板**、**近期高光动态**，并将原 4 大固定剧本保留为「可选经典挑战与教程关卡」。
- **沉浸式 AI 角色工坊 (`#screen-creator`) 与「角色苏醒」演出 (`#awakening-overlay`)**：
  - 支持中英文自然语言描述自动拆解为**严格解耦**的外观属性与 8 维连续性格滑块（自信、耐心、固执、幽默、共情、强势、妥协意愿、情绪敏感度），严禁以外貌推断性格。
  - 新增可随时跳过的「角色苏醒」动画仪式（剪影揭示、性格条动画、原创苏醒和弦、个性化开场白），绝不伪造实时 AI 生图进度。
- **国产图像生成架构 (`image_module/`)**：
  - 评估并实现阿里云百炼 **Qwen-Image-3.0 / Qwen-Image-Edit** 与 **通义万相 Wan2.7-Image** 参考图一致性适配层，明确按张计费并持久化本地缓存（绝不每次聊天重复生图）。
  - 无生图密钥时诚实回退至原创预设立绘系统并清晰标注。
- **8 态表情与新原创角色资产**：
  - 完成周明轩 **8/8 全套真实 AI 重绘一致性表情**（`neutral`, `confident`, `amused`, `annoyed`, `angry`, `surprised`, `embarrassed`, `defeated`）。
  - 新增 2 位原创商业级动漫角色原型：**苏婉晴 (`mentor_su`)** 与 **陆凯 (`founder_kai`)**，全角色扩展至 6 原型 × 8 表情。
- **完全开放式动态对话引擎 (`game_engine/living_engine.py`)**：
  - 移除脚本化回合推进，每次回应动态基于玩家真实消息、8 维性格、当前情绪、附带证据依据、持久记忆与关系演变实时计算。
  - 服务端校验 7 层联动表现：8 表情 × 5 动画性格 × 7 姿态 × 5 镜头 × 6 灯光 × 6 打字节奏 × 8 情感配乐态。
- **持久记忆与关系可视化**：
  - 非数字堆砌的可视化关系状态卡（如「仍然对你保持警惕」「开始认真听取你的意见」「你们之间的关系有所缓和」）、未解分歧标签、记忆事实列表、持久记忆开关与一键清空记忆。
- **我的角色收藏与完整生命周期管理**：支持继续对话、新对话、编辑外观/性格/立绘、复制、分享卡、删除与免费 5 角色位 + 付费扩容位。
- **8 态自适应情感音频 (`scripts/generate_audio_v2.py` + `frontend/js/audio.js`)**：
  - 新增 3 首原创情感循环配乐（`bgm_calm`, `bgm_suspicion`, `bgm_warm`）与 5 个细腻情感音效（`sfx_char_awaken`, `sfx_trust_up`, `sfx_suspicion`, `sfx_embarrassed`, `sfx_char_select`），加入 9.5 秒防抖冷却、1.35 秒平滑交叉淡化与 Web Audio 程序化过渡音。
- **全新个性化社交分享工坊 (`#modal-living-share`)**：
  - 新增 4 种本地 Canvas 高清导出：**角色名片卡**、**关系演变报告**、**高能名场面**、**零额外生图费用的 AI 对话漫画**。
  - 新增 **安全角色挑战分享码 (`?import_char=CH...`)**：服务端自动剥离原作者全部私密记忆、关系记录与历史对话，好友可一键复刻空白副本迎战。
- **商业化商品扩展 (`payment_module/catalog.py`)**：
  - 完整保留 v1.0 支付宝 Vibe Pay 安全架构与 5 个原商品，新增 4 个可配置虚拟商品试行价：定制 AI 立绘包 ×5、8 表情一致性包 ×1、角色收藏位 +5、深度自由对话 +50 轮。
- **自动化验证扩展**：测试套件由 12 项升级至 **20 项全量通过**（覆盖同句双性格对比、单角色多策略对比、跨对话持久记忆、脱敏分享码、扩容付费闭环与全部 v1.0 回归测试）。

## v1.0.0 — Initial Commercial-Grade MVP (2026-12-03)
- 4 大固定职场反杀剧本、服务端状态机、底牌证据卡、策略罗盘、高情商锦囊、8 首 BGM + 20 SFX、可复用 Alipay Vibe Pay 支付安全模块、战报海报/金句卡/四格漫画/长图导出与 12 项自动化测试。

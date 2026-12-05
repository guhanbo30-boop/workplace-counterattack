# 职场反杀局 | Workplace Counterattack (v2.0 — Living AI Characters)

> **PAYATHON 2026 — Vibe Pay 赛道参赛作品**  
> **核心理念升级**：从“固定关卡对话”全面跃迁为 **「活态 AI 角色创造 × 开放式动态博弈 × 情感视觉小说」**。玩家用自然语言创造独一无二的虚构职场角色，在无脚本开放对话中体验实时情绪、肢体演出、自适应情感配乐、长期记忆与关系演变；原有 4 大职场反杀剧本完整保留为「可选经典挑战与教程关卡」。

---

## 1. 快速启动与实时预览

- **本地项目路径**：`/Users/guhanbo/.gemini/antigravity/scratch/workplace-counterattack`
- **当前运行预览地址**（独立端口，不与 Codex 冲突）：`http://127.0.0.1:8799`
- **一键启动命令**：
  ```bash
  cd /Users/guhanbo/.gemini/antigravity/scratch/workplace-counterattack
  PORT=8799 python3 backend/server.py
  ```
- **运行全部 20 项自动化测试**：
  ```bash
  python3 tests/test_suite.py
  ```

---

## 2. 功能完成度分类清单（严格区分：已完成已测 / 已完成待外部密钥 / 规划中）

### A. 已完成并通过自动化实测的核心功能
- **角色驱动首页 (`#screen-home`)**：核心 CTA「创造你的专属对手」、一句话自然语言速建栏、6 角色轮播展示、继续上次对话、我的角色收藏 (`My Characters`)、5 套推荐性格模板、可选经典挑战关卡、近期高光动态。
- **沉浸式角色工坊 (`#screen-creator`) & 角色苏醒演出 (`#awakening-overlay`)**：自然语言解析（外观与 8 维性格严格解耦）、6 套高清原创立绘原型 × 8 表情实时预览、可跳过苏醒揭示仪式。
- **开放式活态对话引擎 (`game_engine/living_engine.py` + `#screen-chat`)**：无回合上限、无脚本推进，同一句话不同性格产生截然不同反应，同一角色面对不同策略（批评/证据/共情）呈现不同情绪与关系轨迹。
- **多维情绪演出与 8 态自适应配乐**：8 表情 × 5 动画性格 × 7 姿态 × 5 镜头 × 6 灯光 × 6 打字节奏 × 11 首原创 BGM（9.5s 防抖冷却 + 1.35s 交叉淡化 + Web Audio 程序化过渡音）+ 25 个原创 SFX。
- **角色持久记忆与关系可视化**：非数字堆砌的关系状态卡、未解分歧、长期记忆事实列表、跨对话记忆召回、记忆开关与一键清空。
- **社交分享工坊升级 (`#modal-living-share` & `#screen-result`)**：角色名片卡、关系演变报告、高能名场面、零额外生图费用的 AI 对话漫画、脱敏角色挑战分享码 (`?import_char=...`，自动剥离私密记忆与对话) + 原有挑战战报海报/3尺寸金句卡/对话长图 + 纯 JS 真可扫二维码。
- **完整保留的 v1.0 挑战模式与 Alipay Vibe Pay 安全支付模块 (`payment_module/`)**：4 大经典剧本、证据底牌、策略罗盘、高情商锦囊、严格环境隔离 (`mock`/`sandbox`/`production`)、验签防重放、越权隔离、退款回收，并新增角色位扩容/立绘额度/表情包/对话额度等可配置试行价商品。

### B. 已完成架构与接口适配、等待外部密钥/资质即可启用的功能
- **国产实时文本大模型 (`ai_module/providers.py`)**：支持 Qwen / DeepSeek / GLM / Kimi；填入对应 API Key 自动从透明标注的 `demo` 模式切换为 `live` 模式。
- **国产实时图像生成 (`image_module/providers.py`)**：支持阿里云百炼 `Qwen-Image-3.0` 与 `Wan2.7-Image` 参考图一致性多表情生成；填入 `DASHSCOPE_API_KEY` 自动启用，未配置时透明使用原创预设立绘系统。
- **支付宝 Vibe Pay 官方沙箱与生产收款 (`payment_module/providers/vibe_pay_provider.py`)**：填入官方 `APP_ID` 与 RSA2 密钥并将 `PAYMENT_ENV=sandbox` 或 `production` 即可切换（`production` 下强制关闭一切模拟接口）。

### C. 后续规划中 (Proposed / P2)
- 原创角色实时 AI 语音配音 (TTS)。
- 更多画风滤镜与其余 5 位预设角色的独立面部表情重绘（周明轩已 8/8 全套实绘完成，详见 [docs/ASSET_LICENSING.md](docs/ASSET_LICENSING.md)）。

---

## 3. 完整交付文档索引
- 更新日志：[CHANGELOG.md](CHANGELOG.md)
- 活态角色动画与情绪联动文档：[docs/CHARACTER_ANIMATION_AND_REACTION_SPEC.md](docs/CHARACTER_ANIMATION_AND_REACTION_SPEC.md)
- 动态对话与角色创建实测案例：[docs/DYNAMIC_CONVERSATION_EXAMPLES.md](docs/DYNAMIC_CONVERSATION_EXAMPLES.md)
- 视听素材署名与国产图像模型调研：[docs/ASSET_LICENSING.md](docs/ASSET_LICENSING.md)
- 官方支付宝 Vibe Pay 接入调研：[docs/VIBE_PAY_RESEARCH_REPORT.md](docs/VIBE_PAY_RESEARCH_REPORT.md)
- 支付安全架构与测试报告：[docs/PAYMENT_SECURITY_REPORT.md](docs/PAYMENT_SECURITY_REPORT.md)
- 国产大模型成本分析：[docs/AI_MODEL_COST_ANALYSIS.md](docs/AI_MODEL_COST_ANALYSIS.md)
- 20 项自动化测试验收结果：[docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)

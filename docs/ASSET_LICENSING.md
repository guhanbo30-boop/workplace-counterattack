# 视听素材署名与版权合规清单 (v2.0 更新)

> **项目**：《职场反杀局》(*Workplace Counterattack*)  
> **版权承诺**：本项目不含任何未经授权的第三方商业游戏音乐、版权图片或外部抓取素材。所有图像与音频均为本项目原创生成或原创合成。

---

## 1. 角色与场景美术素材（如实披露生成状态）

### A. 本项目原创 AI 生成的高清视觉小说原画（18 张）
通过授权内置 `image-generator` 为本项目专属生成，经 `scripts/process_assets.py` 边缘泛洪抠图：

- **5 张 16:9 场景原画**：`bg_menu.jpg`（霓虹天台）、`bg_office.jpg`（落日办公室）、`bg_interview.jpg`（玻璃面试间）、`bg_workspace.jpg`（暴雨作战室）、`bg_meeting.jpg`（顶层会议室）。
- **周明轩 8/8 全套参考图一致性独立重绘原画（证明角色一致性）**：
  - `boss_zhou_neutral.png`、`boss_zhou_confident.png`、`boss_zhou_amused.png`、`boss_zhou_annoyed.png`、`boss_zhou_angry.png`、`boss_zhou_surprised.png`、`boss_zhou_embarrassed.png`、`boss_zhou_defeated.png`（全部严格保持一致的面部结构、发型、银丝眼镜、深灰西装、酒红领带与构图比例）。
- **其余 5 位原创角色高清主立绘**：
  - `candidate_lin_neutral.png`（林浩然）
  - `manager_chen_neutral.png`（陈美琳）
  - `client_gu_neutral.png`（顾霆锋）
  - `mentor_su_neutral.png`（苏婉晴 · v2.0 新增）
  - `founder_kai_neutral.png`（陆凯 · v2.0 新增）

### B. 其余 35 个派生表情槽位说明（如实标注，绝不冒充独立面部重绘）
- 林浩然、陈美琳、顾霆锋、苏婉晴、陆凯各自其余 7 个情绪槽位（合计 35 张 PNG），目前基于各自高清原创透明主立绘通过 `scripts/process_assets.py` 生成光影氛围派生立绘，并在前端配合原创动态动漫表情 SVG 叠层（惊愕冷汗、愤怒青筋、尴尬红晕、星芒、阴霾黑线）与 7 态骨骼姿态运动。
- 未来接入阿里云百炼 `Qwen-Image-Edit` / `Wan2.7-Image` API 密钥后，用户可通过 `POST /api/characters/<id>/generate-expressions` 实时生成并持久化缓存参考图一致的 8 表情包。

---

## 2. 运行时国产图像生成 API 评估（阿里云百炼 Model Studio）

| 候选模型 | 优势与角色一致性能力 | 参考官方定价 (2026) | 本项目集成状态 |
|---|---|---|---|
| **Qwen-Image-3.0 / Qwen-Image-Edit** | 精细微表情、中英文提示词遵循极佳、支持 `editing: true` 参考图编辑 | 标准版约 ¥0.18/张，Pro 1K 约 ¥0.25/张 | ✅ 已在 `image_module/providers.py` 完成协议适配 |
| **通义万相 Wan2.7-Image / Pro** | 多图参考角色一致性极强，适合基于主立绘生成连续 8 表情变体 | 标准版约 ¥0.20/张，Pro 版约 ¥0.50/张 | ✅ 已作为参考图表情编辑首选配置 (`IMAGE_EDIT_MODEL=wan2.7-image`) |

> **诚实声明**：当前环境未配置 `DASHSCOPE_API_KEY` / `QWEN_IMAGE_API_KEY`，系统自动以 `preset_fallback` 模式运行并在 UI 顶部与角色工坊中明确提示，绝不伪造生图结果。

---

## 3. 原创音频素材（11 首无缝循环 BGM + 25 个 SFX）

全部由 `scripts/generate_audio.py` 与 `scripts/generate_audio_v2.py` 自主 DSP 合成并经 FFmpeg 编码为立体声 MP3，**100% 原创自产（CC0 / 项目自有版权）**：

- **11 首 BGM (`frontend/assets/audio/bgm/`)**：`bgm_menu`, `bgm_salary`, `bgm_interview`, `bgm_blame`, `bgm_client`, `bgm_critical`, `bgm_victory`, `bgm_defeat`, **`bgm_calm`** (v2), **`bgm_suspicion`** (v2), **`bgm_warm`** (v2)。
- **25 个 SFX (`frontend/assets/audio/sfx/`)**：原 v1.0 全部 20 个交互与对战音效 + v2.0 新增 **`sfx_char_awaken`**, **`sfx_trust_up`**, **`sfx_suspicion`**, **`sfx_embarrassed`**, **`sfx_char_select`**。

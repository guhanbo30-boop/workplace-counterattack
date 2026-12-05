# 活态角色演出、动态情绪联动与自适应音频设计文档 (v2.0)

> **项目**：《职场反杀局》(*Workplace Counterattack*) — Living AI Characters Upgrade  
> **前端核心实现**：`frontend/css/styles.css` · `frontend/js/living_ui.js` · `frontend/js/audio.js`  
> **服务端状态联动**：`game_engine/living_engine.py`

---

## 1. 服务端驱动的多维度情绪联动矩阵

每一次开放式对话提交后，服务端结合 **8 维性格参数**、**玩家真实发言语义**、**附带证据依据** 与 **当前关系状态** 生成并校验结构化反应包 (`reaction_json`)，前端同步编排 7 层演出：

| 典型情景 | 面部表情 (8态) | 姿态位移 (7态) | 镜头运镜 (5态) | 场景灯光 (6态) | 打字节奏 | 音乐情绪态 (8态) | 精准音效 |
|---|---|---|---|---|---|---|---|
| **产生怀疑与戒备** | `annoyed`（警惕不悦） | `step_back` / `lean_in` | `subtle_closer`（微推进） | `cool_suspicion`（冷蓝收束） | `slow_suspicious`（放慢） | `suspicion`（克制试探） | `sfx_suspicion` |
| **被铁证打个措手不及** | `surprised` / `embarrassed` | `flinch` / `step_back` | `closeup_evidence`（临时特写后回落） | `spotlight_surprise`（焦点聚光） | `hesitant`（停顿犹疑） | `breakthrough`（关键突破） | `sfx_emotion_shock` / `sfx_embarrassed` |
| **强势性格被尖锐批评** | `angry`（锋利动怒） | `tense`（前倾紧绷） | `tense_tight`（压迫拉近） | `crimson_anger`（深红张力） | `sharp_fast`（明快凌厉） | `conflict`（高压对峙） | `sfx_emotion_annoyed` |
| **幽默反讽化解冲突** | `amused`（兴味轻笑） | `relax` / `lean_in` | `normal` / `relax_wide` | `warm_trust` / `neutral` | `playful`（轻快跳脱） | `calm_discuss`（沉静深谈） | `sfx_emotion_smug` |
| **共情协商建立信任** | `confident` / `amused` | `relax`（姿态放松） | `relax_wide`（视野舒展） | `warm_trust`（暖金回暖） | `warm`（温润自然） | `friendly_resolution`（信任回暖） | `sfx_trust_up` |
| **情绪防线彻底瓦解** | `defeated`（防线瓦解） | `slump`（肩部下沉） | `normal` | `dim_defeat`（冷暗退潮） | `hesitant` | `ending`（余韵收束） | `sfx_breakdown` |

> **克制设计原则**：常规中性发言不强行播放夸张震屏或刺耳音效，通过细微的呼吸节奏、眼神光闪烁与缓慢的色温渐变营造沉浸感。

---

## 2. 五种差异化角色动画性格 (`animation_personality`)

不同性格的角色在待机与互动时拥有独立骨骼律动曲线（CSS `@keyframes` 分层驱动）：

1. `deliberate_exec`（沉稳高管节奏）：`5.2s` 深缓呼吸起伏，极小横向位移，沉着克制。
2. `impatient_manager`（锋利急躁节奏）：`2.9s` 紧凑微幅晃动与急促节奏，展现压迫感。
3. `restless_candidate`（灵动不安节奏）：`3.2s` 带有轻微左右偏转与重心切换，体现活跃与心虚感。
4. `sarcastic_wit`（慵懒毒舌节奏）：`4.4s` 轻幅度戏谑偏头律动，笑里藏锋。
5. `warm_mentor`（温润知性节奏）：`4.8s` 舒展流畅微浮，亲和力强。

同时叠加：
- **自然眨眼眼神光**：`.blink-shimmer` 每 `5.6s` 柔和掠过眼部区域。
- **说话律动**：打字机输出期间 `.speaking` 轻微同步律动，点击对话栏即刻完成并停止说话动作。
- **角色苏醒仪式 (`Character Awakening`)**：剪影发光 -> 灯光揭示 -> 6 维性格条动画填充 -> `sfx_char_awaken` 和弦 -> 个性化自我介绍，全程支持一键「跳过演出」。

---

## 3. 8 态自适应情感音频系统 (`frontend/js/audio.js`)

- **平滑交叉淡化**：情绪切歌使用 `1.35s` 线性渐变交叉淡化 (`linearRampToValueAtTime`)。
- **防抖冷却机制**：普通情绪切换具备 `9.5s` 冷却阈值，避免每说一句话都突兀换歌；仅 `conflict`、`breakthrough`、`friendly_resolution`、`ending` 四类高优先级转折允许即时平滑切入。
- **轻量化程序化过渡音**：切换情感音乐状态时，Web Audio API 现场合成柔和的暖调三和弦或低频试探脉冲作为声学桥接，无需额外下载过渡音频。
- **无障碍与偏好控制**：支持独立 BGM/SFX 音量滑块、全局静音（`localStorage` 持久化）、演出/打字机 4 档调速 (`0.75x / 1.0x / 1.5x / Instant`) 与 `Reduced Motion` 无障碍减弱动态模式。

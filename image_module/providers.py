"""
Concrete Chinese Image-Generation Providers:
1. DashScopeImageProvider — Alibaba Cloud Model Studio (Qwen-Image-3.0 / Qwen-Image-Edit & Wan2.7-Image)
   - Supports reference-based expression editing to preserve facial/clothing identity.
   - Saves generated portraits securely under server-controlled storage and NEVER regenerates per chat turn.
2. PresetPortraitProvider — High-craft preset anime character library with transparent status reporting.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from urllib.request import Request as UrlRequest, urlopen

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]

from backend.database import Database, utc_now
from .interfaces import EXPRESSION_PROMPTS_CN, ImageProvider, PortraitResult, SUPPORTED_EXPRESSIONS

BASE_DIR = Path(__file__).resolve().parent.parent


def _resolve_portrait_storage_dir() -> Path:
    explicit = os.environ.get("PORTRAIT_STORAGE_DIR", "").strip()
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env_db = os.environ.get("DATABASE_PATH", "").strip()
    if env_db:
        candidates.append(Path(env_db).parent / "generated_portraits")
    candidates.append(BASE_DIR / "data" / "generated_portraits")
    candidates.append(Path("/tmp/workplace_counterattack/generated_portraits"))
    for cand in candidates:
        try:
            cand.mkdir(parents=True, exist_ok=True)
            return cand
        except OSError:
            continue
    return Path("/tmp")


PORTRAIT_STORAGE_DIR = _resolve_portrait_storage_dir()


def _http_get_bytes(url: str, timeout: float = 45.0) -> bytes:
    if httpx is not None:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(url)
            if r.status_code == 200:
                return r.content
            return b""
    req = UrlRequest(url, method="GET")
    with urlopen(req, timeout=timeout) as resp:
        return resp.read() if getattr(resp, "status", 200) == 200 else b""


def _http_post_json(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: float = 60.0) -> Dict[str, Any]:
    if httpx is not None:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            return resp.json()
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = UrlRequest(url, data=raw, headers=headers, method="POST")
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

PRESET_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "boss_zhou": {
        "id": "boss_zhou",
        "label": "精英高管 · 周明轩原型",
        "style": "现代都市视觉小说风",
        "prefix": "/assets/characters/boss_zhou",
        "default_bg": "/assets/backgrounds/bg_office.jpg",
    },
    "candidate_lin": {
        "id": "candidate_lin",
        "label": "潮流黑话 · 林浩然原型",
        "style": "明亮科技都市风",
        "prefix": "/assets/characters/candidate_lin",
        "default_bg": "/assets/backgrounds/bg_interview.jpg",
    },
    "manager_chen": {
        "id": "manager_chen",
        "label": "冷峻主管 · 陈美琳原型",
        "style": "悬疑职场精英风",
        "prefix": "/assets/characters/manager_chen",
        "default_bg": "/assets/backgrounds/bg_workspace.jpg",
    },
    "client_gu": {
        "id": "client_gu",
        "label": "浮夸甲方 · 顾霆锋原型",
        "style": "戏剧华丽霸总风",
        "prefix": "/assets/characters/client_gu",
        "default_bg": "/assets/backgrounds/bg_meeting.jpg",
    },
    "mentor_su": {
        "id": "mentor_su",
        "label": "知性总监 · 苏婉晴原型",
        "style": "温润轻熟都市风",
        "prefix": "/assets/characters/mentor_su",
        "default_bg": "/assets/backgrounds/bg_interview.jpg",
    },
    "founder_kai": {
        "id": "founder_kai",
        "label": "极客创始人 · 陆凯原型",
        "style": "新锐极客赛博风",
        "prefix": "/assets/characters/founder_kai",
        "default_bg": "/assets/backgrounds/bg_workspace.jpg",
    },
}


def build_appearance_prompt(appearance: Dict[str, Any], expression: str = "neutral") -> str:
    art_style = appearance.get("art_style") or "现代商业日系动漫视觉小说立绘风格，干净清晰线条与高级赛璐璐光影"
    age = appearance.get("age_appearance") or "30岁左右"
    hair = appearance.get("hairstyle") or "利落短发"
    hair_color = appearance.get("hair_color") or "深黑色"
    clothing = appearance.get("clothing") or "剪裁考究的现代职场正装"
    accessories = appearance.get("accessories") or "简洁配饰"
    expr_desc = EXPRESSION_PROMPTS_CN.get(expression, EXPRESSION_PROMPTS_CN["neutral"])
    return (
        f"{art_style}。半身正面微侧人物立绘（虚构原创职场角色），年龄外观：{age}，"
        f"发型：{hair}，发色：{hair_color}，服装：{clothing}，配饰：{accessories}。"
        f"当前面部神态：{expr_desc}。纯白干净背景(#FFFFFF)，无文字、无水印、无边框，人物居中清晰。"
    )


class DashScopeImageProvider(ImageProvider):
    """
    Alibaba Cloud Model Studio (DashScope) provider supporting Qwen-Image & Tongyi Wanxiang (Wan2.7).
    Only executes real API calls when DASHSCOPE_API_KEY or QWEN_IMAGE_API_KEY is explicitly configured.
    """

    MULTIMODAL_GEN_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
    IMAGE_EDIT_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/image2image/image-synthesis"

    def __init__(self, db: Database):
        self.db = db
        self.api_key = (
            os.environ.get("QWEN_IMAGE_API_KEY", "").strip()
            or os.environ.get("DASHSCOPE_API_KEY", "").strip()
        )
        self.model = os.environ.get("IMAGE_GEN_MODEL", "qwen-image-3.0").strip() or "qwen-image-3.0"
        self.edit_model = os.environ.get("IMAGE_EDIT_MODEL", "wan2.7-image").strip() or "wan2.7-image"
        self.cost_per_image_cny = float(os.environ.get("IMAGE_COST_PER_GEN_CNY", "0.20"))
        self.daily_budget_cny = float(os.environ.get("AI_DAILY_BUDGET_CNY", "20.0"))

    @property
    def provider_id(self) -> str:
        return "dashscope_qwen_wanx"

    @property
    def is_live_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("your_"))

    def get_status(self) -> Dict[str, Any]:
        if self.is_live_configured:
            return {
                "provider": self.provider_id,
                "mode": "live",
                "model": self.model,
                "edit_model": self.edit_model,
                "cost_per_image_cny": self.cost_per_image_cny,
                "supports_reference_editing": True,
                "notice": f"已接入阿里云百炼实时图像生成：{self.model} / 一致性编辑：{self.edit_model}",
            }
        return {
            "provider": "preset_studio",
            "mode": "preset_fallback",
            "model": "original-preset-cast-v2",
            "edit_model": None,
            "cost_per_image_cny": 0.0,
            "supports_reference_editing": False,
            "notice": "未配置阿里云百炼 Qwen-Image / 通义万相 API 密钥：当前采用原创预设角色立绘系统，绝不伪造实时 AI 生图。",
        }

    def _download_and_save(self, img_url: str, dest: Path) -> bool:
        dest.parent.mkdir(parents=True, exist_ok=True)
        content = _http_get_bytes(img_url, timeout=45.0)
        if len(content) > 4096:
            dest.write_bytes(content)
            return True
        return False

    def _log_image_cost(self, user_id: str, model: str, cost_cny: float, latency_ms: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_usage_logs (id, user_id, provider, model, prompt_tokens, completion_tokens, estimated_cost_cny, latency_ms, created_at)
                VALUES (?, ?, 'dashscope_image', ?, 0, 0, ?, ?, ?)
                """,
                (f"img_{secrets.token_hex(8)}", user_id, model, cost_cny, latency_ms, utc_now()),
            )

    def generate_character_portrait(
        self,
        *,
        user_id: str,
        character_id: str,
        appearance: Dict[str, Any],
        nickname: str,
    ) -> PortraitResult:
        if not self.is_live_configured:
            return PresetPortraitProvider().generate_character_portrait(
                user_id=user_id, character_id=character_id, appearance=appearance, nickname=nickname
            )

        prompt = build_appearance_prompt(appearance, "neutral")
        t0 = time.monotonic()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "input": {"messages": [{"role": "user", "content": [{"text": prompt}]}]},
            "parameters": {"size": "1024*1360", "watermark": False},
        }
        try:
            body = _http_post_json(self.MULTIMODAL_GEN_URL, headers, payload, timeout=60.0)
            # Extract image URL from DashScope multimodal response structure
            choices = body.get("output", {}).get("choices", [])
            img_url = ""
            if choices:
                for item in choices[0].get("message", {}).get("content", []):
                    if isinstance(item, dict) and item.get("image"):
                        img_url = item["image"]
                        break
            if not img_url:
                raise RuntimeError("DashScope returned no image URL.")

            dest = PORTRAIT_STORAGE_DIR / user_id / character_id / "neutral.png"
            if not self._download_and_save(img_url, dest):
                raise RuntimeError("Failed to persist generated portrait image.")

            latency_ms = int((time.monotonic() - t0) * 1000)
            self._log_image_cost(user_id, self.model, self.cost_per_image_cny, latency_ms)

            served_url = f"/api/portraits/{character_id}/neutral.png"
            # Reuse saved master portrait across expressions until expression pack is generated
            expr_urls = {expr: served_url for expr in SUPPORTED_EXPRESSIONS}
            return PortraitResult(
                success=True,
                provider=self.provider_id,
                model=self.model,
                is_live_generated=True,
                master_portrait_url=served_url,
                expression_urls=expr_urls,
                estimated_cost_cny=self.cost_per_image_cny,
                notice=f"已通过阿里云百炼 {self.model} 实时生成原创角色主立绘并持久化缓存。",
                pending_expressions=[e for e in SUPPORTED_EXPRESSIONS if e != "neutral"],
            )
        except Exception as exc:
            # Explicit failure reporting + transparent fallback to preset (never claim it succeeded!)
            fallback = PresetPortraitProvider().generate_character_portrait(
                user_id=user_id, character_id=character_id, appearance=appearance, nickname=nickname
            )
            fallback.notice = f"实时图像生成调用失败（{exc}），已透明回退至原创预设立绘系统。"
            return fallback

    def generate_expression_pack(
        self,
        *,
        user_id: str,
        character_id: str,
        master_portrait_path: str,
        appearance: Dict[str, Any],
        expressions: Optional[List[str]] = None,
    ) -> PortraitResult:
        if not self.is_live_configured:
            return PresetPortraitProvider().generate_expression_pack(
                user_id=user_id,
                character_id=character_id,
                master_portrait_path=master_portrait_path,
                appearance=appearance,
                expressions=expressions,
            )

        target_exprs = expressions or [e for e in SUPPORTED_EXPRESSIONS if e != "neutral"]
        src_file = PORTRAIT_STORAGE_DIR / user_id / character_id / "neutral.png"
        if not src_file.is_file():
            return PresetPortraitProvider().generate_expression_pack(
                user_id=user_id,
                character_id=character_id,
                master_portrait_path=master_portrait_path,
                appearance=appearance,
                expressions=target_exprs,
            )

        b64_ref = "data:image/png;base64," + base64.b64encode(src_file.read_bytes()).decode("ascii")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        expr_urls: Dict[str, str] = {"neutral": f"/api/portraits/{character_id}/neutral.png"}
        generated_count = 0
        pending: List[str] = []

        for expr in target_exprs:
            edit_prompt = (
                f"严格保持参考图中人物的面部结构、发型、发色、服装、配饰、构图和纯白背景完全一致，"
                f"仅将面部表情与神态调整为：{EXPRESSION_PROMPTS_CN.get(expr, expr)}。"
            )
            payload = {
                "model": self.edit_model,
                "input": {
                    "messages": [
                        {
                            "role": "user",
                            "content": [{"image": b64_ref}, {"text": edit_prompt}],
                        }
                    ]
                },
                "parameters": {"editing": True, "watermark": False},
            }
            try:
                t0 = time.monotonic()
                body = _http_post_json(self.MULTIMODAL_GEN_URL, headers, payload, timeout=60.0)
                img_url = ""
                choices = body.get("output", {}).get("choices", [])
                if choices:
                    for item in choices[0].get("message", {}).get("content", []):
                        if isinstance(item, dict) and item.get("image"):
                            img_url = item["image"]
                            break
                dest = PORTRAIT_STORAGE_DIR / user_id / character_id / f"{expr}.png"
                if img_url and self._download_and_save(img_url, dest):
                    expr_urls[expr] = f"/api/portraits/{character_id}/{expr}.png"
                    generated_count += 1
                    self._log_image_cost(
                        user_id, self.edit_model, self.cost_per_image_cny, int((time.monotonic() - t0) * 1000)
                    )
                else:
                    expr_urls[expr] = expr_urls["neutral"]
                    pending.append(expr)
            except Exception:
                expr_urls[expr] = expr_urls["neutral"]
                pending.append(expr)

        return PortraitResult(
            success=generated_count > 0,
            provider=self.provider_id,
            model=self.edit_model,
            is_live_generated=generated_count > 0,
            master_portrait_url=expr_urls["neutral"],
            expression_urls=expr_urls,
            estimated_cost_cny=round(generated_count * self.cost_per_image_cny, 3),
            notice=f"基于参考主立绘完成 {generated_count}/{len(target_exprs)} 张一致性表情生成。",
            pending_expressions=pending,
        )


class PresetPortraitProvider(ImageProvider):
    @property
    def provider_id(self) -> str:
        return "preset_studio"

    @property
    def is_live_configured(self) -> bool:
        return False

    def get_status(self) -> Dict[str, Any]:
        return {
            "provider": self.provider_id,
            "mode": "preset_fallback",
            "model": "original-preset-cast-v2",
            "edit_model": None,
            "cost_per_image_cny": 0.0,
            "supports_reference_editing": False,
            "notice": "未配置阿里云百炼 Qwen-Image / 通义万相 API 密钥：当前采用原创预设角色立绘系统（已如实标注，非实时 AI 生图）。",
        }

    def generate_character_portrait(
        self,
        *,
        user_id: str,
        character_id: str,
        appearance: Dict[str, Any],
        nickname: str,
    ) -> PortraitResult:
        tpl_id = str(appearance.get("portrait_template") or "boss_zhou")
        if tpl_id not in PRESET_TEMPLATES:
            tpl_id = "boss_zhou"
        prefix = PRESET_TEMPLATES[tpl_id]["prefix"]
        expr_urls = {expr: f"{prefix}_{expr}.png" for expr in SUPPORTED_EXPRESSIONS}
        return PortraitResult(
            success=True,
            provider=self.provider_id,
            model=f"preset:{tpl_id}",
            is_live_generated=False,
            master_portrait_url=expr_urls["neutral"],
            expression_urls=expr_urls,
            estimated_cost_cny=0.0,
            notice="当前使用原创预设角色立绘库（未配置阿里云百炼图像 API 密钥，未进行实时云端生图）。",
            pending_expressions=[],
        )

    def generate_expression_pack(
        self,
        *,
        user_id: str,
        character_id: str,
        master_portrait_path: str,
        appearance: Dict[str, Any],
        expressions: Optional[List[str]] = None,
    ) -> PortraitResult:
        return self.generate_character_portrait(
            user_id=user_id, character_id=character_id, appearance=appearance, nickname=""
        )


def build_image_provider(db: Database) -> ImageProvider:
    ds = DashScopeImageProvider(db)
    if ds.is_live_configured:
        return ds
    return PresetPortraitProvider()

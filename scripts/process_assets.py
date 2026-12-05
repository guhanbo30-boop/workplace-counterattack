#!/usr/bin/env python3
"""
v2.0 Asset Processing Pipeline for 《职场反杀局》 (Workplace Counterattack)
- Extracts ALL AI-generated character sprites via border-seeded flood-fill alpha matting.
- Now includes FULL 8/8 genuine AI-redrawn facial expressions for Zhou Mingxuan
  (neutral, confident, amused, annoyed, angry, surprised, embarrassed, defeated)
  plus 2 brand-new original preset cast archetypes (mentor_su, founder_kai)!
- Generates cohesive expression-graded transparent PNG variants for remaining slots
  (honestly documented in docs/ASSET_LICENSING.md) AND keeps `shocked.png` alias for v1.0 compatibility.
"""

from collections import deque
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ARTIFACT_DIR = Path("/Users/guhanbo/.gemini/antigravity/brain/ba9bb693-fb0d-4dc2-b20e-03df3c46f6cf")
PROJECT_DIR = Path("/Users/guhanbo/.gemini/antigravity/scratch/workplace-counterattack")
BG_OUT = PROJECT_DIR / "frontend" / "assets" / "backgrounds"
CHAR_OUT = PROJECT_DIR / "frontend" / "assets" / "characters"
BG_OUT.mkdir(parents=True, exist_ok=True)
CHAR_OUT.mkdir(parents=True, exist_ok=True)

BACKGROUNDS = {
    "bg_menu.jpg": "bg_menu_1796228684762.jpg",
    "bg_office.jpg": "bg_office_1796228699082.jpg",
    "bg_interview.jpg": "bg_interview_1796228703340.jpg",
    "bg_workspace.jpg": "bg_workspace_1796228740316.jpg",
    "bg_meeting.jpg": "bg_meeting_1796228712481.jpg",
}

RAW_CHARACTERS = {
    "boss_zhou": {
        "neutral": "boss_zhou_neutral_raw_1796228772192.jpg",
        "confident": "boss_zhou_confident_1796228887903.jpg",
        "amused": "boss_zhou_amused_1796305416823.jpg",
        "annoyed": "boss_zhou_annoyed_1796305418296.jpg",
        "angry": "boss_zhou_angry_1796305309695.jpg",
        "surprised": "boss_zhou_surprised_1796305309787.jpg",
        "embarrassed": "boss_zhou_embarrassed_1796305417439.jpg",
        "defeated": "boss_zhou_defeated_1796305316483.jpg",
    },
    "candidate_lin": {
        "neutral": "candidate_lin_neutral_raw_1796228796695.jpg",
    },
    "manager_chen": {
        "neutral": "manager_chen_neutral_raw_1796228695529.jpg",
    },
    "client_gu": {
        "neutral": "client_gu_neutral_raw_v2_1796228759358.jpg",
    },
    "mentor_su": {
        "neutral": "mentor_su_neutral_1796305313611.jpg",
    },
    "founder_kai": {
        "neutral": "founder_kai_neutral_1796305325403.jpg",
    },
}

ALL_EXPRESSIONS = [
    "neutral",
    "confident",
    "amused",
    "annoyed",
    "angry",
    "surprised",
    "embarrassed",
    "defeated",
]


def extract_sprite_rgba(src_path: Path, max_height: int = 960) -> Image.Image:
    img = Image.open(src_path).convert("RGBA")
    if img.height > max_height:
        ratio = max_height / img.height
        img = img.resize((int(img.width * ratio), max_height), Image.Resampling.LANCZOS)

    w, h = img.size
    pix = img.load()
    visited = bytearray(w * h)
    bg_mask = bytearray(w * h)

    def is_white_bg(r, g, b):
        return r >= 232 and g >= 232 and b >= 232 and (max(r, g, b) - min(r, g, b)) <= 18

    q = deque()
    for x in range(w):
        for y in (0, 1, h - 1):
            idx = y * w + x
            if not visited[idx]:
                r, g, b, _ = pix[x, y]
                if is_white_bg(r, g, b):
                    visited[idx] = 1
                    bg_mask[idx] = 1
                    q.append((x, y))
    for y in range(h):
        for x in (0, 1, w - 1, w - 2):
            idx = y * w + x
            if not visited[idx]:
                r, g, b, _ = pix[x, y]
                if is_white_bg(r, g, b):
                    visited[idx] = 1
                    bg_mask[idx] = 1
                    q.append((x, y))

    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                nidx = ny * w + nx
                if not visited[nidx]:
                    r, g, b, _ = pix[nx, ny]
                    if is_white_bg(r, g, b):
                        visited[nidx] = 1
                        bg_mask[nidx] = 1
                        q.append((nx, ny))

    alpha = Image.new("L", (w, h), 255)
    apix = alpha.load()
    for y in range(h):
        row_off = y * w
        for x in range(w):
            if bg_mask[row_off + x]:
                apix[x, y] = 0

    for y in range(1, h - 1):
        row_off = y * w
        for x in range(1, w - 1):
            if not bg_mask[row_off + x]:
                if (
                    bg_mask[row_off + x - 1]
                    or bg_mask[row_off + x + 1]
                    or bg_mask[(y - 1) * w + x]
                    or bg_mask[(y + 1) * w + x]
                ):
                    r, g, b, _ = pix[x, y]
                    lum = (r + g + b) / 3.0
                    if lum > 205 and (max(r, g, b) - min(r, g, b)) < 22:
                        apix[x, y] = int(max(0, min(255, (242 - lum) * 6.5)))

    alpha = alpha.filter(ImageFilter.GaussianBlur(radius=0.5))
    img.putalpha(alpha)

    bbox = img.getbbox()
    if bbox:
        left, top, right, bottom = bbox
        img = img.crop((max(0, left - 18), max(0, top - 18), min(w, right + 18), bottom))
    return img


def make_expression_variant(base_rgba: Image.Image, expr: str) -> Image.Image:
    img = base_rgba.copy()
    w, h = img.size
    rgb = img.convert("RGB")
    alpha = img.split()[3]

    if expr == "confident":
        rgb = ImageEnhance.Contrast(rgb).enhance(1.07)
        rgb = ImageEnhance.Color(rgb).enhance(1.09)
        rgb = Image.blend(rgb, Image.new("RGB", (w, h), (255, 226, 168)), 0.05)
    elif expr == "amused":
        rgb = ImageEnhance.Brightness(rgb).enhance(1.04)
        rgb = ImageEnhance.Color(rgb).enhance(1.11)
        rgb = Image.blend(rgb, Image.new("RGB", (w, h), (255, 215, 228)), 0.05)
    elif expr == "annoyed":
        rgb = ImageEnhance.Contrast(rgb).enhance(1.11)
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for y in range(int(h * 0.36)):
            a = int(38 * (1.0 - y / (h * 0.36)))
            draw.line([(0, y), (w, y)], fill=(95, 22, 48, a))
        out = Image.alpha_composite(Image.merge("RGBA", (*rgb.split(), alpha)), overlay)
        out.putalpha(alpha)
        return out
    elif expr == "angry":
        rgb = ImageEnhance.Contrast(rgb).enhance(1.18)
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for y in range(int(h * 0.45)):
            a = int(64 * (1.0 - y / (h * 0.45)))
            draw.line([(0, y), (w, y)], fill=(165, 16, 32, a))
        out = Image.alpha_composite(Image.merge("RGBA", (*rgb.split(), alpha)), overlay)
        out.putalpha(alpha)
        return out
    elif expr == "surprised":
        rgb = ImageEnhance.Brightness(rgb).enhance(1.06)
        rgb = ImageEnhance.Color(rgb).enhance(0.86)
        rgb = Image.blend(rgb, Image.new("RGB", (w, h), (188, 222, 255)), 0.13)
    elif expr == "embarrassed":
        rgb = ImageEnhance.Brightness(rgb).enhance(1.03)
        rgb = Image.blend(rgb, Image.new("RGB", (w, h), (255, 185, 200)), 0.09)
    elif expr == "defeated":
        rgb = ImageEnhance.Color(rgb).enhance(0.62)
        rgb = ImageEnhance.Brightness(rgb).enhance(0.88)
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for y in range(int(h * 0.48)):
            a = int(110 * (1.0 - y / (h * 0.48)))
            draw.line([(0, y), (w, y)], fill=(15, 22, 48, a))
        out = Image.alpha_composite(Image.merge("RGBA", (*rgb.split(), alpha)), overlay)
        out.putalpha(alpha)
        return out

    return Image.merge("RGBA", (*rgb.split(), alpha))


def process_all():
    for char_id, raw_map in RAW_CHARACTERS.items():
        extracted = {}
        for expr, fname in raw_map.items():
            rgba = extract_sprite_rgba(ARTIFACT_DIR / fname, max_height=960)
            extracted[expr] = rgba
            out_path = CHAR_OUT / f"{char_id}_{expr}.png"
            rgba.save(out_path, "PNG", optimize=True)
            print(f"[AI-ORIGINAL] {out_path.name} ({rgba.size[0]}x{rgba.size[1]})")

        base_neutral = extracted["neutral"]
        for expr in ALL_EXPRESSIONS:
            if expr not in extracted:
                variant = make_expression_variant(base_neutral, expr)
                out_path = CHAR_OUT / f"{char_id}_{expr}.png"
                variant.save(out_path, "PNG", optimize=True)
                extracted[expr] = variant
                print(f"[DERIVED]     {out_path.name}")

        # Keep shocked.png synced with surprised.png for v1.0 Challenge Mode backward compatibility
        extracted["surprised"].save(CHAR_OUT / f"{char_id}_shocked.png", "PNG", optimize=True)


if __name__ == "__main__":
    process_all()
    print("v2.0 Character sprite library complete (6 archetypes x 8 expressions + shocked alias)!")

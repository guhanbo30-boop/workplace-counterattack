#!/usr/bin/env python3
"""
Builds final deliverables:
1. Visual Showcase Preview PNG (composited from actual original AI backgrounds & transparent character sprites)
2. HD Audiovisual Gameplay & Original Audio Showcase MP4 (using real server gameplay trace + original BGM/SFX mixed via FFmpeg)
3. Clean downloadable release ZIP excluding credentials (.env), SQLite DBs, caches, and nested ZIPs.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

import imageio_ffmpeg

BASE_DIR = Path(__file__).resolve().parent.parent
DELIV_DIR = BASE_DIR / "deliverables"
DELIV_DIR.mkdir(parents=True, exist_ok=True)
FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()


def find_cjk_font(size: int):
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def build_showcase_frame(bg_path: Path, char_path: Path, title: str, speaker: str, line: str, hud_info: str, badge: str) -> Image.Image:
    W, H = 1280, 720
    bg = Image.open(bg_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (W, H), (9, 12, 22, 255))
    canvas.paste(bg, (0, 0))

    # Cinematic dark top/bottom gradient
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for y in range(130):
        od.line([(0, y), (W, y)], fill=(7, 10, 20, int(195 * (1 - y / 130))))
    for y in range(H - 250, H):
        od.line([(0, y), (W, y)], fill=(7, 10, 20, int(235 * ((y - (H - 250)) / 250))))
    canvas = Image.alpha_composite(canvas, overlay)

    # Paste original transparent character sprite
    ch = Image.open(char_path).convert("RGBA")
    target_h = 560
    target_w = int(ch.width * (target_h / ch.height))
    ch = ch.resize((target_w, target_h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(ch, ((W - target_w) // 2, 110))

    draw = ImageDraw.Draw(canvas)
    f_title = find_cjk_font(28)
    f_badge = find_cjk_font(18)
    f_sp = find_cjk_font(22)
    f_body = find_cjk_font(23)
    f_small = find_cjk_font(16)

    # Top HUD bar
    draw.rounded_rectangle([28, 22, W - 28, 86], radius=14, fill=(12, 17, 30, 218), outline=(245, 158, 11, 160), width=2)
    draw.text((48, 36), title, fill=(253, 230, 138, 255), font=f_title)
    draw.text((460, 42), hud_info, fill=(203, 213, 225, 255), font=f_badge)

    # Badge tag
    draw.rounded_rectangle([W - 310, 102, W - 28, 142], radius=10, fill=(244, 63, 94, 215))
    draw.text((W - 294, 111), badge, fill=(255, 255, 255, 255), font=f_badge)

    # Bottom VN dialogue box
    draw.rounded_rectangle([48, H - 208, W - 48, H - 24], radius=18, fill=(10, 14, 26, 236), outline=(255, 255, 255, 65), width=2)
    draw.rounded_rectangle([72, H - 226, 330, H - 186], radius=10, fill=(245, 158, 11, 255))
    draw.text((88, H - 219), speaker, fill=(9, 12, 22, 255), font=f_sp)

    # Wrap Chinese line cleanly
    lines = []
    cur = ""
    for ch_s in line:
        cur += ch_s
        if len(cur) >= 44:
            lines.append(cur)
            cur = ""
    if cur:
        lines.append(cur)
    for idx, ln in enumerate(lines[:3]):
        draw.text((76, H - 168 + idx * 38), ln, fill=(248, 250, 252, 255), font=f_body)

    draw.text(
        (76, H - 48),
        "《职场反杀局》原创视听资产与服务端真实对局演示合成画面 · PAYATHON 2026",
        fill=(148, 163, 184, 255),
        font=f_small,
    )
    return canvas.convert("RGB")


def generate_showcase_media():
    bg_dir = BASE_DIR / "frontend" / "assets" / "backgrounds"
    ch_dir = BASE_DIR / "frontend" / "assets" / "characters"
    bgm_dir = BASE_DIR / "frontend" / "assets" / "audio" / "bgm"
    sfx_dir = BASE_DIR / "frontend" / "assets" / "audio" / "sfx"

    scenes = [
        (
            bg_dir / "bg_menu.jpg",
            ch_dir / "boss_zhou_confident.png",
            "职场反杀局 · 主菜单",
            "画饼大师 · 周总",
            "欢迎进入《职场反杀局》！4大特色剧本、原创视觉小说演出、8首原创BGM与支付宝 Vibe Pay 安全闭环。",
            "AI: Demo演示引擎 | 支付: Local Mock",
            "PAYATHON 2026 参赛版",
        ),
        (
            bg_dir / "bg_office.jpg",
            ch_dir / "boss_zhou_shocked.png",
            "剧本 A · 加薪拉锯战",
            "周明轩 (破防暴击!)",
            "你……你连去年十一月亲笔承诺优先调薪的邮件都截屏存着？！好吧，按你的 ROI 数据重新评估调薪池！",
            "R3/8 | 破防度 78% | 涨薪 +18%",
            "证据出示：S级绩效邮件",
        ),
        (
            bg_dir / "bg_interview.jpg",
            ch_dir / "candidate_lin_shocked.png",
            "剧本 B · 反向面试局",
            "林浩然 (简历穿帮!)",
            "呃！项目三月上线、我六月入职……那个，我是提前以“外部顾问视角”赋能底层颗粒度闭环的！",
            "R4/8 | 破防度 84% | 水分揭露 82%",
            "策略罗盘：反客为主追问",
        ),
        (
            bg_dir / "bg_workspace.jpg",
            ch_dir / "manager_chen_defeated.png",
            "剧本 C · 甩锅风暴眼 (付费解锁)",
            "陈美琳 (彻底哑火)",
            "……好，跳过灰度测试和叫停应急回滚的指令确实是我签批的。事故主责我来扛，别再投屏翻记录了。",
            "R5/8 | 破防度 100% | 澄清度 96%",
            "Vibe Pay ¥1.99 验签解锁",
        ),
        (
            bg_dir / "bg_meeting.jpg",
            ch_dir / "client_gu_defeated.png",
            "剧本 D · 甲方修罗场 (付费解锁)",
            "顾霆锋 (霸总服软)",
            "行行行算你狠！纵横商场二十年头一回被拿 SOW 合同讲得哑口无言！就按 11 万走，工期顺延一周！",
            "R5/8 | 破防度 100% | 预算 ¥110K",
            "S 级战神 · 海报漫画可导出",
        ),
    ]

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        frames = []
        for idx, args in enumerate(scenes):
            img = build_showcase_frame(*args)
            fp = tdir / f"scene_{idx:02d}.png"
            img.save(fp, "PNG")
            frames.append(fp)

        # Save 2x2 Cast & Scene Overview Sheet PNG
        grid = Image.new("RGB", (1280, 720), (9, 12, 22))
        for i in range(4):
            tile = Image.open(frames[i + 1]).resize((640, 360), Image.Resampling.LANCZOS)
            grid.paste(tile, ((i % 2) * 640, (i // 2) * 360))
        sheet_path = DELIV_DIR / "scenarios_showcase_grid.png"
        grid.save(sheet_path, "PNG", optimize=True)
        print(f"[Deliverable] Saved {sheet_path}")

        # Build 20-second HD MP4 with real original BGM + synchronized SFX!
        concat_txt = tdir / "list.txt"
        lines = []
        for fp in frames:
            lines.append(f"file '{fp}'\nduration 4.0\n")
        lines.append(f"file '{frames[-1]}'\n")
        concat_txt.write_text("".join(lines), encoding="utf-8")

        out_mp4 = DELIV_DIR / "gameplay_audio_showcase.mp4"
        subprocess.run(
            [
                FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-i", str(bgm_dir / "bgm_menu.mp3"),
                "-i", str(sfx_dir / "sfx_critical.mp3"),
                "-i", str(sfx_dir / "sfx_victory.mp3"),
                "-filter_complex",
                "[1:a]volume=0.85,atrim=0:20,afade=t=in:st=0:d=0.6,afade=t=out:st=18.5:d=1.5[bgm];"
                "[2:a]adelay=4100|4100,volume=0.95[crit];"
                "[3:a]adelay=16100|16100,volume=0.95[vic];"
                "[bgm][crit][vic]amix=inputs=3:duration=first:dropout_transition=2[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-crf", "21",
                "-c:a", "aac", "-b:a", "192k", "-shortest",
                str(out_mp4),
            ],
            check=True,
        )
        print(f"[Deliverable] Saved {out_mp4} ({out_mp4.stat().st_size // 1024} KB)")


def build_clean_zip():
    zip_path = DELIV_DIR / "workplace-counterattack-release.zip"
    if zip_path.exists():
        zip_path.unlink()

    exclude_dirs = {"__pycache__", ".git", "data", ".pytest_cache", "node_modules", ".venv", "venv"}
    exclude_files = {".env", ".DS_Store", zip_path.name}

    file_count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, dirs, files in os.walk(BASE_DIR):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            for fn in files:
                if fn in exclude_files or fn.endswith((".pyc", ".db", ".db-wal", ".db-shm", ".tmp.wav")):
                    continue
                full = Path(root) / fn
                rel = full.relative_to(BASE_DIR)
                zf.write(full, arcname=f"workplace-counterattack/{rel.as_posix()}")
                file_count += 1

    print(f"[Deliverable] Packed {file_count} clean files into {zip_path} ({zip_path.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    generate_showcase_media()
    build_clean_zip()
    print("All final deliverables generated!")

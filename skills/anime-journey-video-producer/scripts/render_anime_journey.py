#!/usr/bin/env python3
"""
Anime Journey Video Producer - Dedicated Wrapper CLI (Portable OSS Edition)

Validates a customer-journey anime Markdown script for:
  1. Title subtitle length (<= 60 chars to prevent truncation)
  2. Every chapter (##) has:
     - An existing local anime image (`![...](...)`)
     - NO Markdown table (which would override split-image layout)
     - Explicit Journey Stage (`ジャーニー段階` or `段階`)
     - Explicit Customer Emotion Arc (`心情変化` / `心情` with `→`)
     - Explicit Provider & Customer concrete actions/deliverables (4+ bullets)
     - Explicit `<!-- narration: ... -->` block
  3. Unconverted ASCII token warnings (suggesting `--pronunciation` entries)

Then delegates rendering non-destructively to `course-video-producer`
(located via COURSE_VIDEO_SCRIPT env var or standard skill paths).
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_PRONUNCIATION_PAIRS = [
    "Before=ビフォー",
    "After=アフター",
    "A4=エーヨン",
    "24h=ニジュウヨジカン",
    "LP=エルピー",
    "SNS=エスエヌエス",
    "Zoom=ズーム",
    "AI=エーアイ",
    "BOOK=ブック",
    "FB=フェイスブック",
]

SAFE_ASCII_TOKENS = {
    "AI", "LP", "SNS", "Zoom", "OK", "NG", "PDCA", "KPI", "ROI", "B2B", "B2C",
    "UI", "UX", "URL", "PDF", "MP4", "CSV", "LINE", "YouTube", "Instagram",
    "X", "Threads", "Meta", "Google", "Before", "After", "A4", "24h", "BOOK", "FB",
}


def resolve_course_video_script() -> Path | None:
    env_val = os.environ.get("COURSE_VIDEO_SCRIPT", "").strip()
    candidates = []
    if env_val:
        candidates.append(Path(env_val))
    skills_root = Path(__file__).resolve().parent.parent.parent
    candidates.extend([
        skills_root / "course-video-producer" / "scripts" / "render_course_package.py",
        Path.home() / ".agent" / "skills" / "course-video-producer" / "scripts" / "render_course_package.py",
    ])
    for c in candidates:
        p = c.expanduser().resolve()
        if p.exists():
            return p
    return None


def merge_pronunciation(user_pron: str | None) -> str:
    merged: dict[str, str] = {}
    for pair in DEFAULT_PRONUNCIATION_PAIRS:
        k, v = pair.split("=", 1)
        merged[k.strip()] = v.strip()
    if user_pron:
        for item in user_pron.split(","):
            item = item.strip()
            if "=" in item:
                k, v = item.split("=", 1)
                merged[k.strip()] = v.strip()
    return ",".join(f"{k}={v}" for k, v in merged.items())


def validate_markdown(md_path: Path, pron_str: str) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []

    if not md_path.exists():
        return [f"入力ファイルが存在しません: {md_path}"], [], {}

    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    pron_keys = set()
    for item in pron_str.split(","):
        if "=" in item:
            pron_keys.add(item.split("=", 1)[0].strip())

    sections: list[tuple[str, list[str]]] = []
    current_title = "__TITLE__"
    current_lines: list[str] = []
    for line in lines:
        if line.startswith("## "):
            sections.append((current_title, current_lines))
            current_title = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)
    sections.append((current_title, current_lines))

    title_block = sections[0][1]
    chapters = sections[1:]

    if not [l for l in title_block if l.startswith("# ")]:
        errors.append("タイトル行（# 見出し）が見つかりません。")

    title_paragraphs = [
        l.strip()
        for l in title_block
        if l.strip()
        and not l.startswith("#")
        and not l.startswith("![")
        and not l.startswith("<!--")
        and not l.startswith("-")
    ]
    if title_paragraphs and len(title_paragraphs[0]) > 60:
        lead = title_paragraphs[0]
        warnings.append(
            f"タイトル直下のリード文が{len(lead)}文字あります（60文字以内推奨・見切れ防止）: {lead[:40]}..."
        )

    for img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", "\n".join(title_block)):
        if not (md_path.parent / img).resolve().exists():
            errors.append(f"タイトル画像が見つかりません: {img}")

    if not chapters:
        errors.append("章見出し（## ...）が1つも見つかりません。")

    total_narration_chars = 0
    unmapped_ascii: set[str] = set()

    for idx, (heading, body_lines) in enumerate(chapters, start=1):
        body = "\n".join(body_lines)
        prefix = f"章{idx}「{heading[:28]}」"

        imgs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", body)
        if not imgs:
            errors.append(f"{prefix}: アニメ画像（![caption](path)）がありません。")
        else:
            for img in imgs:
                if not (md_path.parent / img).resolve().exists():
                    errors.append(f"{prefix}: 画像ファイルが存在しません: {img}")

        if any(re.match(r"^\s*\|.+\|\s*$", l) for l in body_lines):
            errors.append(
                f"{prefix}: Markdown表が含まれています。split-imageレイアウトを維持するため箇条書きに変換してください。"
            )

        bullets = [l.strip()[2:].strip() for l in body_lines if l.strip().startswith("- ")]
        if len(bullets) < 4:
            errors.append(
                f"{prefix}: 箇条書きが{len(bullets)}項目です（4要素：段階・心情変化・提供側・顧客側を揃えてください）。"
            )
        elif len(bullets) > 5:
            warnings.append(
                f"{prefix}: 箇条書きが{len(bullets)}項目あります（可読性のため4〜5項目以内推奨）。"
            )

        bullet_text = "\n".join(bullets)
        if "段階" not in bullet_text and "ジャーニー" not in bullet_text:
            errors.append(f"{prefix}: 「ジャーニー段階」の記述が箇条書きに見当たりません。")
        if "心情" not in bullet_text and "感情" not in bullet_text:
            errors.append(f"{prefix}: 「心情変化」の記述が箇条書きに見当たりません。")
        elif "→" not in bullet_text:
            warnings.append(f"{prefix}: 心情変化に「Before → After」の矢印（→）を入れると変化が明確になります。")

        narr_matches = re.findall(r"<!--\s*narration:(.*?)-->", body, flags=re.DOTALL)
        if not narr_matches:
            errors.append(f"{prefix}: 明示ナレーション `<!-- narration: ... -->` がありません。")
        else:
            narr = narr_matches[0].strip()
            total_narration_chars += len(narr)
            if len(narr) < 100:
                warnings.append(f"{prefix}: ナレーションが短すぎます（{len(narr)}文字。180〜280文字推奨）。")
            elif len(narr) > 350:
                warnings.append(f"{prefix}: ナレーションが長めです（{len(narr)}文字。テンポ維持のため280文字前後推奨）。")

            for tok in re.findall(r"\b[A-Za-z][A-Za-z0-9._-]*\b", narr):
                if tok not in SAFE_ASCII_TOKENS and tok not in pron_keys:
                    unmapped_ascii.add(tok)

    if unmapped_ascii:
        warnings.append(
            "ナレーション内に発音辞書未登録の英数字トークンがあります（必要に応じ --pronunciation へ追加）: "
            + ", ".join(sorted(unmapped_ascii))
        )

    stats = {
        "chapters": len(chapters),
        "total_narration_chars": total_narration_chars,
        "estimated_minutes": round(total_narration_chars / 320.0, 1) if total_narration_chars else 0.0,
    }
    return errors, warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Anime Customer Journey Video Producer (wraps course-video-producer)"
    )
    parser.add_argument("--input", required=True, help="Markdown原稿ファイルのパス")
    parser.add_argument("--validate-only", action="store_true", help="原稿の構造検証のみ実行")
    parser.add_argument("--strict", action="store_true", help="警告でも終了コード1で停止")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16", "1:1"])
    parser.add_argument("--theme", default="warm-academy")
    parser.add_argument("--bgm", default="warm-acoustic")
    parser.add_argument("--tts", default="fish", choices=["auto", "fish", "gemini", "edge", "say"])
    parser.add_argument("--pronunciation", default="", help="追加の発音辞書（例: 固有名詞=よみかた,v2=ブイツー）")
    parser.add_argument("--no-se", action="store_true", help="章切替効果音を無効化")
    args, extra_args = parser.parse_known_args()

    md_path = Path(args.input).expanduser().resolve()
    merged_pron = merge_pronunciation(args.pronunciation)

    errors, warnings, stats = validate_markdown(md_path, merged_pron)

    print(f"=== Anime Journey Lint: {md_path.name} ===")
    if stats:
        print(
            f"章数: {stats['chapters']} / ナレーション合計: {stats['total_narration_chars']}文字 "
            f"(推定尺: 約{stats['estimated_minutes']}分)"
        )

    if warnings:
        print(f"\n[WARN] {len(warnings)}件:")
        for w in warnings:
            print(f"  - {w}")

    if errors:
        print(f"\n[ERROR] {len(errors)}件:")
        for e in errors:
            print(f"  - {e}")
        return 1

    if args.strict and warnings:
        print("\n[--strict] 警告が存在するため停止します。")
        return 1

    print("\n[PASS] 4要素・アニメ画像・split-image整合性チェック合格")

    if args.validate_only:
        return 0

    course_script = resolve_course_video_script()
    if not course_script:
        print(
            "[ERROR] 委譲先の course-video-producer が見つかりません。"
            "環境変数 COURSE_VIDEO_SCRIPT を設定するか、~/.agent/skills/course-video-producer を配置してください。",
            file=sys.stderr,
        )
        return 1

    cmd = [
        sys.executable,
        str(course_script),
        "--input",
        str(md_path),
        "--aspect",
        args.aspect,
        "--theme",
        args.theme,
        "--bgm",
        args.bgm,
        "--tts",
        args.tts,
        "--pronunciation",
        merged_pron,
    ]
    if args.no_se:
        cmd.append("--no-se")
    cmd.extend(extra_args)

    print(f"\n[DELEGATE] {course_script} へレンダリングを委譲します...")
    proc = subprocess.run(cmd)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())

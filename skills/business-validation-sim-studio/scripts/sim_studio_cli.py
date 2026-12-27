#!/usr/bin/env python3
"""
Business Validation Sim Studio - Deterministic Helper CLI (Portable OSS Edition)

Subcommands:
  status        : Verify optional simulator engine, companion video skills, and run stats tests if present
  audit-blind   : Verify a persona JSONL / prompt template has zero holdout leakage
  compare-arms  : Deterministic McNemar exact two-sided p-value + ID-level diff (retained/added/dropped)
  scaffold      : Scaffold a new business validation project workspace
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILLS_ROOT = SCRIPT_DIR.parent.parent

FORBIDDEN_HOLDOUT_KEYS = (
    "holdout",
    "A_reply",
    "B_reply",
    "A_stage_reason",
    "B_intent",
    "B_reaction",
    "B_stage",
    "shared_followup",
    "ground_truth",
    "expected_outcome",
)


def _find_path(env_var: str, candidates: list[Path]) -> Path | None:
    env_val = os.environ.get(env_var, "").strip()
    if env_val:
        p = Path(env_val).expanduser().resolve()
        if p.exists():
            return p
    for c in candidates:
        p = c.expanduser().resolve()
        if p.exists():
            return p
    return None


def exact_mcnemar_two_sided(b: int, c: int) -> float:
    """Exact two-sided McNemar test using binomial distribution (stdlib only)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def cmd_status(args: argparse.Namespace) -> int:
    print("=== Business Validation Sim Studio: Health Check ===")
    sim_lab_dir = _find_path(
        "SIM_LAB_DIR",
        [Path.cwd() / "business-sim-lab", Path.cwd() / "dev" / "business-sim-lab"],
    )
    anime_script = _find_path(
        "ANIME_JOURNEY_SCRIPT",
        [
            SKILLS_ROOT / "anime-journey-video-producer" / "scripts" / "render_anime_journey.py",
            Path.home() / ".agent" / "skills" / "anime-journey-video-producer" / "scripts" / "render_anime_journey.py",
        ],
    )
    course_script = _find_path(
        "COURSE_VIDEO_SCRIPT",
        [
            SKILLS_ROOT / "course-video-producer" / "scripts" / "render_course_package.py",
            Path.home() / ".agent" / "skills" / "course-video-producer" / "scripts" / "render_course_package.py",
        ],
    )

    print(f"  [{'OK' if anime_script else 'MISSING'}] anime-journey-video-producer: {anime_script or 'not found'}")
    print(f"  [{'OK' if course_script else 'OPTIONAL'}] course-video-producer: {course_script or 'set COURSE_VIDEO_SCRIPT to enable MP4 rendering'}")
    print(f"  [{'OK' if sim_lab_dir else 'OPTIONAL'}] business-sim-lab: {sim_lab_dir or 'set SIM_LAB_DIR to link local simulator'}")

    if sim_lab_dir and not args.skip_tests:
        venv_py = sim_lab_dir / ".venv" / "bin" / "python"
        py_exec = str(venv_py) if venv_py.exists() else sys.executable
        test_script = sim_lab_dir / "scripts" / "test_stats.py"
        if test_script.exists():
            print(f"\n[TEST] Running {test_script} ...")
            proc = subprocess.run([py_exec, str(test_script)], capture_output=True, text=True)
            if proc.returncode == 0:
                for line in [l for l in proc.stdout.splitlines() if l.strip()][-3:]:
                    print(f"  {line}")
                print("  [PASS] test_stats.py passed")
            else:
                print("  [FAIL] test_stats.py failed")
                print(proc.stdout[-500:])
                print(proc.stderr[-500:])
                return 1

    return 0 if anime_script else 1


def cmd_audit_blind(args: argparse.Namespace) -> int:
    jsonl_path = Path(args.jsonl).expanduser().resolve()
    if not jsonl_path.exists():
        print(f"[ERROR] File not found: {jsonl_path}", file=sys.stderr)
        return 1

    prompt_text = ""
    if args.prompt_file:
        p = Path(args.prompt_file).expanduser().resolve()
        if not p.exists():
            print(f"[ERROR] Prompt file not found: {p}", file=sys.stderr)
            return 1
        prompt_text = p.read_text(encoding="utf-8")

    total = 0
    leaks: list[str] = []
    missing_fields: list[str] = []

    with jsonl_path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            raw = raw.strip()
            if not raw:
                continue
            total += 1
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError as e:
                leaks.append(f"Line {line_no}: invalid JSON ({e})")
                continue

            if "id" not in obj or "input" not in obj:
                missing_fields.append(f"Line {line_no}: missing required 'id' or 'input'")

            sanitized = json.dumps({"id": obj.get("id"), "input": obj.get("input")}, ensure_ascii=False)
            for key in FORBIDDEN_HOLDOUT_KEYS:
                if key in sanitized:
                    leaks.append(f"Line {line_no} ({obj.get('id')}): forbidden key '{key}' found inside input payload")

    for key in FORBIDDEN_HOLDOUT_KEYS:
        if key in prompt_text:
            leaks.append(f"Prompt template contains forbidden holdout key '{key}'")

    print(f"=== Blind Audit: {jsonl_path.name} ===")
    print(f"Records checked: {total}")
    if missing_fields:
        print(f"[ERROR] Missing fields: {len(missing_fields)}")
        for m in missing_fields[:10]:
            print(f"  - {m}")
    if leaks:
        print(f"[FAIL] Holdout leakage detected: {len(leaks)}")
        for l in leaks[:10]:
            print(f"  - {l}")
        return 1
    if missing_fields:
        return 1

    print("[PASS] Zero holdout leakage verified across all records.")
    return 0


def _load_arm_records(path: Path) -> dict[str, dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if "records" in data and isinstance(data["records"], list):
            items = data["records"]
        elif "results" in data and isinstance(data["results"], list):
            items = data["results"]
        else:
            return {str(k): v for k, v in data.items() if isinstance(v, dict)}
    elif isinstance(data, list):
        items = data
    else:
        raise ValueError(f"Unsupported JSON structure in {path}")
    return {str(item["id"]): item for item in items if isinstance(item, dict) and "id" in item}


def _is_proceed(rec: dict[str, Any], positive_values: set[str]) -> bool:
    for field in ("intent", "decision", "status", "stage"):
        val = rec.get(field)
        if isinstance(val, str) and val.strip() in positive_values:
            return True
    return False


def cmd_compare_arms(args: argparse.Namespace) -> int:
    base_path = Path(args.base).expanduser().resolve()
    target_path = Path(args.target).expanduser().resolve()
    pos_vals = {v.strip() for v in args.positive.split(",") if v.strip()}

    base_map = _load_arm_records(base_path)
    target_map = _load_arm_records(target_path)
    common_ids = sorted(set(base_map.keys()) & set(target_map.keys()))

    if not common_ids:
        print("[ERROR] No overlapping persona IDs between base and target.", file=sys.stderr)
        return 1

    retained, added, dropped = [], [], []
    for pid in common_ids:
        b_ok = _is_proceed(base_map[pid], pos_vals)
        t_ok = _is_proceed(target_map[pid], pos_vals)
        if b_ok and t_ok:
            retained.append(pid)
        elif (not b_ok) and t_ok:
            added.append(pid)
        elif b_ok and (not t_ok):
            dropped.append(pid)

    base_count = len(retained) + len(dropped)
    target_count = len(retained) + len(added)
    p_val = exact_mcnemar_two_sided(len(added), len(dropped))

    print(f"=== Blind Arm Comparison (n={len(common_ids)}) ===")
    print(f"Base   ({base_path.name}): {base_count}/{len(common_ids)} ({base_count/len(common_ids)*100:.1f}%)")
    print(f"Target ({target_path.name}): {target_count}/{len(common_ids)} ({target_count/len(common_ids)*100:.1f}%)")
    print(f"Diff   : {target_count - base_count:+d} (+{len(added)} added / -{len(dropped)} dropped / {len(retained)} retained)")
    print(f"McNemar exact two-sided p = {p_val:.6f} ({'p < 0.05 significant' if p_val < 0.05 else 'not significant'})")
    if added:
        print(f"  Added   IDs: {', '.join(added)}")
    if dropped:
        print(f"  Dropped IDs: {', '.join(dropped)}")
    return 0


def cmd_scaffold(args: argparse.Namespace) -> int:
    slug = args.slug.strip()
    out_root = Path(args.out_dir).expanduser().resolve()
    target_dir = out_root / slug
    (target_dir / "anime_assets").mkdir(parents=True, exist_ok=True)
    (target_dir / "experiments").mkdir(parents=True, exist_ok=True)

    checklist = target_dir / "VALIDATION_CHECKLIST.md"
    if not checklist.exists() or args.force:
        checklist.write_text(
            f"""# {args.title} 検証プロジェクト チェックリスト

- [ ] Phase 1: ビジネス構造・単価・粗利・キャパ上限・境界条件（非代行/返金）を確定
- [ ] Phase 2: 市場シミュレーターにプリセット追加（本商品と別枠モニターをタブ分離）
- [ ] Phase 3: 統計単体テスト合格＋実ブラウザ表示・コンソールエラー0件確認
- [ ] Phase 4: ペルソナJSONLのHoldout漏洩ゼロ検証（`sim_studio_cli.py audit-blind`）
- [ ] Phase 4b: Arm A〜F ブラインドAI実験＆McNemar検定（`sim_studio_cli.py compare-arms`）
- [ ] Phase 5: セールススクリプト外科的改訂（原本無傷・`*_v2改訂案.md` 作成）
- [ ] Phase 6: 統一アニメキャラ画像生成（`anime_assets/scene_XX.jpg`）＆4要素原稿作成
- [ ] Phase 6b: `anime-journey-video-producer` で3本MP4生成・`ffprobe`＋フレーム目視検証
- [ ] Phase 7: 公開前未決項目（法務・書面・稼働表）確認＆実地計測開始（1回1変数）
""",
            encoding="utf-8",
        )
    print(f"[OK] Scaffolded validation workspace: {target_dir}")
    print(f"  - {checklist}")
    print(f"  - {target_dir / 'anime_assets'}")
    print(f"  - {target_dir / 'experiments'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Business Validation Sim Studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Check companion skills, simulator, and run stats tests")
    p_status.add_argument("--skip-tests", action="store_true")
    p_status.set_defaults(func=cmd_status)

    p_audit = sub.add_parser("audit-blind", help="Check persona JSONL for holdout leakage")
    p_audit.add_argument("--jsonl", required=True)
    p_audit.add_argument("--prompt-file", default="")
    p_audit.set_defaults(func=cmd_audit_blind)

    p_cmp = sub.add_parser("compare-arms", help="Run exact McNemar test between two arm JSONs")
    p_cmp.add_argument("--base", required=True)
    p_cmp.add_argument("--target", required=True)
    p_cmp.add_argument("--positive", default="進行,proceed,PROCEED,成約")
    p_cmp.set_defaults(func=cmd_compare_arms)

    p_scaf = sub.add_parser("scaffold", help="Scaffold a new validation workspace")
    p_scaf.add_argument("--slug", required=True)
    p_scaf.add_argument("--title", required=True)
    p_scaf.add_argument("--out-dir", default="./sales", help="Base directory for new validation workspace")
    p_scaf.add_argument("--force", action="store_true")
    p_scaf.set_defaults(func=cmd_scaffold)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

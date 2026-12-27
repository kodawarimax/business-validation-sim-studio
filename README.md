# Business Validation Sim Studio & Anime Journey Video Producer

新規事業や既存サービスの事前検証を、**統計市場シミュレーション → 厳密ブラインドAI実験（Holdout物理隔離・McNemar検定） → セールス台本の外科的改訂 → 統一アニメキャラ×心情変化の解説動画化**まで一気通貫で進めるための AI Agent スキルパック（2スキル同梱）です。

> An end-to-end AI agent skill suite for rigorous business validation: statistical market simulation, zero-leakage blind persona experiments (exact McNemar test), surgical sales-script revision, and cohesive anime customer-journey explainer videos.

---

## 📦 同梱スキル（Included Skills）

| スキル名 | パス | 役割 |
| :--- | :--- | :--- |
| **`business-validation-sim-studio`** | `skills/business-validation-sim-studio/` | 市場シミュレーター設計・ビジネスMD統合・100/300人ブラインドAI検証・McNemar検定・台本改訂・プロジェクト雛形生成 |
| **`anime-journey-video-producer`** | `skills/anime-journey-video-producer/` | 統一アニメキャラクター＋4要素（ジャーニー段階・心情変化Before→After・提供側・顧客側）の事前Lint検証＆動画生成ラッパー |

---

## 🗺️ 7フェーズ検証パイプライン

```mermaid
flowchart LR
  P1["Phase 1<br/>コンサル要件ヒアリング"] --> P2["Phase 2<br/>統計市場シミュレーター<br/>(Mesa 4 + アニメUI)"]
  P2 --> P3["Phase 3<br/>ビジネスMD統合<br/>& 別枠・キャパ分離"]
  P3 --> P4["Phase 4<br/>100/300人厳密ブラインド<br/>AI実験 (A/B/C/D/E/F)"]
  P4 --> P5["Phase 5<br/>セールススクリプト<br/>外科的改訂 (v2)"]
  P5 --> P6["Phase 6<br/>心情変化×実務<br/>アニメ動画化 (3本MP4)"]
  P6 --> P7["Phase 7<br/>誠実性ガード<br/>& 実地計測計画"]
```

---

## 🚀 インストール（Installation）

お使いのエージェント環境（Antigravity / Claude Code / Codex 等）のスキルディレクトリにコピーしてください。

```bash
git clone https://github.com/kodawarimax/business-validation-sim-studio.git
cp -r business-validation-sim-studio/skills/business-validation-sim-studio ~/.agent/skills/
cp -r business-validation-sim-studio/skills/anime-journey-video-producer ~/.agent/skills/
```

### 動作要件
- **Python 3.10+**（標準ライブラリのみでCLI単体動作。外部依存ゼロ）
- **動画レンダリング時**: `anime-journey-video-producer` はラッパースキルです。`--validate-only`（原稿Lint検証）は単体で動作し、MP4レンダリング実行時は `COURSE_VIDEO_SCRIPT` 環境変数（または `~/.agent/skills/course-video-producer/scripts/render_course_package.py`）に配置した動画生成パイプラインへ委譲します。

---

## 🛠️ CLIツールの使い方

### 1. `sim_studio_cli.py`（検証・統計・雛形生成）

```bash
# 環境ヘルスチェック（関連スキル・シミュレーター基盤の確認）
python3 skills/business-validation-sim-studio/scripts/sim_studio_cli.py status

# ブラインドAI実験前の Holdout 物理隔離・漏洩ゼロ検査
python3 skills/business-validation-sim-studio/scripts/sim_studio_cli.py audit-blind \
  --jsonl ./personas.jsonl

# 2つのArm結果JSONの McNemar 正確検定（両側p値）＋ID単位の維持/追加/離脱の突合
python3 skills/business-validation-sim-studio/scripts/sim_studio_cli.py compare-arms \
  --base ./arm_a.json \
  --target ./arm_e.json

# 新規ビジネス検証プロジェクトの雛形を生成
python3 skills/business-validation-sim-studio/scripts/sim_studio_cli.py scaffold \
  --slug "new_service" \
  --title "新サービス事前検証" \
  --out-dir ./sales
```

### 2. `render_anime_journey.py`（アニメ・カスタマージャーニー動画の事前Lint＆生成）

```bash
# 原稿の4要素・画像存在・表混在・タイトル文字数・未登録ASCIIの厳密検証（0秒）
python3 skills/anime-journey-video-producer/scripts/render_anime_journey.py \
  --input ./journey_script.md \
  --validate-only --strict

# 検証合格後にレンダリング実行
python3 skills/anime-journey-video-producer/scripts/render_anime_journey.py \
  --input ./journey_script.md \
  --tts fish \
  --pronunciation "固有名詞=よみかた"
```

---

## ⚠️ 誠実性ガードと限界（Integrity & Limitations）

- シミュレーターおよび架空ペルソナによるブラインド実験の結果は「改善の仮説検証・詰まりの発見」を目的としたものであり、**実測の売上予測・営業実績・お客様の声として使用しないでください**。
- 本番募集前には、法務・特商法・返金条件・提供キャパ上限の人間による最終確認と、実地データによる1回1変数の計測改善を前提としています。

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

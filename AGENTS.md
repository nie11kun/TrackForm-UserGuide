# Repository Instructions

## Promotional Videos (`promo-videos/`)

When planning, scripting, generating, modifying, or reviewing any TrackForm promotional video in this repository, **always read and follow [promo-videos/PRODUCTION_STANDARD.md](promo-videos/PRODUCTION_STANDARD.md)** first.

Key mandatory defaults (from the approved Ep 02 Douyin 57.70s cut):
- Place all episodes under `promo-videos/epXX_<slug>/`, reusing shared `promo-videos/node_modules/` and `promo-videos/shared/fonts/`.
- Format: `1080×1920 @ 60fps`, target duration **`48–58 s`** (strictly `< 60 s`), 6-act rhythm, immediate 0–3s conflict hook, `0.45 s` crisp end tail, concrete two-choice comment CTA.
- Voice & Audio: keep female voice **`zh-CN-XiaoxiaoNeural` at `+14%`** (with local caching and retry backoff), bright D-major `122 BPM` BGM, synced SFX, `-14 LUFS` master.
- Visuals: bright wide-latitude HDR steel-blue studio (`AgXToneMapping`, continuous PMREM dome, cavity fill light, zero pure-black `#04070d` backdrops), multi-camera switching (7–8+ shots every 3–5s), and a **mandatory dedicated 3D computed form cutter showcase** (macro orbit + upright 1:1 profile matching the CAD blueprint).
- Douyin UI Safe Zone: keep all 2D cards/CTAs within **`x = 48..884px`** and subtitles at `top: 1384px; left: 36px; right: 184px;` (chunks ≤ 13 chars); verify with dotted `x=905px` / `y=1480px` guides on QA contact sheets only.
- Quantitative QA gate: `avg_mean` `75–98`, crushed (`Y < 15`) `< 1%`, clipped (`Y > 248`) `< 2%`, plus final encoded MP4 verification via `ffprobe` and extracted frame sheet.
- Publishing copy (`output/发布文案_抖音视频号.md`): **only include 4 sections** — `## 标题`, `## 文案`, `## 标签` (5-tag SEO traffic pyramid), and `## 第一条评论文本` (no extra tables, variants, or checklists); ensure all spoken/on-screen engineering metrics match TrackForm kernel exports identically.

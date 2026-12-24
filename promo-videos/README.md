# TrackForm 系列宣传片工程目录

本目录统一归类 TrackForm 全部 9:16 竖屏三维宣传片，共享 `node_modules/`（Three.js）与 `shared/fonts/`（`NotoSansSC-VF.ttf`、`bahnschrift.ttf`）。

> **默认制作标准**：自第 3 期（`ep03+`）起，全部新宣传片均按 [PRODUCTION_STANDARD.md](PRODUCTION_STANDARD.md)（以第 2 期 `57.70 s` 抖音爆款精剪版为基准）制作。

## 剧集目录

| 期数 | 目录 | 主题工件 | 示例数据源 | 视觉基调 | 成片 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 第 1 期 | `ep01_inner_race/` | 星形套（固定节内圈）+ 斜筒形壳 | `AC3300-G` / `AC10000` / `EVL12508M` | 深色科技影棚（初版归档） | `ep01_inner_race/output/TrackForm_Promo_9x16.mp4` |
| 第 2 期（完整版 · 视频号） | `ep02_bell_housing/` | **钟形壳（固定节外圈）** | `AC2600i_钟形壳_参数.json` | 明亮宽容度 HDR 影棚（99.35s / 7 幕） | `ep02_bell_housing/output/TrackForm_EP02_BellHousing_9x16.mp4` |
| 第 2 期（抖音爆款精剪版） | `ep02_bell_housing/` | **钟形壳 · 撞刀钩子 + 独立刀型展示** | `AC2600i_钟形壳_参数.json` | 明亮宽容度 + 多机位 + 抖音安全区（57.70s / 6 幕） | `ep02_bell_housing/output/TrackForm_EP02_BellHousing_Douyin_9x16.mp4` |
| 第 3 期（抖音标准版） | `ep03_vl_inner_race/` | **星形套（VL 斜球道）· 截刀悬念视角** | `VL10000A_星型套_参数.json` | 明亮宽容度 + 8 机位 + 20mm 激光截断钩子 + 独立刀型（59.83s / 6 幕） | `ep03_vl_inner_race/output/TrackForm_EP03_VLInnerRace_9x16.mp4` |
| 第 4 期（抖音标准版） | `ep04_vl_outer_race/` | **斜筒形壳（VL 斜球道）· 36° 咬死反转** | `EVL12508M.0F2-1_斜筒形壳_参数.json` | 明亮宽容度 + 15 机位快切 + 36° 咬死钩子 + 独立单圆弧刀型（57.89s / 6 幕） | `ep04_vl_outer_race/output/TrackForm_EP04_VLOuterRace_9x16.mp4` |

## 共享资源

- `package.json` / `package-lock.json` / `node_modules/`：所有剧集共用的 `three` 模块（`importmap` 引用 `../../node_modules/three/...`）。
- `shared/fonts/`：中英文可变字体（`NotoSansSC-VF.ttf`、`bahnschrift.ttf`）。

## 单期标准流水线

在 `promo-videos/<ep>/` 下依次执行：

```powershell
# 1. 从 TrackForm 内核导出真实三维网格、扫掠切深、刀颈干涉包络与工程曲线
python scripts/export_trackform_data.py

# 2. 合成中文配音 (edge-tts)、程序化 BGM/SFX、侧链闪避并母带化到 -14 LUFS
python scripts/build_audio.py

# 3. 无头 GPU 关键帧截图与亮度直方图 QA
python scripts/qa_keyframes.py

# 4. RTX 硬件编码渲染 1080x1920 @ 60fps MP4 成片
python scripts/render_video.py

# 5. 渲染 9:16 抖音封面与 3:4 视频号封面
python scripts/render_covers.py
```

## Git 忽略策略

大型生成文件（`.bin`、`.wav`、`.mp3`、`*_meta.json`、`curves_data.json`、`timeline.json`、`_qa/`、`_audio_tmp/`、`_render_chunks/`、`*.mp4`、`*.png`、`node_modules/`、`shared/fonts/`）均在仓库根目录 `.gitignore` 中忽略，仅提交源码、脚本、策划案、配音稿与发布文案。

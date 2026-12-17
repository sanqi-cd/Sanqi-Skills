# 交付与故障恢复

## 文件职责

| 文件 | 检查内容 |
|---|---|
| `manifest.md` | 推荐标题、目标读者、角度、页序、文件路径、状态、事实来源和使用说明。需要完整策划时附 3–5 个角度、10 个标题、3 个封面方向，标清最终选择 |
| `carousel.json`、`cards.html` | 文案、页码、来源和排版基准。修改文案后同步重渲染 |
| `images/page-01.png` 等 | 与 JSON 顺序对应，统一尺寸，每页各一张。允许 PNG、JPEG、WebP，竖版 4:5 或 3:4，宽度至少 720px |
| `caption.txt` | 首句说明读者能解决的问题，再举例、补条件、提醒限制，写清下一步。可直接复制 |
| `hashtags.txt` | 核心主题、人群、场景和长尾词。按内容选择，默认 12–18 个，避免重复和不相关热词 |
| `comments.txt` | 置顶评论、3–5 条读者常见疑问与回复。确有资料才写领取方式 |
| `image-prompts.md` | 每页目标、画面要素、配色、文字留白和禁止项。纯排版页记录可复用的设计说明与导出方式 |
| `quality-check.md` | 记录核验来源、逐页视觉检查、评分依据及修正。删除初始化占位，未实测的部分写明未测 |

## 文字卡导出

在隔离 Python 环境中按需安装 [图片校验依赖](../requirements.txt)。本地排版导出另需 Playwright 和有中文字体的 Chromium。已安装 Chrome 时设置 `CHROME_BIN` 为可执行文件路径，或传入 `--chrome`，跳过下载浏览器。

```bash
python3 -m pip install -r "$SKILL_DIR/requirements.txt" playwright
# 仅在没有可用浏览器时执行
python3 -m playwright install chromium
python3 "$SKILL_DIR/scripts/export_pages.py" "$PACKAGE/carousel.json" "$PACKAGE/images"
```

导出器从 JSON 重新渲染，浏览器离线排版，在全部页面截图成功前不写成品。目标目录必须为空。要更新旧版时导出到新目录，验证后交付新版。排版器支持文字卡片和固定几何图案，不会把 `visual_note` 自动变成插图。

导出后将 `images/export.json` 与图片一同保留。它记录本次渲染内容和每个 PNG 的 SHA-256。只把 PNG 上传到平台。若更新了文字、颜色或样式，重新渲染预览并导出全套到新目录。换图、重压缩或手工修图也会改变文件校验值。校验值只能判断文件与导出记录是否一致，不证明图片内容真实或有发布授权。

```bash
python3 "$SKILL_DIR/scripts/validate_delivery.py" "$PACKAGE" --require-export
```

## 逐页验收

1. 同时看全部缩略图，确认首图承诺在正文中兑现，页序连续，每页有新增信息。
2. 打开放大检查最密集一页、专名、负号、小数点、时间和来源。涉及敏感材料时只用允许公开的部分。
3. 图片校验检查解码、序号、尺寸、纯色与完全重复页。HTML 与数据不一致会失败。图片文字、缺字、真实证据及品牌规范仍需人工核验。仅能展示远程引用时逐页给出链接，标明本地包没有通过图片校验。

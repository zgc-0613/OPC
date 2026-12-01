# SoloFirm OPC 网站采集说明

来源为 https://findopc.online/。制作视频时使用 `website-to-video` 技能。

## 采集内容

| 文件 | 用途 |
| --- | --- |
| `screenshots/contact-sheet.jpg` | 滚动截图总览，先查看此处以快速理解整页。 |
| `screenshots/scroll-*.png` | 单张视口截图，供查看细节。 |
| `extracted/tokens.json` | 设计变量，含 20 种颜色、2 种字体、9 个标题和 2 个操作入口。 |
| `extracted/design-styles.json` | 从页面 DOM 提取的排版、按钮和卡片样式、间距、圆角与阴影。设计规范以此为素材。 |
| `extracted/asset-descriptions.md` | 下载素材的简要描述，供挑选素材。打开单张图片核对安全区域。 |
| `extracted/visible-text.txt` | DOM 顺序中的页面文字，包含 `[h1]`、`[a]` 等标签，可作为内容参考。 |
| `assets/contact-sheet.jpg` | 下载图片的带标签总览。 |
| `assets/svgs/contact-sheet.jpg` | SVG 缩略图总览。 |
| `assets/` | 下载的图片、SVG 和字体。 |

## 品牌速查

中性色为 #474B45，浅色背景为 #FFFFFF、#F8FAFC 和 #F7F7F4。强调和文字颜色包括 #111827、#315CDB、#64748B、#334155 与 #EFF6FF。字体为 SF Pro Display（400、700、750、800、850、900）和 SF Mono（700、800、850、900）。

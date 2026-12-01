---
name: SoloFirm Prisma Light
description: 采用墨色与纸面界面的可追溯资料索引。
colors:
  paper-canvas: "#F2F3EF"
  paper-surface: "#FBFBF8"
  paper-card: "#ECEEEB"
  ink: "#181A18"
  ink-muted: "#515752"
  ink-quiet: "#747B75"
  state-green: "#4F6F58"
  hero-cream: "#E1E0CC"
typography:
  display:
    fontFamily: "Bookman Old Style, URW Bookman, Georgia, serif"
    fontSize: "13.25rem"
    fontWeight: 500
    lineHeight: 0.85
    letterSpacing: "0"
  headline:
    fontFamily: "ZCOOL XiaoWei, STKaiti, KaiTi, serif"
    fontSize: "4rem"
    fontWeight: 400
    lineHeight: 0.95
    letterSpacing: "0"
  body:
    fontFamily: "Noto Serif SC, Songti SC, STSong, SimSun, serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0"
  label:
    fontFamily: "Noto Serif SC, Songti SC, STSong, SimSun, serif"
    fontSize: "0.75rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0"
rounded:
  sm: "6px"
  md: "8px"
  hero: "32px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "40px"
  section: "96px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper-surface}"
    typography: "{typography.body}"
    rounded: "{rounded.pill}"
    padding: "12px 18px"
  button-secondary:
    backgroundColor: "{colors.paper-surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.pill}"
    padding: "12px 18px"
  input:
    backgroundColor: "{colors.paper-canvas}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "14px 16px"
  data-surface:
    backgroundColor: "{colors.paper-card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "24px"
---

# SoloFirm Prisma Light 设计规范

## 整体风格

首页采用内嵌式视频首屏。视频在圆角框内连续播放，外框背景使用本地优化后的视频第 5.5 秒静帧。下方的介绍、功能、数据分析、联系方式与页脚使用浅色纸面，便于连续阅读和查阅资料。

Prisma 采用轻微纹理、克制的错峰动效、桌面四列布局和胶囊形控件。首页、目录、列表、详情、来源页和登录页共用设计变量。交互以黑、白、灰为主，绿色用于表示状态。

## 色彩

| 设计变量 | 用途 |
| --- | --- |
| `ink` | 正文、当前导航项、主要按钮、图表线条和选中页码 |
| `paper-surface` | 主要内容区、次要按钮、输入框、数据行和表格主体 |
| `state-green` | 成功提示、对勾、聚焦反馈和图表中有明确含义的选中状态 |
| `paper-canvas` | 公共页面底色与两侧留白 |
| `paper-card` | 功能卡片、数据分析卡片、摘要块与未选中导航项的悬停状态 |
| `ink-muted` | 说明、元数据和辅助标签 |
| `hero-cream` | 视频首屏上的文字和控件 |

操作按钮使用黑、白、灰。页面下半部分统一保留浅色纸面。

## 字体与层级

英文展示字使用 Bookman Old Style，依次回退到 URW Bookman 和 Georgia。中文展示标题使用 ZCOOL XiaoWei 或楷体，正文使用 Noto Serif SC 或系统宋体。展示字保留清晰的衬线和笔画反差。正文以阅读和浏览数据为主，公共页面使用衬线体系，Almarai 等圆润几何字体不在本套设计范围内。

| 层级 | 规格与用途 |
| --- | --- |
| 首屏品牌字 | 字重 500，字号按断点设定，行高 0.85，仅用于 SoloFirm 字标 |
| 栏目标题 | 字重 400，2–4rem，行高 0.95，用于介绍和区块标题 |
| 页面与卡片标题 | 字重 700，1.25–2rem，行高 1.1 |
| 正文 | 字重 400，1rem，行高 1.5，说明文字和记录通常控制在 65–75 字符 |
| 标签 | 字重 700，0.75rem，行高 1.2，用于元数据、筛选器、导航和状态 |

## 层次与组件

页面通过纸面层次、1px 边框、留白和媒体覆盖层建立层级。组件悬停时只调整位置或色调。公共界面避免常驻阴影、文字阴影、渐变文字、发光和玻璃效果。

- **按钮**。主要按钮使用墨色背景、纸色文字和全圆角。次要按钮使用纸色背景、墨色文字、灰边与全圆角。第三级按钮为透明底和墨色文字。悬停微调色调或间距，焦点使用清晰描边，禁用态仍需可读。
- **标签和卡片**。标签使用纸色背景、墨色文字和灰边，并清晰显示状态。功能卡片和分析卡片使用 8px 圆角、`paper-card`、灰边和统一内边距。数据分析桌面四列、平板两列、手机一列。内部数据行使用 `paper-surface`。
- **输入框**。使用浅纸色背景、墨色文字、可辨识的灰边、6px 圆角和墨色焦点环。占位文字要清晰。
- **导航**。首屏保留悬挂式深色胶囊导航与五个公共入口。工作页沿用侧栏与移动端抽屉，当前项使用墨色态，其他项采用纸面色。
- **首页视频**。首屏视频自动播放、循环、静音，并以行内方式展示。第 5.5 秒静帧仅用于首屏外框。`SoloFirm*` 使用单一奶油色，避免渐变、文字阴影、滤镜和衬底。
- **公共数据组件**。筛选、自定义下拉、标签、分页、表格、列表、徽标、空态、错误、详情元数据和登录控件共用设计变量与状态表现。

## 变更检查

- 保留现有功能、路由、筛选、控件、API 调用、来源、导出、分析区块、联系入口、认证操作和 SVG 品牌标记。
- 保留首屏视频和下方功能卡片的视频播放方式。纸面区维持统一的视觉语言与文字对比度。
- 检查桌面、平板和手机宽度。动效期间也应保持内容可读、操作可达。

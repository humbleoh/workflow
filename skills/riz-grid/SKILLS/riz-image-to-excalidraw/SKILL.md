---
name: riz-image-to-excalidraw
description: Use when 需要把图片(png/jpg 截图、架构图、组件图、流程图、UML、白板照片)转写为 Excalidraw 场景文件(.excalidraw JSON)——图片转 excalidraw、看图写 excalidraw、redraw diagram as excalidraw、截图转 excalidraw JSON;或既有转换结果出现文本乱码方块(□)、文字丢失/被占位、文字与形状脱钩、箭头不跟随形状等需要检查修复。只产出 Excalidraw JSON,不生成 PlantUML/draw.io/mermaid。
---

# 图片转 Excalidraw(image → .excalidraw)

## 概述

Excalidraw 文件是严格的 JSON 场景。转换成败取决于三件事:

1. **文字逐字转录**——含中日韩文字,禁止乱码方块,禁止改写
2. **关系用绑定表达**——框内文字用 `containerId`,箭头用 `startBinding`/`endBinding`
3. **相对位置保持**——元素间的左右/上下/包含关系与原图一致;整体平移、缩放、对齐可自行调整

交付前必须运行本技能 `scripts/validate.py` 并清零 ERROR。

## 工作流

### 1. 盘点(先看图,后写 JSON)

用 read 工具读图,先列元素清单再动手:

```
| 角色 | 类型 | bbox(x,y,w,h) | 文字(逐字) | 连接(从→到) |
```

盘点时先做**文字转录测试**:把图中所有可见文字逐条列出。转录不出(中文等 CJK 常见)时,向用户索要图中文字清单,或直接使用任务中已提供的文字清单;清单之外的文字按下方铁律一处理。

坐标直接取图像像素:图像与 Excalidraw 画布都是左上原点、y 轴向下,可 1:1 复用。

### 2. 类型映射

| 图中元素 | type | 要点 |
|---|---|---|
| 方框 | `rectangle` | 圆角框加 `"roundness": {"type": 3}`;虚线框 `"strokeStyle": "dashed"` |
| 圆/椭圆 | `ellipse` | bbox 为外接矩形 |
| 菱形 | `diamond` | bbox 为外接矩形 |
| 带箭头的连线 | `arrow` | `points` 为相对坐标且首点必须是 `[0,0]`;两端加 binding |
| 无箭头的连线 | `line` | 同 arrow,但 `endArrowhead: null` |
| 框内文字 | `text` | `containerId` = 所在形状 id |
| 标题/边上的标签/注记 | `text` | `containerId: null` |
| 视觉上成组的元素 | 任意 | 共享同一 `groupIds` 字符串 |

### 3. 三条铁律

**文字逐字。** 能读到的文字不翻译、不改写、不概括:图中是"批准"就写"批准",不是"处理"。**读不出的文字(常见:视觉层无法解析 CJK)绝不编造**——凭印象写出"看起来像"的字比留空更糟。按下列情形处理:

- 用户可交互 → 先向用户要这些文字,再交付;
- 被要求不提问/批处理 → 该文字写成唯一编号占位符 `[待补#1]`、`[待补#2]`…,并在交付回复中**逐条列出**每个占位符对应的元素和位置。

禁止:交付不含占位说明的场景、用重复的同一个占位符、把猜测当转录。写完文件后必须重读输出文件:出现 □(U+25A1)或 �(U+FFFD)即转录失败,回原图(或文字清单)重写该条。

**关系 = 绑定。** 框内文字必须 `containerId` 绑定,且形状的 `boundElements` 回列该 text(`textAlign: "center"`, `verticalAlign: "middle"`,x/y/w/h 与形状一致)。箭头必须 `startBinding`/`endBinding`.`elementId` 指向两端形状,且两端形状的 `boundElements` 各自回列该箭头。只把坐标摆得接近不算完成——用户拖动形状时,文字与箭头必须跟随。

**相对位置。** 全部元素的左右、上下、包含关系与原图一致;尺寸与对齐可调整。

### 4. 最小模板

文件骨架:

```json
{
  "type": "excalidraw",
  "version": 2,
  "source": "image-to-excalidraw",
  "elements": [],
  "appState": { "viewBackgroundColor": "#ffffff" },
  "files": {}
}
```

矩形 + 框内文字(其余类型同字段结构,只换 type/几何):

```json
{
  "id": "rect-1", "type": "rectangle",
  "x": 100, "y": 100, "width": 200, "height": 80, "angle": 0,
  "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid",
  "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100,
  "groupIds": [], "frameId": null, "roundness": { "type": 3 }, "seed": 1001,
  "version": 1, "versionNonce": 2001, "isDeleted": false,
  "boundElements": [
    { "id": "text-1", "type": "text" },
    { "id": "arrow-1", "type": "arrow" }
  ],
  "updated": 1700000000000, "link": null, "locked": false
},
{
  "id": "text-1", "type": "text",
  "x": 100, "y": 100, "width": 200, "height": 80, "angle": 0,
  "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid",
  "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100,
  "groupIds": [], "frameId": null, "roundness": null, "seed": 1002,
  "version": 1, "versionNonce": 2002, "isDeleted": false, "boundElements": null,
  "updated": 1700000000000, "link": null, "locked": false,
  "text": "应用服务器", "fontSize": 20, "fontFamily": 1,
  "textAlign": "center", "verticalAlign": "middle",
  "containerId": "rect-1", "originalText": "应用服务器", "lineHeight": 1.25
}
```

绑定箭头(x,y = 起点;points 相对起点;首点恒为 [0,0]):

```json
{
  "id": "arrow-1", "type": "arrow",
  "x": 300, "y": 140, "width": 100, "height": 0, "angle": 0,
  "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid",
  "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100,
  "groupIds": [], "frameId": null, "roundness": { "type": 2 }, "seed": 1003,
  "version": 1, "versionNonce": 2003, "isDeleted": false, "boundElements": null,
  "updated": 1700000000000, "link": null, "locked": false,
  "points": [[0, 0], [100, 0]],
  "startBinding": { "elementId": "rect-1", "focus": 0, "gap": 1, "fixedPoint": [1, 0.5] },
  "endBinding": { "elementId": "rect-2", "focus": 0, "gap": 1, "fixedPoint": [0, 0.5] },
  "lastCommittedPoint": null, "startArrowhead": null, "endArrowhead": "arrow"
}
```

独立文字(标题、边标签、注记):同 text-1,但 `containerId: null`、`textAlign: "left"`、`verticalAlign: "top"`,x/y 为文字左上角;多行文本 text 中直接用 `\n`。

### 5. 验证与交付

```bash
python3 <本技能目录>/scripts/validate.py 输出.excalidraw
```

修复全部 ERROR(WARN 也应清零),然后自查:

- [ ] 重读输出文件,无 □(U+25A1)、无 �(U+FFFD)
- [ ] 若有 `[待补#n]` 占位符:编号唯一,且交付回复中逐条列出
- [ ] 每个框内文字都有 `containerId`,且形状 `boundElements` 回列
- [ ] 每条箭头都有 `startBinding`/`endBinding`,且两端形状回列
- [ ] validate.py 最后一行是 `OK`

## 常见错误

| 症状 | 原因 | 修复 |
|---|---|---|
| 文字全是 □□□ | CJK 转录失败 | 回原图逐字重写;重读文件确认 |
| "批准"变成"处理"、注记被编造 | 凭印象改写/脑补 | 逐字转录;读不出按占位符规则并报告 |
| 文字丢失或全是同一个占位符 | 视觉层无法解析 CJK,静默放弃 | 向用户要文字清单;或唯一编号占位符 + 交付时逐条列出 |
| 拖动形状,文字不跟随 | text 未绑 `containerId` | 补 containerId + boundElements 回列 |
| 箭头悬空,不吸附形状 | 缺 startBinding/endBinding | 补双向绑定 |
| 箭头整体错位 | points 首点不是 [0,0] | points 是相对 x,y 的坐标,首点恒为 [0,0] |
| 元素不可见 | width/height 为 0 或负数 | 形状必须正尺寸;arrow/line 允许单轴为 0 |

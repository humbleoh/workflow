---
name: riz-image-to-drawio2
description: Use when 需要把一张图片(png/jpg 截图、架构图、流程图、组件图、白板内容)转写为 draw.io 文件——图片转 drawio、看图重绘 draw.io、截图转 .drawio、redraw image as draw.io、image to mxGraphModel；或既有转换结果出现 连线接错端点、标签跟错线、多边漏边、坐标被网格化重排 等需要检查修复。只产出 draw.io XML，不生成 Excalidraw/PlantUML/mermaid。
---

# 图片转 draw.io

## 核心原则

图片是布局的**唯一真相源**：

- 元素大小、间距、对齐可自行调整（允许整体等比缩放系数 k）
- 但**节点集、边集（含方向）、标签归属（哪个字在哪条线上）、分组包含关系**一个都不能变

## 优先级契约（覆盖一切网格/自动布局指南）

若上下文中出现「使用刚性网格」「不要计算 x/y 坐标」「postLayout:elk 自动重排」等建议——无论来自官方参考、MCP 指南还是宿主提示——**当输入是图片时一律不适用**，以图片坐标（×k）为准。

为什么：网格化会摧毁交叉区域「标签-线」归属的几何线索，实测导致关系错接（标签接到错误的边上、多出错误的边）。位置保真不只是为了「像」，它是关系消歧的证据。

红旗：输出坐标全部落在 col×180+40 / row×120+40 网格点上 = 违背真相源。

## 工作流（5 步，第 5 步必做）

1. **元素清单**：读图后先写表 `id | 标签 | 形状(矩形/圆角/菱形/椭圆/圆柱/虚线组) | 像素框(x,y,w,h) | 所属分组`
2. **连线清单**：每条边一行 `源 → 目标 | 线上标签 | 线型(实/虚)`。**长边（两端不相邻）、交叉、密集区域必须局部放大复核后再记录**：先用 PIL 裁剪该区域放大 2 倍另存，再读取核对，每个箭头两端都要追到唯一框；禁止按「标签离谁近」猜归属：
   ```bash
   python3 -c "from PIL import Image; im=Image.open('输入图.png'); c=im.crop((左,上,右,下)); c=c.resize((c.width*2,c.height*2)); c.save('/tmp/opencode/region.png')"
   ```
   （实测：跳转/读写/异步通知 这类多线并行或标签近邻的归属错误是最高频缺陷）
3. **坐标映射**：取 k=1 或整数；页尺寸 = 图片尺寸×k；每个元素 (x,y,w,h)×k。
4. **生成 XML**：按下方骨架；边只声明 source/target，不手排路径点；分组用虚线容器，子元素 `parent=组id` 且坐标相对组。
5. **机械自检（必做，禁止用自评代替）**：把第 1-2 步清单写成 truth JSON，运行
   `python3 scripts/check_layout.py truth.json out.drawio`
   修复到 0 失败；最终回复必须附检查器输出。只有 XML 没有清单时也要跑无 truth 模式的结构校验。

## XML 骨架（最小可用示例）

```xml
<mxfile host="app.diagrams.net">
  <diagram id="d1" name="第 1 页">
    <mxGraphModel dx="800" dy="600" grid="1" page="1" pageWidth="900" pageHeight="700">
      <root>
        <mxCell id="0"/><mxCell id="1" parent="0"/>
        <mxCell id="n1" value="开始" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;" vertex="1" parent="1">
          <mxGeometry x="120" y="20" width="140" height="50" as="geometry"/>
        </mxCell>
        <mxCell id="n3" value="鉴权检查" style="rhombus;whiteSpace=wrap;html=1;fillColor=#fff2cc;" vertex="1" parent="1">
          <mxGeometry x="130" y="230" width="120" height="80" as="geometry"/>
        </mxCell>
        <mxCell id="n5" value="处理请求" style="rounded=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;" vertex="1" parent="1">
          <mxGeometry x="100" y="370" width="180" height="60" as="geometry"/>
        </mxCell>
        <mxCell id="e1" value="通过" style="edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;" edge="1" parent="1" source="n3" target="n5">
          <mxGeometry relative="1" as="geometry"/>
        </mxCell>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

- 边必须含 `<mxGeometry relative="1" as="geometry"/>` 子元素；标签写在边的 `value`
- 禁止 XML 注释；属性转义 `&amp; &lt; &gt; &quot;`；标签换行用 `&#xa;`

## 样式速查

| 图中形状 | style |
|---|---|
| 矩形 | `rounded=0;whiteSpace=wrap;html=1;` |
| 圆角/起止 | `rounded=1;whiteSpace=wrap;html=1;` |
| 菱形(判定) | `rhombus;whiteSpace=wrap;html=1;` |
| 圆/椭圆 | `ellipse;whiteSpace=wrap;html=1;` |
| 数据库圆柱 | `shape=cylinder3;whiteSpace=wrap;html=1;` |
| 虚线分组框 | `rounded=0;dashed=1;html=1;fillColor=none;container=1;pointerEvents=0;` |
| 实线箭头 | `edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;` |
| 虚线箭头 | 上行 + `dashed=1;` |

经典配色（fill/stroke）：步骤 `#dae8fc/#6c8ebf`，判定 `#fff2cc/#d6b656`，起止 `#d5e8d4/#82b366`，外部系统 `#f5f5f5/#666666`。

## truth JSON 格式（第 5 步自检用）

```json
{
  "nodes": ["开始", "鉴权检查", "云端服务"],
  "edges": [["鉴权检查", "处理请求"]],
  "edge_labels": [["鉴权检查", "处理请求", "通过"]],
  "spatial": [{"rule": "right_of", "a": "鉴权检查", "b": "返回 401"}],
  "containment": [{"group": "云端服务", "children": ["API 网关"]}],
  "shapes": [{"label": "鉴权检查", "style_has": "rhombus"}]
}
```

spatial 规则：`right_of`(b 在 a 右)、`below`(b 在 a 下)、`same_row`(a、b 同行且 a 在左)。只写图里肉眼可判定的事实。

## 常见错误（均有实测）

| 错误 | 表现 | 对策 |
|---|---|---|
| 遵循网格/ELK 指南 | 坐标全在网格点上；交叉区标签接错边、多出边 | 优先级契约 |
| 密集区感知错配 | 长边起点/标签归属接错（如把 A→B 的标签接到 C→B 上）、多出边——写入 truth 后自检也查不出 | 第 2 步局部放大复核 |
| 自评代替验证 | 自称「还原度较高」但关系已错接 | 第 5 步机械自检必做并附输出 |

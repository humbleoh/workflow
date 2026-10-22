#!/usr/bin/env python3
"""structure.py <file.svg> — 从 PlantUML 渲染的 SVG 提取结构表（stdout，Markdown）。

提取内容：元素清单（含分组归属与包围盒坐标）、行带/列带次序、边表（含虚实线）。
用途：与「原图盘点清单」逐项比对，机器提取的结构不怕看走眼。
不支持的结构（sequence/activity/class/state 等）会被显式报告，不会静默出空表。
"""
import sys
import xml.etree.ElementTree as ET

NS = "{http://www.w3.org/2000/svg}"


def txt(el):
    return " ".join(t.text for t in el.iter(f"{NS}text") if t.text and t.text.strip()).strip()


def bbox(el):
    """组内 rect/ellipse/path 的并集包围盒（database 圆柱体等只有 path）"""
    import re
    xs, ys, xe, ye = [], [], [], []
    for r in el.iter(f"{NS}rect"):
        try:
            x, y = float(r.get("x", 0)), float(r.get("y", 0))
            w, h = float(r.get("width", 0)), float(r.get("height", 0))
        except ValueError:
            continue
        if w > 0 and h > 0:
            xs.append(x); ys.append(y); xe.append(x + w); ye.append(y + h)
    for e in el.iter(f"{NS}ellipse"):
        try:
            cx, cy = float(e.get("cx", 0)), float(e.get("cy", 0))
            rx, ry = float(e.get("rx", 0)), float(e.get("ry", 0))
        except ValueError:
            continue
        if rx > 0 and ry > 0:
            xs.append(cx - rx); ys.append(cy - ry); xe.append(cx + rx); ye.append(cy + ry)
    for p in el.iter(f"{NS}path"):
        d = p.get("d", "")
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
        if len(nums) >= 4:
            px, py = nums[0::2], nums[1::2]
            xs.append(min(px)); ys.append(min(py)); xe.append(max(px)); ye.append(max(py))
    for pg in el.iter(f"{NS}polygon"):
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", pg.get("points", ""))]
        if len(nums) >= 4:
            px, py = nums[0::2], nums[1::2]
            xs.append(min(px)); ys.append(min(py)); xe.append(max(px)); ye.append(max(py))
    if not xs:
        return None
    return min(xs), min(ys), max(xe), max(ye)


def overlap(a, b):
    """纵向重叠占较小者高度的比例"""
    inter = min(a[3], b[3]) - max(a[1], b[1])
    if inter <= 0:
        return 0.0
    smaller = min(a[3] - a[1], b[3] - b[1])
    return inter / smaller if smaller > 0 else 0.0


def bands(items, axis):
    """axis='y': 行带(横向带,带内按 x 排序); axis='x': 列带(纵向带,带内按 y 排序)"""
    ovl = overlap if axis == "y" else xoverlap
    i = 1 if axis == "y" else 0
    ordered = sorted(items, key=lambda it: (it["box"][i] + it["box"][i + 2]) / 2)
    groups = []
    for it in ordered:
        if groups and ovl(groups[-1][0]["box"], it["box"]) >= 0.5:
            groups[-1].append(it)
        else:
            groups.append([it])
    for g in groups:
        g.sort(key=lambda it: (it["box"][0] + it["box"][2]) / 2 if axis == "y"
               else (it["box"][1] + it["box"][3]) / 2)
    return groups


def xoverlap(a, b):
    inter = min(a[2], b[2]) - max(a[0], b[0])
    if inter <= 0:
        return 0.0
    smaller = min(a[2] - a[0], b[2] - b[0])
    return inter / smaller if smaller > 0 else 0.0


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: structure.py <file.svg>")
    tree = ET.parse(sys.argv[1])
    root = tree.getroot()

    clusters, entities, links, notes = {}, {}, {}, {}

    for g in tree.iter(f"{NS}g"):
        cls = g.get("class", "")
        if cls == "cluster":
            clusters[g.get("id")] = {"id": g.get("id"), "label": txt(g), "box": bbox(g)}
        elif cls == "entity":
            qname = g.get("data-qualified-name", "")
            if qname.startswith("GMN"):  # 悬浮标注(note)，非结构元素
                notes[g.get("id")] = {"label": txt(g), "box": bbox(g)}
                continue
            entities[g.get("id")] = {"id": g.get("id"), "el": g, "label": txt(g), "box": bbox(g)}
        elif cls == "link":
            links[g.get("id")] = {
                "a": g.get("data-entity-1"), "b": g.get("data-entity-2"),
                "label": txt(g),
                "dashed": any("stroke-dasharray" in (p.get("style", "") or "")
                              for p in g.iter(f"{NS}path")),
            }

    w = root.get("width", "").replace("px", "")
    print(f"# 结构表: {sys.argv[1]}")
    print(f"- SVG 尺寸: {w} x {root.get('height', '')}")
    print(f"- 元素 {len(entities)} 个, 分组 {len(clusters)} 个, 连线 {len(links)} 条")

    if not entities:
        print("\n⚠️ 未识别出任何元素——可能是 sequence/activity/class/state 等不输出 "
              "entity/cluster 结构的图类型。本表不可用，请回退为纯视觉对比。")
        return

    # 分组归属：SVG 中 cluster 与 entity 是兄弟节点，用几何包含判定
    # （元素中心落在 cluster 包围盒内，取面积最小的包含者）
    def owner(box):
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        best, best_area = None, float("inf")
        for cid, c in clusters.items():
            if not c["box"]:
                continue
            bx, by, ex, ey = c["box"]
            area = (ex - bx) * (ey - by)
            if bx <= cx <= ex and by <= cy <= ey and area < best_area:
                best, best_area = cid, area
        return best

    for e in entities.values():
        e["cluster"] = owner(e["box"]) if e["box"] else None

    # 方向猜测：整体宽高比
    xs = [e["box"][0] for e in entities.values() if e["box"]]
    xe = [e["box"][2] for e in entities.values() if e["box"]]
    ys = [e["box"][1] for e in entities.values() if e["box"]]
    ye = [e["box"][3] for e in entities.values() if e["box"]]
    layout_w, layout_h = max(xe) - min(xs), max(ye) - min(ys)
    lr = layout_w > layout_h * 1.2
    print(f"- 方向猜测: {'左右 (LR)' if lr else '上下 (TB)'} (布局区 {layout_w:.0f}x{layout_h:.0f})")

    items = [e for e in entities.values() if e["box"]]
    unit, axis = ("列", "x") if lr else ("行", "y")
    print(f"\n## 全局{unit}带（{'从左到右' if lr else '从上到下'}，带内{'从上到下' if lr else '从左到右'}）")
    for i, g in enumerate(bands(items, axis), 1):
        names = []
        for it in g:
            cl = clusters.get(it["cluster"])
            names.append(f"{cl['label']}/{it['label']}" if cl else it["label"])
        print(f"{unit}{i}: {' | '.join(names)}")

    print("\n## 分组归属")
    by_cluster = {}
    for e in items:
        by_cluster.setdefault(e["cluster"], []).append(e)
    for cid, members in sorted(by_cluster.items(), key=lambda kv: kv[1][0]["box"][1]):
        cname = clusters[cid]["label"] if cid else "（无分组）"
        members.sort(key=lambda e: (e["box"][1], e["box"][0]))
        print(f"- {cname}: " + "、".join(m["label"] for m in members))

    if notes:
        print("\n## 悬浮标注(note)")
        for n in sorted(notes.values(), key=lambda n: (n["box"][1], n["box"][0]) if n["box"] else (0, 0)):
            print(f"- {n['label']}")

    if links:
        print("\n## 连线")
        for lk in sorted(links.values(), key=lambda l: (l["a"] or "", l["b"] or "")):
            la = entities.get(lk["a"], {}).get("label", lk["a"])
            lb = entities.get(lk["b"], {}).get("label", lk["b"])
            style = "虚线" if lk["dashed"] else "实线"
            tag = f"「{lk['label']}」" if lk["label"] else ""
            print(f"- {la} --> {lb} ({style}) {tag}")


if __name__ == "__main__":
    main()

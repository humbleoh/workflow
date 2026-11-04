#!/usr/bin/env python3
"""structure.py <file.drawio> — 从 .drawio 提取结构表（stdout，Markdown）。纯标准库。

提取：节点（含容器归属、绝对坐标、形状）、容器成员、行带次序、边表（方向/实虚/标签）。
警告（对应实测翻车点，逐条消除或在记分卡说明）：
  ⚠️ 假分组框（大矩形却无任何子节点/无 parent 挂载）
  ⚠️ 脱离边的浮动文本（text 样式且父不是边 —— 边标签必须写在边的 value 上）
  ⚠️ 缺 source/target 的边
  ⚠️ 同层节点包围盒重叠
用法：与 inventory.md 逐项核对。
"""
import base64
import re
import sys
import xml.etree.ElementTree as ET
import zlib


def page_root(path):
    """支持 mxfile 包裹（压缩/未压缩页）与裸 mxGraphModel 两种存法"""
    tree = ET.parse(path)
    root = tree.getroot()
    if root.tag == "mxGraphModel":
        return root
    for d in root.iter("diagram"):
        txt = (d.text or "").strip()
        if not txt:
            continue
        if "<" in txt:
            return ET.fromstring(txt)
        try:
            raw = base64.b64decode(txt + "===")
            return ET.fromstring(zlib.decompress(raw, -15).decode("utf-8"))
        except Exception:
            m = re.search(r"<mxGraphModel.*</mxGraphModel>", ET.tostring(d, encoding="unicode"), re.S)
            if m:
                return ET.fromstring(m.group(0))
    return root.find(".//mxGraphModel")


def kind(style):
    s = style or ""
    if "rhombus" in s:
        return "菱形"
    if "cylinder" in s:
        return "圆柱"
    if "shape=cloud" in s:
        return "云"
    if "ellipse" in s:
        return "椭圆/圆"
    if s.replace(" ", "").startswith("text"):
        return "文本"
    if "swimlane" in s:
        return "泳道容器"
    return "矩形"


def dash(style):
    m = re.search(r"dashed=(\d)", style or "")
    return "虚线" if (m and m.group(1) == "1") else "实线"


def label(v):
    return (v or "").replace("\n", " ").strip()


def geo(c):
    g = c.find("mxGeometry")
    if g is None:
        return None, None, None, None
    try:
        return (float(g.get("x", 0) or 0), float(g.get("y", 0) or 0),
                float(g.get("width", 0) or 0), float(g.get("height", 0) or 0))
    except ValueError:
        return None, None, None, None


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: structure.py <file.drawio>")
    root = page_root(sys.argv[1])
    if root is None:
        sys.exit("错误: 未找到 mxGraphModel")

    containers, nodes, edges, texts = {}, {}, [], []
    for c in root.iter("mxCell"):
        if c.get("vertex") == "1":
            x, y, w, h = geo(c)
            rec = {"id": c.get("id"), "label": label(c.get("value")),
                   "style": c.get("style") or "", "parent": c.get("parent"),
                   "x": x, "y": y, "w": w, "h": h}
            st = rec["style"].replace(" ", "")
            if "swimlane" in rec["style"] or "container=1" in rec["style"] or st.startswith("group"):
                containers[rec["id"]] = rec
            elif st.startswith("text"):
                texts.append(rec)
            else:
                nodes[rec["id"]] = rec
        elif c.get("edge") == "1":
            edges.append({"id": c.get("id"), "label": label(c.get("value")),
                          "source": c.get("source"), "target": c.get("target"),
                          "style": c.get("style") or "",
                          "has_geom": c.find("mxGeometry") is not None})

    def abs_pos(n):
        """相对坐标 → 绝对坐标（沿容器链累加）"""
        x, y = n["x"] or 0, n["y"] or 0
        p = containers.get(n["parent"])
        guard = 0
        while p is not None and guard < 20:
            x += p["x"] or 0
            y += p["y"] or 0
            p = containers.get(p["parent"])
            guard += 1
        return x, y

    def owner_of(n):
        if n["parent"] in containers:
            return n["parent"]
        # 几何兜底：中心落在最小容器框内
        if n["x"] is None:
            return None
        nx, ny = abs_pos(n)
        cx, cy = nx + (n["w"] or 0) / 2, ny + (n["h"] or 0) / 2
        best, best_area = None, float("inf")
        for cid, cr in containers.items():
            ax, ay = abs_pos(cr)
            if ax <= cx <= ax + (cr["w"] or 0) and ay <= cy <= ay + (cr["h"] or 0):
                area = (cr["w"] or 1) * (cr["h"] or 1)
                if area < best_area:
                    best, best_area = cid, area
        return best

    for n in nodes.values():
        n["container"] = owner_of(n)

    def nm(i):
        n = nodes.get(i) or containers.get(i)
        return (n["label"] or n["id"]) if n else (i or "?")

    print(f"# 结构表: {sys.argv[1]}")
    print(f"- 节点 {len(nodes)} 个, 容器 {len(containers)} 个, 边 {len(edges)} 条")

    placed = [(n, *abs_pos(n)) for n in nodes.values() if n["x"] is not None]
    placed.sort(key=lambda t: (round(t[2] / 60), t[1]))
    print("\n## 节点（行带序，行带≈绝对y/60）")
    prev_b = None
    for n, x, y in placed:
        b = round(y / 60)
        if b != prev_b:
            print(f"\n行带~{b}:")
            prev_b = b
        print(f"  [{kind(n['style'])}] {n['label'] or '(无标签)'} @({x:.0f},{y:.0f}) "
              f"{(n['w'] or 0):.0f}x{(n['h'] or 0):.0f} 容器={nm(n['container']) if n['container'] else '无'}")

    print("\n## 容器")
    for c in containers.values():
        members = [n["label"] for n in nodes.values() if n["container"] == c["id"]]
        print(f"- {c['label'] or c['id']}: {'、'.join(members) if members else '(空)'}")

    print("\n## 边")
    for e in sorted(edges, key=lambda e: (nm(e["source"]), nm(e["target"]))):
        tag = f"「{e['label']}」" if e["label"] else ""
        noarrow = " ⚠️缺geometry子元素" if not e["has_geom"] else ""
        print(f"- {nm(e['source'])} --> {nm(e['target'])} ({dash(e['style'])}) {tag}{noarrow}")

    print("\n## 警告")
    warned = False
    edge_ids = set()
    for e in edges:
        edge_ids.update(x for x in (e["source"], e["target"]) if x)
    # 假分组框①：矩形几何上包住了别的节点，但那些节点没挂它当 parent（视觉包含≠容器）
    for n in nodes.values():
        if (n["w"] or 0) < 160 or (n["h"] or 0) < 80:
            continue
        xs, ys = abs_pos(n)
        xe, ye = xs + (n["w"] or 0), ys + (n["h"] or 0)
        captives = []
        for m in nodes.values():
            if m is n or m["x"] is None:
                continue
            mx, my = abs_pos(m)
            if xs < mx + (m["w"] or 0) / 2 < xe and ys < my + (m["h"] or 0) / 2 < ye and m["container"] != n["id"]:
                captives.append(m["label"] or m["id"])
        if captives:
            print(f"- ⚠️ 假分组框嫌疑: 「{n['label'] or n['id']}」视觉上包住了 {('、'.join(captives))} 但未做容器挂载——分组必须用 swimlane 容器 + 成员 parent")
            warned = True
    # 假分组框②：大框无成员、也无任何边连到它（孤立的空分组框，成员多半丢了）
    for n in nodes.values():
        if (n["w"] or 0) >= 200 and (n["h"] or 0) >= 100 and n["id"] not in edge_ids:
            has_captive = any(m["container"] == n["id"] for m in nodes.values())
            if not has_captive:
                print(f"- ⚠️ 空分组框嫌疑: 「{n['label'] or n['id']}」无成员也无连线——若是分组，成员 parent 挂载丢了")
                warned = True
    # 浮动文本（非边子节点）
    for t in texts:
        if t["parent"] not in (e["id"] for e in edges):
            print(f"- ⚠️ 脱边浮动文本: 「{t['label']}」——若是边标签，必须写进边的 value，不能用独立文本格")
            warned = True
    # 缺 source/target
    for e in edges:
        if not e["source"] or not e["target"]:
            print(f"- ⚠️ 边缺 source/target 引用: 「{e['label'] or e['id']}」")
            warned = True
    # 同父节点重叠
    sib = {}
    for n in nodes.values():
        sib.setdefault(n["parent"], []).append(n)
    for members in sib.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if a["x"] is None or b["x"] is None:
                    continue
                ax, ay = abs_pos(a)
                bx, by = abs_pos(b)
                ow = min(ax + (a["w"] or 0), bx + (b["w"] or 0)) - max(ax, bx)
                oh = min(ay + (a["h"] or 0), by + (b["h"] or 0)) - max(ay, by)
                if ow > 0 and oh > 0:
                    inter = ow * oh
                    smaller = min((a["w"] or 1) * (a["h"] or 1), (b["w"] or 1) * (b["h"] or 1))
                    if inter > 0.3 * smaller:
                        print(f"- ⚠️ 节点重叠: 「{a['label']}」与「{b['label']}」交叠 {inter / smaller:.0%}")
                        warned = True
    if not warned:
        print("- （无）")


if __name__ == "__main__":
    main()

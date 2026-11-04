#!/usr/bin/env python3
"""check_layout.py — draw.io 转换自检（riz-image-to-drawio2 随附脚本）

用法:
  python3 check_layout.py out.drawio              # 结构校验（无 truth）
  python3 check_layout.py truth.json out.drawio   # 全量校验（结构 + 节点/连线/标签/方位/包含/形状）

truth.json 格式见 SKILL.md。退出码 0=全过，1=有失败。仅用 Python 标准库。
"""
import json, sys, xml.etree.ElementTree as ET

def norm(s): return (s or "").replace(" ", "").replace("　", "").replace("\n", "")

class Graph:
    def __init__(self, path):
        self.ok, self.err = True, ""
        self.vertices, self.edges, self.struct = {}, [], []
        try:
            self.root = ET.parse(path).getroot()
        except Exception as e:
            self.ok, self.err = False, str(e); return
        if self.root.tag != "mxfile" and self.root.tag != "mxGraphModel" and self.root.find(".//mxGraphModel") is None:
            self.ok, self.err = False, "找不到 mxGraphModel"; return
        raw_v, seen = {}, set()
        for c in self.root.iter("mxCell"):
            cid = c.get("id")
            if cid in seen: self.struct.append(f"重复 id: {cid}")
            seen.add(cid)
            if c.get("vertex") == "1":
                g = c.find("mxGeometry")
                raw_v[cid] = dict(value=c.get("value") or "", style=c.get("style") or "",
                                  parent=c.get("parent") or "1",
                                  x=float(g.get("x", 0) if g is not None else 0),
                                  y=float(g.get("y", 0) if g is not None else 0),
                                  w=float(g.get("width", 0) if g is not None else 0),
                                  h=float(g.get("height", 0) if g is not None else 0))
                if g is None: self.struct.append(f"顶点 {cid} 缺 mxGeometry")
                elif raw_v[cid]["w"] <= 0 or raw_v[cid]["h"] <= 0:
                    self.struct.append(f"顶点 {cid} 宽/高为 0")
            elif c.get("edge") == "1":
                e = dict(id=cid, value=c.get("value") or "", source=c.get("source"), target=c.get("target"))
                self.edges.append(e)
                if c.find("mxGeometry") is None:
                    self.struct.append(f"边 {cid} 缺 mxGeometry 子元素")
        ids = set(raw_v) | {"0", "1"}
        for e in self.edges:
            if not e["source"] or not e["target"]:
                self.struct.append(f"边 {e['id']} 未同时声明 source/target")
            elif e["source"] not in ids or e["target"] not in ids:
                self.struct.append(f"边 {e['id']} 的 source/target 引用了不存在的节点")
        def abs_pos(cid, depth=0):
            v = raw_v.get(cid)
            if v is None or depth > 8: return 0.0, 0.0
            px, py = abs_pos(v["parent"], depth + 1)
            return v["x"] + px, v["y"] + py
        for cid, v in raw_v.items():
            ax, ay = abs_pos(cid)
            self.vertices[cid] = dict(**v, ax=ax, ay=ay, cx=ax + v["w"] / 2, cy=ay + v["h"] / 2)

    def match(self, label):
        n = norm(label)
        ids = [cid for cid, v in self.vertices.items() if norm(v["value"]) == n]
        if ids: return ids
        return [cid for cid, v in self.vertices.items() if n and n in norm(v["value"])]

def lint(g):
    fails = []
    for s in g.struct: fails.append(s); print("FAIL " + s)
    print(f"结构: {len(g.vertices)} 顶点, {len(g.edges)} 边" + ("" if fails else " 全部合法"))
    return fails

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); sys.exit(1)
    if len(args) == 1:
        g = Graph(args[0])
        if not g.ok: print(f"FAIL XML 解析: {g.err}"); sys.exit(1)
        print("PASS XML 可解析")
        sys.exit(1 if lint(g) else 0)
    truth = json.load(open(args[0])); g = Graph(args[1]); fails = []
    def rec(cond, msg):
        print(("PASS " if cond else "FAIL ") + msg)
        if not cond: fails.append(msg)
    if not g.ok: print(f"FAIL XML 解析: {g.err}"); sys.exit(1)
    rec(True, "XML 可解析")
    fails += lint(g)
    label2id = {}
    for n in truth.get("nodes", []):
        ids = g.match(n); label2id[n] = ids[0] if ids else None
        rec(bool(ids), f"节点出现: {n}" + ("" if ids else " ❌缺失"))
    have = {(e["source"], e["target"]) for e in g.edges if e["source"] and e["target"]}
    def vl(cid): return next((n for n, i in label2id.items() if i == cid), None)
    for s, t in truth.get("edges", []):
        sid, tid = label2id.get(s), label2id.get(t)
        rec((sid, tid) in have, f"连线接线: {s} → {t}" + ("" if (sid, tid) in have else " ❌未按 id 连接或缺失"))
    want = {(label2id.get(s), label2id.get(t)) for s, t in truth.get("edges", [])}
    extra = [(vl(a), vl(b)) for a, b in have - want if vl(a) and vl(b)]
    rec(not extra, "无多余连线" + ("" if not extra else f" ❌多出: {extra}"))
    for s, t, lab in truth.get("edge_labels", []):
        sid, tid = label2id.get(s), label2id.get(t)
        hit = any(e["source"] == sid and e["target"] == tid and norm(lab) in norm(e["value"]) for e in g.edges)
        rec(hit, f"连线标签: {s}→{t} '{lab}'")
    V, get = g.vertices, lambda n: V.get(label2id.get(n)) if label2id.get(n) else None
    for sp in truth.get("spatial", []):
        a, b, r = get(sp["a"]), get(sp["b"]), sp["rule"]
        if not a or not b: rec(False, f"方位 {sp['a']} {r} {sp['b']} ❌节点缺失"); continue
        if r == "right_of": ok = b["ax"] >= a["cx"] - 1
        elif r == "below": ok = b["ay"] >= a["ay"] + a["h"] - 25
        elif r == "same_row":
            vov = min(a["ay"]+a["h"], b["ay"]+b["h"]) - max(a["ay"], b["ay"])
            ok = a["cx"] < b["cx"] and a["ax"]+a["w"] <= b["ax"] + 40 and vov > 0.3 * min(a["h"], b["h"])
        else: ok = False
        rec(ok, f"方位: {sp['a']} {r} {sp['b']}" + ("" if ok else " ❌"))
    for ct in truth.get("containment", []):
        if "group" in ct and "children" in ct:
            G = get(ct["group"])
            if not G: rec(False, f"分组缺失: {ct['group']}"); continue
            for ch in ct["children"]:
                C = get(ch)
                if not C: rec(False, f"组内节点缺失: {ch}"); continue
                inside = G["ax"] <= C["cx"] <= G["ax"]+G["w"] and G["ay"] <= C["cy"] <= G["ay"]+G["h"]
                rec(inside, f"包含: {ct['group']} ⊃ {ch}" + ("" if inside else " ❌中心不在组内"))
        elif ct.get("rule") == "outside":
            G, C = get(ct["group"]), get(ct["a"])
            if not G or not C: rec(False, "outside 校验节点缺失"); continue
            out = not (G["ax"] <= C["cx"] <= G["ax"]+G["w"] and G["ay"] <= C["cy"] <= G["ay"]+G["h"])
            rec(out, f"组外: {ct['a']} 在 {ct['group']} 外" + ("" if out else " ❌被误收进组"))
    for sh in truth.get("shapes", []):
        kws = sh["style_has"] if isinstance(sh["style_has"], list) else [sh["style_has"]]
        v = get(sh["label"])
        if not v: rec(False, f"形状节点缺失: {sh['label']}"); continue
        ok = any(k.lower() in v["style"].lower() for k in kws)
        rec(ok, f"形状: {sh['label']} 含 {kws}" + ("" if ok else f" ❌实际 style={v['style'][:60]}"))
    print(f"\n== {len(truth.get('nodes', []))} 节点图: {len(fails)} 项失败 ==")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()

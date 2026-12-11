#!/usr/bin/env python3
"""Layout checker for image->drawio conversions.

Usage:
  python3 check_layout.py truth.json out.drawio      # truth mode
  python3 check_layout.py out.drawio                 # structure mode

Exits non-zero when any check fails. Prints one line per check.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET

FAILS = []
OKS = []


def ok(msg):
    OKS.append(msg)


def fail(msg):
    FAILS.append(msg)


def parse(path):
    tree = ET.parse(path)
    root = tree.getroot()
    cells = {}
    order = []
    for c in root.iter("mxCell"):
        cid = c.get("id")
        if cid is None:
            continue
        geo = c.find("mxGeometry")
        box = None
        if geo is not None and geo.get("as") == "geometry":
            def f(k):
                v = geo.get(k)
                return float(v) if v not in (None, "") else 0.0
            box = (f("x"), f("y"), f("width"), f("height"))
        elif geo is not None and c.get("edge") == "1":
            box = None
        cells[cid] = {
            "el": c,
            "value": c.get("value") or "",
            "style": c.get("style") or "",
            "vertex": c.get("vertex") == "1",
            "edge": c.get("edge") == "1",
            "source": c.get("source"),
            "target": c.get("target"),
            "parent": c.get("parent"),
            "box": box,
        }
        order.append(cid)
    return cells, order


def norm(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&nbsp;", " ")
    s = s.replace("\n", "").replace("&#xa;", "")
    s = re.sub(r"\s+", "", s)
    return s


def find_vertex_by_label(cells, label):
    tgt = norm(label)
    hits = [c for c in cells.values() if c["vertex"] and not is_text(c) and norm(c["value"]) == tgt]
    if len(hits) > 1:
        # fall back to prefix match (longer labels may have extra text)
        hits = [c for c in hits if norm(c["value"]) == tgt]
    return hits


def resolve_vertex(cells, label):
    hits = find_vertex_by_label(cells, label)
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        subs = [h for h in hits if norm(h["value"]).startswith(norm(label))]
        if len(subs) == 1:
            return subs[0]
    # allow substring containment when unique
    subs = [c for c in cells.values() if c["vertex"] and not is_text(c) and norm(label) and norm(label) in norm(c["value"])]
    if len(subs) == 1:
        return subs[0]
    return None


def structure_mode(cells, order):
    ids = set(cells)
    for cid, c in cells.items():
        if cid in ("0", "1"):
            continue
        if c["parent"] and c["parent"] not in ids:
            fail(f"cell {cid}: parent {c['parent']} missing")
        if c["vertex"] and c["box"] is None:
            fail(f"cell {cid}: vertex without geometry")
        if c["edge"]:
            if c["box"] is not None and not c["source"] and not c["target"]:
                fail(f"cell {cid}: edge with absolute geometry needs source/target")
            if c["source"] and c["source"] not in ids:
                fail(f"cell {cid}: source {c['source']} missing")
            if c["target"] and c["target"] not in ids:
                fail(f"cell {cid}: target {c['target']} missing")
            geo = c["el"].find("mxGeometry")
            if geo is None or geo.get("relative") != "1":
                fail(f"cell {cid}: edge geometry needs relative=1")
    if not FAILS:
        ok(f"structure: {len(cells)} cells, all ids/parents/edges consistent")


def box_of(cells, c):
    b = c["box"]
    if b is None:
        return None
    # account for container parents
    x, y, w, h = b
    p = c["parent"]
    while p and p in cells and cells[p]["box"] is not None:
        pb = cells[p]["box"]
        x += pb[0]
        y += pb[1]
        p = cells[p]["parent"]
    return (x, y, w, h)


def is_text(c):
    return "text;" in c["style"] and "edgeFlow" not in c["style"]


def truth_mode(cells, truth):
    # nodes
    node_cells = {}
    for label in truth.get("nodes", []):
        c = resolve_vertex(cells, label)
        if c is None:
            fail(f"node missing or ambiguous: {label}")
        else:
            node_cells[label] = c
            ok(f"node: {label}")

    # edges
    for src_label, dst_label in truth.get("edges", []):
        src = node_cells.get(src_label) or resolve_vertex(cells, src_label)
        dst = node_cells.get(dst_label) or resolve_vertex(cells, dst_label)
        if src is None or dst is None:
            fail(f"edge {src_label}->{dst_label}: endpoint missing")
            continue
        found = [c for c in cells.values() if c["edge"] and c["source"] == src["el"].get("id") and c["target"] == dst["el"].get("id")]
        if not found:
            fail(f"edge missing: {src_label}->{dst_label}")
        else:
            ok(f"edge: {src_label}->{dst_label}")

    # edge labels
    for src_label, dst_label, text in truth.get("edge_labels", []):
        src = node_cells.get(src_label) or resolve_vertex(cells, src_label)
        dst = node_cells.get(dst_label) or resolve_vertex(cells, dst_label)
        if src is None or dst is None:
            fail(f"label {text}: endpoint missing")
            continue
        found = [
            c for c in cells.values()
            if c["edge"] and c["source"] == src["el"].get("id") and c["target"] == dst["el"].get("id")
            and norm(text) in norm(c["value"])
        ]
        if not found:
            fail(f"edge label missing: {src_label}->{dst_label} [{text}]")
        else:
            ok(f"edge label: {src_label}->{dst_label} [{text}]")

    # shapes
    shapes_iter = []
    for item in truth.get("shapes", []):
        if isinstance(item, dict):
            shapes_iter.append([item["label"], item["style_has"]])
        else:
            shapes_iter.append(list(item))
    for label, need in shapes_iter:
        c = node_cells.get(label) or resolve_vertex(cells, label)
        if c is None:
            fail(f"shape {label}: node missing")
        elif need not in c["style"]:
            fail(f"shape {label}: style lacks {need}")
        else:
            ok(f"shape {label}: {need}")

    # containment
    for item in truth.get("containment", []):
        g = node_cells.get(item["group"]) or resolve_vertex(cells, item["group"])
        if g is None:
            fail(f"group missing: {item['group']}")
            continue
        gid = g["el"].get("id")
        for ch_label in item["children"]:
            ch = node_cells.get(ch_label) or resolve_vertex(cells, ch_label)
            if ch is None:
                fail(f"containment child missing: {ch_label}")
                continue
            p = ch["parent"]
            chain = []
            while p and p in cells:
                chain.append(p)
                p = cells[p]["parent"]
            if gid not in chain:
                fail(f"containment: {ch_label} not under {item['group']}")
            elif ch["box"] is not None and g["box"] is not None:
                gb, cb = g["box"], ch["box"]
                if cb[0] < -1 or cb[1] < -1 or cb[0] + cb[2] > gb[2] + 1 or cb[1] + cb[3] > gb[3] + 1:
                    fail(f"containment: {ch_label} box outside {item['group']}")
                else:
                    ok(f"containment: {ch_label} in {item['group']}")

    # spatial
    for item in truth.get("spatial", []):
        a = node_cells.get(item["a"]) or resolve_vertex(cells, item["a"])
        b = node_cells.get(item["b"]) or resolve_vertex(cells, item["b"])
        if a is None or b is None:
            fail(f"spatial {item['rule']}: node missing {item}")
            continue
        ab, bb = box_of(cells, a), box_of(cells, b)
        if ab is None or bb is None:
            fail(f"spatial {item['rule']}: no box for {item}")
            continue
        acx, acy = ab[0] + ab[2] / 2, ab[1] + ab[3] / 2
        bcx, bcy = bb[0] + bb[2] / 2, bb[1] + bb[3] / 2
        rule = item["rule"]
        good = False
        if rule == "right_of":
            good = acx < bcx - 1
        elif rule == "left_of":
            good = bcx < acx - 1
        elif rule == "below":
            good = acy < bcy - 1
        elif rule == "above":
            good = bcy < acy - 1
        elif rule == "same_row":
            good = abs(acy - bcy) <= max(ab[3], bb[3]) * 0.6 and acx < bcx
        if good:
            ok(f"spatial {rule}: {item['a']} / {item['b']}")
        else:
            fail(f"spatial {rule} violated: {item['a']} ({acx:.0f},{acy:.0f}) / {item['b']} ({bcx:.0f},{bcy:.0f})")


def overlaps(cells):
    """Report vertex overlaps not explained by containment or by known bg groups."""
    verts = [c for c in cells.values() if c["vertex"] and c["box"] is not None and c["parent"] == "1"]
    for i in range(len(verts)):
        for j in range(i + 1, len(verts)):
            a, b = verts[i], verts[j]
            ax, ay, aw, ah = a["box"]
            bx, by, bw, bh = b["box"]
            if ax < bx + bw - 1 and bx < ax + aw - 1 and ay < by + bh - 1 and by < ay + ah - 1:
                # text cells overlapping shapes are fine (labels inside boxes handled by containers)
                if "text;" in a["style"] or "text;" in b["style"]:
                    continue
                fail(f"overlap: {norm(a['value'])[:24]} <-> {norm(b['value'])[:24]}")


def main():
    args = sys.argv[1:]
    if not args:
        print("usage: check_layout.py [truth.json] out.drawio")
        return 2
    if len(args) == 1:
        truth, drawio = None, args[0]
    else:
        truth = json.load(open(args[0], encoding="utf-8"))
        drawio = args[1]
    cells, order = parse(drawio)
    structure_mode(cells, order)
    if truth:
        truth_mode(cells, truth)
    overlaps(cells)

    for line in OKS:
        print("PASS", line)
    for line in FAILS:
        print("FAIL", line)
    print(f"--- {len(OKS)} passed, {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())

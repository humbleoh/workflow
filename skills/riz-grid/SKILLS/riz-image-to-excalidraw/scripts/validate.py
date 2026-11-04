#!/usr/bin/env python3
"""validate.py — structural validator for .excalidraw scene JSON.

Usage: python3 validate.py <file.excalidraw>
Exit 0 = structurally sound; exit 1 = errors found (printed to stdout).
Errors = things that break rendering or restore. Warnings = tolerated but sloppy.
"""
import json, sys

ALLOWED_TYPES = {"rectangle", "ellipse", "diamond", "arrow", "line", "text", "image", "freedraw", "frame"}
STROKE_WIDTHS = {1, 2, 4}
FILL_STYLES = {"hachure", "cross-hatch", "solid"}
STROKE_STYLES = {"solid", "dashed", "dotted"}
POSITIVE_SIZE = {"rectangle", "ellipse", "diamond", "text", "image"}

def run(path):
    errors, warnings = [], []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"ERROR: not valid JSON ({e})")
        return 1

    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        print("ERROR: top-level 'elements' array is missing")
        return 1

    els = data["elements"]
    # pass 1: index all live ids (bindings may reference elements defined later)
    by_id = {}
    for i, el in enumerate(els):
        if not isinstance(el, dict):
            continue
        eid = el.get("id")
        if not eid or not isinstance(eid, str) or el.get("isDeleted", False):
            continue
        if eid in by_id:
            errors.append(f"elements[{i}]: duplicate id '{eid}' (first at elements[{by_id[eid]}])")
        else:
            by_id[eid] = i
    # pass 2: per-element checks
    for i, el in enumerate(els):
        where = f"elements[{i}]"
        if not isinstance(el, dict):
            errors.append(f"{where}: not an object"); continue
        eid = el.get("id")
        t = el.get("type")
        if not eid or not isinstance(eid, str):
            errors.append(f"{where}: missing/invalid id")
        if t not in ALLOWED_TYPES:
            errors.append(f"{where} id={eid}: invalid type '{t}' (allowed: {sorted(ALLOWED_TYPES)})")
            continue
        for k in ("x", "y", "width", "height"):
            v = el.get(k)
            if not isinstance(v, (int, float)):
                errors.append(f"{where} id={eid}: missing/non-numeric {k}")
        for k in ("width", "height"):
            v = el.get(k)
            if isinstance(v, (int, float)) and v < 0:
                errors.append(f"{where} id={eid}: negative {k}={v}")
            if isinstance(v, (int, float)) and v == 0 and t in POSITIVE_SIZE:
                errors.append(f"{where} id={eid}: zero {k} on '{t}' (invisible element)")

        if t in ("arrow", "line"):
            pts = el.get("points")
            if not isinstance(pts, list) or len(pts) < 2:
                errors.append(f"{where} id={eid}: '{t}' needs a 'points' array with >= 2 [x,y] pairs")
            else:
                p0 = pts[0]
                if not (isinstance(p0, list) and len(p0) == 2 and p0[0] == 0 and p0[1] == 0):
                    errors.append(f"{where} id={eid}: points must start at [0,0] (coordinates are relative to x,y); got {p0}")
            for side in ("startBinding", "endBinding"):
                b = el.get(side)
                if b is not None:
                    ref = b.get("elementId") if isinstance(b, dict) else None
                    if ref is not None and ref not in by_id:
                        errors.append(f"{where} id={eid}: {side}.elementId='{ref}' does not exist (dangling binding)")

        if t == "text":
            cid = el.get("containerId")
            if cid is not None and cid not in by_id:
                errors.append(f"{where} id={eid}: containerId='{cid}' does not exist")
            if not isinstance(el.get("text"), str) or not el.get("text", "").strip():
                warnings.append(f"{where} id={eid}: empty text")
            fs = el.get("fontSize")
            if not isinstance(fs, (int, float)) or fs <= 0:
                warnings.append(f"{where} id={eid}: suspicious fontSize={fs}")

        fid = el.get("frameId")
        if fid is not None and fid not in by_id:
            errors.append(f"{where} id={eid}: frameId='{fid}' does not exist")
        elif fid is not None and els[by_id[fid]].get("type") != "frame":
            warnings.append(f"{where} id={eid}: frameId='{fid}' is not a frame element")

        be = el.get("boundElements")
        if be is not None:
            for r in be:
                ref = r.get("id") if isinstance(r, dict) else None
                if ref is not None and ref not in by_id:
                    warnings.append(f"{where} id={eid}: boundElements id='{ref}' does not exist")

        if el.get("opacity", 100) not in range(0, 101):
            warnings.append(f"{where} id={eid}: opacity={el.get('opacity')} outside 0..100")
        if el.get("strokeWidth") not in STROKE_WIDTHS:
            warnings.append(f"{where} id={eid}: strokeWidth={el.get('strokeWidth')} (Excalidraw uses 1/2/4)")
        if el.get("fillStyle") not in FILL_STYLES:
            warnings.append(f"{where} id={eid}: fillStyle={el.get('fillStyle')}")
        if el.get("strokeStyle") not in STROKE_STYLES:
            warnings.append(f"{where} id={eid}: strokeStyle={el.get('strokeStyle')}")

    # symmetric binding check: arrow bound to shape -> shape.boundElements lists arrow
    idx = {e.get("id"): e for e in els if isinstance(e, dict)}
    for el in els:
        if not isinstance(el, dict) or el.get("type") not in ("arrow", "line"):
            continue
        for side in ("startBinding", "endBinding"):
            b = el.get(side)
            if isinstance(b, dict) and b.get("elementId") in idx:
                shape = idx[b["elementId"]]
                be = shape.get("boundElements") or []
                if not any(isinstance(r, dict) and r.get("id") == el.get("id") for r in be):
                    warnings.append(
                        f"id={el.get('id')}: {side} targets '{b['elementId']}' but that shape's boundElements does not list this arrow")
    # container text symmetry
    for el in els:
        if isinstance(el, dict) and el.get("type") == "text" and el.get("containerId") in idx:
            shape = idx[el["containerId"]]
            be = shape.get("boundElements") or []
            if not any(isinstance(r, dict) and r.get("id") == el.get("id") for r in be):
                warnings.append(
                    f"id={el.get('id')}: containerId='{el['containerId']}' but shape's boundElements does not list this text")

    for w in warnings:
        print("WARN:", w)
    if errors:
        for e in errors:
            print("ERROR:", e)
        print(f"{len(errors)} error(s), {len(warnings)} warning(s) in {len(els)} elements")
        return 1
    print(f"OK: {len(els)} elements structurally valid" + (f", {len(warnings)} warning(s)" if warnings else ""))
    return 0

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 validate.py <file.excalidraw>"); sys.exit(2)
    sys.exit(run(sys.argv[1]))

#!/usr/bin/env python3
"""side_by_side.py <a.png> <b.png> <out.png> [labelA] [labelB] — 等高并排拼接，顶部标注标签。
用于把「原图」与「渲染图」放进同一张图里做视觉对比（尺寸对齐后相对位置差异更醒目）。
"""
import sys

from PIL import Image, ImageDraw


def load(p):
    im = Image.open(p).convert("RGB")
    if im.width == 0 or im.height == 0:
        sys.exit(f"错误: 空图片 {p}")
    return im


def main():
    if len(sys.argv) < 4:
        sys.exit("用法: side_by_side.py <a.png> <b.png> <out.png> [labelA] [labelB]")
    a, b = load(sys.argv[1]), load(sys.argv[2])
    la = sys.argv[4] if len(sys.argv) > 4 else "A"
    lb = sys.argv[5] if len(sys.argv) > 5 else "B"

    h = min(a.height, b.height)
    a = a.resize((max(1, round(a.width * h / a.height)), h))
    b = b.resize((max(1, round(b.width * h / b.height)), h))

    bar, gap = 36, 16
    canvas = Image.new("RGB", (a.width + b.width + gap, h + bar), "white")
    canvas.paste(a, (0, bar))
    canvas.paste(b, (a.width + gap, bar))
    d = ImageDraw.Draw(canvas)
    d.line([(a.width + gap // 2, 0), (a.width + gap // 2, h + bar)], fill="#c00", width=2)
    d.text((8, 8), f"{la}  ({a.width}x{a.height})", fill="#c00")
    d.text((a.width + gap + 8, 8), f"{lb}  ({b.width}x{b.height})", fill="#c00")
    canvas.save(sys.argv[3])
    print(f"OK: {sys.argv[3]}")


if __name__ == "__main__":
    main()

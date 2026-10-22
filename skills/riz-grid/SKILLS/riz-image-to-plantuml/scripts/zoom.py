#!/usr/bin/env python3
"""zoom.py <in.png> <out.png> [倍数=3] — 放大图片（LANCZOS），供小字号文字逐字重读。
原图文字太小时，视觉模型易把形近字看错（实测「越限」误读「超限」）；放大后再读可消除。
"""
import sys

from PIL import Image


def main():
    if len(sys.argv) < 3:
        sys.exit("用法: zoom.py <in.png> <out.png> [倍数=3]")
    f = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    if f <= 0:
        sys.exit("错误: 倍数必须为正")
    im = Image.open(sys.argv[1])
    if im.width == 0 or im.height == 0:
        sys.exit(f"错误: 空图片 {sys.argv[1]}")
    out = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
    out.save(sys.argv[2])
    print(f"OK: {sys.argv[2]} ({im.width}x{im.height} -> {out.width}x{out.height})")


if __name__ == "__main__":
    main()

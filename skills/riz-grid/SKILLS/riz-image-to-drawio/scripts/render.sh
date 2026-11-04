#!/usr/bin/env bash
# render.sh <file.drawio> — 用 drawio CLI 导出同名 .png；失败或产物缺失时非零退出
# snap 版 drawio 读不了 /tmp、~/.cache 及一切点开头的隐藏目录：
# 复制到 $HOME 下**非隐藏**临时目录导出，完成后搬回并清理
set -euo pipefail
f=${1:?用法: render.sh <file.drawio>}
command -v drawio >/dev/null 2>&1 || { echo "错误: 未找到 drawio 命令" >&2; exit 127; }
[[ -f $f ]] || { echo "错误: 文件不存在: $f" >&2; exit 1; }

src_abs=$(readlink -f "$f")
out_png="${src_abs%.*}.png"
tmpdir=$(mktemp -d "$HOME/drawio-render-XXXXXX")
trap 'rm -rf "$tmpdir"' EXIT
cp "$src_abs" "$tmpdir/render.drawio"

if ! log=$(drawio -x -f png "$tmpdir/render.drawio" -o "$tmpdir/render.png" 2>&1); then
  echo "$log" | grep -v "Gtk-Message" >&2 || true
  echo "错误: drawio 导出失败（多半是 XML 不合法或页面为空）" >&2
  exit 1
fi
[[ -s "$tmpdir/render.png" ]] || { echo "错误: 导出产物缺失或为空" >&2; exit 1; }

mv "$tmpdir/render.png" "$out_png"
echo "OK: $out_png"

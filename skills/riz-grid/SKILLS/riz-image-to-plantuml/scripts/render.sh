#!/usr/bin/env bash
# render.sh <file.puml> — 渲染为同名 .png 与 .svg；语法错误或产物缺失时非零退出
set -euo pipefail
f=${1:?用法: render.sh <file.puml>}
command -v plantuml >/dev/null 2>&1 || { echo "错误: 未找到 plantuml 命令" >&2; exit 127; }
[[ -f $f ]] || { echo "错误: 文件不存在: $f" >&2; exit 1; }

plantuml -tpng "$f"   # 语法错误时 plantuml 以非零码退出（实测 200）
plantuml -tsvg "$f"

base=${f%.*}
for out in "$base.png" "$base.svg"; do
  [[ -s $out ]] || { echo "错误: 渲染产物缺失或为空: $out" >&2; exit 1; }
done
echo "OK: $base.png $base.svg"

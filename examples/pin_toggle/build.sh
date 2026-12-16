#!/bin/sh
# Build both variants and report their cost. Needs sdcc and bytebudget.
set -eu
cd "$(dirname "$0")"

for name in inline static_inline; do
    mkdir -p "build/$name"
    sdcc -mstm8 --opt-code-size "$name.c" -o "build/$name/$name.ihx"
    echo "== $name"
    # STM8S103F3: 8 KB flash, 1 KB RAM. Keep part of the RAM free for the stack.
    bytebudget "build/$name/$name.map" --max-flash 8192 --max-ram 768
done

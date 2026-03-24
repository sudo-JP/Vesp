#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

python3 -m vesp.main

for cfile in vesp/test/out/*.c; do
    name="$(basename "$cfile" .c)"
    gcc -o "vesp/test/out/$name" "$cfile" -lm
done

for cfile in vesp/test/out/*.c; do
    name="$(basename "$cfile" .c)"
    "vesp/test/out/$name" || true
done

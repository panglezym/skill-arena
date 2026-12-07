#!/bin/sh
# Run the release checks in an isolated temporary directory.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python3 -B -m unittest discover -s tests -v
python3 -B arena.py report examples/receipts.json --out "$tmp/replay"
cmp docs/index.html "$tmp/replay/index.html"
python3 -B arena.py run --suite examples/suite.json --skill examples/skill.md --runner examples/fixture.py --model fixture --repeat 3 --out "$tmp/fixture"
python3 -B arena.py report "$tmp/fixture/results.json" --out "$tmp/check"
cmp "$tmp/fixture/index.html" "$tmp/check/index.html"

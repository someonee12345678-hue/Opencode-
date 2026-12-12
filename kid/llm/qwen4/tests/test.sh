#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
for file in tests/fixtures/*.json; do
    actual=$(sh install.sh plan "$file")
    python3 - "$file" "$actual" <<'PY'
import json, sys, pathlib
expected = json.load(open("tests/cases.json"))[pathlib.Path(sys.argv[1]).stem]
assert expected.items() <= json.loads(sys.argv[2]).items(), sys.argv
PY
done
echo "Shell plans passed."

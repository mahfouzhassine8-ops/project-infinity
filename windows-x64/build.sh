#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# A generated source binding is meaningful only for a clean committed tree.
test -z "$(git status --porcelain -- . ../.github/workflows/infinity-windows-x64.yml)" || {
    echo 'Commit Windows source changes before packaging.' >&2
    exit 1
}
printf 'Infinity Windows x64 QA 1 • source %s\n' "$(git rev-parse HEAD)"
cat SCOPE.md
python3 --version
bash toolchain.sh
source env.sh
python3 stage.py
python3 compile.py
python3 verify.py

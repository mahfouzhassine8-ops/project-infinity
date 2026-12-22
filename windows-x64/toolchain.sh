#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p cache/tools
while read -r pkg url digest; do
    deb="cache/$pkg.deb"
    if [[ ! -e "$deb" ]]; then
        curl -fsSL --proto '=https' --retry 3 "$url" -o "$deb.part"
        mv "$deb.part" "$deb"
    fi
    echo "$digest  $deb" | sha256sum --check -
    dpkg-deb -x "$deb" cache/tools
done <tools.lock
python3 -m pip install --disable-pip-version-check --target cache/python --upgrade --require-hashes -r requirements.txt

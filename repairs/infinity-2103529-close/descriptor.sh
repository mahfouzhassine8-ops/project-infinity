#!/usr/bin/env bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
ulimit -c 0
cases="control reuse reuse-dup reuse-same borrowed unconfirmed denied denied-dup missing-pre missing-final other-error denied-perm"
flags=()
if [ "$2" = candidate ]; then
  cases="$cases parser"
  flags=(-DCANDIDATE)
fi
g++ "${flags[@]}" -O0 -std=c++17 -pthread -I"$1/xbmc" "$here/descriptor.cpp" -Wl,--wrap=fstat,--wrap=read -o "$tmp/check"
for mode in $cases; do
  mkdir "$tmp/$mode"
  (cd "$tmp/$mode"; "$tmp/check" "$mode" "$2")
done

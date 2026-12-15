set -eu
ulimit -c 0
for mode in "${@:2}"; do
  d="$(mktemp -d "$E/session-XXXXXX")"
  mkdir -p "$d/profile/sessions/expired"
  echo probe > "$d/profile/input"
  echo test > "$d/profile/sessions/expired/state.json"
  (cd "$d"; timeout 20 "$E/$1" "$mode" "$PY/Lib")
done

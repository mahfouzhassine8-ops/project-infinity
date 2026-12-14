# Inputs are the two staged source trees, the retained 3.11.7 build, its lab
# extension objects and prior reviewed import.o and ceval.o. Use a scratch B.
set -eu
run() (
  folder="$(mktemp -d "$B/observer-XXXXXX")"
  mkdir -p "$folder/profile/addon_data/script.infinityqa.locks"
  cd "$folder"
  timeout 20 "$B/$1" "$2" "$PY/Lib"
)
bash "$L/compile-host.sh" "$SRC" before
bash "$L/compile-host.sh" "$B/tree" after
run before old
for mode in closed unconsumed readmit failed-owner active os-close duplicate reused explicit live borrowed ordinary replace pending buffer child exhausted sqlite failed-close unconfirmed; do
  run after "$mode"
done

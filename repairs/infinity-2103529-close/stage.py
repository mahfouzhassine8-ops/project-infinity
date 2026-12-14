"""Replay both deltas, validating the signed 529 inventory and both outputs."""
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
HERE = Path(__file__).resolve().parent
PREV = HERE.parent / "infinity-2103529-monitor"
SPEC = importlib.util.spec_from_file_location("monitor", PREV / "stage.py")
monitor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(monitor)


def prepare(root, baseline, intermediate, final):
    assert not final.exists() and not final.resolve().is_relative_to(root.resolve())
    monitor.prepare(root, baseline, intermediate)
    pins = json.loads((HERE / "inputs.json").read_bytes())
    assert monitor.digest(intermediate) == pins["baseline_map"]
    assert monitor.digest(HERE / "native.patch") == pins["patch"]
    files = {"xbmc/platform/android/activity/" + name for name in
             ("InfinityProtectedWrites.h", "InfinityScriptPersistence.h")}
    assert set(pins["native"]) == files
    expected = json.loads(intermediate.read_bytes())
    for name in files:
        assert expected[name] == pins["native"][name]["before"]
        expected[name] = pins["native"][name]["after"]
    subprocess.run(["patch", "-p1", "--batch", "--forward", "--fuzz=0",
                    "-i", HERE / "native.patch"], cwd=root, check=True)
    assert monitor.inventory(root) == expected
    original = json.loads(baseline.read_bytes())
    assert {p for p in original if expected[p] != original[p]} == monitor.FILES | files
    result = (json.dumps(expected, indent=2, sort_keys=True) + "\n").encode()
    assert hashlib.sha256(result).hexdigest() == pins["map"]
    final.write_bytes(result)


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))

"""Build on the complete 521 inventory. Never overlay an unverified source."""
import hashlib, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "inputs.json").read_bytes())
if not __debug__:
    raise RuntimeError("Assertions required")

def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def inventory(root):
    return {p.relative_to(root).as_posix():digest(p) for p in root.rglob("*") if p.is_file()}

def apply(root, group):
    pins = PLAN[group]
    assert all(digest(root / n)==row["before"] for n,row in pins.items())
    subprocess.run(["patch","-p1","--batch","--forward","--fuzz=0","-i",HERE/(group+".patch")],cwd=root,check=True)
    assert all(digest(root / n)==row["after"] for n,row in pins.items())

def prepare(root, baseline, out):
    assert digest(baseline)==PLAN["baseline_map"]
    expected=json.loads(baseline.read_bytes())
    assert len(expected)==9419 and inventory(root)==expected
    assert set(PLAN["native"])=={"xbmc/interfaces/python/PythonInvoker.cpp",
                                 "xbmc/interfaces/python/InfinityPythonPersistence.h"}
    assert set(PLAN["python"])=={"Python/import.c","Python/ceval.c"}
    apply(root,"native")
    for path, row in PLAN["native"].items():
        assert expected[path]==row["before"]
        expected[path]=row["after"]
    assert inventory(root)==expected
    out.write_text(json.dumps(expected,sort_keys=True,indent=2)+"\n")
    assert digest(out)==PLAN["map"]

if __name__=="__main__":
    prepare(*map(Path,sys.argv[1:]))

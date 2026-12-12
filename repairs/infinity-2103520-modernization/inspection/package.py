"""Produce a deterministic standalone USB audit utility using the signed APK and retained filters."""
from pathlib import Path
import json
import sys
import zipfile

HERE = Path(__file__).resolve().parent
REPAIRS = HERE.parents[1]
STARTUP = REPAIRS/'infinity-2103518-empty-shell-20261119'
CONTINUE = REPAIRS/'infinity-2103514-targeted-20261118'
sys.path[:0] = [str(STARTUP),str(CONTINUE)]
from device import reference

if __name__ == '__main__':
    files = {'__main__.py':(HERE/'device.py').read_bytes(),
             'extra_milestones.py':(HERE/'extra_milestones.py').read_bytes(),
             'filter_fold_trace.py':(STARTUP/'filter_fold_trace.py').read_bytes(),
             'filter_continue_trace.py':(CONTINUE/'filter_continue_trace.py').read_bytes(),
             'reference.json':json.dumps(reference(Path(sys.argv[1])), sort_keys=True).encode()}
    with zipfile.ZipFile(sys.argv[2],'w') as zipout:
        for name, raw in files.items():
            zipout.writestr(zipfile.ZipInfo(name),raw,compress_type=zipfile.ZIP_DEFLATED)

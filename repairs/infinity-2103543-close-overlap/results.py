"""Assert reproduction and fail-closed controls from the isolated host binaries."""
import json
import sys
from pathlib import Path

out = {}
for source in ['before', 'after']:
    text = Path(sys.argv[1], source+'2.out').read_text()
    cases = {line.split()[0]: int(line.split('=')[-1]) for line in text.splitlines() if ' authorized=' in line}
    if source == 'before':
        assert cases == {'read': 0, 'buffer': 0}
        assert text.count('absence_verified=0;concurrent_unknown_target;operation=close;') >= 2
        assert text.count('protected_durability_failed:') >= 2
    else:
        assert cases == dict(read=1, buffer=1, write=1, overridden=0, custom=0, pending=0,
                             dirty=0, conflict=0, unknown=0, missing=0, recreate=0, syncfail=0)
        assert 'concurrent_unknown_target' in text and 'concurrent_overlap' in text
        assert 'revoked_overlap' in text and 'observed_absent' in text
    out[source] = cases
print(json.dumps({'CPython': '3.11.7', 'essential_writes_authorized': out,
                  'physical_acceptance': False}, sort_keys=True, indent=2))

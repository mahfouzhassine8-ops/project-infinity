"""Selected Search inventory latency only. No RPC beyond the mock installed list."""
import json
from pathlib import Path
import statistics
import sys
import tempfile
import time
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'infinity-2103523-search'))
from test_search import ids, Host, ROOT, REGISTRY, sources


def sample(work):
    import saved_navigation as nav, infinity_search as search, provider_inventory as inv
    scans, cached, examined = [], [], []
    original = nav.fingerprint
    def fingerprint(raw,aid):
        active.append([aid,len(raw)])
        return original(raw,aid)
    nav.fingerprint=fingerprint
    try:
        for _ in range(7):
            inv._verified.clear()
            active=[]
            start=time.perf_counter_ns()
            ready,unavailable=search.providers('movie',force=True)
            scans.append((time.perf_counter_ns()-start)/1e6)
            examined.append(active)
            count=len(active)
            start=time.perf_counter_ns()
            same,missing=search.providers('tv',force=True)
            cached.append((time.perf_counter_ns()-start)/1e6)
            assert [item['id'] for item in same]==[item['id'] for item in ready]
            assert count==len(active)
        assert all(row==examined[0] for row in examined)
        return dict(eligible=sorted(row['id'] for row in ready),rejected=sorted(row['id'] for row in unavailable),
                    source_parses=examined[0],fresh_ms=round(statistics.median(scans),3),
                    repeat_ms=round(statistics.median(cached),3))
    finally:
        nav.fingerprint=original


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        apk,fixtures,work=Path(sys.argv[1]),Path(sys.argv[2]).resolve(),Path(folder)/'cc'
        sources(apk,fixtures,work)
        host=Host(work,fixtures)
        added=(work/REGISTRY).read_bytes()
        with zipfile.ZipFile(apk) as z:
            (work/REGISTRY).write_bytes(z.read(ROOT+REGISTRY))
        record={'523':sample(work)}
        (work/REGISTRY).write_bytes(added)
        record['search_stage']=sample(work)
        assert record['523']['rejected']==sorted(ids) and record['search_stage']['eligible']==sorted(ids)
        print(json.dumps(record,sort_keys=True))

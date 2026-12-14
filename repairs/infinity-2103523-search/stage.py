"""Stage only the two Infinity Search inputs for the existing signing process."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
APK = '1d2b8aa11c98ccbfacdac57d62e3c22569b6739c19d4df92f61ffb283f686023'
ROOT = 'assets/addons/script.infinity.commandcenter/'
REGISTRY = 'NAVIGATION-CONTRACTS.json'
SEARCH = 'infinity_search.py'
FAMILIES = {
    'plugin.video.otaku': 'otaku-path-search-v1',
    'plugin.video.watchnixtoons2': 'nixtoons-query-search-v1',
    'plugin.video.absolution': 'indexers-action-search-v1',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode()


def extend(raw):
    data = json.loads(raw)
    if encode(data) != raw or data['schema'] != 1:
        raise ValueError('unexpected 523 registry encoding')
    old = {item['family']: item for item in data['contracts']}
    pins = json.loads((HERE/'sources.json').read_bytes())
    if [p['provenance']['addon'] for p in pins] != list(FAMILIES):
        raise ValueError('unexpected provider set')
    for variant in pins:
        origin = variant['provenance']
        family = FAMILIES[origin['addon']]
        spec = deepcopy(old[family])
        if spec['operations'] != ['search'] or family != origin['family']:
            raise ValueError('search-only contract required')
        spec['entrypoint'] = origin['entrypoint']
        spec['sources'] = variant['sources']
        spec['exact_sources'] = {p: h for p, h in origin['raw_sha256'].items() if p != 'addon.xml'}
        if set(spec['exact_sources']) != set(spec['sources']) or spec['entrypoint'] not in spec['sources']:
            raise ValueError('incomplete provider bindings')
        if family == 'indexers-action-search-v1':
            for media, request in spec['search'].items():
                if request != {'params': {'action': media+'Searchterm'}, 'query_key': 'name'}:
                    raise ValueError('unexpected native term route')
                request['prepare_search_menu'] = True
        data['contracts'].append(spec)
        data['provenance'].append(origin)
    return encode(data)


def stage(apk, target):
    with apk.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != APK:
            raise ValueError('use the original signed 2103523 QA')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            before = {f: z.read(ROOT+f) for f in (SEARCH, REGISTRY)}
    target.mkdir(parents=True, exist_ok=False)
    (target/REGISTRY).write_bytes(extend(before[REGISTRY]))
    (target/SEARCH).write_bytes(before[SEARCH])
    subprocess.run(['patch', '--batch', '--forward', '--fuzz=0', '-p1', '-i',
                    str(HERE/'infinity_search.patch')], cwd=target, check=True)
    if {p.name for p in target.iterdir()} != set(before):
        raise ValueError('unexpected staging output')
    return {ROOT+f: {'before':digest(raw), 'after':digest((target/f).read_bytes())}
            for f, raw in before.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('new_directory', type=Path)
    options = parser.parse_args()
    print(json.dumps(stage(options.apk, options.new_directory), indent=2))

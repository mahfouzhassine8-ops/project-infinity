"""Verify the incoming 537-derived link before authorizing key-free preparation."""
import json
from pathlib import Path
import sys
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'infinity-2103520-modernization'
sys.path.insert(0, str(OLD))
from verify_linked_stage import digest, file_sha, inspect, ENGINE, require


def git(*cmd):
    return subprocess.check_output(['git', '-C', str(HERE), *cmd])


def verify(apk, original_map, archive, row):
    inputs = json.loads((HERE / 'inputs.json').read_bytes())
    require(file_sha(apk) == inputs['baseline']['APK_sha256'] and
            file_sha(original_map) == inputs['baseline_map'], 'Unknown source or package')
    require('sha256:' + file_sha(archive) == row['digest'] and archive.stat().st_size == row['size_in_bytes']
            and row['workflow_id'] == 454388183 and
            row['name'] == f"Infinity537-Drawer-ARM64-{row['run']}-NO-INSTALLER", 'Wrong artifact')
    request = (HERE / 'ARM64-REQUEST.json').read_bytes()
    require(git('show', row['source'] + ':repairs/' + HERE.name + '/ARM64-REQUEST.json') == request,
            'Different native request')
    for path, sha in json.loads(request)['files'].items():
        require(file_sha(HERE.parents[1] / path) == digest(git('show', row['source'] + ':' + path)) == sha,
                'Producer input mismatch ' + path)
    expected = json.loads(original_map.read_bytes())
    for name, changes in inputs['native'].items():
        require(expected[name] == changes['before'], 'Incorrect preimage')
        expected[name] = changes['after']
    with ZipFile(archive) as native, ZipFile(apk) as signed, TemporaryDirectory() as tmp:
        require(sorted(native.namelist()) ==
                ['ABI.json','ARM64.json','CPYTHON.json','NATIVE-SOURCE-MAP.json','libkodi.so'],
                'Unexpected native output')
        require(len(set(signed.namelist())) == len(signed.namelist()) == 7780, 'Unexpected 537 inventory')
        mapping = native.read('NATIVE-SOURCE-MAP.json')
        proof = json.loads(native.read('ARM64.json'))
        require(proof['status'] == 'PASS_ARM64_LINK_AND_537_ABI' and not proof['apk']
                and not proof['fold_acceptance'] and proof['commit'] == row['source']
                and digest(mapping) == inputs['map'] == proof['staged_map']
                and json.loads(mapping) == expected and len(expected) == proof['reviewed'] == 9419
                and proof['retained'] == len(expected) - len(inputs['native']) == 9415,
                'Unapproved source changes')
        python = json.loads(native.read('CPYTHON.json'))
        require(python == json.loads((HERE.parent/'infinity-2103529-combined/linked-stage.json').read_bytes())['python'],
                'CPython must be unchanged from 537')
        require(python['sha512'] == inputs['python_sha512'] and python['inputs'] == inputs['python']
                and python['archives'] and all(set(item['changes']) == {'import.o','ceval.o'}
                and item['before'] != item['after'] and item['members'] > 2
                and all(a != b for a,b in item['changes'].values()) for item in python['archives']),
                'Unexpected Python archive change')
        before, after = Path(tmp) / 'before.so', Path(tmp) / 'after.so'
        before.write_bytes(signed.read(ENGINE))
        after.write_bytes(native.read('libkodi.so'))
        require(file_sha(before) == inputs['engine'] == proof['baseline'] != proof['sha256'] == file_sha(after),
                'Unrecognized engine')
        abi = inspect(before)
        revised = inspect(after)
        require(abi == revised == json.loads((OLD / 'linked-stage.json').read_bytes())['engine_abi'],
                'Native ABI mismatch ' + repr([k for k in abi if abi[k] != revised[k]]))
        report = json.loads(native.read('ABI.json'))
        require(not report['removed'] and not report['added'] and report['baseline_depends'] == report['depends']
                and report['baseline_versions'] == report['versions'], 'ABI receipt mismatch')
        require(proof['symbols'] == abi['exports'], 'Unexpected dynamic symbol count')
    return dict(commit=row['source'], artifact=row, signed_537_sha256=inputs['baseline']['APK_sha256'],
                staged_map=inputs['map'], archive_sha256=row['digest'].split(':')[1], engine_abi=abi,
                proposed_member_changes={ENGINE:dict(before=proof['baseline'],after=proof['sha256'])},
                python=python, physical_acceptance=False)


if __name__ == '__main__':
    apk, original_map, archive, metadata = map(Path, sys.argv[1:])
    report = verify(apk, original_map, archive, json.loads(metadata.read_bytes()))
    (HERE / 'linked-stage.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(report['engine_abi']['exports'], report['engine_abi']['imports'], report['proposed_member_changes'])

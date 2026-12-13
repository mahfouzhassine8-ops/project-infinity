"""Verify a retained native archive and project the exact offline 520 member delta."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from diggz import skin
from native.stage import MAP, PINS
from verify_inputs import digest, require

HERE = Path(__file__).resolve().parent
ENGINE = 'lib/arm64-v8a/libkodi.so'


def file_sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def inspect(path):
    def elf(*args):
        return subprocess.check_output(['readelf', '-W', *args, path],
                                       env=dict(os.environ, LC_ALL='C'), text=True)
    header = elf('-h')
    require(all(key in header for key in ('AArch64', 'ELF64', 'DYN')), 'Expected ARM64 shared object')
    dynamic = elf('-d')
    sonames = re.findall(r'\(SONAME\).*?\[([^\]]+)\]', dynamic)
    require(sonames == ['libkodi.so'], 'Wrong SONAME')
    needed = re.findall(r'\(NEEDED\).*?\[([^\]]+)\]', dynamic)
    requirements = []
    for line in elf('-V').splitlines():
        file = re.search(r'File:\s+(\S+)\s+Cnt:', line)
        if file:
            library = file[1]
            require(library in needed, 'Unknown version dependency')
        version = re.search(r'Name:\s+(\S+)\s+Flags:\s+(\S+)\s+Version:\s+(\d+)', line)
        if version:
            requirements.append([library, *version.groups()])
    require(requirements, 'Missing version information')
    imports, exports = [], []
    for line in elf('--dyn-syms').splitlines():
        fields = line.split()
        if len(fields) < 8 or fields[4] not in ('GLOBAL', 'WEAK', 'UNIQUE'):
            continue
        size, kind, binding, visibility, section = fields[2:7]
        record = [fields[7:], kind, binding, visibility, size if kind in ('OBJECT', 'TLS') else None]
        (imports if section == 'UND' else exports).append(record)
    require(imports and any(row[0][0] == 'InfinityCommandCenterIdentityV1' for row in exports),
            'Missing Infinity identity or imports')
    return dict(soname=sonames[0], needed=needed, version_needs=requirements,
                exports=len(exports), imports=len(imports),
                export_sha256=digest(json.dumps(sorted(exports)).encode()),
                import_sha256=digest(json.dumps(sorted(imports)).encode()))


def compare(apk, manifest, archive, archive_digest, commit):
    stage = json.loads((HERE/'stage-receipt.json').read_bytes())
    require(file_sha(apk) == stage['signed_apk_sha256'] == skin.APK_SHA, 'Unsigned or unrecognized input')
    require(file_sha(manifest) == MAP, 'Unknown source input')
    require(file_sha(archive) == archive_digest, 'CI artifact hash mismatch')
    sources = json.loads(manifest.read_bytes())
    require(PINS == stage['selected_native'] and len(PINS) == 7, 'Wrong overlay')
    for name, values in PINS.items():
        require(sources[name] == values['before'], 'Wrong preimage')
        sources[name] = values['after']
    with ZipFile(archive) as linked, ZipFile(apk) as signed, TemporaryDirectory() as tmp:
        require(sorted(linked.namelist()) == ['ABI.json', 'ARM64.json', 'NATIVE-SOURCE-MAP.json', 'libkodi.so'],
                'Unexpected native artifact inventory')
        receipt = json.loads(linked.read('ARM64.json'))
        require(receipt['commit'] == commit and receipt['status'] == 'PASS_ARM64_LINK_AND_520_ABI',
                'Unexpected build or missing link receipt')
        mapping = linked.read('NATIVE-SOURCE-MAP.json')
        require(json.loads(mapping) == sources and digest(mapping) == receipt['staged_map'], 'Source map mismatch')
        names = signed.namelist()
        require(len(names) == len(set(names)) == stage['total_apk_members'], 'Input inventory mismatch')
        edits = {}
        for name in skin.PINS:
            key = skin.PREFIX + name
            raw = signed.read(key)
            edits[key] = dict(before=digest(raw), after=digest(skin.adapt(name, raw)))
        require(edits == stage['selected_skin'], 'Skin selection changed')
        before, after = Path(tmp)/'before.so', Path(tmp)/'after.so'
        before.write_bytes(signed.read(ENGINE))
        after.write_bytes(linked.read('libkodi.so'))
        original, revised = file_sha(before), file_sha(after)
        require(original == stage['engine_before'] == receipt['baseline'] and
                revised == receipt['sha256'] != original, 'Engine binding mismatch')
        prior, current = inspect(before), inspect(after)
        require(prior == current, 'ELF differences: ' + repr({k: (prior[k], current[k]) for k in prior
                                                            if prior[k] != current[k]}))
        edits[ENGINE] = dict(before=original, after=revised)
        require(len(edits) == 3 and set(edits) <= set(names), 'Unexpected proposed member edit')
        return dict(phase='LINKED_STAGE_ONLY', installer=False, fold_acceptance=False,
                    commit=commit, archive_sha256=archive_digest, engine_abi=current,
                    signed_520_sha256=skin.APK_SHA, reviewed_sources=len(sources),
                    unchanged_sources=len(sources)-len(PINS), staged_map=digest(mapping),
                    proposed_member_changes=edits, other_input_members_outside_stage=len(names)-len(edits))


if __name__ == '__main__':
    print(json.dumps(compare(*map(Path, sys.argv[1:4]), *sys.argv[4:]), indent=2))

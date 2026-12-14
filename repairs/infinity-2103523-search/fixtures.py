"""Collect just the source files for the offline checks. Never install any add-on."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

from stage import APK, HERE, ROOT, REGISTRY, digest


def get(url, limit):
    return subprocess.check_output(['curl','--proto','=https','-fsSL','--retry','2',
                                    '--max-filesize',str(limit),'--max-time','45',url])


def prepare(apk, output):
    with apk.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=APK:
            raise ValueError('incorrect base')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            legacy=json.loads(z.read(ROOT+REGISTRY))['provenance'][4:6]
    output.mkdir(parents=True,exist_ok=False)
    for item in legacy+[r['provenance'] for r in json.loads((HERE/'sources.json').read_bytes())]:
        repository=item['source_repository'].removeprefix('https://github.com/')
        prefix='https://raw.githubusercontent.com/'+repository+'/'+item['source_commit']+'/'
        archive=None
        if item['addon']!='plugin.video.otaku':
            data=get(item['archive_url'],2_000_000)
            if digest(data)!=item['archive_sha256']:
                raise ValueError('unexpected release archive')
            archive=zipfile.ZipFile(io.BytesIO(data))
        root=output/item['version']
        for name,expected in item['raw_sha256'].items():
            member=item['addon']+'/'+name
            if archive is None:
                raw=get(prefix+member,524288)
            else:
                if archive.getinfo(member).file_size>524288:
                    raise ValueError('source exceeds the Search bound')
                raw=archive.read(member)
            if digest(raw)!=expected or not (root/name).resolve().is_relative_to(root.resolve()):
                raise ValueError('unexpected search input '+member)
            (root/name).parent.mkdir(parents=True,exist_ok=True)
            (root/name).write_bytes(raw)
        if archive:
            archive.close()
        print(item['addon'],item['version'],len(item['raw_sha256']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk',type=Path)
    parser.add_argument('new_directory',type=Path)
    args=parser.parse_args()
    prepare(args.apk,args.new_directory)

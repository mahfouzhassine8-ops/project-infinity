"""Assemble and verify a source overlay only. Never signs an APK or writes to a device."""
import argparse
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import zipfile

from compare import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'infinity-2103523-search'))
from stage import APK, REGISTRY, ROOT, SEARCH, digest, stage

KEY = HERE.parent/'infinity-final-closure-2103407/ORIGINAL-INFINITY-PUBLIC-KEY.pem'
KEY_SHA = 'bc883be4515d328935b1f3e28294bfc0fe0f2614083274db63b1d24d4da172e8'
CHANGES = {
    ROOT+'plugin.py': '98f6e775958647f838ffc546a9d76f74bd6fa6540471f2fd396ea1bef2c56a86',
    ROOT+REGISTRY: 'ac7186be9f87d389a036aca39b1d8dd6b1136d1ca24415480362c935a757fc19',
    ROOT+SEARCH: '21ecf8a232dfbd280819967da1b795ab214c93101e8574f84e4a096f03d8c5a8'
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def combined(apk, dest, key):
    require(digest(key.read_bytes())==KEY_SHA, 'incorrect module verification key')
    require(not dest.exists(),'output directory must be new')
    with tempfile.TemporaryDirectory() as scratch:
        temp = Path(scratch)
        staged=temp/'changes'
        stage(apk,staged)
        with zipfile.ZipFile(apk) as z:
            names=z.namelist()
            require(len(names)==len(set(names))==7780,'unexpected 523 APK inventory')
            original=z.read(ROOT+'INFINITY-MODULES.v1')
            (temp/'manifest').write_bytes(original)
            (temp/'manifest.sig').write_bytes(z.read(ROOT+'INFINITY-MODULES.v1.sig'))
            subprocess.run(['openssl','dgst','-sha256','-verify',key,'-signature',
                            temp/'manifest.sig',temp/'manifest'],check=True)
            lines=original.decode('ascii').splitlines()
            require(lines[:3]==['INFINITY-MODULES/1','package\t0.3.5.87','protocol\t1'],'module protocol')
            pins = {'assets/addons/'+name:h for _,h,name in
                    (line.split('\t') for line in lines if line.startswith('file\t'))}
            require(len(pins)==81 and CHANGES.keys()<=pins.keys(),'incorrect signed module coverage')
            require(all(digest(z.read(name))==h for name,h in pins.items()),'module verification')
            (staged/'plugin.py').write_bytes(patch(z.read(ROOT+'plugin.py')))
            after=dict(pins)
            require({ROOT+p.name for p in staged.iterdir()}==CHANGES.keys(),'out of scope')
            for name,expected in CHANGES.items():
                raw=(staged/Path(name).name).read_bytes()
                after[name]=digest(raw)
                require(after[name]==expected and after[name]!=pins[name],name)
                if name.endswith('.py'):
                    compile(raw,name,'exec')
                else:
                    old,updated=json.loads(z.read(name)),json.loads(raw)
                    for field in ('contracts','provenance'):
                        require(updated[field][:7]==old[field] and len(updated[field])==10,field)
                    require(all(row['operations']==['search'] for row in updated['contracts'][7:]),
                            'unexpected capability')
            receipt=dict(base=2103523,base_apk_sha256=APK,base_members=len(names),
                         base_manifest_sha256=digest(original),base_module_signature_verified=True,
                         source_files=len(pins),unchanged=sum(after[n]==pins[n] for n in pins),
                         changed={n:{'before':pins[n],'after':after[n]} for n in sorted(CHANGES)},
                         kind='unsigned_source_overlay',built_apk=False,installed=False)
            target=dest/ROOT
            target.mkdir(parents=True)
            for name in CHANGES:
                path=target/Path(name).name
                path.write_bytes((staged/path.name).read_bytes())
                require(digest(path.read_bytes())==after[name],'output mismatch')
            (dest/'source-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk',type=Path)
    parser.add_argument('new_directory',type=Path)
    parser.add_argument('--public-key',type=Path,default=KEY)
    args=parser.parse_args()
    combined(args.apk,args.new_directory,args.public_key)

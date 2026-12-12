"""Independently bind the source stages to the signed APK. No assembly or release."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

from diggz import skin
from native.stage import PINS, MAP, inventory
HERE=Path(__file__).resolve().parent
AUTHORITY=HERE.parent/'dual-experience-isolation-2103420'
sys.path.insert(0,str(AUTHORITY))
from release_gate import normalize_manifest,manifest_tree


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, why):
    if not condition:
        raise ValueError(why)


def check(package,root,manifest):
    record=json.loads((HERE.parent/'infinity-2103518-empty-shell-20261119/DEVELOPMENT-BASELINE.json').read_bytes())['development_baseline']
    authority=(AUTHORITY/'release-authority.json').read_bytes()
    require(digest(authority)==record['complete_release_authority']['sha256'], 'Registry mismatch')
    registry=json.loads(authority)
    require(digest(package.read_bytes())==skin.APK_SHA==record['signed_apk']['APK_sha256'], 'APK mismatch')
    payload=registry['payload']
    members={k[7:]:v for k,v in payload.items() if k.startswith('member:')}
    dex=['classes'+(str(i) if i>1 else '')+'.dex' for i in range(1,8)]
    signature=['META-INF/'+n for n in ('INFINITY.SF','INFINITY.RSA','MANIFEST.MF')]
    with zipfile.ZipFile(package) as apk:
        require(len(set(apk.namelist()))==len(apk.namelist()),'Duplicate APK names')
        require(set(apk.namelist())==set(members)|set(dex)|set(signature),'APK inventory differs')
        for path,expected in members.items():
            raw=apk.read(path)
            if path=='AndroidManifest.xml':
                identity=manifest_tree(raw)['attributes']['package']['value']
                raw,code=normalize_manifest(raw)
                require(identity=='com.projectinfinity.kodi' and code==2103520,'Wrong Android application')
            require(digest(raw)==expected['sha256'],path)
        dex_pins={n:digest(apk.read(n)) for n in dex}
        layouts={}
        for name in skin.PINS:
            path=skin.PREFIX+name
            require(members[path]['owner']=='INFINITY','Wrong skin owner')
            layouts[path]=dict(before=members[path]['sha256'],after=digest(skin.adapt(name,apk.read(path))))
        require(members['lib/arm64-v8a/libkodi.so']['owner']=='INFINITY','Wrong engine owner')
    mapping=manifest.read_bytes()
    require(digest(mapping)==MAP and inventory(root)==json.loads(mapping),'Wrong native source')
    return dict(application=identity,code=code,authority_sha256=digest(authority),
                signed_apk_sha256=skin.APK_SHA, signer_expected=record['certificate_sha256'],
                engine_before=members['lib/arm64-v8a/libkodi.so']['sha256'],
                native_source_count=len(json.loads(mapping)), native_map_sha256=MAP, selected_native=PINS,
                normalized_authority_members_verified=len(members),raw_dex_pins=dex_pins,
                total_apk_members=len(members)+len(dex)+len(signature),selected_skin=layouts,
                cobra=registry['bundle_catalog']['bundles']['COBRA']['version'],
                status='INPUT_AND_OFFLINE_OVERLAYS_ONLY', successor_built=False)


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),indent=2))

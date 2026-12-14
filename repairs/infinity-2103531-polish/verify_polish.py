"""Offline combined skin checks. No device writes."""
import json, re, sys, zipfile, tempfile, subprocess
from collections import Counter
from pathlib import Path
from itertools import product
import xml.etree.ElementTree as ET
import skin

def choose(var,eff,host,appearance):
 for e in var:
  s=e.get('condition','True').replace('Skin.String(Infinity.DarkAppearance)',appearance)
  s=s.replace('Window(Home).Property(Infinity.SystemTheme)',eff).replace('Window(Home).Property(Infinity.NativeSystemTheme)',host)
  s=re.sub(r'String.IsEqual\(([^,]*),([^)]*)\)',lambda m:str(m[1].lower()==m[2].lower()),s)
  s=re.sub(r'String.IsEmpty\(([^)]*)\)',lambda m:str(len(m[1])==0),s)
  s=s.replace('[','(').replace(']',')').replace('+',' and ').replace('|',' or ')
  assert not re.sub(r'(True|False|and|or|[() ])','',s)
  if eval(s,{'__builtins__':{}}):return e.text
def luma(c):
 rgb=[int(c[i:i+2],16)/255 for i in (2,4,6)]
 return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for w,x in zip([.2126,.7152,.0722],rgb))
def contrast(a,b):
 hi,lo=sorted((luma(a),luma(b)),reverse=True)
 return round((hi+.05)/(lo+.05),2)

def verify(apk):
    with apk.open('rb') as f:
        assert skin.hashlib.file_digest(f,'sha256').hexdigest()==skin.BASE
    changes={}
    for role in ('QA','Recovery'):
        files,changes[role] = skin.changes(apk,role)
        assert len(files)==(8 if role=='QA' else 3)
        with zipfile.ZipFile(apk) as z:
            old=json.loads(z.read(skin.SKIN+skin.MANIFEST))
            new=json.loads(files[skin.SKIN+skin.MANIFEST])
            assert {k for k in new['protected_files'] if new['protected_files'][k]!=old['protected_files'][k]} == {k[len(skin.SKIN):] for k in files}-{skin.MANIFEST}
            assert set(new['protected_files']) == set(old['protected_files'])
            version=ET.fromstring(files[skin.SKIN+'addon.xml']).get("version")
            assert version==json.loads(files[skin.SKIN+'infinity-skin.json'])['version']==new['skin_version']
            print(role,version,len(files),'skin entries, unchanged protected set')
        if role=='QA':final=files

    with zipfile.ZipFile(apk) as z, tempfile.TemporaryDirectory() as temp:
        for name in skin.FILES:z.extract(skin.SKIN+name,temp)
        subprocess.run(['git','apply',skin.PLAYER/'player.patch',skin.HEADER/'headers.patch'],cwd=temp,check=True)
        ui=skin.SKIN+'unified/'
        first=lambda f: ET.parse(Path(temp)/ui/f).getroot()
        after=lambda f: ET.fromstring(final[ui+f])
        def same(a,b):
            assert ET.canonicalize(ET.tostring(a),strip_text=True)==ET.canonicalize(ET.tostring(b),strip_text=True)
        for f in ('VideoOSD.xml','Variables.xml'): same(first(f),after(f))
        a,b=first('IncludesVariables.xml'),after('IncludesVariables.xml')
        var=lambda root,key:root.find('./variable[@name="'+key+'"]')
        heading=var(a,'InfinityCollectiveTextPrimary')
        board=[v.get('name') for v in a.findall("variable") if v.get('name').startswith("InfinityBoard")]
        assert len(board)==10
        checks=Counter()
        for modes in product(['','light','dark','OLED','unknown'],['','light','dark','unknown'],['','oled']):
            for n in board:
                ov,nv=choose(var(a,n),*modes),choose(var(b,n),*modes)
                if modes[:2]==('','light'):
                    assert nv==choose(var(a,n),'light',*modes[1:]) and nv!=ov
                    checks['native light']+=1
                else:
                    assert ov==nv
                    checks['preserved']+=1
            fill=choose(var(b,'InfinityHomeSelectedFill'),*modes)
            assert contrast(choose(heading,*modes),fill)>7 and contrast(choose(var(b,'InfinityHomeSelectedIcon'),*modes),fill)>4.5
        for n in board:
            item,=[c for c in var(a,n) if c.get('condition')=='String.IsEqual(Window(Home).Property(Infinity.SystemTheme),light)']
            item.set('condition',heading[0].get('condition'))
        for k in ['InfinityHomeSelectedIcon','InfinityHomeSelectedFill']:b.remove(var(b,k))
        same(a,b)
        print('Board palette',dict(checks),'all selection colors passed')
        before,after_home=first('Home.xml'),after('Home.xml')
        focus='.//control[@id="9000"]/focusedlayout'
        color_map={'InfinityHomeSelectedFill':'InfinityPaletteCardSurface','InfinityHomeSelectedIcon':'InfinityCollectiveTextPrimary'}
        for key,prior in color_map.items():
            el,=[e for e in after_home.find(focus).iter("texture") if e.get("colordiffuse")=="$VAR["+key+"]"]
            el.set("colordiffuse","$VAR["+prior+"]")
        motion=Counter()
        for old,new in zip(before.iter('animation'),after_home.iter('animation'),strict=True):
            if old.attrib==new.attrib: continue
            assert 'OptionalMotionAllowed' in new.get('condition') and old.get('condition')==new.get('condition')
            delta=(old.get('time'),new.get('time'))
            motion[delta]+=1
            for k in ('time','tween','start','end'):
                if k in new.attrib:new.set(k,old.get(k))
        assert motion=={('700','360'):13,('160','145'):13,('140','125'):17,('90','115'):7}
        same(before,after_home)
        v=after('MyVideoNav.xml')
        group,=[g for g in v.iter('control') if g.find('include[@content="InfinitySecondaryHeader"]') is not None]
        anim,=group.findall('animation')
        assert anim.get('condition')=='!String.IsEqual(Window(Home).Property(Infinity.OptionalMotionAllowed),false)' and anim.get('effect')=='fade' and anim.get('time')=='135'
        group.remove(anim)
        same(v,first('MyVideoNav.xml'))
        print('Home animation counts',motion,'header fade, layout and actions verified')
    return changes

if __name__=='__main__':
    print('Signed input',skin.BASE)
    changes=verify(Path(sys.argv[1]))
    if len(sys.argv)==3:Path(sys.argv[2]).write_text(json.dumps(changes,sort_keys=True,indent=2)+'\n')

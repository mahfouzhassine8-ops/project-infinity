"""Offline overlay for two signed 520 XML inputs. Never edits installed files."""
import hashlib
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

APK_SHA = '6fde8ec9abe3bd4cf0b6a669fb39f91378d1f3bd9ae56075b97268757df3a3b6'
PREFIX = 'assets/addons/skin.infinity.diggz/unified/'
DIALOG = 'DialogVideoInfo.xml'
MENU = 'script-skinshortcuts-includes.xml'
PINS = {DIALOG: '5e79e8db63567c27753d8d058382d20ecc74b2bb21a32be2e96ebe1261f22b32',
        MENU: '544425b90d3cdccbf21b01b2cfff0f673fc592091dd8e3e8b83f53d5411dea18'}
# Catalogued in Diggz repository 29. Required runtime dependencies must be enabled.
TRAILERS = 'System.AddonIsEnabled(tmdbm.trailers) + System.AddonIsEnabled(inputstream.adaptive) + System.AddonIsEnabled(script.module.requests)'
MOVIE_ITEMS = ((9,'TMDbM Trailers','trailers'),(10,'Trending Videos','trending'))
PORTAL_REQUIRED = ('script.diggzportal', 'tmdbm.trailers', 'inputstream.adaptive',
                   'script.module.requests', 'resource.images.studios.white', 'script.module.pil',
                   'script.module.dateutil', 'plugin.video.themoviedb.helper', 'script.module.qrcode')
PORTAL_AVAILABLE = '!System.AddonIsEnabled(script.extendedinfo) + ' + ' + '.join(
    f'System.AddonIsEnabled({addon})' for addon in PORTAL_REQUIRED)
PORTAL = PORTAL_AVAILABLE + ' + Skin.HasSetting(AutoExtendedInfo) + !String.IsEmpty(ListItem.UniqueID(tmdb))'
PORTAL_LISTS = (('Movie', 'allmovies'), ('TV', 'alltvshows'))
DETAILS = {'movie':'diggzportal', 'tvshow':'diggzportaltvinfo'}


def details(text):
    # Only the opt-in auto-info path when the legacy script is absent.
    # Keep the Kodi dialog available underneath if the optional add-on fails.
    marker = '  <controls>'
    if text.count(marker)!=1:
        raise ValueError('Unexpected information dialog')
    additions = ''.join(
        f'  <onload condition="{PORTAL} + String.IsEqual(ListItem.DBType,{media})">'
        f'RunScript(script.diggzportal,info={action},id=$INFO[ListItem.UniqueID(tmdb)])</onload>\n'
        for media,action in DETAILS.items())
    return text.replace(marker,additions+marker)


def portal_lists(text):
    # The action, list-item path and before/after loading receipts use the
    # same selector. The command is still a RunScript built-in in both cases.
    variables = []
    for media, section in PORTAL_LISTS:
        old = f'RunScript(script.extendedinfo,info={section})'
        new = f'RunScript(script.diggzportal,info={section})'
        key = 'InfinityPortal' + media
        for suffix, original, replacement in (
                ('Action', old, new),
                ('Target', hashlib.sha256(old.encode()).hexdigest(), hashlib.sha256(new.encode()).hexdigest())):
            if text.count(original) != 6 or key + suffix in text:
                raise ValueError('Unexpected Portal menu or variable')
            variables.append(f'  <variable name="{key}{suffix}">\n'
                             f'    <value condition="{PORTAL_AVAILABLE}">{replacement}</value>\n'
                             f'    <value>{original}</value>\n  </variable>')
            text = text.replace(original, '$VAR[' + key + suffix + ']')
    if text.count('<includes>') != 1:
        raise ValueError('Menu include root changed')
    return text.replace('<includes>', '<includes>\n' + '\n'.join(variables))


def menu(text):
    # Append to each native Movies projection without regenerating the skin shortcuts.
    seen = 0
    def extend(match):
        nonlocal seen
        item = match[0]
        node = ET.fromstring(item)
        if node.findtext("property[@name='mainmenuid']")!='4' or node.findtext('label')!='Trending Trakt Lists':
            return item
        visible = node.findtext('visible')
        if not visible or 'System.ProfileName' not in visible:
            raise ValueError('Movies visibility contract changed')
        seen += 1
        for index,label,mode in MOVIE_ITEMS:
            action = f'ActivateWindow(Videos,"plugin://tmdbm.trailers/?mode={mode}",return)'
            item += f'''
    <item id="{index}">
      <property name="id">$NUMBER[{index}]</property>
      <property name="mainmenuid">4</property>
      <label>{label}</label>
      <label2>Video Add-On</label2>
      <icon>DefaultFolder.png</icon>
      <thumb>thumb</thumb>
      <property name="translatedPath">{action}</property>
      <onclick condition="{TRAILERS}">{action}</onclick>
      <property name="path">{action}</property>
      <visible>[{visible}] + {TRAILERS}</visible>
      <property name="isSubmenu">True</property>
    </item>'''
        return item
    result = re.sub(r'<item id="8">.*?</item>',extend,text,flags=re.S)
    if seen != 3:
        raise ValueError('Movies projections changed')
    return portal_lists(result)


def adapt(name,raw):
    if hashlib.sha256(raw).hexdigest()!=PINS[name]:
        raise ValueError('Only exact 520 input is supported')
    updated = (details if name==DIALOG else menu)(raw.decode()).encode()
    ET.fromstring(updated)
    return updated


def stage(package, target):
    if hashlib.sha256(package.read_bytes()).hexdigest()!=APK_SHA or target.exists():
        raise ValueError('Use the signed 520 APK and a new output directory')
    with zipfile.ZipFile(package) as apk:
        output = {name:adapt(name,apk.read(PREFIX+name)) for name in PINS}
    target.mkdir()
    for name,raw in output.items():
        path=target/PREFIX/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
        print(name,hashlib.sha256(raw).hexdigest())


if __name__=='__main__':
    stage(*map(Path,sys.argv[1:]))

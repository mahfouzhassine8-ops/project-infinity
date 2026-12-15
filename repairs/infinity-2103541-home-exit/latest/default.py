"""Infinity-owned feeds using Kodi's authorized directory API to Umbrella.

Umbrella remains installed and unmodified; its installed version owns upstream
requests, filters, sorting, pagination, artwork and metadata transformations.
"""
import json
import sys
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlencode
import xbmc
import xbmcgui
import xbmcplugin
from identity import BASE, FEEDS, decode, equivalent, wrap

FIELDS = ['title', 'originaltitle', 'year', 'genre', 'plot', 'plotoutline',
          'runtime', 'rating', 'mpaa', 'premiered', 'trailer', 'uniqueid',
          'imdbnumber', 'art', 'thumbnail', 'fanart', 'season', 'episode',
          'showtitle', 'playcount', 'lastplayed', 'resume', 'cast', 'director',
          'writer', 'studio', 'country', 'tagline']
INFO = {'originaltitle', 'title', 'year', 'genre', 'plot', 'plotoutline',
        'rating', 'mpaa', 'premiered', 'trailer', 'imdbnumber', 'season', 'episode',
        'playcount', 'lastplayed', 'director', 'writer', 'studio',
        'country', 'tagline'}


def rpc(method, params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1,
                                                     'method': method, 'params': params})))
    if 'error' in reply:
        raise RuntimeError('Kodi directory request failed')
    return reply.get('result', {})


def listing(route):
    rows = rpc('Files.GetDirectory', {'directory': route, 'media': 'video',
                                      'properties': FIELDS}).get('files', [])
    if not isinstance(rows, list) or len(rows) > 1000:
        raise RuntimeError('Unexpected provider listing')
    return rows


def item(row):
    path = row['file']
    li = xbmcgui.ListItem(label=row.get('label') or row.get('title') or '', path=path)
    art=dict(row.get('art') or {})
    if row.get('thumbnail'): art.setdefault('thumb',row['thumbnail'])
    if row.get('fanart'): art.setdefault('fanart',row['fanart'])
    li.setArt(art)
    info = {k: row[k] for k in INFO if row.get(k) not in (None, '', [])}
    if row.get('showtitle'): info['tvshowtitle']=row['showtitle']
    if row.get('runtime') is not None: info['duration']=row['runtime']
    kind = row.get('_infinity_kind') or row.get('type')
    if kind in ('movie', 'tvshow', 'season', 'episode'):
        info['mediatype'] = kind
    li.setInfo('video', info)
    if row.get('uniqueid'):
        li.setUniqueIDs({k: str(v) for k, v in row['uniqueid'].items()})
    if row.get('cast'):
        li.setCast(row['cast'])
    resume = row.get('resume') or {}
    if resume.get('position'):
        li.setProperty('ResumeTime', str(resume['position']))
        li.setProperty('TotalTime', str(resume.get('total', 0)))
    folder = kind in ('tvshow', 'season') or row.get('filetype') == 'directory'
    if path.startswith(BASE):
        verified = decode(path)
        li.setProperty('Infinity.LatestReleases.Identity', 'v1')
        li.setProperty('Infinity.LatestReleases.Kind', verified['kind'])
    if not folder:
        li.setProperty('IsPlayable', 'true')
    return path, li, folder


# Kodi's Home projection consumes 20 cards. One extra row preserves its automatic
# More item. A directory opened via More or View All never uses this projection.
HOME_LIMIT = 21
PREVIEW_AGE = 600
PREVIEW_BYTES = 2 * 1024 * 1024


def _preview_key(section, route):
    import os
    import xbmcaddon
    import xbmcvfs
    if not xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.umbrella)'):
        return None
    provider = xbmcaddon.Addon('plugin.video.umbrella')
    profile = xbmcvfs.translatePath('special://profile/')
    temp = xbmcvfs.translatePath('special://temp/')
    directory = xbmcvfs.translatePath(provider.getAddonInfo('profile'))
    if not all(os.path.isabs(p) for p in (profile, temp, directory)):
        return None
    try:
        info = os.stat(os.path.join(directory, 'settings.xml'))
        stamp = (info.st_size, info.st_mtime_ns)
    except FileNotFoundError:
        stamp = None
    scope = hashlib.sha256(profile.encode()).hexdigest()
    path = Path(temp) / ('infinity-home-' + scope + '-' + section + '.json')
    context = [scope, section, route, provider.getAddonInfo('version'), directory, stamp]
    return path, hashlib.sha256(json.dumps(context).encode()).hexdigest()


def _cacheable(rows, section):
    # Only public metadata and typed, reversible routes to the existing provider.
    # Never persist a direct stream, fallback link, provider header or credential.
    import re
    from urllib.parse import unquote
    if not isinstance(rows, list) or not 1 <= len(rows) <= HOME_LIMIT:
        return False
    for row in rows:
        path = row['file']
        url = urlsplit(path)
        query = parse_qs(url.query, keep_blank_values=True)
        if (url.fragment or set(query) - {'action', 'title', 'tvshowtitle', 'year', 'imdb',
                                        'tvdb', 'tmdb', 'meta', 'art'} or
                any(len(values) != 1 for values in query.values())):
            return False
        wrapped = wrap(row, section)
        if decode(wrapped['file'])['route'] != path:
            return False
    raw = json.dumps(rows, ensure_ascii=False)
    for _ in range(4):
        if re.search(r'(?i)(?:cookie|authorization|bearer|password|passphrase|access[_-]?token|'
                     r'refresh[_-]?token|api[_-]?key|client[_-]?secret|x-amz-|[?&](?:sig|key|token|auth|signature)=|'
                     r'://[^/\s"]+@|\|(?:user-agent|referer)|"(?:token|secret|headers)"\s*:)', raw):
            return False
        unfolded = unquote(raw)
        if unfolded == raw:
            return True
        raw = unfolded
    return False


def _preview_read(key, section):
    if key is None:
        return
    import time
    path, context = key
    if path.is_symlink():
        return
    with path.open('rb') as source:
        raw = source.read(PREVIEW_BYTES + 1)
    if len(raw) > PREVIEW_BYTES:
        return
    data = json.loads(raw)
    if data['context'] != context or not 0 <= time.time() - data['created'] < PREVIEW_AGE:
        return
    rows = data['rows']
    if data['digest'] != hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest():
        return
    if _cacheable(rows, section):
        return rows


def _preview_write(key, rows, section):
    if key is None or not _cacheable(rows, section):
        return
    import os
    import time
    path, context = key
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    data = json.dumps(dict(context=context, created=time.time(), rows=rows,
                           digest=digest), ensure_ascii=False).encode()
    if len(data) > PREVIEW_BYTES:
        return
    # NamedTemporaryFile reaches through the observed stream to .raw
    # to set its name. Keep every byte on the regular observed file path.
    candidate = path.with_name('.infinity-preview-' + os.urandom(16).hex())
    created = False
    try:
        with open(str(candidate), 'xb', opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
            created = True
            if f.write(data) != len(data):
                raise OSError('Incomplete preview')
        os.replace(candidate, path)
        created = False
    finally:
        if created:
            os.unlink(candidate)


def home_listing(section, route):
    key = None
    try:
        key = _preview_key(section, route)
        saved = _preview_read(key, section)
        if saved:
            return saved, True, key
    except Exception:
        # Bad snapshots, unavailable paths and permission errors are cache misses.
        pass
    result = rpc('Files.GetDirectory', {'directory': route, 'media': 'video',
                 'properties': FIELDS, 'limits': {'start': 0, 'end': HOME_LIMIT}})
    rows = result.get('files', [])
    if not isinstance(rows, list) or len(rows) > 1000 or result.get('limits', {}).get('total', 0) > 1000:
        raise RuntimeError('Unexpected provider listing')
    return rows[:HOME_LIMIT], False, key


def run():
    handle = int(sys.argv[1])
    q = parse_qs(sys.argv[2].lstrip('?'), keep_blank_values=True)
    source_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    action = q.get('action', ['feed'])[0]
    if action == 'open':
        verified = decode(sys.argv[0] + sys.argv[2])
        if verified['kind'] == 'movie':
            xbmcplugin.setResolvedUrl(handle, True, xbmcgui.ListItem(path=verified['route']))
            return
        rows = listing(verified['route'])
        content = 'seasons' if 'action=seasons' in verified['route'] else 'episodes'
    elif action == 'feed':
        section = q.get('section', ['movies'])[0]
        if section not in FEEDS:
            raise ValueError('Unknown Latest Releases feed')
        route=FEEDS[section]
        if q.get('reload'):
            route+='&'+urlencode({'reload':q['reload'][0][:200]})
        import time
        started = time.monotonic()
        preview = q.get('infinity_home') == ['20']
        if preview:
            before, hit, key = home_listing(section, route)
        else:
            before = listing(route)
        fetch_ms = round((time.monotonic() - started) * 1000)
        rows = []
        for row in before:
            # Preserve next-page/navigation entries exactly. Only genuine media
            # with real identifiers receive an Infinity media identity.
            try:
                rows.append(wrap(row, section))
            except (ValueError, KeyError):
                rows.append(dict(row))
        if not equivalent(before, rows):
            raise RuntimeError('Latest Releases output equivalence failed')
        xbmcgui.Window(10000).setProperty('Infinity.LatestReleases.Equivalent.' + section, 'true')
        # Count successful ownership and fallback separately. No title, media ID,
        # provider URL or token is written into this runtime receipt.
        owned = sum(row['file'].startswith(BASE) for row in rows)
        fact = dict(event='infinity.latest.feed', section=section, count=len(rows),
                    owned=owned, fallback=len(rows)-owned, source_sha256=source_hash,
                    path=str(Path(__file__).parent), emitted=False)
        content = section
    else:
        raise ValueError('Unknown Latest Releases action')
    xbmcplugin.setContent(handle, content)
    emitted = xbmcplugin.addDirectoryItems(handle, [item(row) for row in rows], len(rows))
    # SORT_METHOD_NONE preserves the provider's exact ordering and pagination.
    xbmcplugin.addSortMethod(handle, xbmcplugin.SORT_METHOD_NONE)
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)
    if action == 'feed':
        fact['emitted'] = emitted is not False
        if preview:
            fact.update(home=True, cache_hit=hit, fetch_ms=fetch_ms,
                        total_ms=round((time.monotonic() - started) * 1000))
            if fact['emitted'] and not hit and key and owned == len(rows):
                try:
                    if key == _preview_key(section, route):
                        _preview_write(key, before, section)
                except Exception:
                    pass  # A disposable preview must not invalidate a successful listing.
        xbmc.log('[Infinity Latest Releases] ' + json.dumps(fact, sort_keys=True), xbmc.LOGINFO)
        xbmcgui.Window(10000).setProperty('Infinity.LatestReleases.Receipt.' + section, json.dumps(fact, sort_keys=True))


if __name__ == '__main__':
    try:
        run()
    except Exception:
        xbmc.log('[Infinity Latest Releases] listing or identity validation failed', xbmc.LOGERROR)
        xbmcgui.Dialog().notification('Infinity Latest Releases', 'The existing provider listing is unavailable.')
        xbmcplugin.endOfDirectory(int(sys.argv[1]), succeeded=False, cacheToDisc=False)

"""Windows source fragment staged inside Infinity's existing Search owner.

Uses its RPC wrapper, media selectors, shared history writer, provider inventory
and exact route/dependency verification. No standalone service or profile.
"""

_LABELS = {'movie': 'Movies', 'tv': 'TV shows', 'anime': 'Anime', 'cartoon': 'Cartoons'}


def _search_modal_admission():
    from module_contract import WindowsMutex
    return WindowsMutex.claim('SearchDialog')


def _native_search_admission():
    from module_contract import WindowsMutex
    return WindowsMutex.claim('SearchResults')


def _leased_directory(path, home, progress=None, *, setup_only=False):
    # The bundled engine cannot issue authenticated Android invoker receipts.
    # Never substitute a Windows directory result for a provider lease.
    return 'unsupported', {'error': {'message': 'Android provider leases are unavailable on Windows.'}}


def _provider_result(provider, query, home, cancel, progress=None):
    # Explicit callers requiring an authenticated provider identity must defer.
    status, answer = _leased_directory('', home)
    return provider, status, answer, ''


def _open_search(media):
    labels = _LABELS
    history = shared_history()
    dialog = xbmcgui.Dialog()
    query = ''
    if history:
        choices = ['New search'] + [
            labels[row['media']] + '  ·  ' + row['query'] for row in history
        ] + ['Clear search history']
        choice = dialog.select('Infinity Search', choices)
        if choice < 0:
            return
        if choice == len(history) + 1:
            if dialog.yesno('Infinity Search', 'Clear the search history for this Windows profile?'):
                shared_history(clear=True)
            return
        if choice:
            row = history[choice - 1]
            media, query = row['media'], row['query'].strip()
    if not query:
        keyboard = xbmc.Keyboard('', 'Infinity Search  ·  ' + labels[media], False)
        try:
            keyboard.doModal()
            if not keyboard.isConfirmed():
                return
            query = keyboard.getText().strip()
        finally:
            del keyboard
    if not query:
        return
    if len(query) > 160 or any(ord(ch) < 32 for ch in query):
        raise ValueError('Enter a search of up to 160 characters on one line.')
    target = 'plugin://' + CC + '/?' + urlencode(dict(action='search-all', media=media, query=query))
    shared_history(query=query, media=media, provider='all', name='Infinity Search')
    if not xbmc.Monitor().abortRequested():
        answer = rpc('GUI.ActivateWindow', {'window': 'videos', 'parameters': [target, 'return']})
        if answer.get('result') != 'OK':
            raise RuntimeError('Could not open the search results.')


def _library_item(handle, kind, row):
    if not isinstance(row, dict):
        return False
    dbid = row.get(kind + 'id')
    title = row.get('title') or row.get('label')
    if type(dbid) is not int or dbid <= 0 or not isinstance(title, str) or not title:
        return False
    label = title
    if kind == 'movie':
        path = 'videodb://movies/titles/%d' % dbid
    elif kind == 'tvshow':
        path = 'videodb://tvshows/titles/%d/' % dbid
        label += '  ·  TV'
    else:
        show, season, episode = row.get('tvshowid'), row.get('season'), row.get('episode')
        if any(type(v) is not int or v < 0 for v in (show, season, episode)) or show == 0:
            return False
        path = 'videodb://tvshows/titles/%d/%d/%d' % (show, season, dbid)
        label = '%s  ·  S%02dE%02d  ·  %s' % (row.get('showtitle') or '', season, episode, title)
    item = xbmcgui.ListItem(label=label, path=path, offscreen=True)
    tag = item.getVideoInfoTag()
    tag.setMediaType(kind)
    tag.setDbId(dbid)
    tag.setTitle(title)
    if kind == 'episode':
        tag.setSeason(season)
        tag.setEpisode(episode)
        tag.setTvShowTitle(row.get('showtitle') or '')
    if row.get('plot'):
        tag.setPlot(row['plot'])
    if row.get('year'):
        tag.setYear(row['year'])
    if row.get('runtime'):
        tag.setDuration(row['runtime'])
    if type(row.get('playcount')) is int:
        tag.setPlaycount(row['playcount'])
    if row.get('uniqueid'):
        tag.setUniqueIDs(row['uniqueid'])
    if row.get('art'):
        item.setArt(row['art'])
    progress = row.get('resume') or {}
    if 0 < progress.get('position', 0) < progress.get('total', 0):
        tag.setResumePoint(progress['position'], progress['total'])
    xbmcplugin.addDirectoryItem(handle, path, item, isFolder=kind == 'tvshow')
    return True


def _library_search(handle, query, media):
    # Methods, properties and videodb destinations follow Kodi Omega's
    # VideoLibrary schema and CVideoDatabase::Get*ByName.
    sources = [('Movies', 'movie', ['year', 'resume']),
               ('TVShows', 'tvshow', ['year']),
               ('Episodes', 'episode', ['tvshowid', 'showtitle', 'season', 'episode', 'resume'])]
    if media == 'tv':
        sources = sources[1:] + sources[:1]
    count = 0
    failed = []
    monitor = xbmc.Monitor()
    for method, kind, extra in sources:
        if monitor.abortRequested():
            break
        options = dict(properties=['title', 'plot', 'runtime', 'playcount', 'uniqueid', 'art'] + extra,
                       filter={'field': 'title', 'operator': 'contains', 'value': query},
                       limits={'start': 0, 'end': MAX_RESULTS},
                       sort={'method': 'title', 'order': 'ascending'})
        try:
            reply = rpc('VideoLibrary.Get' + method, options)
            if 'error' in reply or not isinstance(reply.get('result'), dict):
                raise RuntimeError('Library query unavailable')
            rows = reply['result'].get(method.lower(), [])
            if not isinstance(rows, list):
                raise ValueError('Invalid library response')
            for row in rows[:MAX_RESULTS]:
                if monitor.abortRequested():
                    break
                count += int(_library_item(handle, kind, row))
        except (TypeError, ValueError, RuntimeError, OSError, KeyError):
            failed.append(method)
    if failed:
        xbmcgui.Dialog().notification('Infinity Search', 'Unavailable library sections: ' + ', '.join(failed))
    elif not count and not monitor.abortRequested():
        xbmcgui.Dialog().notification('Infinity Search', 'No matching titles in your Windows library.')


def _search_results(handle, media, query, provider_id=None):
    if (media not in _LABELS or not isinstance(query, str) or not query.strip() or len(query) > 160
            or any(ord(ch) < 32 for ch in query)):
        return
    owner = _native_search_admission()
    if owner is None:
        xbmcgui.Dialog().notification('Infinity Search', 'A search is already running.')
        return
    try:
        xbmcplugin.setPluginCategory(handle, 'Infinity Search')
        xbmcplugin.setContent(handle, 'videos')
        if provider_id is None:
            _library_search(handle, query, media)
        if xbmc.Monitor().abortRequested():
            return
        # A provider folder is a user-selected handoff. No result count,
        # playback status or Android lease is inferred from a folder.
        try:
            ready, _ = providers(media, force=True, provider_id=provider_id)
        except (ValueError, RuntimeError, OSError, TypeError, KeyError, AttributeError):
            xbmcgui.Dialog().notification('Infinity Search', 'Provider inventory unavailable.')
            return
        published = 0
        for provider in ready:
            if provider_id is not None and provider['id'] != provider_id:
                continue
            try:
                path = route(provider, query)
            except (OSError, ValueError, RuntimeError, KeyError, TypeError):
                continue
            item = xbmcgui.ListItem(label='Search ' + _LABELS[media] + ' in ' + provider['name'],
                                   path=path, offscreen=True)
            if provider.get('icon'):
                item.setArt({'icon': provider['icon']})
            item.setProperty('Infinity.Search.Provider', provider['id'])
            xbmcplugin.addDirectoryItem(handle, path, item, isFolder=True)
            published += 1
        if provider_id is not None and not published:
            xbmcgui.Dialog().notification('Infinity Search', 'Provider unavailable or no longer verified.')
    finally:
        owner.close()

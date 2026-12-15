"""On-demand Kodi navigation only; no service, player or persistent state."""
import hashlib
import json
import os
import sys
import ast
from pathlib import Path
import xml.etree.ElementTree as ET


def rpc(xbmc, method, params):
    try:
        value = json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
        return value.get('result') if 'error' not in value else None
    except (TypeError, ValueError, RuntimeError):
        return None


def activate(xbmc, gui, path, direct_library=False, downloads_only=False):
    # JSON-RPC passes a vector of window parameters; folder names never become
    # executable builtin text. Kodi retains its own directory/player history.
    parameters = [path, 'return']
    if downloads_only:
        if path != 'files' or direct_library:
            return False
        parameters.append('infinity-downloads-only')
    if direct_library:
        if path not in ('videodb://movies/titles/', 'videodb://tvshows/titles/',
                        'plugin://script.infinity.commandcenter/?action=movies',
                        'plugin://script.infinity.commandcenter/?action=tv'):
            return False
        parameters.append('infinity-library-direct')
    result = rpc(xbmc, 'GUI.ActivateWindow',
                 {'window': 'videos', 'parameters': parameters})
    if result != 'OK':
        gui.Dialog().ok('Infinity', 'Kodi could not open this location. '
                        'Your files and media sources have not been changed.')
        return False
    return True  # Request accepted, not a claim of completed directory loading.


def browse(xbmc, gui):
    # VideoNav maps "files" to sources://video/. This is Kodi's existing
    # folder/video browser, not the shared dialog skinned for ZIP installation.
    # Playback, Back/history and source access remain owned by Kodi.
    return activate(xbmc, gui, 'files')


def _provider_tools():
    # Reuse authenticated first-party source/inventory checks. No provider
    # module is imported, executed, searched or modified by this helper.
    import xbmcaddon
    import xbmcvfs
    root = xbmcvfs.translatePath(xbmcaddon.Addon('script.infinity.commandcenter').getAddonInfo('path'))
    sys.path.insert(0, root)
    try:
        from provider_inventory import eligible
        from infinity_search import route
        from saved_navigation import _source
        return eligible, route, _source
    finally:
        sys.path.remove(root)


def _umbrella_menu(raw, action, method):
    """Verify the installed router's exact existing Navigator dispatch."""
    tree = ast.parse(raw)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'router']
    if len(functions) != 1:
        return False
    expected = ast.parse('navigator.Navigator().%s(folderName=folderName)' % method).body[0]
    for node in ast.walk(functions[0]):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if not (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
                and test.left.id == 'action' and len(test.ops) == len(test.comparators) == 1
                and isinstance(test.ops[0], ast.Eq) and isinstance(test.comparators[0], ast.Constant)
                and test.comparators[0].value == action):
            continue
        if len(node.body) != 2 or not isinstance(node.body[0], ast.ImportFrom):
            return False
        imported = node.body[0]
        return (imported.module == 'resources.lib.menus' and imported.level == 0
                and len(imported.names) == 1 and imported.names[0].name == 'navigator'
                and imported.names[0].asname is None
                and ast.dump(node.body[1]) == ast.dump(expected))
    return False


# Reviewed Fold menu sources only. Never grant search, title or identity
# capabilities to an add-on based on a successful drawer menu check.
_UMBRELLA_6804_MENU = {
    'addon.xml': '876fadc1f81f43157ba9d22d4a4b43f1b68db623f19118f941e9d58a53e1490f',
    'umbrella.py': '8875307040fd671afae5d460085730419dff2b1f84857394ddee742e18daa980',
    'resources/lib/menus/episodes.py': '8a92c90e59d622c3ab811a7371eab9059ad49c320a8d67b2e2832ec9d7dced21',
    'resources/lib/menus/movies.py': '1de06407aba49cde9fb60d98273cd32ee237ae4d38981ef3eb93e69f7cb05428',
    'resources/lib/menus/seasons.py': 'd4dd8c64a2a040f743b99f2d5b61e7a5f5668900aeaf1c2181e7ba5bf12e8af6',
    'resources/lib/menus/tvshows.py': '3abd2f522a6fe2b47d32af9be471bf145c4d95346f0a7427ffc8b68a22dee988',
    'resources/lib/modules/control.py': 'e0a82fd895eee826c9934b22611a01d05dbfc4792a41272b1c4723fd02e5e885',
    'resources/lib/modules/router.py': 'd49e79f41f256106e7ad3f0fe26e4fe92b617baccbe00dc2965c4be938085f63',
    'resources/lib/menus/navigator.py': '8465f127750e9394f79d4f51dbbe535e2a6851f9d68c7e838417c53165e7bb95',
    'resources/lib/database/menu.py': '44affb6303734e6233ff69311aeca4306a14791df4eba53f7146ef12ed140a83',
}


def _verified_drawer_menu(source, xbmc):
    import xbmcaddon
    import xbmcvfs
    identity = 'plugin.video.umbrella'
    if not xbmc.getCondVisibility('System.AddonIsEnabled(' + identity + ')'):
        raise ValueError('Provider disabled')
    addon = xbmcaddon.Addon(identity)
    root = Path(xbmcvfs.translatePath(addon.getAddonInfo('path')))
    if (addon.getAddonInfo('id') != identity or addon.getAddonInfo('version') != '6.8.04'
            or not root.is_absolute() or root.is_symlink()):
        raise ValueError('Unverified provider')
    root = root.resolve()
    for name, digest in _UMBRELLA_6804_MENU.items():
        if hashlib.sha256(source(root, name)).hexdigest() != digest:
            raise ValueError('Unverified menu source')
    return dict(id=identity, root=str(root), contract=dict(pins=dict(_UMBRELLA_6804_MENU)))


def direct(action, xbmc, gui):
    try:
        eligible, route, source = _provider_tools()
        if action in ('movies', 'tv'):
            media = 'movie' if action == 'movies' else 'tv'
            ready, unavailable = eligible(media, operation='title_navigation', force=True,
                                          provider_id='plugin.video.umbrella')
            if (not ready and len(unavailable) == 1 and unavailable[0]['id'] == 'plugin.video.umbrella'
                    and unavailable[0]['reason'] == 'unverified_operation'):
                provider = _verified_drawer_menu(source, xbmc)
                params = {'folderName': 'Discover Movies' if action == 'movies' else 'Discover TV Shows'}
            elif (len(ready) == 1 and ready[0]['id'] == 'plugin.video.umbrella'
                  and ready[0]['family'] == 'action-list-v1'):
                provider = ready[0]
                params = {}
            else:
                raise ValueError('unverified provider')
            menu, method = ('movieNavigator', 'movies') if action == 'movies' else ('tvNavigator', 'tvshows')
            if not _umbrella_menu(source(Path(provider['root']), 'resources/lib/modules/router.py'), menu, method):
                raise ValueError('unverified menu')
            # Only params change; all installed source/dependency pins remain.
            operation = dict(provider, contract=dict(provider['contract'], params=dict(action=menu, **params)))
            destination = route(operation)  # Recheck actual installed pins now.
        elif action == 'sports':
            identity = 'plugin.video.sporthdme'  # Reviewed SportHD publisher identity.
            details = rpc(xbmc, 'Addons.GetAddonDetails', {
                'addonid': identity, 'properties': ['name', 'version', 'path', 'enabled']})
            addon = details.get('addon') if isinstance(details, dict) else None
            if not (isinstance(addon, dict) and addon.get('addonid') == identity and addon.get('enabled') is True
                    and addon.get('name') == 'SportHD' and xbmc.getCondVisibility('System.AddonIsEnabled(' + identity + ')')):
                raise ValueError('unverified provider')
            import xbmcvfs
            root = Path(xbmcvfs.translatePath(addon['path'])).resolve()
            raw = source(root, 'addon.xml')
            text = raw.decode('utf-8-sig')
            if '\x00' in text or '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
                raise ValueError('unsupported manifest')
            manifest = ET.fromstring(text)
            plugin = manifest.find('extension[@point="xbmc.python.pluginsource"]')
            if (manifest.get('id') != identity or manifest.get('name') != 'SportHD'
                    or manifest.get('version') != addon.get('version')
                    or manifest.get('provider-name') != 'Bugatsinho' or plugin is None
                    or plugin.get('library') != 'default.py'):
                raise ValueError('unverified entrypoint')
            source(root, 'default.py')  # Existing bounded/non-symlink source reader.
            destination = 'plugin://' + identity + '/'  # Provider-owned root only.
        else:
            return False
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError, SyntaxError, ET.ParseError):
        gui.Dialog().ok('Infinity navigation',
                        'The installed destination or its entrypoint could not be verified. '
                        'Check the existing Umbrella or SportHD add-on. No other provider was opened.')
        return False
    return activate(xbmc, gui, destination)


def run(action, xbmc, gui, environ=None):
    if action in ('library-movies', 'library-tv'):
        path = ('plugin://script.infinity.commandcenter/?action=movies'
                if action == 'library-movies'
                else 'plugin://script.infinity.commandcenter/?action=tv')
        return activate(xbmc, gui, path, direct_library=True)
    if action in ('movies', 'tv', 'sports'):
        return direct(action, xbmc, gui)
    if action == 'browse':
        return browse(xbmc, gui)
    if action == 'downloads':
        # Native scoped source view; no Android storage probe or source deletion.
        return activate(xbmc, gui, 'files', downloads_only=True)

    return False


if __name__ == '__main__':
    import xbmc
    import xbmcgui
    run(sys.argv[1] if len(sys.argv) > 1 else '', xbmc, xbmcgui)

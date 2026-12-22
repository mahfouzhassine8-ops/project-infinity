"""Compile the signed Infinity 545 unified layout for the Windows Kodi 21.3 renderer.

Run only on the Windows package staging tree after adapting the Python modules.
Android's GetNativeWindowResolution and GUIListItemLayout::ReflowResponsiveSize
are absent in Kodi for Windows. Materialize the same logical area, element sizes
and aspect constraints at package time, leaving regular percentage positioning
and input hit testing to Kodi.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET


# Keep the original folder for callers that explicitly request the unified XML.
# Both canvases approximate the authored area of 1080 x 2400 logical units.
CANVASES = (("unified", "16:9", 2160, 1215), ("windows1610", "16:10", 2048, 1280))
MOVIES = "ActivateWindow(Videos,videodb://movies/titles/,return)"
SHOWS = "ActivateWindow(Videos,videodb://tvshows/titles/,return)"
FILES = "ActivateWindow(Videos,files,return)"
SETTINGS = "ActivateWindow(Settings)"
ADDONS = "ActivateWindow(AddonBrowser)"
DRAWER = "ActivateWindow(1198)"
SEARCH = "RunScript(script.infinity.commandcenter,universal-search,movie)"
SHORTCUTS = {"f2": DRAWER, "f3": FILES, "f4": SEARCH, "f5": MOVIES, "f6": SHOWS, "f7": SETTINGS}


def _parse(data):
    return ET.fromstring(data, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))


def _write(path, doc):
    data = ET.tostring(doc, encoding="utf-8", xml_declaration=True)
    ET.fromstring(data)
    path.write_bytes(data)


def _length(raw, parent):
    if raw is None or not re.fullmatch(r"-?[0-9]+(?:[.][0-9]+)?[%r]?", raw):
        return None
    n = float(raw.rstrip("%r"))
    if raw.endswith("%"):
        return parent * n / 100
    return parent - n if raw.endswith("r") else n


def _size(control, parent, dim, start, end):
    node = control.find(dim)
    if node is not None:
        size = _length(node.text, parent)
        limit = _length(node.get("max"), parent)
        if size is not None:
            if limit and limit < size:
                # Omega supports max only on <width>auto</width>.
                node.text = f"{limit:.4f}"
                return limit
            return size
        if limit and node.text == "auto":
            return limit
    left = _length(control.findtext(start), parent) or 0
    right = _length(control.findtext(end), parent) or 0
    return max(1, parent - left - right)


def _resolve(node, width, height):
    if node.tag == "control" or (node.tag in ("include", "definition")
                                 and node.find("itemlayout") is not None):
        width = _size(node, width, "width", "left", "right")
        height = _size(node, height, "height", "top", "bottom")
    elif node.tag in ("itemlayout", "focusedlayout"):
        w, h = node.get("width", ""), node.get("height", "")
        if w == "auto" or "%" in w + h:
            # Stock Kodi reads these attributes using QueryFloatAttribute().
            # With '100%' this would silently give a 100-unit item.
            item_h = max(1, _length(h, height) or height)
            if w == "auto" and node.get("aspectratio"):
                ratio = float(node.attrib["aspectratio"])
                item_w = max(1, min(width, item_h * ratio))
                item_h = item_w / ratio
            else:
                item_w = max(1, _length(w, width) or width)
            node.set("width", f"{item_w:.4f}")
            node.set("height", f"{item_h:.4f}")
            width, height = item_w, item_h
    for child in node:
        _resolve(child, width, height)


def _guard(parent, action, enabled, fallback):
    """Leave provider actions and caller restrictions intact when available."""
    condition = action.get("condition")
    prefix = f"[{condition}] + " if condition else ""
    alternate = deepcopy(action)
    action.set("condition", prefix + f"[{enabled}]")
    alternate.set("condition", prefix + f"![{enabled}]")
    alternate.text = fallback
    parent.insert(list(parent).index(action) + 1, alternate)


def _routes(root):
    # The signed Android package references providers installed in the user's
    # profile. The clean Windows profile may have none. Never fake their rows.
    umbrella = "System.AddonIsEnabled(plugin.video.umbrella)"
    release = umbrella + " + System.AddonIsEnabled(plugin.infinity.latestreleases)"
    for parent in root.iter():
        for action in parent.findall("onclick") + parent.findall("value"):
            text = action.text or ""
            if "plugin://plugin.infinity.latestreleases/" in text:
                path = ("videodb://recentlyaddedmovies/" if "section=movies" in text
                        else "videodb://recentlyaddedepisodes/")
                if action.tag == "onclick":
                    path = f"SetProperty(Infinity.BrowsePath,{path},Home)"
                _guard(parent, action, release, path)
            elif text.startswith("RunScript(script.infinity.commandcenter,library-navigation,"):
                route = text.rsplit(",", 1)[-1].rstrip(")")
                if route in ("movies", "tv"):
                    _guard(parent, action, umbrella, MOVIES if route == "movies" else SHOWS)
                elif route == "sports":
                    _guard(parent, action, "System.AddonIsEnabled(plugin.video.sporthdme)", ADDONS)
            elif text.startswith("ActivateWindow(") and "plugin://" in text:
                provider = re.search(r'plugin://([A-Za-z0-9_.-]+)', text)[1]
                if provider == "script.infinity.commandcenter":
                    continue
                fallback = ADDONS
                if provider == "plugin.video.umbrella":
                    if "action=movieNavigator" in text:
                        fallback = MOVIES
                    elif "action=tvNavigator" in text:
                        fallback = SHOWS
                elif provider == "plugin.audio.m3sr2019":
                    fallback = "ActivateWindow(Music)"
                _guard(parent, action, f"System.AddonIsEnabled({provider})", fallback)
            elif action.tag == "value" and text.startswith("plugin://"):
                provider = re.search(r'plugin://([A-Za-z0-9_.-]+)', text)[1]
                if provider != "script.infinity.commandcenter":
                    old = action.get("condition", "true")
                    action.set("condition", f"[{old}] + System.AddonIsEnabled({provider})")


def _drawer(root):
    # Reuse the existing scroll group and its ordinary button focus handling.
    group = root.find('.//control[@id="1198899"]')
    home = next(g for g in group if g.find('control[@id="1198101"]') is not None)
    rows = (("Infinity Search", SEARCH, "search"), ("Video files", FILES, "library"), ("Local movies", MOVIES, "movies"),
            ("Local TV shows", SHOWS, "tv"), ("System settings", SETTINGS, "settings"))
    index = list(group).index(home) + 1
    for i, (label, action, icon) in enumerate(rows):
        row = deepcopy(home)
        button = row.find('control[@id="1198101"]')
        identity = str(1198601 + i)
        if root.find(f'.//control[@id="{identity}"]') is not None:
            raise ValueError("Unexpected existing Windows drawer control")
        button.set("id", identity)
        button.find("label").text = label
        for previous in list(button):
            if previous.tag in ("onclick", ET.Comment):
                button.remove(previous)
        for builtin in ("Dialog.Close(1198)", action):
            ET.SubElement(button, "onclick").text = builtin
        for visible in row.iter("visible"):
            visible.text = visible.text.replace("1198101", identity)
        for texture in row.iter("texture"):
            if texture.text == "infinity_polish/home.png":
                texture.text = f"infinity_polish/{icon}.png"
        group.insert(index + i, row)


def _keymap(engine):
    keymap = ET.Element("keymap")
    home = ET.SubElement(keymap, "Home")
    keyboard = ET.SubElement(home, "keyboard")
    for key, action in SHORTCUTS.items():
        ET.SubElement(keyboard, key).text = action
    ET.SubElement(ET.SubElement(home, "mouse"), "middleclick").text = DRAWER
    ET.SubElement(ET.SubElement(home, "touch"), "swipe", direction="right", pointers="2").text = DRAWER
    joystick = ET.SubElement(home, "joystick", profile="game.controller.default")
    ET.SubElement(joystick, "start").text = DRAWER
    _write(engine / "system/keymaps/zz-infinity-windows.xml", keymap)


def _replace(path, edits):
    data = path.read_text(encoding="utf-8")
    for anchor, replacement in edits:
        if data.count(anchor) != 1:
            raise ValueError(f"Unexpected {path.name} source at {anchor!r}")
        data = data.replace(anchor, replacement)
    compile(data, str(path), "exec")
    path.write_bytes(data.encode("utf-8"))


def _compat(service):
    # Kodi starts one service per add-on. Use its existing monitor for layout
    # changes (including resizes within one aspect class) and theme revisions.
    entry = service / "addon.xml"
    root = _parse(entry.read_bytes())
    extras = root.findall('extension[@point="xbmc.service"]')
    if [e.get("library") for e in extras] != ["service.py", "layout_service.py", "theme_contract.py"]:
        raise ValueError("Unexpected compatibility service manifest")
    for extra in extras[1:]:
        root.remove(extra)
    _write(entry, root)
    _replace(service / "layout_service.py", [
        ("device = 'tablet' if layout == 'expanded' else 'phone'", "device = 'desktop'"),
        ("'source', 'revision', 'width_dp'", "'source', 'revision', 'width', 'height', 'width_dp'"),
    ])
    _replace(service / "theme_contract.py", [
        ("    # Bridge v5 separates raw host truth from the effective skin output.",
         r"""    # Windows per-user application theme. No registry writes.
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            light, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            return 'light' if light else 'dark'
    except (ImportError, OSError):
        pass"""),
    ])
    _replace(service / "service.py", [
        ("    monitor = xbmc.Monitor()", "    import layout_service, theme_contract\n    monitor = xbmc.Monitor()"),
        ("    started = time.monotonic()", """    theme = theme_contract.ThemeMonitor(addon, profile)
    layout_service.publish(force=True)
    theme_contract.publish(addon, profile, force=True)
    started = time.monotonic()"""),
        ("        now = time.monotonic()", """        now = time.monotonic()
        if layout_service.publish() or now - last >= 10.0:
            theme_contract.publish(addon, profile)"""),
    ])


def adapt(engine: Path):
    addons = engine / "addons"
    skin = addons / "skin.infinity.diggz"
    _keymap(engine)
    _compat(addons / "service.infinity.compat")
    entry = skin / "addon.xml"
    root = _parse(entry.read_bytes())
    extension = root.find('extension[@point="xbmc.gui.skin"]')
    source = extension.find("res")
    if source.get("folder") != "unified" or root.get("version") != "1.0.5.285":
        raise ValueError("Unexpected Infinity skin source")
    extension.remove(source)
    templates = {p.name: p.read_bytes() for p in sorted((skin / "unified").glob("*.xml"))}
    manifest = skin / "Infinity-Protected-Manifest.json"
    metadata = json.loads(manifest.read_bytes())
    files = metadata["protected_files"]
    for folder, aspect, width, height in CANVASES:
        destination = skin / folder
        destination.mkdir(exist_ok=True)
        profile = ET.SubElement(extension, "res", width=str(width), height=str(height),
                                folder=folder, aspect=aspect)
        if folder == "unified":
            profile.set("default", "true")
        for name, data in templates.items():
            doc = _parse(data)
            if name in ("Home.xml", "Custom_1198_InfinityNav.xml", "Includes_InfinityHomeUnified.xml"):
                _routes(doc)
            if name == "Home.xml":
                for event in doc.findall("onload"):
                    if event.text == "RunScript(special://skin/resources/lib/infinity_native_ambient.py)":
                        event.attrib.clear()
                        event.text = "SetProperty(Infinity.NativeAmbient.Status,unavailable-windows-native,Home)"
                    elif event.text == "SetProperty(Infinity.NativeAmbient.Profile,portrait,Home)":
                        event.text = "ClearProperty(Infinity.NativeAmbient.Active,Home)"
            if name == "Custom_1198_InfinityNav.xml":
                _drawer(doc)
            if name == "Settings.xml":
                # The Android fork sets this property natively.
                doc.insert(0, ET.Element("onload"))
                doc[0].text = f"SetProperty(Infinity.LogicalWidth,{width})"
            _resolve(doc, width, height)
            path = destination / name
            _write(path, doc)
            files[f"{folder}/{name}"] = sha256(path.read_bytes()).hexdigest()
    _write(entry, root)
    for name in ("addon.xml", "resources/lib/infinity_continuity.py"):
        files[name] = sha256((skin / name).read_bytes()).hexdigest()
    # Verify the remaining protected inputs rather than re-baselining all files.
    for name, digest in files.items():
        if not (skin / name).is_file() or sha256((skin / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected protected file change: {name}")
    manifest.write_bytes((json.dumps(metadata, indent=2, sort_keys=True) + "\n").encode())
    return {"profiles": CANVASES, "xml_per_profile": len(templates), "protected_files": len(files),
            "home_keys": SHORTCUTS}

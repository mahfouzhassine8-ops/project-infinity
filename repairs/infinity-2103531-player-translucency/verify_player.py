"""Offline check for the signed 531 video overlay and its changes only."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
SKIN = "assets/addons/skin.infinity.diggz/"
UI = SKIN + "unified/"
BASE = "206e3c4fbc6f9e4ffbb927eb8c271e197a3afecd8235068fc8f24f159529ea2b"
PANEL = "InfinityPlayerPanelFill"
DRAWER = "InfinityPlayerDrawerFill"
ROW = "InfinityPlayerQuietRow"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def apply(apk, folder):
    fields = ["VideoOSD.xml", "IncludesVariables.xml", "MyVideoNav.xml", "Variables.xml"]
    with apk.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == BASE
    with zipfile.ZipFile(apk) as z:
        dirs = {r.get("folder") for r in ET.fromstring(z.read(SKIN + "addon.xml")).iter("res")}
        assert dirs == {"unified"}
        for f in fields:
            z.extract(UI + f, folder)
        # An existing variable may only change if used by this player alone.
        for n in z.namelist():
            if n.startswith(UI) and n.endswith(".xml"):
                data = z.read(n)
                assert PANEL.encode() not in data and DRAWER.encode() not in data
                if n not in (UI + fields[0], UI + fields[1]):
                    assert ROW.encode() not in data
        src = {f: z.read(UI + f) for f in fields}
    dest = folder / UI
    subprocess.run(["git", "apply", "--whitespace=error", str(HERE / "player.patch")], cwd=folder, check=True)
    current = {f: (dest / f).read_bytes() for f in fields}
    assert [f for f in fields if current[f] != src[f]] == fields[:2]
    for f in fields[:2]:
        print(f, sha(src[f]), "->", sha(current[f]))
    headers = HERE.parent / "infinity-2103531-section-headers" / "headers.patch"
    subprocess.run(["git", "apply", "--whitespace=error", str(headers)], cwd=folder, check=True)
    assert {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()} == {UI+f for f in fields}
    for f in fields:
        ET.parse(dest / f)
        assert ((dest / f).read_bytes() == current[f]) == (f in fields[:2])
    return src, current


def check_markup(src, edited):
    name = "IncludesVariables.xml"
    old, new = (ET.fromstring(d[name]) for d in (src, edited))
    get = lambda root, key: root.find(f'variable[@name="{key}"]')
    palette = {k: get(new, k) for k in (PANEL, DRAWER, ROW, "InfinityGlassTextPrimary")}
    for new_key, old_key, alpha in ((PANEL, "InfinityGlassSurfaceElevated", ["BA","AA","B8","AA"]),
                                    (DRAWER, "InfinityGlassControlSurface", ["C4","B8","BF","B8"])):
        before, after = get(old, old_key), palette[new_key]
        assert [x.attrib for x in before] == [x.attrib for x in after]
        assert [x.text for x in after] == [a + x.text[2:] for a, x in zip(alpha, before, strict=True)]
        new.remove(after)
    assert get(old, ROW)[0].text == "FF000000" and get(new, ROW)[0].text == "24000000"
    get(old, ROW)[0].text = "24000000"
    assert ET.tostring(old) == ET.tostring(new)

    # Reconstruct the only permitted edits to the signed XML by control ID.
    old, new = (ET.fromstring(d["VideoOSD.xml"]) for d in (src, edited))
    colors = {"InfinityGlassSurfaceElevated": PANEL, "InfinityGlassControlSurface": DRAWER}
    surfaces = old.findall(".//texture[.='infinity_polish/surface.png']")
    assert len(surfaces) == 4
    for node in surfaces:
        key = colors[node.get("colordiffuse")[5:-1]]
        node.set("colordiffuse", "$VAR["+key+"]")
    for cid in [257,6121,201,200,205,204,253,250,255,262]:
        node = old.find(f'.//control[@id="{cid}"]/texturenofocus')
        assert node.text == "$VAR[InfinityPlayerButtonTexture]" and not node.attrib
        node.set("colordiffuse", "3CFFFFFF")
    for cid in (264,263,271):
        node = old.find(f'.//control[@id="{cid}"]/texturenofocus')
        assert node.get("colordiffuse") == "$VAR[InfinityDrawerQuietRow]"
        node.set("colordiffuse", "$VAR["+ROW+"]")
    for action in ("play","pause"):
        node = old.find(f".//texture[.='infinity_reference/{action}.png']")
        assert node.get("colordiffuse") == "FFFFFFFF"
        node.set("colordiffuse", "$VAR[InfinityGlassTextPrimary]")
    assert ET.tostring(old) == ET.tostring(new)
    print("Preserved all actions, labels, positions, focus, icons, visibility and animations across",
          len(new.findall(".//control")), "controls. Separate header patch applies cleanly.")
    return palette


def composite(color, bg):
    a, r, g, b = bytes.fromhex(color)
    return tuple((fg*a + base*(255-a))/255 for fg, base in zip((r,g,b),bg))


def luminance(rgb):
    def linear(x):
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    return sum(weight*linear(x/255) for x, weight in zip(rgb, (.2126,.7152,.0722)))


def contrast(a, b):
    lo, hi = sorted([luminance(a), luminance(b)])
    return (hi+.05)/(lo+.05)


def check_contrast(palette):
    # Cases in the original signed palette order. Both panel predicates
    # and their native fallback are compared against 531 above.
    for i, primary, label in [(0,0,"OLED"),(1,0,"OLED system"),(2,1,"Light"),(3,2,"Dark")]:
        text = bytes.fromhex(palette["InfinityGlassTextPrimary"][primary].text)[1:]
        panel = palette[PANEL][i].text
        drawer = palette[DRAWER][i].text
        row = palette[ROW][i].text
        values = []
        for gray in range(256):
            bg = (gray,gray,gray)
            bar = composite(panel, bg)
            menu = composite(drawer, bg)
            # Model a fully opaque texel on Play/Pause, including focus.
            for c in [bar, menu, composite(row,menu), composite(row,bar),
                      composite("44050C11",bar),composite("18050C11",bar),
                      composite("3CDCE7F1" if label=="Light" else "3C000000",bar)]:
                values.append(contrast(text,c))
        print(label, "panel %.1f%%, drawer %.1f%%, minimum modeled primary contrast %.2f:1" %
              (int(panel[:2],16)/2.55,int(drawer[:2],16)/2.55,min(values)))
        assert min(values) >= 4.5


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        original, candidate = apply(Path(sys.argv[1]), Path(tmp))
        check_contrast(check_markup(original, candidate))

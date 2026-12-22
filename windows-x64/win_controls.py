"""Stage Windows DirectInput navigation maps in a disposable Kodi 21.3 tree.

Template from xbmc/peripheral.joystick 21.1.23-Omega (GPL-2.0-or-later),
726fff66366638c4738b3209c5e21992eb8f8d48, resources/buttonmaps/xml/directinput.
The Windows mappings in gabomdq/SDL_GameControllerDB at
3fcd764d7663159540146fc2840e044938581c1e, gamecontrollerdb.txt, confirm
matching buttons, POV and axes for 054C:09CC and 054C:0CE6. The latter
includes mute on b14. Leave touchpad and mute unbound in the default layout.
Device names and counts must match the driver (Device.cpp, SimilarTo).
"""
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

TEMPLATE = "Wireless_Controller_v054C_p09CC_14b_1h_6a.xml"
TEMPLATE_SHA256 = "fff374368f388a9b599aeaae879a91efdb4534df85312595087be10e2eddbc9c"
FEATURES = {
    "analog": "guide", "cross": "a", "circle": "b", "square": "x",
    "triangle": "y", "l3": "leftthumb", "r3": "rightthumb", "select": "back",
}


def adapt(engine: Path) -> list[str]:
    """Return generated paths relative to the engine. No device is accessed."""
    addons = engine / "addons"
    joystick = addons / "peripheral.joystick" / "resources"
    maps = joystick / "buttonmaps/xml"
    source = (maps / "directinput" / TEMPLATE).read_bytes()
    if hashlib.sha256(source).hexdigest() != TEMPLATE_SHA256:
        raise ValueError("Unexpected DirectInput template")
    settings = ET.parse(joystick / "settings.xml")
    for driver in ("driver_directinput", "driver_xinput"):
        if settings.findtext(f".//setting[@id='{driver}']/default") != "true":
            raise ValueError(f"Missing enabled {driver} default")
    controller = "game.controller.default"
    layout = ET.parse(addons / controller / "resources/layout.xml")
    controls = {node.get("name") for tag in ("button", "analogstick")
                for node in layout.iter(tag)}
    xbox = ET.parse(maps / "xinput/Xbox_360-compatible_controller_15b_6a.xml")
    if xbox.find(f"./device/controller[@id='{controller}']") is None:
        raise ValueError("Missing default Xbox XInput mapping")

    root = ET.fromstring(source)
    device = root.find("device")
    config = device.find("configuration")
    config.remove(config.find("appearance"))
    pad = device.find("controller")
    pad.set("id", controller)
    for feature in pad.findall("feature"):
        old = feature.attrib["name"]
        feature.set("name", FEATURES.get(old, old))
    names = [f.attrib["name"] for f in pad.findall("feature")]
    if len(names) != len(controls) or set(names) != controls:
        raise ValueError("DualSense features differ from the packaged default layout")

    paths = []
    for name in ("Wireless Controller", "DualSense Wireless Controller"):
        for buttons in (14, 15):
            device.attrib.update(name=name, pid="0CE6", buttoncount=str(buttons))
            filename = f"{name.replace(' ', '_')}_v054C_p0CE6_{buttons}b_1h_6a.xml"
            target = maps / "directinput" / filename
            data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            if target.exists() and target.read_bytes() != data:
                raise FileExistsError(target)
            target.write_bytes(data)
            paths.append(target.relative_to(engine).as_posix())
    return paths

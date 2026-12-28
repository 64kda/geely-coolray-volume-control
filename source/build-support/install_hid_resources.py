"""Install HID resources into the already-patched redesign20 apktool tree.
Run AFTER the active patch_apk.py, BEFORE apktool b.
The compiled helper smali is installed by the normal build pipeline.
"""
import argparse
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

A = "{http://schemas.android.com/apk/res/android}"
ET.register_namespace("android", A[1:-1])
SERVICE = "rubberbigpepper.VolumeControl.redesign.AccessoryService"
PERMISSIONS = ("android.permission.BLUETOOTH", "android.permission.BLUETOOTH_ADMIN")

def integrate(decoded, resource):
    decoded, resource = Path(decoded), Path(resource)
    smali = list(decoded.glob("smali*/rubberbigpepper/VolumeControl/redesign/AccessoryService.smali"))
    if not smali:
        raise ValueError("AccessoryService helper smali missing: compile and copy helper classes first")
    manifest = decoded / "AndroidManifest.xml"
    tree = ET.parse(manifest)
    root = tree.getroot()
    if root.get("package") != "rubberbigpepper.VolumeControl.redesign":
        raise ValueError("Wrong APK package")
    app = root.find("application")
    if app is None:
        raise ValueError("Application missing")
    for item in list(app.findall("service")):
        if item.get(A+"name")==SERVICE:
            app.remove(item)
    service = ET.SubElement(app,"service",{
        A+"name":SERVICE,A+"label":"Внешний регулятор громкости",
        A+"exported":"true",A+"permission":"android.permission.BIND_ACCESSIBILITY_SERVICE"})
    f = ET.SubElement(service,"intent-filter")
    ET.SubElement(f,"action",{A+"name":"android.accessibilityservice.AccessibilityService"})
    ET.SubElement(service,"meta-data",{A+"name":"android.accessibilityservice",A+"resource":"@xml/hid_accessories"})
    for permission in PERMISSIONS:
        if not any(n.get(A+"name")==permission for n in root.findall("uses-permission")):
            ET.SubElement(root,"uses-permission",{A+"name":permission})
    dest = decoded / "res/xml/hid_accessories.xml"
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(resource,dest)
    tree.write(manifest,encoding="utf-8",xml_declaration=True)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("decoded",type=Path)
    parser.add_argument("--resource",type=Path,default=Path(__file__).resolve().parents[1]/"app/src/main/res/xml/hid_accessories.xml")
    args=parser.parse_args()
    integrate(args.decoded,args.resource)

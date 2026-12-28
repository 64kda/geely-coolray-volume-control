import importlib.util
import pathlib
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("hid",ROOT/"build-support/install_hid_resources.py")
hid=importlib.util.module_from_spec(spec)
spec.loader.exec_module(hid)

class HidManifestTest(unittest.TestCase):
    def test_integration_is_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d)
            xml=ROOT/"app/src/main/res/xml/hid_accessories.xml"
            m=base/"AndroidManifest.xml"
            m.write_text('<manifest package="rubberbigpepper.VolumeControl.redesign"><application/></manifest>')
            with self.assertRaises(ValueError):
                hid.integrate(base,xml)
            smali=base/"smali/rubberbigpepper/VolumeControl/redesign/AccessoryService.smali"
            smali.parent.mkdir(parents=True)
            smali.touch()
            hid.integrate(base,xml)
            hid.integrate(base,xml)
            root=ET.parse(m).getroot()
            a=hid.A
            services=root.findall("application/service")
            self.assertEqual(len(services),1)
            self.assertEqual(services[0].get(a+"permission"),"android.permission.BIND_ACCESSIBILITY_SERVICE")
            self.assertEqual(len(root.findall("uses-permission")),2)
            resource=ET.parse(base/"res/xml/hid_accessories.xml").getroot()
            self.assertEqual(resource.get(a+"canRequestFilterKeyEvents"),"true")
            self.assertEqual(resource.get(a+"canRetrieveWindowContent"),"false")
            self.assertEqual((base/"res/xml/hid_accessories.xml").read_bytes(),xml.read_bytes())

    def test_wrong_package_not_modified(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d)
            m=base/"AndroidManifest.xml"
            m.write_text('<manifest package="other"><application/></manifest>')
            smali=base/"smali/rubberbigpepper/VolumeControl/redesign/AccessoryService.smali"
            smali.parent.mkdir(parents=True)
            smali.touch()
            old=m.read_bytes()
            with self.assertRaises(ValueError):
                hid.integrate(base,ROOT/"app/src/main/res/xml/hid_accessories.xml")
            self.assertEqual(m.read_bytes(),old)

    def test_preserves_other_components_and_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d)
            m=base/"AndroidManifest.xml"
            a=hid.A
            root=ET.Element("manifest",{"package":"rubberbigpepper.VolumeControl.redesign",a+"versionCode":"43"})
            app=ET.SubElement(root,"application",{a+"label":"Original",a+"icon":"@drawable/original"})
            ET.SubElement(app,"service",{a+"name":"Legacy"})
            ET.SubElement(app,"activity-alias",{a+"name":"LauncherIcon7",a+"enabled":"true"})
            ET.SubElement(root,"uses-permission",{a+"name":"android.permission.SYSTEM_ALERT_WINDOW"})
            ET.SubElement(root,"uses-permission",{a+"name":"android.permission.BLUETOOTH"})
            ET.ElementTree(root).write(m,encoding="utf-8")
            smali=base/"smali/rubberbigpepper/VolumeControl/redesign/AccessoryService.smali"
            smali.parent.mkdir(parents=True)
            smali.touch()
            hid.integrate(base,ROOT/"app/src/main/res/xml/hid_accessories.xml")
            out=ET.parse(m).getroot()
            self.assertEqual(out.get(a+"versionCode"),"43")
            self.assertEqual(out.find("application").get(a+"icon"),"@drawable/original")
            self.assertEqual(out.find("application/activity-alias").get(a+"name"),"LauncherIcon7")
            self.assertEqual(out.find("application/service").get(a+"name"),"Legacy")
            self.assertEqual(len(out.findall("uses-permission")),3)

    def test_source_manifest_and_settings_entry(self):
        a=hid.A
        m=ET.parse(ROOT/"app/src/main/AndroidManifest.xml").getroot()
        services=[s for s in m.findall("application/service") if s.get(a+"name")==hid.SERVICE]
        self.assertEqual(len(services),1)
        self.assertEqual(services[0].get(a+"permission"),"android.permission.BIND_ACCESSIBILITY_SERVICE")
        self.assertEqual(services[0].find("meta-data").get(a+"resource"),"@xml/hid_accessories")
        for permission in hid.PERMISSIONS:
            self.assertEqual(sum(p.get(a+"name")==permission for p in m.findall("uses-permission")),1)
        ui=(ROOT/"app/src/main/java/rubberbigpepper/VolumeControl/redesign/MainUi.java").read_text()
        self.assertEqual(ui.count("AccessoryService.addSettings(a,pages[4]);"),1)

if __name__=="__main__":
    unittest.main()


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

if __name__=="__main__":
    unittest.main()

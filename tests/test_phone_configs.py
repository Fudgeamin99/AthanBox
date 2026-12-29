"""Tests for downloading and uploading phone configs (azan_sip/phoneconfigs.py and provision.py):
python3 -m unittest discover -s tests"""
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from azan_sip import phoneconfigs, provision

KEY = "k" * 32
MAC = "805ec0123456"
POLY = "0004f2abcdef"


def cfg(sync=None):
    accts = [{"name": "Hall", "username": "101", "password": "secret", "mac": provision.pretty(MAC), "line": 2},
             {"name": "Office", "username": "102", "password": "pw2", "mac": provision.pretty(POLY), "line": 1}]
    c = {"provisioning": {"enabled": True, "key": KEY}, "location": {"timezone": "Europe/London"},
         "targets": [{"type": "phones", "port": 5060, "accounts": accts}]}
    if sync is not None:
        c["provisioning"]["sync"] = sync
    return c


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.pv = provision.Provisioner()

    def tearDown(self):
        self.tmp.cleanup()

    def get(self, c, brand, name):
        return self.pv.handle({"main": c}, f"/provision/{KEY}/{brand}/{name}", "192.168.1.50", "192.168.1.20:8766",
                              "192.168.1.20", "", {"main": self.base})

    def put(self, c, brand, name, data=b"x = 1\n", key=KEY):
        return self.pv.put({"main": c}, f"/provision/{key}/{brand}/{name}", "192.168.1.50", data, {"main": self.base})


class Check(unittest.TestCase):
    def test_yealink(self):
        brand, text = phoneconfigs.check(b"\xef\xbb\xbf#!version:1.0.0.1\r\n# backlight\r\nphone_setting.backlight_time = 60\r\n")
        self.assertEqual(brand, "yealink")
        self.assertEqual(text, "# backlight\nphone_setting.backlight_time = 60\n")

    def test_yealink_bad_line(self):
        with self.assertRaisesRegex(ValueError, "Line 2"):
            phoneconfigs.check(b"a.b = 1\nnot a setting\n")

    def test_polycom(self):
        brand, _ = phoneconfigs.check(b'<?xml version="1.0"?><polycomConfig up.backlight.idleIntensity="1" />')
        self.assertEqual(brand, "polycom")

    def test_polycom_entities_refused(self):
        with self.assertRaisesRegex(ValueError, "DOCTYPE"):
            phoneconfigs.check(b'<!DOCTYPE x [<!ENTITY a "b">]><polycomConfig a="&a;" />')

    def test_wrong_brand(self):
        with self.assertRaisesRegex(ValueError, "Polycom config, but this phone is a Yealink"):
            phoneconfigs.check(b'<polycomConfig a="1" />', "yealink")

    def test_too_big(self):
        with self.assertRaisesRegex(ValueError, "too big"):
            phoneconfigs.check(b"a = 1\n" * 50_000)


class Upload(Base):
    def test_yealink_phone_gets_it_before_athanbox_lines(self):
        phoneconfigs.save_upload(self.base, MAC, b"account.2.password = hacked\nphone_setting.backlight_time = 60\n", "mine.cfg")
        code, body, _ = self.get(cfg(), "yealink", f"{MAC}.cfg")
        self.assertEqual(code, 200)
        text = body.decode()
        self.assertTrue(text.startswith("#!version:1.0.0.1\n## Uploaded on AthanBox for this phone\n"))
        self.assertLess(text.index("backlight_time"), text.index("account.2.enable"))
        # AthanBox's own value comes last, so it's the one the phone keeps
        self.assertGreater(text.rindex("account.2.password = secret"), text.index("account.2.password = hacked"))

    def test_yealink_every_phone_after_shared_settings(self):
        phoneconfigs.save_upload(self.base, "all", b"force.voice.ring_vol = 5\n")
        text = self.get(cfg(), "yealink", "y000000000000.cfg")[1].decode()
        self.assertGreater(text.index("force.voice.ring_vol = 5"), text.index("force.voice.ring_vol = 0"))

    def test_polycom_master_lists_uploads_in_order(self):
        phoneconfigs.save_upload(self.base, POLY, b'<polycomConfig up.backlight.idleIntensity="1" />')
        phoneconfigs.save_upload(self.base, "all-polycom", b'<polycomConfig up.screenSaver.enabled="1" />')
        master = ET.fromstring(self.get(cfg(), "polycom", f"{POLY}.cfg")[1])
        self.assertEqual(master.get("CONFIG_FILES"),
                         f"{POLY}-athanbox.cfg, {POLY}-custom.cfg, athanbox-custom.cfg, athanbox-common.cfg")
        self.assertIn(b"idleIntensity", self.get(cfg(), "polycom", f"{POLY}-custom.cfg")[1])
        self.assertIn(b"screenSaver", self.get(cfg(), "polycom", "athanbox-custom.cfg")[1])
        unknown = ET.fromstring(self.get(cfg(), "polycom", "000000000000.cfg")[1])
        self.assertEqual(unknown.get("CONFIG_FILES"), "athanbox-custom.cfg, athanbox-common.cfg")

    def test_no_uploads_no_change(self):
        master = ET.fromstring(self.get(cfg(), "polycom", f"{POLY}.cfg")[1])
        self.assertEqual(master.get("CONFIG_FILES"), f"athanbox-common.cfg, {POLY}-athanbox.cfg")
        self.assertEqual(self.get(cfg(), "polycom", f"{POLY}-custom.cfg")[0], 404)
        self.assertNotIn(b"custom.sync", self.get(cfg(), "yealink", "y000000000000.cfg")[1])

    def test_remove(self):
        phoneconfigs.save_upload(self.base, MAC, b"a.b = 1\n", "x.cfg")
        self.assertEqual(phoneconfigs.uploaded(self.base, MAC)["name"], "x.cfg")
        self.assertTrue(phoneconfigs.remove_upload(self.base, MAC))
        self.assertIsNone(phoneconfigs.uploaded(self.base, MAC))
        self.assertNotIn(b"a.b = 1", self.get(cfg(), "yealink", f"{MAC}.cfg")[1])


class FromPhone(Base):
    def test_polycom_put_is_kept(self):
        code, _, _ = self.put(cfg(), "polycom", f"{POLY}-phone.cfg", b'<PHONE_CONFIG><OVERRIDES up.x="1"/></PHONE_CONFIG>')
        self.assertEqual(code, 201)
        self.assertEqual([x["file"] for x in phoneconfigs.from_phone(self.base, POLY)], [f"{POLY}-phone.cfg"])
        self.assertEqual(self.put(cfg(), "polycom", f"{POLY}-app.log")[0], 204)   # logs: answered, not kept
        self.assertFalse((self.base / "phone-configs" / "from-phone" / f"{POLY}-app.log").exists())

    def test_wrong_key_unknown_phone_and_other_files_refused(self):
        self.assertEqual(self.put(cfg(), "polycom", f"{POLY}-phone.cfg", key="w" * 32)[0], 404)
        self.assertEqual(self.put(cfg(), "polycom", "001122334455-phone.cfg")[0], 404)
        self.assertEqual(self.put(cfg(), "yealink", f"{MAC}.cfg")[0], 404)
        self.assertEqual(self.put(cfg(), "yealink", "../../x-local.cfg")[0], 404)
        self.assertEqual(self.put(cfg(), "yealink", f"{MAC}-local.cfg", None)[0], 413)

    def test_yealink_sync(self):
        common = self.get(cfg(sync=True), "yealink", "y000000000000.cfg")[1].decode()
        self.assertIn("static.auto_provision.custom.protect = 1", common)
        self.assertIn("static.auto_provision.custom.sync = 1", common)
        self.assertIn("static.auto_provision.custom.sync = 0", self.get(cfg(sync=False), "yealink", "y000000000000.cfg")[1].decode())
        self.assertEqual(self.get(cfg(sync=True), "yealink", f"{MAC}-local.cfg")[0], 404)
        self.assertEqual(self.put(cfg(sync=True), "yealink", f"{MAC}-local.cfg", b"phone_setting.x = 1\n")[0], 201)
        # the phone downloads its own copy back while sync is on
        self.assertEqual(self.get(cfg(sync=True), "yealink", f"{MAC}-local.cfg")[1], b"phone_setting.x = 1\n")
        self.assertEqual(self.get(cfg(sync=False), "yealink", f"{MAC}-local.cfg")[0], 404)


class Download(Base):
    def test_bundle(self):
        self.get(cfg(), "yealink", f"{MAC}.cfg")   # the phone asked, so its brand is known
        self.put(cfg(sync=True), "yealink", f"{MAC}-local.cfg", b"phone_setting.x = 1\n")
        phoneconfigs.save_upload(self.base, MAC, b"a.b = 1\n")
        brand, files = self.pv.bundle_files({"main": cfg()}, "main", MAC, "192.168.1.20", self.base)
        self.assertEqual(brand, "Yealink")
        self.assertEqual(sorted(files), [f"{MAC}.cfg", "y000000000000.cfg"])
        self.assertIn("account.2.password = secret", files[f"{MAC}.cfg"])
        self.assertIn("a.b = 1", files[f"{MAC}.cfg"])
        z = zipfile.ZipFile(io.BytesIO(phoneconfigs.bundle([{"folder": MAC, "athanbox": files,
                                                             "phone": {f"{MAC}-local.cfg": b"phone_setting.x = 1\n"}}])))
        self.assertIn(f"from-athanbox/{MAC}.cfg", z.namelist())
        self.assertIn(f"from-the-phone/{MAC}-local.cfg", z.namelist())
        self.assertIn("README.txt", z.namelist())

    def test_bundle_unknown_brand_has_both(self):
        _, files = self.pv.bundle_files({"main": cfg()}, "main", POLY, "192.168.1.20", self.base)
        self.assertIn(f"polycom/{POLY}-athanbox.cfg", files)
        self.assertIn(f"yealink/{POLY}.cfg", files)
        self.assertEqual(self.pv.recent(), [])   # Download config isn't a phone asking


class ZeroMac(Base):
    def test_polycom_any_phone_directory_isnt_a_phone(self):
        self.assertEqual(self.get(cfg(), "polycom", "000000000000-directory.xml")[0], 404)
        self.assertEqual(self.pv.recent(), [])


class Seen(Base):
    def test_kept_over_a_restart(self):
        self.pv.attach(self.base)
        self.get(cfg(), "yealink", f"{MAC}.cfg")
        again = provision.Provisioner()
        again.attach(self.base)
        self.assertEqual([x["key"] for x in again.recent()], [MAC])
        self.assertEqual(again.brand_of(MAC), "Yealink")


if __name__ == "__main__":
    unittest.main()

"""Tests for the phones' wallpaper of your own (azan_sip/wallpaper.py): python3 -m unittest discover -s tests"""
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from azan_sip import provision, wallpaper

from test_provision import KEY, MAC, POLYCOM_UA, YEALINK_UA, cfg


def jpg(w, h, tag=b""):
    """A JPEG's header with its size (what wallpaper.py checks), as the control panel's canvas makes."""
    return (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            b"\xff\xc0\x00\x11\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03" + bytes(9) + tag + b"\xff\xd9")


def pictures(tag=b"a"):
    return {s: jpg(*map(int, s.split("x")), tag) for s in wallpaper.SIZES}


class Wallpaper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def get(self, c, brand, name, agent=""):
        return provision.Provisioner().handle({"main": c}, f"/provision/{KEY}/{brand}/{name}", "192.168.1.50",
                                              "192.168.1.20:8766", "192.168.1.20", agent, {"main": self.base})

    def test_jpeg_size(self):
        self.assertEqual(wallpaper.jpeg_size(jpg(480, 272)), (480, 272))
        self.assertIsNone(wallpaper.jpeg_size(b"\x89PNG\r\n\x1a\n"))
        real = provision.WALLPAPERS / "athanbox-wallpaper-800x480.jpg"
        self.assertEqual(wallpaper.jpeg_size(real.read_bytes()), (800, 480))

    def test_default_until_one_is_chosen(self):
        self.assertIsNone(wallpaper.current(self.base))
        body = self.get(cfg(), "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode()
        self.assertIn("phone_setting.backgrounds = Config:athanbox-wallpaper-480x272.jpg", body)

    def test_own_picture_reaches_the_phones(self):
        info = wallpaper.save(self.base, pictures(), "masjid.png", "fit")
        self.assertEqual(wallpaper.current(self.base)["fit"], "fit")
        own = f"athanbox-wallpaper-{info['id']}-480x272.jpg"
        body = self.get(cfg(), "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode()
        self.assertIn(f"wallpaper_upload.url = http://192.168.1.20:8766/provision/{KEY}/yealink/{own}", body)
        self.assertIn(f"phone_setting.backgrounds = Config:{own}", body)
        p = ET.fromstring(self.get(cfg(), "polycom", f"{MAC}-athanbox.cfg", POLYCOM_UA)[1]).attrib
        self.assertEqual(p["bg.color.bm.1.name"], own)
        code, data, ctype = self.get(cfg(), "polycom", own)
        self.assertEqual((code, ctype, data), (200, "image/jpeg", pictures()["480x272"]))
        # AthanBox's own still answers (a phone that hasn't updated yet), a wrong id doesn't
        self.assertEqual(self.get(cfg(), "yealink", "athanbox-wallpaper-480x272.jpg")[0], 200)
        self.assertEqual(self.get(cfg(), "yealink", "athanbox-wallpaper-00000000-480x272.jpg")[0], 404)

    def test_new_picture_new_name(self):
        a = wallpaper.save(self.base, pictures(b"a"))["id"]
        b = wallpaper.save(self.base, pictures(b"b"))["id"]
        self.assertNotEqual(a, b)
        self.assertEqual(self.get(cfg(), "yealink", f"athanbox-wallpaper-{a}-480x272.jpg")[0], 404)
        self.assertEqual(self.get(cfg(), "yealink", f"athanbox-wallpaper-{b}-480x272.jpg")[0], 200)

    def test_back_to_default(self):
        ident = wallpaper.save(self.base, pictures())["id"]
        self.assertTrue(wallpaper.remove(self.base))
        self.assertIsNone(wallpaper.current(self.base))
        body = self.get(cfg(), "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode()
        self.assertIn("phone_setting.backgrounds = Config:athanbox-wallpaper-480x272.jpg", body)
        self.assertEqual(self.get(cfg(), "yealink", f"athanbox-wallpaper-{ident}-480x272.jpg")[0], 404)
        self.assertFalse(wallpaper.remove(self.base))

    def test_off_sends_none(self):
        ident = wallpaper.save(self.base, pictures())["id"]
        c = cfg()
        c["provisioning"]["wallpaper"] = False
        self.assertNotIn("wallpaper", self.get(c, "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        self.assertEqual(self.get(c, "yealink", f"athanbox-wallpaper-{ident}-480x272.jpg")[0], 404)

    def test_refuses_wrong_pictures(self):
        bad = pictures()
        bad["480x272"] = jpg(400, 272)
        with self.assertRaises(ValueError):
            wallpaper.save(self.base, bad)
        missing = pictures()
        del missing["1024x600"]
        with self.assertRaises(ValueError):
            wallpaper.save(self.base, missing)
        with self.assertRaises(ValueError):
            wallpaper.save(self.base, {**pictures(), "320x240": b"<svg/>"})
        self.assertIsNone(wallpaper.current(self.base))

    def test_a_phone_of_its_own(self):
        other = "0004f2000001"
        mine = wallpaper.save(self.base, pictures(b"p"), "hall.jpg", phone=MAC)["id"]
        c = cfg()
        c["targets"][0]["accounts"].append({**c["targets"][0]["accounts"][0], "username": "102", "mac": provision.pretty(other)})
        # this phone gets its own; another phone still gets AthanBox's
        self.assertIn(f"Config:athanbox-wallpaper-{mine}-480x272.jpg", self.get(c, "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        self.assertIn("Config:athanbox-wallpaper-480x272.jpg", self.get(c, "yealink", f"{other}.cfg", YEALINK_UA)[1].decode())
        # with a picture for every phone, the other phone gets that one, and this phone keeps its own
        shared = wallpaper.save(self.base, pictures(b"s"))["id"]
        self.assertIn(f"Config:athanbox-wallpaper-{mine}-480x272.jpg", self.get(c, "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        self.assertIn(f"Config:athanbox-wallpaper-{shared}-480x272.jpg", self.get(c, "yealink", f"{other}.cfg", YEALINK_UA)[1].decode())
        code, data, _ = self.get(c, "yealink", f"athanbox-wallpaper-{mine}-800x480.jpg")
        self.assertEqual((code, data), (200, pictures(b"p")["800x480"]))
        self.assertEqual(wallpaper.phones_with_own(self.base), [MAC])
        # Back to AthanBox's wallpaper (for every phone) leaves this phone's own alone
        wallpaper.remove(self.base)
        self.assertIn(f"Config:athanbox-wallpaper-{mine}-480x272.jpg", self.get(c, "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        # the phone back to the wallpaper for every phone (here AthanBox's)
        self.assertTrue(wallpaper.remove(self.base, MAC))
        self.assertIn("Config:athanbox-wallpaper-480x272.jpg", self.get(c, "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        self.assertEqual(self.get(c, "yealink", f"athanbox-wallpaper-{mine}-480x272.jpg")[0], 404)

    def test_phone_taken_off_loses_its_picture(self):
        from azan_sip import phoneconfigs
        wallpaper.save(self.base, pictures(), phone=MAC)
        phoneconfigs.forget(self.base, MAC)
        self.assertIsNone(wallpaper.current(self.base, MAC))

    def test_not_a_mac(self):
        with self.assertRaises(ValueError):
            wallpaper.save(self.base, pictures(), phone="../../etc")
        self.assertIsNone(wallpaper.current(self.base, "../x"))

    def test_kept_in_phone_configs(self):
        # phone-configs/ is kept by the Debian updater (updater.USER_DIRS) and is in /data in Docker
        from azan_sip import updater
        wallpaper.save(self.base, pictures())
        self.assertEqual(wallpaper.folder(self.base).relative_to(self.base).parts[0], "phone-configs")
        self.assertIn("phone-configs", updater.USER_DIRS)


if __name__ == "__main__":
    unittest.main()

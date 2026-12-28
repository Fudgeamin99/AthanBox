"""Tests for remote provisioning (azan_sip/provision.py): python3 -m unittest discover -s tests"""
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from azan_sip import provision

KEY = "k" * 32
MAC = "0004f2abcdef"


def cfg(line=1, cordless=False, keys=None, quran=None):
    a = {"name": "Hall", "username": "101", "password": "secret", "mac": provision.pretty(MAC), "line": line}
    if cordless:
        a["handset"] = 1
    c = {"provisioning": {"enabled": True, "key": KEY},
         "location": {"timezone": "Europe/London"},
         "targets": [{"type": "phones", "port": 5060, "accounts": [a]}]}
    if keys is not None:
        c["provisioning"]["keys"] = keys
    if quran is not None:
        c["quran_line"] = quran
    return c


def get(c, brand, name, agent=""):
    return provision.Provisioner().handle({"main": c}, f"/provision/{KEY}/{brand}/{name}", "192.168.1.50",
                                          "192.168.1.20:8766", "192.168.1.20", agent)


class Polycom(unittest.TestCase):
    def test_master_lists_its_files(self):
        code, body, _ = get(cfg(), "polycom", f"{MAC}.cfg")
        self.assertEqual(code, 200)
        app = ET.fromstring(body)
        self.assertEqual(app.get("CONFIG_FILES"), f"athanbox-common.cfg, {MAC}-athanbox.cfg")

    def test_unknown_phone_gets_shared_settings_only(self):
        self.assertEqual(get(cfg(), "polycom", "0004f2000000.cfg")[0], 404)
        code, body, _ = get(cfg(), "polycom", "000000000000.cfg")
        self.assertEqual(code, 200)
        self.assertEqual(ET.fromstring(body).get("CONFIG_FILES"), "athanbox-common.cfg")

    def test_lines(self):
        code, body, _ = get(cfg(line=2), "polycom", f"{MAC}-athanbox.cfg")
        self.assertEqual(code, 200)
        p = ET.fromstring(body).attrib
        self.assertEqual(p["reg.2.address"], "101")
        self.assertEqual(p["reg.2.auth.password"], "secret")
        self.assertEqual(p["reg.2.server.1.address"], "192.168.1.20")
        self.assertEqual(p["reg.2.server.1.port"], "5060")

    def test_common_auto_answer_and_clock(self):
        code, body, _ = get(cfg(), "polycom", "athanbox-common.cfg")
        self.assertEqual(code, 200)
        p = ET.fromstring(body).attrib
        self.assertEqual(p["voIpProt.SIP.alertInfo.1.value"], "http://www.notused.com")
        self.assertEqual(p["se.rt.custom1.type"], "answer")
        self.assertEqual(p["tcpIpApp.sntp.gmtOffset"], "0")
        self.assertEqual(p["tcpIpApp.sntp.daylightSavings.enable"], "1")
        self.assertEqual(p["tcpIpApp.sntp.daylightSavings.start.month"], "3")
        self.assertEqual(p["tcpIpApp.sntp.daylightSavings.stop.month"], "10")

    def test_reboot_and_update(self):
        pv = provision.Provisioner()
        fetch = lambda name: pv.handle({"main": cfg()}, f"/provision/{KEY}/polycom/{name}", "192.168.1.50",  # noqa: E731
                                       "192.168.1.20:8766", "192.168.1.20")[1]
        flag = lambda: ET.fromstring(fetch(f"{MAC}-athanbox.cfg")).get("voIpProt.SIP.specialEvent.checkSync.alwaysReboot")  # noqa: E731
        self.assertEqual(flag(), "0")   # Update now: no restart
        pv.arm_restart(MAC)
        fetch(f"{MAC}.cfg")             # the first check-sync: the phone downloads its files
        self.assertEqual(flag(), "1")   # so the second one restarts it
        pv.restart_sent(MAC)
        pv.restarts[MAC]["sent"] -= 30  # it restarts, and asks for its master file again
        fetch(f"{MAC}.cfg")
        self.assertEqual(flag(), "0")

    def test_quran_keys_in_directory(self):
        code, body, _ = get(cfg(), "polycom", f"{MAC}-directory.xml")
        self.assertEqual(code, 200)
        items = ET.fromstring(body).findall("./item_list/item")
        self.assertEqual([(i.findtext("fn"), i.findtext("ct"), i.findtext("sd")) for i in items],
                         [("Makkah live", "700", "1"), ("Quran", "701", "2")])

    def test_no_keys_when_athanbox_is_not_line_1(self):
        body = get(cfg(line=2), "polycom", f"{MAC}-directory.xml")[1]
        self.assertEqual(ET.fromstring(body).findall("./item_list/item"), [])

    def test_model(self):
        self.assertEqual(provision.model("FileTransport PolycomVVX-VVX_411-UA/6.4.0.0001"), "VVX 411")
        self.assertEqual(provision.model("Poly/Edge E350-UA/8.0.0.1234"), "Edge E350")


class Yealink(unittest.TestCase):
    def test_quran_keys_after_the_lines(self):
        body = get(cfg(line=2), "yealink", f"{MAC}.cfg")[1].decode()
        self.assertIn("linekey.3.type = 13", body)
        self.assertIn("linekey.3.value = 700", body)
        self.assertIn("linekey.3.line = 2", body)
        self.assertIn("linekey.4.value = 701", body)

    def test_own_extension_numbers(self):
        body = get(cfg(quran={"live_ext": "800", "playlist_ext": "801"}), "yealink", f"{MAC}.cfg")[1].decode()
        self.assertIn("linekey.2.value = 800", body)
        self.assertIn("linekey.3.value = 801", body)

    def test_no_keys_when_off(self):
        for c in (cfg(keys=False), cfg(quran={"enabled": False})):
            self.assertNotIn("linekey", get(c, "yealink", f"{MAC}.cfg")[1].decode())

    def test_no_keys_on_cordless_bases(self):
        self.assertNotIn("linekey", get(cfg(cordless=True), "yealink", f"{MAC}.cfg")[1].decode())

    def test_common_file_unchanged(self):
        code, body, _ = get(cfg(), "yealink", "y000000000077.cfg")
        self.assertEqual(code, 200)
        self.assertIn("local_time.time_zone = +0", body.decode())


YEALINK_UA = "Yealink SIP-T54W 96.86.0.100 00:15:65:12:34:56"
POLYCOM_UA = "FileTransport PolycomVVX-VVX_601-UA/6.4.0.0001"


class Wallpaper(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual(provision.wallpaper_size("Yealink", "T54W"), "480x272")
        self.assertEqual(provision.wallpaper_size("Yealink", "T48U"), "800x480")
        self.assertEqual(provision.wallpaper_size("Yealink", "T58W"), "1024x600")
        self.assertEqual(provision.wallpaper_size("Yealink", "T42U"), "")   # no colour screen
        self.assertEqual(provision.wallpaper_size("Polycom", "VVX 411"), "320x240")
        self.assertEqual(provision.wallpaper_size("Polycom", "VVX 601"), "480x272")
        self.assertEqual(provision.wallpaper_size("Polycom", "Edge E550"), "480x272")

    def test_every_size_has_a_picture(self):
        for size in ("320x240", "480x272", "800x480", "1024x600"):
            self.assertTrue((provision.WALLPAPERS / f"athanbox-wallpaper-{size}.jpg").is_file(), size)

    def test_yealink(self):
        body = get(cfg(), "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode()
        self.assertIn(f"wallpaper_upload.url = http://192.168.1.20:8766/provision/{KEY}/yealink/athanbox-wallpaper-480x272.jpg", body)
        self.assertIn("phone_setting.backgrounds = Config:athanbox-wallpaper-480x272.jpg", body)

    def test_polycom(self):
        p = ET.fromstring(get(cfg(), "polycom", f"{MAC}-athanbox.cfg", POLYCOM_UA)[1]).attrib
        self.assertEqual(p["bg.color.bm.1.name"], "athanbox-wallpaper-480x272.jpg")
        self.assertEqual(p["bg.color.selection"], "2,1")

    def test_picture_served_from_the_link(self):
        code, body, ctype = get(cfg(), "polycom", "athanbox-wallpaper-320x240.jpg")
        self.assertEqual((code, ctype), (200, "image/jpeg"))
        self.assertTrue(body.startswith(b"\xff\xd8"))
        self.assertEqual(get(cfg(), "yealink", "athanbox-wallpaper-999x999.jpg")[0], 404)

    def test_off(self):
        c = cfg()
        c["provisioning"]["wallpaper"] = False
        self.assertNotIn("wallpaper", get(c, "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        self.assertEqual(get(c, "yealink", "athanbox-wallpaper-480x272.jpg")[0], 404)

    def test_not_on_cordless_or_unknown_models(self):
        self.assertNotIn("wallpaper", get(cfg(cordless=True), "yealink", f"{MAC}.cfg", YEALINK_UA)[1].decode())
        self.assertNotIn("wallpaper", get(cfg(), "yealink", f"{MAC}.cfg", "")[1].decode())


class Sharing(unittest.TestCase):
    A, B = "805ec0000001", "805ec0000002"

    def base(self):
        c = {"provisioning": {"enabled": True, "key": KEY}, "targets": []}
        provision.assign_phone(c, self.A, "Hall", rows=[{"line": 1, "username": "new"}])
        return c

    def test_one_extension_on_two_phones(self):
        c = self.base()
        provision.assign_phone(c, self.B, "Office", rows=[{"line": 2, "username": "101"}])
        ph = provision.phones(c)
        self.assertEqual([a["username"] for a in ph[self.A]], ["101"])   # still on the first phone
        self.assertEqual([a["username"] for a in ph[self.B]], ["101"])   # and on the second
        self.assertEqual([n for n, _a, _t in provision.lines_for(c, self.A)], [1])
        self.assertEqual([n for n, _a, _t in provision.lines_for(c, self.B)], [2])
        acct = c["targets"][0]["accounts"][0]
        self.assertEqual(acct["max_signins"], 2)
        provision.check(c)
        for m, line in ((self.A, 1), (self.B, 2)):
            body = get(c, "yealink", f"{m}.cfg")[1].decode()
            self.assertIn(f"account.{line}.user_name = 101", body)

    def test_taking_one_phone_off_keeps_the_other(self):
        c = self.base()
        provision.assign_phone(c, self.B, rows=[{"line": 1, "username": "101"}])
        self.assertEqual(provision.remove_phone(c, self.A), 1)
        self.assertEqual(list(provision.phones(c)), [self.B])
        provision.assign_phone(c, self.A, rows=[{"line": 1, "username": "101"}])
        self.assertEqual(provision.delete_phone(c, self.B), 1)
        self.assertEqual(list(provision.phones(c)), [self.A])   # the extension stays, for the other phone
        self.assertEqual(len(c["targets"][0]["accounts"]), 1)

    def test_editing_a_phone_keeps_the_others(self):
        c = self.base()
        provision.assign_phone(c, self.B, rows=[{"line": 1, "username": "101"}])
        provision.assign_phone(c, self.A, rows=[{"line": 3, "username": "101"}])   # moved to line 3 on the first
        self.assertEqual([n for n, _a, _t in provision.lines_for(c, self.A)], [3])
        self.assertEqual([n for n, _a, _t in provision.lines_for(c, self.B)], [1])

    def test_too_few_sign_ins(self):
        c = self.base()
        provision.assign_phone(c, self.B, rows=[{"line": 1, "username": "101"}])
        c["targets"][0]["accounts"][0]["max_signins"] = 1
        with self.assertRaises(ValueError):
            provision.check(c)


class Clock(unittest.TestCase):
    def test_seconds_and_parts(self):
        c = provision.clock({"location": {"timezone": "America/New_York"}}, datetime(2026, 6, 1, tzinfo=timezone.utc))
        self.assertEqual(c["seconds"], -5 * 3600)
        self.assertEqual(c["dst"]["starts"], (3, 8, 2))
        self.assertEqual(c["dst"]["ends"], (11, 1, 2))


if __name__ == "__main__":
    unittest.main()

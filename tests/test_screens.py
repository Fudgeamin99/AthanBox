"""Tests for the TV screens' app updates (azan_sip/screens.py): python3 -m unittest discover -s tests"""
import re
import time
import unittest
from pathlib import Path

from azan_sip import screens

ROOT = Path(__file__).resolve().parent.parent
CLIENT_UA = "azan-sip-client/0.8.0"
ANDROID_UA = "Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 Chrome/120 Safari/537.36 AzanSIPTV/1.5.0"


class AppOf(unittest.TestCase):
    def test_apps(self):
        self.assertEqual(screens.app_of(CLIENT_UA), ("client", "0.8.0"))
        self.assertEqual(screens.app_of(ANDROID_UA), ("android", "1.5.0"))
        self.assertEqual(screens.app_of("Mozilla/5.0 ... Safari/537.36 AzanSIPTV"), ("android", ""))   # 1.4.0 and older
        self.assertEqual(screens.app_of("Mozilla/5.0 (iPad; CPU OS 16_0) Safari/604.1"), ("browser", ""))
        self.assertEqual(screens.app_of(""), ("browser", ""))

    def test_android_version_matches_the_app(self):
        m = re.search(r'android:versionName="([^"]+)"', (ROOT / "android" / "AndroidManifest.xml").read_text())
        self.assertEqual(m.group(1), screens.ANDROID_APP)


class Updates(unittest.TestCase):
    def setUp(self):
        self.s = screens.Screens()
        self.s.touch("wyse", "10.0.0.2", "Hall", True, "on", None, CLIENT_UA)
        self.s.touch("old", "10.0.0.3", "Office", True, "on", None, "azan-sip-client/0.7.0")
        self.s.touch("tv", "10.0.0.4", "Lobby", True, "on", None, ANDROID_UA)
        self.s.touch("ipad", "10.0.0.5", "iPad", True, "on", None, "Safari")

    def info(self):
        return {x["id"]: x for x in self.s.info()}

    def test_listed(self):
        i = self.info()
        self.assertEqual((i["wyse"]["app"], i["wyse"]["version"], i["wyse"]["updatable"]), ("client", "0.8.0", True))
        self.assertFalse(i["old"]["updatable"])
        self.assertTrue(i["tv"]["updatable"])
        self.assertFalse(i["ipad"]["updatable"])

    def test_one(self):
        self.assertEqual(self.s.ask_update("wyse"), 1)
        self.assertIsInstance(self.s.update_token("wyse"), int)
        self.assertIsNone(self.s.update_token("tv"))
        self.assertTrue(self.info()["wyse"]["asked"])
        self.assertEqual(self.s.ask_update("old"), 0)     # too old: updated on the screen itself
        self.assertEqual(self.s.ask_update("ipad"), 0)

    def test_all_skips_up_to_date(self):
        n = self.s.ask_update(None, {"client": "0.8.0", "android": "1.6.0"})
        self.assertEqual(n, 1)
        self.assertIsNone(self.s.update_token("wyse"))
        self.assertIsNotNone(self.s.update_token("tv"))

    def test_all_when_newest_unknown(self):
        self.assertEqual(self.s.ask_update(None, {"client": None, "android": "1.5.0"}), 1)   # the client checks itself
        self.assertIsNotNone(self.s.update_token("wyse"))

    def test_done_when_it_comes_back_newer(self):
        self.s.ask_update("wyse")
        self.s.touch("wyse", "10.0.0.2", "Hall", True, "on", None, CLIENT_UA, "installing")
        self.assertEqual(self.info()["wyse"]["step"], "installing")
        self.assertIsNotNone(self.s.update_token("wyse"))
        self.s.touch("wyse", "10.0.0.2", "Hall", True, "on", None, "azan-sip-client/0.8.1")
        self.assertIsNone(self.s.update_token("wyse"))
        self.assertFalse(self.info()["wyse"]["asked"])

    def test_not_connected(self):
        self.s.seen["wyse"]["last"] = time.time() - 60
        self.assertEqual(self.s.ask_update("wyse"), 0)


if __name__ == "__main__":
    unittest.main()

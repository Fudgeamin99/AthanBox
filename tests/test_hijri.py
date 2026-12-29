"""Tests for following Saudi Arabia's moonsighting (azan_sip/hijri.py): python3 -m unittest discover -s tests"""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from azan_sip import hijri, holidays, ramadan


class UmmAlQura(unittest.TestCase):
    def setUp(self):
        hijri.set_known({})

    def test_matches_saudi_1447(self):
        # What Saudi Arabia's Supreme Court announced in 1447: Ramadan from Wednesday 18 February 2026,
        # Eid al-Fitr on Friday 20 March (30 days), Eid al-Adha on Wednesday 27 May
        self.assertEqual(hijri.to_gregorian(1447, 9, 1), date(2026, 2, 18))
        self.assertEqual(hijri.to_gregorian(1447, 10, 1), date(2026, 3, 20))
        self.assertEqual(hijri.to_gregorian(1447, 12, 10), date(2026, 5, 27))
        self.assertEqual(hijri.month_days(1447, 9), 30)

    def test_round_trip(self):
        for o in range(date(1979, 11, 20).toordinal(), date(2077, 11, 16).toordinal(), 37):
            d = date.fromordinal(o)
            self.assertEqual(hijri.to_gregorian(*hijri.to_hijri(d)), d)
        self.assertEqual(hijri.to_hijri(date(2026, 12, 29)), (1448, 7, 20))
        self.assertEqual(hijri.to_hijri(date(2026, 12, 29), "tabular"), (1448, 7, 19))

    def test_outside_the_table_falls_back(self):
        self.assertEqual(hijri.to_hijri(date(1950, 1, 1)), hijri.tabular_to_islamic(date(1950, 1, 1)))


class Announcements(unittest.TestCase):
    def tearDown(self):
        hijri.set_known({})

    def test_a_day_later(self):
        hijri.set_known({"1448-09": "2027-02-09"})
        self.assertEqual(hijri.to_gregorian(1448, 9, 1), date(2027, 2, 9))
        self.assertEqual(hijri.to_gregorian(1448, 9, 1, "ummalqura"), date(2027, 2, 8))
        self.assertEqual(hijri.to_hijri(date(2027, 2, 8)), (1448, 8, 30))      # no 31 Sha'ban
        self.assertIn(hijri.month_days(1448, 9), (29, 30))
        self.assertEqual(hijri.moved(), {"1448-09": "2027-02-09"})

    def test_too_far_is_ignored(self):
        hijri.set_known({"1448-09": "2027-02-12", "nonsense": "x"})
        self.assertEqual(hijri.known(), {})

    def test_confirmed_months_stay(self):
        hijri.set_known({"1448-09": "2027-02-08", "1448-10": "2027-03-08"})
        self.assertEqual(hijri.to_gregorian(1448, 9, 1), date(2027, 2, 8))
        self.assertEqual(hijri.moved(), {"1448-10": "2027-03-08"})

    def test_ramadan_and_calendar_follow(self):
        hijri.set_known({"1448-09": "2027-02-09"})
        r = ramadan.Ramadan({})
        start, n, expected = r.period(date(2027, 1, 1))
        self.assertEqual((start, expected), (date(2027, 2, 9), True))
        self.assertTrue(r.fasting(date(2027, 2, 9)) and not r.fasting(date(2027, 2, 8)))
        self.assertTrue(r.eid_day(start + timedelta(days=n)))
        got = {h["id"]: h["date"] for h in holidays.view(date(2027, 1, 1), None, r)["upcoming"]}
        self.assertEqual(got["ramadan"], "2027-02-09")
        self.assertEqual(got["eid_fitr"], hijri.to_gregorian(1448, 10, 1).isoformat())
        # the masjid's own first day wins
        self.assertEqual(ramadan.Ramadan({"start": "2027-02-07", "days": 30}).period(date(2027, 1, 1))[0], date(2027, 2, 7))

    def test_old_boxes_keep_their_calendar(self):
        self.assertEqual(holidays.clean({"adjust": 1})["source"], "tabular")
        self.assertEqual(holidays.clean({"adjust": 0})["source"], "saudi")
        self.assertEqual(holidays.clean({"adjust": 1, "source": "saudi"})["source"], "saudi")
        self.assertEqual(holidays.clean({"source": "moon"})["source"], "saudi")


class Checking(unittest.TestCase):
    def tearDown(self):
        hijri.set_known({})

    def test_check_saves_and_loads(self):
        with tempfile.TemporaryDirectory() as d:
            answers = {(1448, 8): date(2027, 1, 9), (1448, 9): date(2027, 2, 9)}
            s = hijri.Sighting(Path(d), today=lambda: date(2027, 2, 7))
            with mock.patch.object(hijri, "saudi_first_day", lambda y, m: answers[(y, m)]):
                self.assertTrue(s.check())
                self.assertFalse(s.check())          # nothing new
            self.assertEqual(hijri.to_gregorian(1448, 9, 1), date(2027, 2, 9))
            self.assertEqual(json.loads((Path(d) / hijri.STATE_FILE).read_text())["months"]["1448-09"], "2027-02-09")
            self.assertEqual(s.interval(), hijri.FAST)
            hijri.set_known({})
            hijri.Sighting(Path(d))                  # a restart reads it back
            self.assertEqual(hijri.to_gregorian(1448, 9, 1), date(2027, 2, 9))
            st = s.status("saudi")
            self.assertTrue(st["ramadan"]["moved"])
            self.assertEqual(st["ramadan"]["date"], "2027-02-09")

    def test_offline_keeps_umm_al_qura(self):
        with tempfile.TemporaryDirectory() as d:
            s = hijri.Sighting(Path(d), today=lambda: date(2027, 1, 20))

            def fail(y, m):
                raise OSError("no internet")
            with mock.patch.object(hijri, "saudi_first_day", fail):
                self.assertFalse(s.check())
            self.assertIn("Umm al-Qura", s.error)
            self.assertEqual(s.interval(), hijri.RETRY)
            self.assertEqual(hijri.to_gregorian(1448, 9, 1), date(2027, 2, 8))

    def test_reads_aladhan(self):
        body = {"code": 200, "data": [{"hijri": {"day": "1", "month": {"number": 9}, "year": "1448"},
                                       "gregorian": {"date": "08-02-2027"}}]}

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return json.dumps(body).encode()
        with mock.patch("urllib.request.urlopen", lambda req, timeout: R()):
            self.assertEqual(hijri.saudi_first_day(1448, 9), date(2027, 2, 8))
            with self.assertRaises(ValueError):
                hijri.saudi_first_day(1448, 10)


if __name__ == "__main__":
    unittest.main()

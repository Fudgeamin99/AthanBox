"""Tests for the Calendar view (azan_sip/holidays.py): python3 -m unittest discover -s tests"""
import unittest
from datetime import date

from azan_sip import holidays, ramadan

TAB = {"source": "tabular"}   # the calendar AthanBox used up to Box 0.19


class Clean(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(holidays.clean(None), {"button": True, "source": "saudi", "adjust": 0, "hide": []})

    def test_checked(self):
        self.assertEqual(holidays.clean({"button": False, "adjust": "5", "hide": ["mawlid", "nonsense"]}),
                         {"button": False, "source": "tabular", "adjust": 2, "hide": ["mawlid"]})
        self.assertEqual(holidays.clean({"adjust": "x", "hide": "mawlid"})["adjust"], 0)


class Dates(unittest.TestCase):
    def test_hijri_today(self):
        self.assertEqual(holidays.hijri(date(2026, 12, 20), 0, "tabular"), (1448, 7, 10))
        self.assertEqual(holidays.hijri(date(2026, 12, 20), 1, "tabular"), (1448, 7, 11))
        self.assertEqual(holidays.gregorian(1448, 7, 10, 0, "tabular"), date(2026, 12, 20))
        self.assertEqual(holidays.gregorian(1448, 7, 10, 1, "tabular"), date(2026, 12, 19))

    def test_year_ahead(self):
        v = holidays.view(date(2026, 12, 20), TAB)
        got = {h["id"]: h["date"] for h in v["upcoming"]}
        self.assertEqual(len(got), len(holidays.HOLIDAYS))
        off = holidays.view(date(2026, 12, 20), {"hide": list(holidays.DISPUTED), **TAB})["upcoming"]
        self.assertEqual(len(off), len(holidays.HOLIDAYS) - len(holidays.DISPUTED))
        self.assertEqual(got["last_ten"], "2027-02-28")
        self.assertEqual(got["tashreeq"], "2027-05-18")
        self.assertEqual(got["ramadan"], "2027-02-08")
        self.assertEqual(got["eid_fitr"], "2027-03-10")
        self.assertEqual(got["eid_adha"], "2027-05-17")
        self.assertEqual(got["new_year"], "2027-06-06")
        self.assertEqual([h["date"] for h in v["upcoming"]], sorted(got.values()))
        first = v["upcoming"][0]
        self.assertEqual((first["id"], first["days"], first["night"], first["eve"]), ("isra_miraj", 17, True, "2027-01-05"))
        self.assertEqual(v["hijri"], "10 Rajab 1448")

    def test_hidden_and_adjusted(self):
        v = holidays.view(date(2026, 12, 20), {"hide": ["mawlid"], "adjust": 1})
        ids = [h["id"] for h in v["upcoming"]]
        self.assertNotIn("mawlid", ids)
        self.assertEqual({h["id"]: h["date"] for h in v["upcoming"]}["eid_adha"], "2027-05-16")

    def test_masjid_set_ramadan(self):
        r = ramadan.Ramadan({"start": "2027-02-09", "days": 29})
        got = {h["id"]: h["date"] for h in holidays.view(date(2026, 12, 20), None, r)["upcoming"]}
        self.assertEqual(got["ramadan"], "2027-02-09")
        self.assertEqual(got["qadr"], "2027-03-07")
        self.assertEqual(got["eid_fitr"], "2027-03-10")
        got = {h["id"]: h["date"] for h in holidays.view(date(2026, 12, 20), TAB, ramadan.Ramadan({"start": "2027-02-09", "days": 29}, "tabular"))["upcoming"]}
        self.assertEqual(got["ramadan"], "2027-02-09")
        self.assertEqual(got["qadr"], "2027-03-07")
        self.assertEqual(got["eid_fitr"], "2027-03-10")

    def test_sunnah_fasts(self):
        f = holidays.sunnah_fast
        self.assertEqual(f(7, 13), f(7, 15))
        self.assertIsNone(f(7, 16))
        self.assertIsNone(f(9, 13))           # Ramadan
        self.assertIsNone(f(12, 13))          # Tashreeq
        self.assertIsNone(f(10, 1))           # Eid al-Fitr
        self.assertEqual(f(12, 9), "Day of Arafah")
        self.assertEqual(f(1, 10), "Ashura")
        self.assertTrue(f(10, 2) and f(10, 7) and not f(10, 8))
        dec = holidays.view(date(2026, 12, 20), TAB)["month"]["days"]
        self.assertEqual([x["d"] for x in dec if x["fast"]], [23, 24, 25])   # 13-15 Rajab

    def test_month(self):
        v = holidays.view(date(2026, 12, 20), TAB)
        m = v["month"]
        self.assertEqual((m["title"], m["lead"], len(m["days"])), ("December 2026", 1, 31))
        self.assertTrue(m["days"][19]["today"])
        self.assertEqual(m["hijri_title"], "Jumada al-Akhirah – Rajab 1448")
        jan = holidays.view(date(2026, 12, 20), {"hide": [], **TAB}, offset=1)["month"]
        self.assertEqual(jan["days"][5]["holiday"]["id"], "isra_miraj")
        self.assertEqual(holidays.view(date(2026, 12, 20), offset=-12)["month"]["title"], "December 2025")


if __name__ == "__main__":
    unittest.main()

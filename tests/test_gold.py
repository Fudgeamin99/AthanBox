"""Tests for the Gold view's prices (azan_sip/gold.py): python3 -m unittest discover -s tests"""
import unittest
from unittest import mock

from azan_sip import gold


class Clean(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(gold.clean(None), {"currency": "gbp", "karat": 24, "button": True})

    def test_checked(self):
        self.assertEqual(gold.clean({"currency": "USD", "karat": "24", "button": False}),
                         {"currency": "usd", "karat": 24, "button": False})
        self.assertEqual(gold.clean({"currency": "xyz", "karat": 18}), {"currency": "gbp", "karat": 24, "button": True})


class Prices(unittest.TestCase):
    def test_per_gram_and_bhori(self):
        p = gold.prices(3110.34768, 1.0, 22)   # £100 a gram of pure gold
        k = {r["karat"]: r for r in p["karats"]}
        self.assertEqual(list(k), [24, 23, 22, 21])
        self.assertAlmostEqual(k[24]["gram"], 99.9, places=2)
        self.assertAlmostEqual(k[21]["gram"], 87.5, places=2)
        self.assertAlmostEqual(k[22]["bhori"], round(91.6 * 11.664, 2), places=2)
        self.assertEqual(p["bhori"]["karat"], 22)
        self.assertEqual(p["bhori"]["grams"], 11.664)
        # up 1% today: the bhori was 1/1.01 of today's price yesterday
        self.assertAlmostEqual(p["bhori"]["moved"], round(k[22]["bhori"] - k[22]["bhori"] / 1.01, 2), places=2)

    def test_no_change(self):
        self.assertIsNone(gold.prices(2000, None, 24)["bhori"]["moved"])


class Fetch(unittest.TestCase):
    def test_get(self):
        answer = [{"id": "pax-gold", "current_price": 3110.34768, "price_change_percentage_24h": -0.5,
                   "sparkline_in_7d": {"price": [3100.0, 3110.34768]}}]
        g = gold.Gold()
        with mock.patch.object(gold.crypto, "_get", return_value=answer) as get:
            d = g.get({"currency": "gbp", "karat": 24})
            g.get({"currency": "gbp", "karat": 21})   # the karat changes without fetching again
            self.assertEqual(get.call_count, 1)
            self.assertEqual(get.call_args.kwargs["ids"], "pax-gold")
            self.assertEqual(get.call_args.kwargs["vs_currency"], "gbp")
        self.assertEqual(d["symbol"], "£")
        self.assertAlmostEqual(d["bhori"]["bhori"], round(99.9 * 11.664, 2), places=2)
        self.assertEqual(d["change"], -0.5)
        self.assertLess(d["bhori"]["moved"], 0)
        self.assertEqual(len(d["spark"]), 2)
        self.assertFalse(d["error"])

    def test_failure(self):
        g = gold.Gold()
        with mock.patch.object(gold.crypto, "_get", side_effect=OSError("offline")):
            d = g.get(None)
        self.assertNotIn("karats", d)
        self.assertIn("offline", d["error"])


if __name__ == "__main__":
    unittest.main()

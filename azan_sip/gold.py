"""Gold prices for the prayer-times screen's Gold view: 1 bhori, and 24, 23, 22 and 21 karat.

The price comes from CoinGecko's free API, the same one as the Crypto view, using PAX Gold (PAXG):
each PAXG token is backed by one troy ounce of fine gold in London vaults, so its price follows the
spot price of gold, in any currency, with no API key. AthanBox fetches it at most every 2 minutes and
every screen reads it from /api/gold. The karat prices are the value of the gold in it (spot price x
purity): a jeweller's price adds making charges, and VAT where it applies.
"""
from __future__ import annotations

import logging
import threading
import time

from . import crypto

log = logging.getLogger("azan-sip")

COIN = "pax-gold"
TTL = 120.0                      # seconds between fetches
TROY_OZ_G = 31.1034768           # grams in a troy ounce (1 PAXG)
BHORI_G = 10.0                   # grams counted as 1 bhori (ভরি) on the screen: a round 10 g (the traditional bhori is 11.664 g)
# The karats shown, with the purity of each (hallmark fineness: 999, 958, 916 and 875 parts in 1000)
KARATS = {24: 0.999, 23: 0.958, 22: 0.916, 21: 0.875}
DEFAULT = {"currency": "gbp", "karat": 22, "button": True}


def clean(cfg: dict | None) -> dict:
    """The [gold] settings, checked: a known currency, the karat of the 1 bhori card, and whether
    screens show the Gold button."""
    c = cfg if isinstance(cfg, dict) else {}
    cur = str(c.get("currency") or DEFAULT["currency"]).lower()
    try:
        k = int(c.get("karat", DEFAULT["karat"]))
    except (TypeError, ValueError):
        k = DEFAULT["karat"]
    return {"currency": cur if cur in crypto.CURRENCIES else DEFAULT["currency"],
            "karat": k if k in KARATS else DEFAULT["karat"],
            "button": c.get("button", True) is not False}


def prices(ounce: float, change: float | None, karat: int) -> dict:
    """From the price of a troy ounce of fine gold: per gram and per bhori for each karat, and the
    1 bhori card for the chosen karat with its change today in money."""
    rows = []
    for k, purity in KARATS.items():
        gram = ounce / TROY_OZ_G * purity
        rows.append({"karat": k, "purity": purity, "gram": round(gram, 4), "bhori": round(gram * BHORI_G, 2)})
    main = next(r for r in rows if r["karat"] == karat)
    moved = None
    if change is not None and change > -100:
        moved = round(main["bhori"] - main["bhori"] / (1 + change / 100), 2)
    return {"karats": rows, "bhori": dict(main, grams=BHORI_G, moved=moved), "ounce": round(ounce, 2)}


class Gold:
    def __init__(self):
        self.lock = threading.Lock()
        self.key: tuple | None = None
        self.raw: dict | None = None     # the ounce price, its change and the 7-day line
        self.at = 0.0
        self.error = ""
        self.fetching = False

    def get(self, cfg: dict | None) -> dict:
        c = clean(cfg)
        key = (c["currency"],)
        base = {"currency": c["currency"], "symbol": crypto.CURRENCIES[c["currency"]], "karat": c["karat"],
                "grams": BHORI_G, "updated": None}
        with self.lock:
            fresh = self.key == key and time.time() - self.at < TTL
            fetch = not fresh and not self.fetching
            if fetch:
                self.fetching = True
        if fetch:
            try:
                rows = crypto._get("coins/markets", vs_currency=c["currency"], ids=COIN, sparkline="true",
                                   price_change_percentage="24h")
                r = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else {}
                ounce = crypto._num(r.get("current_price"))
                if not ounce or ounce <= 0:
                    raise ValueError("no gold price in the answer")
                raw = {"ounce": ounce, "change": crypto._num(r.get("price_change_percentage_24h")),
                       "spark": crypto._spark(((r.get("sparkline_in_7d") or {}).get("price")) or []),
                       "updated": int(time.time())}
                with self.lock:
                    self.key, self.raw, self.at, self.error = key, raw, time.time(), ""
            except Exception as exc:
                msg = f"Couldn't get the gold price from CoinGecko ({getattr(exc, 'reason', None) or exc})"
                with self.lock:
                    if self.error != msg:
                        log.warning("Gold: %s", msg)
                    self.error = msg
                    if self.key != key:
                        self.raw = None
                    self.at = time.time() - TTL + 20   # try again in 20 seconds
            finally:
                with self.lock:
                    self.fetching = False
        with self.lock:
            raw = self.raw if self.key == key else None
            if not raw:
                return dict(base, error=self.error or "Getting the gold price…")
            # the karat is applied here, so changing it on the Display page shows straight away
            return dict(base, **prices(raw["ounce"], raw["change"], c["karat"]), change=raw["change"],
                        spark=[round(p / TROY_OZ_G * KARATS[c["karat"]] * BHORI_G, 2) for p in raw["spark"]],
                        updated=raw["updated"], error=self.error, stale=bool(self.error), now=int(time.time()))

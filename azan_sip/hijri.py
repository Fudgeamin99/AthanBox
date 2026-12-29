"""Hijri (Islamic) dates for the whole box: the Ramadan page, the Calendar view and the display.

Three calendars, picked under [calendar] source:

- "saudi" (the default): follows Saudi Arabia. The dates come from the Umm al-Qura calendar, the official
  calendar of Saudi Arabia, which is built in and needs no internet. Saudi Arabia's Supreme Court starts
  Ramadan, Shawwal and Dhu al-Hijjah (and sometimes Muharram) on an actual sighting of the crescent,
  announced on the evening of the 29th. It nearly always agrees with Umm al-Qura, but not always (for
  example Ramadan 1439 and Muharram 1443 started a day later). So AthanBox also asks AlAdhan's
  "High Judiciary Council of Saudi Arabia" calendar (HJCoSA), which is Umm al-Qura moved after each of
  those announcements, and when it says a month started a day earlier or later, AthanBox moves that month.
  It asks every 6 hours, and every 30 minutes from the 27th of a month to its 2nd day. What it learnt
  is kept in moon-sighting.json next to the settings, so it survives restarts and updates; without the
  internet the box simply keeps to Umm al-Qura.
- "ummalqura": the Umm al-Qura calendar only, never online.
- "tabular": the arithmetical Islamic calendar AthanBox used up to Box 0.19 (it can be a day out).

The masjid can still move every date by up to 2 days ([calendar] adjust) and set its own first day of
Ramadan on the Ramadan page; both win over the calendar.
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
import urllib.request
from bisect import bisect_right
from datetime import date, datetime, timedelta
from pathlib import Path

log = logging.getLogger("azan-sip")

SOURCES = ("saudi", "ummalqura", "tabular")
DEFAULT_SOURCE = "saudi"
STATE_FILE = "moon-sighting.json"

# ------------------------------------------------------------------ the tabular calendar
# (moved here from ramadan.py, which still offers the same names)
def islamic_to_jd(y: int, m: int, d: int) -> float:
    return d + math.ceil(29.5 * (m - 1)) + (y - 1) * 354 + (3 + 11 * y) // 30 + 1948439.5 - 1


def to_jd(day: date) -> float:
    return day.toordinal() + 1721424.5


def from_jd(jd: float) -> date:
    return date.fromordinal(int(math.floor(jd - 1721424.5 + 0.5)))


def tabular_to_islamic(day: date) -> tuple[int, int, int]:
    jd = math.floor(to_jd(day)) + 0.5
    y = math.floor((30 * (jd - 1948439.5) + 10646) / 10631)
    m = min(12, math.ceil((jd - (29 + islamic_to_jd(y, 1, 1))) / 29.5) + 1)
    d = int(jd - islamic_to_jd(y, m, 1)) + 1
    return int(y), int(m), d


# ------------------------------------------------------------------ Umm al-Qura
# The Umm al-Qura calendar from 1 Muharram 1400 (20 November 1979) to the end of 1500 (16 November 2077):
# the length of each month in turn, 9 for 29 days and 0 for 30. From the table in the hijridate package
# (MIT licence, copyright Mohammed Alshehri), which follows the published Umm al-Qura calendar.
UQ_FIRST_YEAR = 1400
UQ_FIRST_DAY = date(1979, 11, 20)
UQ_LENGTHS = (
    "009099090900909090990909000909099090900090909909900900090990990090090909090909090090909090909090"
    "090909099090090090909909090009090990909009009099099009000909909900900900990990900090909099090090"
    "090909099090090900909099090900090909909090090090909909000090990999000090099099900090090909909090"
    "090090990909090090900909909090090090990909009009099099000900909909900900900990909090900909090990"
    "900090909099090090090909909090090099090909090090909090909090090099090990090009909909090009090990"
    "909000909099090900900909909090900909090909090900909009909090900090990990900090099099090009090909"
    "909009009090990909009009090990909009009099090909000909909090900099090909900090909090990090900909"
    "099090900090909909900900090990990090009099099009009090909900909009090909090909090090909909009009"
    "090990909000909099099000090909909090090090990909090090909090990090090099099009090009909909009009"
    "090909909009090090990909009009099090909000909909909000900990990900900099099090090090909909090090"
    "900990909090900900909909090090090990990090009099099009009009909900909000990909090900909090990900"
    "900909099090900090909909090090090990909090090900990909090090099090990090009909909090009090990909"
    "000909099090900900990909090900909090909090909009009909909000"
)
UQ_LAST_YEAR = UQ_FIRST_YEAR + len("".join(UQ_LENGTHS)) // 12 - 1


def _uq_starts() -> list[int]:
    out, o = [], UQ_FIRST_DAY.toordinal()
    for c in "".join(UQ_LENGTHS):
        out.append(o)
        o += 29 if c == "9" else 30
    out.append(o)      # the day after the last month
    return out


_UQ = _uq_starts()


def month_index(y: int, m: int) -> int:
    return (y - UQ_FIRST_YEAR) * 12 + m - 1


def in_range(y: int, m: int = 1) -> bool:
    return 0 <= month_index(y, m) < len(_UQ) - 1


def uq_first(y: int, m: int) -> date:
    """1 <month> <year> in the Umm al-Qura calendar."""
    return date.fromordinal(_UQ[month_index(y, m)])


# ------------------------------------------------------------------ Saudi Arabia's announcements
_lock = threading.Lock()
_known: dict[int, int] = {}            # month index -> the ordinal of its first day, as AlAdhan last gave it
_saudi = list(_UQ)                     # Umm al-Qura with those months in their place


def _rebuild():
    global _saudi
    # A month has 29 or 30 days, so a month that Saudi Arabia started a day later or earlier can move the
    # next one too, until AthanBox hears about that one, and the month before it (a month that ends a day later
    # also started a day later); a month or two on, the months are back in step with Umm al-Qura.
    s = list(_UQ)
    for k in range(len(s)):
        if k in _known:                   # what Saudi Arabia announced stands
            s[k] = _known[k]
        elif k:
            s[k] = min(max(_UQ[k], s[k - 1] + 29), s[k - 1] + 30)
    for k in range(len(s) - 2, -1, -1):   # and the month before it: a month starts again 29 or 30 days on
        if k not in _known:
            s[k] = min(max(s[k], s[k + 1] - 30), s[k + 1] - 29)
    _saudi = s


def set_known(months: dict[str, str]):
    """{"1448-09": "2027-02-09"}: the first day of each month AlAdhan has given, a day either side of Umm al-Qura at most."""
    clean = {}
    for key, day in (months or {}).items():
        try:
            y, m = (int(x) for x in str(key).split("-"))
            o = date.fromisoformat(str(day)).toordinal()
        except ValueError:
            continue
        if in_range(y, m) and 1 <= m <= 12 and abs(o - _UQ[month_index(y, m)]) <= 1:
            clean[month_index(y, m)] = o
    with _lock:
        _known.clear()
        _known.update(clean)
        _rebuild()


def known() -> dict[str, str]:
    with _lock:
        items = dict(_known)
    return {f"{UQ_FIRST_YEAR + k // 12}-{k % 12 + 1:02d}": date.fromordinal(o).isoformat() for k, o in sorted(items.items())}


def moved() -> dict[str, str]:
    """The months Saudi Arabia started on another day than the Umm al-Qura calendar."""
    return {k: v for k, v in known().items() if date.fromisoformat(v) != uq_first(*(int(x) for x in k.split("-")))}


def _starts(source: str) -> list[int]:
    return _saudi if source == "saudi" else _UQ


# ------------------------------------------------------------------ one calendar, whichever is picked
def to_hijri(day: date, source: str = DEFAULT_SOURCE) -> tuple[int, int, int]:
    """(year, month, day) in the Islamic calendar `source`."""
    if source in ("saudi", "ummalqura"):
        s, o = _starts(source), day.toordinal()
        if s[0] <= o < s[-1]:
            k = bisect_right(s, o) - 1
            return UQ_FIRST_YEAR + k // 12, k % 12 + 1, o - s[k] + 1
    return tabular_to_islamic(day)


def to_gregorian(y: int, m: int, d: int, source: str = DEFAULT_SOURCE) -> date:
    """The date of <d> <month m> <year y> in the Islamic calendar `source`."""
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    if source in ("saudi", "ummalqura") and in_range(y, m):
        return date.fromordinal(_starts(source)[month_index(y, m)] + d - 1)
    return from_jd(islamic_to_jd(y, m, d))


def month_days(y: int, m: int, source: str = DEFAULT_SOURCE) -> int:
    """29 or 30."""
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return (to_gregorian(ny, nm, 1, source) - to_gregorian(y, m, 1, source)).days


def clean_source(v, adjust: int = 0) -> str:
    """The calendar in [calendar] source. A box that moved its Hijri dates before there was a choice keeps
    the calendar it moved them from (the tabular one), so nothing moves when it updates."""
    if v in SOURCES:
        return str(v)
    return "tabular" if v in (None, "") and adjust else DEFAULT_SOURCE


# ------------------------------------------------------------------ asking AlAdhan
API = os.environ.get("AZAN_MOON_API") or "https://api.aladhan.com/v1"   # override only for testing
UA = "Mozilla/5.0 (compatible; AthanBox; +https://github.com/Fudgeamin99/AthanBox)"
TIMEOUT = 15
SLOW, FAST, RETRY = 6 * 3600, 30 * 60, 10 * 60     # seconds between checks: usually, around a new month, after a failure


def saudi_first_day(y: int, m: int) -> date:
    """The first day of a Hijri month by AlAdhan's HJCoSA calendar (Saudi Arabia's announcements)."""
    req = urllib.request.Request(f"{API}/hToGCalendar/{m}/{y}?calendarMethod=HJCoSA",
                                 headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        body = json.loads(r.read(2_000_000).decode("utf-8"))
    rows = body.get("data") if isinstance(body, dict) else None
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        raise ValueError("unexpected answer")
    h, g = rows[0].get("hijri") or {}, rows[0].get("gregorian") or {}
    if str(h.get("day")) not in ("1", "01") or int((h.get("month") or {}).get("number", 0)) != m or int(h.get("year", 0)) != y:
        raise ValueError("the answer is for another month")
    return datetime.strptime(str(g.get("date")), "%d-%m-%Y").date()


SIGHTING: Sighting | None = None      # the one the program runs (web.py starts it)


class Sighting:
    """Keeps the box in step with Saudi Arabia's announcements (see the top of this file)."""

    def __init__(self, base: Path, wanted=lambda: True, today=date.today):
        self.path = Path(base) / STATE_FILE
        self.wanted, self.today = wanted, today
        self.checked = 0.0           # when AthanBox last asked
        self.ok = 0.0                # when an answer last came back
        self.error = ""
        self.wake = threading.Event()
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            set_known(data.get("months") if isinstance(data.get("months"), dict) else {})
            self.ok = float(data.get("ok") or 0)

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps({"months": known(), "ok": self.ok}, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as exc:
            log.warning("Moon sighting: couldn't save %s (%s)", self.path.name, exc)

    def check(self) -> bool:
        """Ask about this month and the next. True if a month moved."""
        today = self.today()
        y, m, _ = to_hijri(today, "saudi")
        months = [(y, m), (y + 1, 1) if m == 12 else (y, m + 1)]
        self.checked = time.time()
        changed = False
        try:
            for yy, mm in months:
                if not in_range(yy, mm):
                    continue
                got, uq = saudi_first_day(yy, mm), uq_first(yy, mm)
                key, was = f"{yy}-{mm:02d}", known()
                diff = (got - uq).days
                if diff not in (-1, 0, 1):
                    log.warning("Moon sighting: AlAdhan says 1 %s %d is %s, %d days from Umm al-Qura; ignored",
                                MONTHS[mm - 1], yy, got.isoformat(), diff)
                    continue
                if was.get(key) == got.isoformat():
                    continue
                before = to_gregorian(yy, mm, 1, "saudi")
                was[key] = got.isoformat()
                set_known(was)
                if got != before:
                    changed = True
                    log.info("Moon sighting: Saudi Arabia starts %s %d on %s%s", MONTHS[mm - 1], yy,
                             f"{got:%A} {got.day} {got:%B %Y}",
                             "" if diff == 0 else f", a day {'later' if diff > 0 else 'earlier'} than the Umm al-Qura calendar")
            self.ok, self.error = time.time(), ""
        except Exception as exc:
            msg = f"Couldn't reach AlAdhan ({getattr(exc, 'reason', None) or exc}): using the Umm al-Qura calendar until it answers"
            if msg != self.error:
                log.warning("Moon sighting: %s", msg)
            self.error = msg
        self.save()
        return changed

    def interval(self) -> int:
        if self.error:
            return RETRY
        d = to_hijri(self.today(), "saudi")[2]
        return FAST if d >= 27 or d <= 2 else SLOW

    def run_forever(self, first_wait: float = 60):
        self.wake.wait(first_wait)
        while True:
            self.wake.clear()
            if self.wanted():
                try:
                    self.check()
                except Exception as exc:     # never let the thread die
                    log.debug("Moon sighting check failed: %s", exc)
                wait = self.interval()
            else:
                wait = SLOW
            self.wake.wait(wait)

    def check_soon(self):
        self.wake.set()

    def status(self, source: str) -> dict:
        today = self.today()
        y = to_hijri(today, source)[0]
        # the next (or current) Ramadan, Eid al-Fitr and Eid al-Adha in the calendar in use
        def nxt(m, d):
            for yy in (y, y + 1):
                g = to_gregorian(yy, m, d, source)
                if g + timedelta(days=1 if (m, d) != (9, 1) else month_days(yy, 9, source)) > today:
                    return {"date": g.isoformat(), "year": yy, "moved": f"{yy}-{m:02d}" in moved() and source == "saudi"}
            return None
        return {"source": source, "checked": int(self.checked) or None, "ok": int(self.ok) or None,
                "error": self.error if source == "saudi" else "", "moved": moved(),
                "ramadan": nxt(9, 1), "eid_fitr": nxt(10, 1), "eid_adha": nxt(12, 10)}


MONTHS = ("Muharram", "Safar", "Rabi al-Awwal", "Rabi al-Thani", "Jumada al-Ula", "Jumada al-Akhirah",
          "Rajab", "Sha'ban", "Ramadan", "Shawwal", "Dhu al-Qadah", "Dhu al-Hijjah")

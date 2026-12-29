"""Ramadan mode: the dates of the month, its extra sounds and what the display shows.

Settings live in config.toml under [ramadan] (flat keys, see DEFAULTS). Ramadan starts on the
date of the Islamic calendar the box follows (hijri.py: Saudi Arabia's, to start with, which follows
the Supreme Court's moonsighting announcements by itself) unless the masjid sets the first day itself.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import hijri

MODES = ("auto", "on", "off")
ISHA_MODES = ("calc", "fixed", "after")

DEFAULTS = {
    "mode": "auto",               # auto: on for the dates below · on: on now · off
    "start": "",                  # first day of Ramadan, YYYY-MM-DD (empty: the calendar's date)
    "days": 30,                   # 29 or 30, with the start set here (or with the tabular calendar)
    # The last minutes of Suhoor: a warning beep this many minutes before Fajr, which is also the
    # Sehri time on the display and timetable. ("suhoor_sound" was its sound up to Box 0.17.0.)
    "suhoor_on": True, "suhoor_minutes": 10, "suhoor_warning_sound": "beep",
    "wakeup_on": False, "wakeup_minutes": 45, "wakeup_sound": "tone",
    "iftar_on": True, "iftar_sound": "",            # empty: the normal Maghrib azan
    "before_iftar_on": False, "before_iftar_minutes": 5, "before_iftar_sound": "tone",
    "taraweeh_on": True, "taraweeh_minutes": 15, "taraweeh_sound": "tone",
    "qiyam_on": False, "qiyam_time": "02:30", "qiyam_sound": "tone",
    "isha_mode": "calc", "isha_time": "19:30", "isha_after": 90,
    "theme_on": True, "countdown_on": True, "dua_on": True, "counter_on": True, "eid_on": True,
    "eid_prayer1": "", "eid_prayer2": "",
    "takbeer_on": True, "takbeer_minutes": 30, "takbeer_sound": "",
}

# Sounds on the phones, in the order of the day
EVENTS = ("qiyam", "wakeup", "suhoor", "iftar_reminder", "taraweeh", "takbeer")
LABELS = {"qiyam": "Qiyam", "wakeup": "Suhoor wake-up", "suhoor": "Suhoor last minutes warning",
          "iftar_reminder": "Before Iftar", "taraweeh": "Taraweeh", "takbeer": "Takbeer"}

_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


def event_label(name: str, kind: str) -> str:
    if kind == "ramadan":
        return LABELS.get(name, name.title())
    return f"{name.title()} {'reminder' if kind == 'reminder' else 'azan'}"


def parse_time(s: str):
    m = _TIME.match((s or "").strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


# ------------------------------------------------------------------ calendar
# The Islamic calendar itself is in hijri.py: Saudi Arabia's (Umm al-Qura, moved after the Supreme Court's
# announcements) unless the masjid picked another on the Display page. The tabular calendar's names are kept
# here for the code that used them.
islamic_to_jd, to_jd, from_jd, to_islamic = hijri.islamic_to_jd, hijri.to_jd, hijri.from_jd, hijri.tabular_to_islamic


def expected_period(today: date, days: int = 30, source: str = hijri.DEFAULT_SOURCE, adjust: int = 0) -> tuple[date, int]:
    """The first day and the number of days of the Ramadan that hasn't finished yet (its Eid day counts as
    not finished). The tabular calendar takes the masjid's 29 or 30 days; the others know the month's length.
    adjust: the days the Display page moves every Hijri date (+1: a day ahead, so Ramadan starts a day sooner)."""
    y = hijri.to_hijri(today + timedelta(days=adjust), source)[0]
    for yy in (y - 1, y, y + 1, y + 2):
        start = hijri.to_gregorian(yy, 9, 1, source) - timedelta(days=adjust)
        n = days if source == "tabular" else hijri.month_days(yy, 9, source)
        if start + timedelta(days=n) >= today:
            return start, n
    return hijri.to_gregorian(y + 1, 9, 1, source) - timedelta(days=adjust), days


def expected_start(today: date, days: int = 30, source: str = hijri.DEFAULT_SOURCE, adjust: int = 0) -> date:
    return expected_period(today, days, source, adjust)[0]


# ------------------------------------------------------------------ settings
def settings(section: dict | None) -> dict:
    s = dict(DEFAULTS)
    if isinstance(section, dict):
        s.update({k: v for k, v in section.items() if k in DEFAULTS})
        # Up to Box 0.17.0 the Suhoor alert was a chime ("suhoor_sound"). It's now a warning beep,
        # but a recording the masjid picked for it is kept.
        old = str(section.get("suhoor_sound") or "")
        if "suhoor_warning_sound" not in section and old.startswith("audio/"):
            s["suhoor_warning_sound"] = old
    return s


def check(section: dict | None):
    """Refuse settings that can't be right, with a message for the person saving them."""
    if section in (None, {}):
        return
    if not isinstance(section, dict):
        raise ValueError("[ramadan] must be a table")
    s = settings(section)
    if s["mode"] not in MODES:
        raise ValueError("Ramadan mode must be automatic, on or off")
    if s["start"]:
        try:
            date.fromisoformat(str(s["start"]))
        except ValueError:
            raise ValueError("The first day of Ramadan must be a date") from None
    if int(s["days"]) not in (29, 30):
        raise ValueError("Ramadan has 29 or 30 days")
    if s["isha_mode"] not in ISHA_MODES:
        raise ValueError("Unknown Isha setting for Ramadan")
    for k in ("qiyam_time", "isha_time"):
        if s[k] and not parse_time(str(s[k])):
            raise ValueError(f"{k.replace('_', ' ').capitalize()} must be a time like 02:30")
    for k in ("eid_prayer1", "eid_prayer2"):
        if s[k] and not parse_time(str(s[k])):
            raise ValueError("Eid prayer times must look like 08:30")
    for k in ("suhoor_minutes", "wakeup_minutes", "before_iftar_minutes", "taraweeh_minutes",
              "isha_after", "takbeer_minutes"):
        try:
            v = int(s[k])
        except (TypeError, ValueError):
            raise ValueError("Minutes must be whole numbers") from None
        if not 0 <= v <= 240:
            raise ValueError("Minutes must be between 0 and 240")


class Ramadan:
    """Answers "is this a fasting day?", "which day of Ramadan?" and so on for a date."""

    def __init__(self, section: dict | None, source: str = hijri.DEFAULT_SOURCE, adjust: int = 0):
        """source and adjust: the Islamic calendar the box follows and the days its dates are moved
        ([calendar] on the Display page)."""
        self.s = settings(section)
        self.source = source if source in hijri.SOURCES else hijri.DEFAULT_SOURCE
        self.adjust = adjust
        self.mode = self.s["mode"] if self.s["mode"] in MODES else "auto"
        self.days = 29 if int(self.s.get("days") or 30) == 29 else 30
        try:
            self.start_set = date.fromisoformat(str(self.s["start"])) if self.s["start"] else None
        except ValueError:
            self.start_set = None

    def num(self, key: str) -> int:
        try:
            return int(self.s[key])
        except (TypeError, ValueError):
            return int(DEFAULTS[key])

    def period(self, today: date) -> tuple[date, int, bool]:
        """(first day, number of days, expected) of the Ramadan that hasn't finished by `today`. expected:
        from the calendar (which, following Saudi Arabia, moves by itself after the moonsighting) rather than
        set by the masjid."""
        if self.start_set and self.start_set + timedelta(days=self.days) >= today:
            return self.start_set, self.days, False
        start, n = expected_period(today, self.days, self.source, self.adjust)
        return start, n, True

    def day_number(self, day: date) -> int | None:
        start, n, _ = self.period(day)
        k = (day - start).days + 1
        return k if 1 <= k <= n else None

    def fasting(self, day: date) -> bool:
        if self.mode == "off":
            return False
        return self.mode == "on" or self.day_number(day) is not None

    def eid_day(self, day: date) -> bool:
        if self.mode == "off":
            return False
        start, n, _ = self.period(day)
        return day == start + timedelta(days=n)

    def hijri_year(self, day: date) -> int:
        start, _, _ = self.period(day)
        return hijri.to_hijri(start + timedelta(days=10), self.source)[0]

    def hijri(self, day: date) -> str | None:
        k = self.day_number(day)
        if k and self.fasting(day):
            return f"{k} Ramadan {self.hijri_year(day)}"
        if self.eid_day(day):
            return f"1 Shawwal {self.hijri_year(day - timedelta(days=1))}"
        return None

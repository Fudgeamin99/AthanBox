"""The Calendar view on the prayer-times screen: a month with its Western (Gregorian) and Islamic
(Hijri) dates side by side, and the Islamic holidays of the year ahead.

The Hijri dates come from the Islamic calendar the box follows (hijri.py), the same one as Ramadan:
Saudi Arabia's to start with (Umm al-Qura, moved by itself after the Supreme Court's moonsighting
announcements), or Umm al-Qura only, or the tabular calendar. The Display page can also move every Hijri
date by up to 2 days. When the masjid set the first day of Ramadan itself (the Ramadan page), the first
of Ramadan, Laylat al-Qadr and Eid al-Fitr follow that date.
Settings live in config.toml under [calendar]: see DEFAULT.
"""
from __future__ import annotations

import calendar as _cal
from datetime import date, timedelta

from . import hijri as islamic
from . import ramadan

MONTHS = ("Muharram", "Safar", "Rabi al-Awwal", "Rabi al-Thani", "Jumada al-Ula", "Jumada al-Akhirah",
          "Rajab", "Sha'ban", "Ramadan", "Shawwal", "Dhu al-Qadah", "Dhu al-Hijjah")
MONTHS_AR = ("محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
             "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة")

# id, name, Arabic name, Hijri month, Hijri day, night (kept on the night before: the evening of the day before)
# The days set by the Quran and the authentic sunnah: the two Eids, Arafah, Ashura, Ramadan and its last ten
# nights, the ten days of Dhu al-Hijjah and the days of Tashreeq, and the start of the year and of the sacred
# months (Quran 9:36: Muharram, Rajab, Dhu al-Qadah and Dhu al-Hijjah).
HOLIDAYS = (
    ("new_year", "Islamic New Year", "رأس السنة الهجرية", 1, 1, False),
    ("ashura", "Day of Ashura", "يوم عاشوراء", 1, 10, False),
    ("mawlid", "Mawlid an-Nabi", "المولد النبوي", 3, 12, False),
    ("rajab", "Sacred month of Rajab", "شهر رجب الحرام", 7, 1, False),
    ("isra_miraj", "Isra and Mi'raj", "الإسراء والمعراج", 7, 27, True),
    ("mid_shaban", "Mid-Sha'ban (Shab-e-Barat)", "ليلة النصف من شعبان", 8, 15, True),
    ("ramadan", "First day of Ramadan", "أول رمضان", 9, 1, False),
    ("last_ten", "Last ten nights", "العشر الأواخر", 9, 21, True),
    ("qadr", "Laylat al-Qadr · 27th", "ليلة القدر", 9, 27, True),
    ("eid_fitr", "Eid al-Fitr", "عيد الفطر", 10, 1, False),
    ("dhul_qadah", "Sacred month of Dhu al-Qadah", "ذو القعدة", 11, 1, False),
    ("dhul_hijjah", "Ten days of Dhu al-Hijjah", "عشر ذي الحجة", 12, 1, False),
    ("arafah", "Day of Arafah", "يوم عرفة", 12, 9, False),
    ("eid_adha", "Eid al-Adha", "عيد الأضحى", 12, 10, False),
    ("tashreeq", "Days of Tashreeq (11–13)", "أيام التشريق", 12, 11, False),
)
IDS = tuple(h[0] for h in HOLIDAYS)
# Kept by some masjids, with no set observance in the Quran or the authentic sunnah that scholars agree on:
# shown in their own group on the Display page, on to start with, so a masjid can turn them off.
DISPUTED = ("mawlid", "isra_miraj", "mid_shaban")


def sunnah_fast(m: int, d: int) -> str | None:
    """The special sunnah fasting day a Hijri date is, if any (shown in bold on the month). Mondays and
    Thursdays are left out, being every week, and so are Ramadan (obligatory), the Eids and the days of
    Tashreeq (11 to 13 Dhu al-Hijjah), when fasting isn't allowed."""
    if m == 1 and d in (9, 10):
        return "Tasu'a" if d == 9 else "Ashura"
    if m == 12 and d <= 9:
        return "Day of Arafah" if d == 9 else "First days of Dhu al-Hijjah"
    if m == 10 and 2 <= d <= 7:
        return "Six days of Shawwal"
    if m not in (9, 12) and d in (13, 14, 15):
        return "White days (13, 14, 15)"
    return None
MAX_ADJUST = 2
AHEAD_DAYS = 366                 # the list shows the holidays of the year ahead
DEFAULT = {"button": True, "source": islamic.DEFAULT_SOURCE, "adjust": 0, "hide": []}


def clean(cfg: dict | None) -> dict:
    """The [calendar] settings, checked: whether screens show the Calendar button, the Islamic calendar
    followed (hijri.SOURCES), how many days the Hijri dates move (-2 to 2), and the holidays the masjid
    leaves out."""
    c = cfg if isinstance(cfg, dict) else {}
    try:
        adj = int(c.get("adjust", 0))
    except (TypeError, ValueError):
        adj = 0
    hide = c.get("hide") if isinstance(c.get("hide"), list) else []
    adj = max(-MAX_ADJUST, min(MAX_ADJUST, adj))
    return {"button": c.get("button", True) is not False,
            "source": islamic.clean_source(c.get("source"), adj),
            "adjust": adj,
            "hide": [h for h in IDS if h in {str(x) for x in hide}]}


def hijri(day: date, adjust: int = 0, source: str = islamic.DEFAULT_SOURCE) -> tuple[int, int, int]:
    """(year, month, day) in the Islamic calendar `source`. adjust moves it: +1 means the Hijri date is a
    day ahead of the calendar (the month was sighted a day earlier)."""
    return islamic.to_hijri(day + timedelta(days=adjust), source)


def gregorian(y: int, m: int, d: int, adjust: int = 0, source: str = islamic.DEFAULT_SOURCE) -> date:
    return islamic.to_gregorian(y, m, d, source) - timedelta(days=adjust)


def hijri_text(h: tuple[int, int, int]) -> str:
    return f"{h[2]} {MONTHS[h[1] - 1]} {h[0]}"


def holidays_between(start: date, end: date, cfg: dict | None = None, ram: ramadan.Ramadan | None = None) -> list[dict]:
    """The holidays from start to end (both included), in date order."""
    c = clean(cfg)
    adj, src, hide = c["adjust"], c["source"], set(c["hide"])
    y0, y1 = hijri(start, adj, src)[0], hijri(end, adj, src)[0]
    out = []
    for y in range(y0 - 1, y1 + 1):
        # The masjid's own first day of Ramadan, for that year's Ramadan, Laylat al-Qadr and Eid al-Fitr
        own = None
        if ram is not None and ram.start_set and abs((ram.start_set - gregorian(y, 9, 1, adj, src)).days) <= 5:
            own = ram.start_set
        for hid, name, ar, m, d, night in HOLIDAYS:
            if hid in hide:
                continue
            g = gregorian(y, m, d, adj, src)
            if own is not None and hid in ("ramadan", "last_ten", "qadr"):
                g = own + timedelta(days=d - 1)
            elif hid == "eid_fitr" and ram is not None and (own or src == "tabular"):   # after the 29 or 30 days set on the Ramadan page
                g = (own or gregorian(y, 9, 1, adj, src)) + timedelta(days=ram.days)
            if not start <= g <= end:
                continue
            out.append({"id": hid, "name": name, "ar": ar, "date": g.isoformat(),
                        "hijri": f"{d} {MONTHS[m - 1]} {y}", "hijri_ar": f"{d} {MONTHS_AR[m - 1]} {y}",
                        "night": night, "eve": (g - timedelta(days=1)).isoformat() if night else None})
    out.sort(key=lambda h: h["date"])
    return out


def month_grid(year: int, month: int, today: date, cfg: dict | None = None, ram: ramadan.Ramadan | None = None) -> dict:
    """One Gregorian month, as weeks starting on Monday, with each day's Hijri date and holiday."""
    c = clean(cfg)
    adj, src = c["adjust"], c["source"]
    first = date(year, month, 1)
    last = date(year, month, _cal.monthrange(year, month)[1])
    marks = {h["date"]: h for h in holidays_between(first, last, cfg, ram)}
    days = []
    for n in range(last.day):
        g = first + timedelta(days=n)
        h = hijri(g, adj, src)
        hol = marks.get(g.isoformat())
        days.append({"d": g.day, "date": g.isoformat(), "hd": h[2], "hm": h[1], "hy": h[0],
                     "today": g == today, "friday": g.weekday() == 4, "fast": sunnah_fast(h[1], h[2]),
                     "holiday": hol and {"id": hol["id"], "name": hol["name"]}})
    h0, h1 = hijri(first, adj, src), hijri(last, adj, src)
    span = [MONTHS[h0[1] - 1]] + ([MONTHS[h1[1] - 1]] if h1[1] != h0[1] else [])
    span_ar = [MONTHS_AR[h0[1] - 1]] + ([MONTHS_AR[h1[1] - 1]] if h1[1] != h0[1] else [])
    return {"year": year, "month": month, "title": f"{first:%B} {year}",
            "hijri_title": " – ".join(span) + f" {h1[0]}" if h0[0] == h1[0] else f"{MONTHS[h0[1] - 1]} {h0[0]} – {MONTHS[h1[1] - 1]} {h1[0]}",
            "hijri_title_ar": " – ".join(span_ar),
            "lead": first.weekday(),   # empty cells before the 1st (Monday first)
            "days": days}


def view(today: date, cfg: dict | None = None, ram: ramadan.Ramadan | None = None, offset: int = 0) -> dict:
    """What /api/calendar sends the screen: today in both calendars, a month (this one, or `offset`
    months away) and the holidays of the year ahead, with the days until each."""
    c = clean(cfg)
    offset = max(-24, min(24, int(offset)))
    y, m = divmod(today.year * 12 + today.month - 1 + offset, 12)
    h = hijri(today, c["adjust"], c["source"])
    ahead = holidays_between(today, today + timedelta(days=AHEAD_DAYS), cfg, ram)
    for x in ahead:
        x["days"] = (date.fromisoformat(x["date"]) - today).days
    return {"today": today.isoformat(), "today_text": f"{today:%A} {today.day} {today:%B %Y}",
            "hijri": hijri_text(h), "hijri_ar": f"{h[2]} {MONTHS_AR[h[1] - 1]} {h[0]}",
            "adjust": c["adjust"], "source": c["source"], "offset": offset,
            "month": month_grid(y, m + 1, today, cfg, ram), "upcoming": ahead}

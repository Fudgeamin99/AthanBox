"""Remote provisioning: desk phones fetch their AthanBox line from a link, on the network or from anywhere.

The Phones page turns it on and shows the link, such as http://203.0.113.7:8766/provision/<key>/yealink/.
Typed into a phone's Auto Provision page (or handed out by DHCP option 66), the phone downloads its
settings from it: the line for each desk phone account whose MAC address matches the phone, with
auto-answer on, so nobody has to type the SIP details on the phone.

- The link carries a long random key; a wrong key is logged (fail2ban's control panel jail reads it)
  and an address that keeps guessing is refused for a while. "New link" makes the old one stop working.
- An optional allow list limits which addresses may download (say the office's public address).
- It answers on its own port (8766 unless changed) as well as the control panel's, so a router can
  forward that one port for phones outside the network without opening the control panel to the internet.
- The SIP server address in the settings is the address the phone used to reach the link, unless the
  Phones page names one, so phones outside the network sign in to the same public address.

Brands: the link names the brand, as each brand asks for its own file names: Yealink (desk phones and
DECT bases) and Polycom (VVX, Edge E, SoundPoint IP and Trio). Another brand is another entry in BRANDS.

Wallpaper: desk phones with a colour screen also get AthanBox's wallpaper (the Shahada, white on black, in
azan_sip/wallpapers/ at each screen size), unless "Phone wallpaper" is off, or a picture of your own chosen there
(wallpaper.py), with "Back to AthanBox's wallpaper" to return to the Shahada. A phone can have its own picture,
chosen on its panel; a phone without one gets the picture for every phone.

Phone configs (phoneconfigs.py): "Download config" gives the files a phone downloads here and the settings it
sent back itself (Polycom always PUTs <mac>-phone.cfg and <mac>-web.cfg to the link; Yealink PUTs <mac>-local.cfg
when "Yealink phones send back their own settings" is on). "Upload a config" adds a file of your own to what a
phone, or every phone of a brand, downloads: after AthanBox's shared settings, before the phone's AthanBox lines.

Quran keys: desk phones also get two speed-dial keys for Quran by phone (quranline.py), such as 700 for the
live recitation from Makkah and 701 for the Quran playlist, on their AthanBox line, unless "Quran keys" is off.
"""
from __future__ import annotations

import ipaddress
import json
import logging
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import phoneconfigs, security, sites, wallpaper as own_wallpaper
from .sipserver import login

log = logging.getLogger("azan-sip")

DEFAULT_PORT = 8766
SEEN_FILE = "provisioning-seen.json"
PREFIX = "/provision/"
_KEY = re.compile(r"^[A-Za-z0-9_-]{20,64}$")
_HOST = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$")
MAX_TRIES, TRY_WINDOW, LOCKOUT = 10, 600, 900   # wrong keys from one address before it is refused for a while
MAX_LINES = 16
MAX_HANDSETS = 10  # a Yealink DECT base takes up to 8 handsets (W60B) or 10 (W70B)


def new_key() -> str:
    return secrets.token_urlsafe(24)


def settings(cfg: dict) -> dict:
    p = cfg.get("provisioning") or {}
    try:
        port = int(p.get("port") or DEFAULT_PORT)
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    allow = p.get("allow") or []
    return {"enabled": bool(p.get("enabled")), "key": str(p.get("key") or ""), "port": port,
            "host": str(p.get("host") or "").strip(), "keys": p.get("keys") is not False,
            "wallpaper": p.get("wallpaper") is not False,
            # Yealink phones send back the settings changed on them: None (never set: AthanBox says nothing), on, off
            "sync": None if p.get("sync") is None else bool(p.get("sync")),
            "allow": [str(x) for x in allow] if isinstance(allow, list) else []}


def mac(text) -> str:
    """A MAC address as the phones name their files: 12 lower-case hex digits ("" for none)."""
    s = re.sub(r"[\s:.\-]", "", str(text or "")).lower()
    if not s:
        return ""
    if not re.fullmatch(r"[0-9a-f]{12}", s):
        raise ValueError(f"{text} isn't a MAC address. It looks like 80:5E:C0:12:34:56, on a sticker under the phone or base")
    return s


def check(cfg: dict) -> None:
    """Refuse provisioning settings that can't work, with a message for the person saving them."""
    s = settings(cfg)
    raw = (cfg.get("provisioning") or {}).get("port")
    if raw not in (None, ""):
        try:
            int(raw)
        except (TypeError, ValueError):
            raise ValueError("The provisioning port must be a number, such as 8766") from None
    if not 1024 <= s["port"] <= 65535:
        raise ValueError("Choose a provisioning port between 1024 and 65535, such as 8766")
    general = int((cfg.get("general") or {}).get("port") or 8765)
    if s["port"] in (80, general, 8770):
        raise ValueError(f"Port {s['port']} is already used by AthanBox. Choose another provisioning port, such as 8766")
    if s["host"]:
        h = s["host"]
        try:
            ipaddress.ip_address(h)
        except ValueError:
            if not _HOST.match(h):
                raise ValueError("Type the public address as a name (azan.example.com) or an IP address, "
                                 "without http:// or a port") from None
    for x in s["allow"]:
        security.parse(x)   # raises with a friendly message
    if s["enabled"] and not _KEY.match(s["key"]):
        raise ValueError("The provisioning link has no key yet. Press New link")
    seen: dict[tuple[str, int], str] = {}
    for t in cfg.get("targets", []):
        if t.get("type") != "phones":
            continue
        for a in (v for acct in t.get("accounts", []) for v in views(acct)):   # each phone an extension is on
            m = mac(a.get("mac"))
            line = a.get("line")
            if line not in (None, ""):
                try:
                    line = int(line)
                except (TypeError, ValueError):
                    line = 0
                if not 1 <= line <= MAX_LINES:
                    raise ValueError(f"The line for {a.get('username')} must be between 1 and {MAX_LINES}")
                if m:
                    other = seen.get((m, line))
                    if other:
                        raise ValueError(f"{other} and {a.get('username')} both use line {line} on the same phone")
                    seen[(m, line)] = str(a.get("username"))
            handset = a.get("handset")
            if handset not in (None, ""):
                try:
                    handset = int(handset)
                except (TypeError, ValueError):
                    handset = 0
                if not 1 <= handset <= MAX_HANDSETS:
                    raise ValueError(f"The handset for {a.get('username')} must be between 1 and {MAX_HANDSETS}")
                if not m:
                    raise ValueError(f"Type the base's MAC address for {a.get('username')}, so its handset can be set")
            keep_lines(a.get("keep_lines"))   # raises with a friendly message
        for acct in t.get("accounts", []):
            n = len(placements(acct))
            if n > 1 and int(acct.get("max_signins") or 1) < n:
                raise ValueError(f"Extension {acct.get('username')} is on {n} phones, so allow at least {n} sign-ins for it")


def phones(cfg: dict) -> dict[str, list[dict]]:
    """MAC address -> the desk phone accounts provisioned to that phone (the Phones page's list)."""
    out: dict[str, list[dict]] = {}
    for t in cfg.get("targets", []):
        if t.get("type") != "phones":
            continue
        for a in (v for acct in t.get("accounts", []) for v in views(acct)):   # an extension on two phones: on both
            try:
                m = mac(a.get("mac"))
            except ValueError:
                continue
            if m:
                out.setdefault(m, []).append(a)
    return out


def pretty(m: str) -> str:
    return ":".join(m[i:i + 2] for i in range(0, 12, 2)).upper()


def add_phone(cfg: dict, phone_mac: str, name: str = "", lines: int = 1, first_line: int = 0,
              cordless: bool = False, keep="") -> list[dict]:
    """Add a phone in one step: `lines` new desk phone extensions with its MAC address, on its next free lines
    (from `first_line` if given), each with its own new extension number and password. Changes cfg in place.

    `cordless`: a Yealink DECT base, one extension per handset. Its handsets only pick up by themselves when the
    line rings that one handset, so each extension also gets the next free handset, and the base is told to ring
    it on that handset only (plus the base's own `keep` lines, such as the phone system's line 1)."""
    m = mac(phone_mac)
    if not m:
        raise ValueError("Type the phone's MAC address. It looks like 80:5E:C0:12:34:56, on a sticker under the phone or base")
    top = MAX_HANDSETS if cordless else 8
    if not 1 <= lines <= top:
        raise ValueError(f"Choose 1 to {top} handsets" if cordless else "Choose 1 to 8 lines")
    keep_list = keep_lines(keep)
    targets = cfg.setdefault("targets", [])
    t = next((x for x in targets if x.get("type") == "phones"), None)
    if t is None:
        port = next((x.get("port") for x in targets if x.get("type") == "server"), None) or 5060
        t = {"name": "Desk phones sign in to AthanBox", "type": "phones", "port": port, "codec": "PCMU",
             "enabled": True, "accounts": []}
        targets.append(t)
    used = {str(a.get("username", "")).lower() for x in targets if x.get("type") in ("server", "phones")
            for a in x.get("accounts", [])}
    taken = {n for n, _, _ in lines_for(cfg, m)} | set(keep_list)
    handsets = {int(a["handset"]) for _, a, _ in lines_for(cfg, m) if str(a.get("handset") or "").isdigit()}
    handset = 1
    name = _v(name)[:40] or f"Phone {pretty(m)[-5:]}"
    added, ext, line = [], 101, max(1, first_line)
    chars = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for i in range(lines):
        while str(ext) in used:
            ext += 1
        while line in taken:
            line += 1
        if line > MAX_LINES:
            raise ValueError(f"That phone has no free line left (up to {MAX_LINES})")
        a = {"name": name if lines == 1 else f"{name} {i + 1}", "username": str(ext),
             "password": "".join(secrets.choice(chars) for _ in range(14)), "kind": "phone", "max_signins": 1,
             "mac": pretty(m), "line": line}
        if cordless:
            while handset in handsets:
                handset += 1
            if handset > MAX_HANDSETS:
                raise ValueError(f"That base has no free handset left (up to {MAX_HANDSETS})")
            a["name"] = f"{name} {handset}"
            a["handset"] = handset
            if keep_list:
                a["keep_lines"] = keep_list
            handsets.add(handset)
        t.setdefault("accounts", []).append(a)
        used.add(str(ext))
        taken.add(line)
        added.append(a)
    return added


def _desk_target(cfg: dict) -> dict:
    """The "Desk phones sign in to AthanBox" entry, made if there isn't one yet."""
    targets = cfg.setdefault("targets", [])
    t = next((x for x in targets if x.get("type") == "phones"), None)
    if t is None:
        port = next((x.get("port") for x in targets if x.get("type") == "server"), None) or 5060
        t = {"name": "Desk phones sign in to AthanBox", "type": "phones", "port": port, "codec": "PCMU",
             "enabled": True, "accounts": []}
        targets.append(t)
    return t


def phone_name(accts: list[dict]) -> str:
    """The name the Remote provisioning page shows for a phone: the one given to it, else its first line's."""
    for a in accts:
        if _v(a.get("phone")):
            return _v(a.get("phone"))
    return _v(accts[0].get("name")) if accts else ""


def assign_phone(cfg: dict, phone_mac: str, name: str = "", cordless: bool = False, keep="",
                 rows: list | None = None, old_mac: str = "") -> list[dict]:
    """The Remote provisioning page's phone: which extensions it has, on which line (desk phone) or handset
    (cordless base). Changes cfg in place and returns the extensions it made.

    Each row is {"line" or "handset": n, "username": an existing desk phone extension, or "new" for a new one
    with its own number and password}; a row without a username is left out (such as the phone system's line 1).
    An extension that is on another phone too stays there as well: both phones sign in with it, and both play
    the azan. Extensions that were on this phone and aren't in the rows any more stay, without this phone."""
    m = mac(phone_mac)
    if not m:
        raise ValueError("Type the phone's MAC address. It looks like 80:5E:C0:12:34:56, on a sticker under the phone or base")
    old = mac(old_mac) or m
    if old != m and m in phones(cfg):
        raise ValueError(f"{pretty(m)} is already in the list. Open it there instead")
    rows = [r for r in (rows or []) if isinstance(r, dict) and str(r.get("username") or "").strip()]
    keep_list = keep_lines(keep) if cordless else []
    t = _desk_target(cfg)
    accts = t.setdefault("accounts", [])
    name = _v(name)[:40]
    slot = "handset" if cordless else "line"
    seen_slot, seen_user = set(), set()
    for r in rows:
        try:
            n = int(r.get(slot))
        except (TypeError, ValueError):
            n = 0
        top = MAX_HANDSETS if cordless else MAX_LINES
        if not 1 <= n <= top:
            raise ValueError(f"Choose a {slot} from 1 to {top}")
        if n in seen_slot:
            raise ValueError(f"{slot.capitalize()} {n} is used twice")
        if not cordless and n in keep_list:
            raise ValueError(f"Line {n} is kept for your phone system")
        seen_slot.add(n)
        u = str(r["username"]).strip()
        if u != "new":
            if u.lower() in seen_user:
                raise ValueError(f"Extension {u} is used twice on this phone")
            seen_user.add(u.lower())
            if not any(str(a.get("username", "")).lower() == u.lower() for a in accts):
                raise ValueError(f"There is no desk phone extension {u}. Add it under Your phones first, or pick New extension")
    # This phone's lines so far: an extension that stays keeps its line on the phone
    here = [v for a in accts for v in views(a) if _mac_or_none(v.get("mac")) in (m, old)]
    before = {str(v.get("username", "")).lower(): v.get("line") for v in here}
    label = name or phone_name(here) or f"Phone {pretty(m)[-5:]}"
    for a in accts:
        drop_placement(a, m)
        drop_placement(a, old)
    used = {str(a.get("username", "")).lower() for x in cfg.get("targets", []) if x.get("type") in ("server", "phones")
            for a in x.get("accounts", [])}
    chars = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    added, chosen, ext = [], [], 101
    for r in sorted(rows, key=lambda r: int(r.get(slot))):
        n, u = int(r.get(slot)), str(r["username"]).strip()
        if u == "new":
            while str(ext) in used:
                ext += 1
            a = {"name": f"{label} {n}" if cordless or len(rows) > 1 else label, "username": str(ext),
                 "password": "".join(secrets.choice(chars) for _ in range(14)), "kind": "phone", "max_signins": 1}
            accts.append(a)
            used.add(str(ext))
            added.append(a)
        else:
            a = next(a for a in accts if str(a.get("username", "")).lower() == u.lower())
        place = {"mac": pretty(m)}
        if name:
            place["phone"] = name
        if cordless:
            place["handset"] = n
            if keep_list:
                place["keep_lines"] = keep_list
        else:
            place["line"] = n
        chosen.append((a, place))
    if cordless:   # each handset's own line on the base: the one it had, else the next free one
        taken = set(keep_list)
        for a, place in chosen:
            ln = before.get(str(a["username"]).lower())
            if str(ln or "").isdigit() and int(ln) not in taken:
                place["line"] = int(ln)
                taken.add(int(ln))
        ln = 1
        for a, place in chosen:
            if "line" not in place:
                while ln in taken:
                    ln += 1
                if ln > MAX_LINES:
                    raise ValueError(f"That base has no free line left (up to {MAX_LINES})")
                place["line"] = ln
                taken.add(ln)
    for a, place in chosen:
        add_placement(a, place)
    return added


def remove_phone(cfg: dict, phone_mac: str) -> int:
    """Take a phone off Remote provisioning. Its extensions stay, without the phone. Returns how many it had."""
    m = mac(phone_mac)
    n = 0
    for t in cfg.get("targets", []):
        if t.get("type") != "phones":
            continue
        for a in t.get("accounts", []):
            n += drop_placement(a, m)
    return n


def delete_phone(cfg: dict, phone_mac: str) -> int:
    """Remove a phone and the desk phone extensions on it (All sites › Find a phone). Returns how many went.
    An extension that another phone shares stays, for that phone. A desk phones entry left with no extensions
    goes too, as it can't be saved empty."""
    m = mac(phone_mac)
    n = 0
    for t in [t for t in cfg.get("targets", []) if t.get("type") == "phones"]:
        keep = []
        for a in t.get("accounts", []):
            on_it = any(_mac_or_none(p.get("mac")) == m for p in placements(a))
            if on_it:
                n += 1
                drop_placement(a, m)
                if placements(a):   # still on another phone
                    keep.append(a)
            else:
                keep.append(a)
        t["accounts"] = keep
        if not keep:
            cfg["targets"].remove(t)
    return n


# ------------------------------------------------------------------ an extension on several phones
# An extension's phone is in its own "mac", "line", "handset", "keep_lines" and "phone"; any other phones that share
# it are in "more_phones", each with the same keys. So a settings file from before sharing still reads the same.
PLACE_KEYS = ("mac", "line", "handset", "keep_lines", "phone")


def placements(a: dict) -> list[dict]:
    """The phones an extension is on: one dict of PLACE_KEYS each, its own phone first."""
    out = []
    if str(a.get("mac") or "").strip():
        out.append({k: a[k] for k in PLACE_KEYS if k in a})
    for p in a.get("more_phones") or []:
        if isinstance(p, dict) and str(p.get("mac") or "").strip():
            out.append({k: p[k] for k in PLACE_KEYS if k in p})
    return out


def views(a: dict) -> list[dict]:
    """The extension as each of its phones sees it: the extension with that phone's mac, line and so on."""
    base = {k: v for k, v in a.items() if k not in PLACE_KEYS and k != "more_phones"}
    return [{**base, **p} for p in placements(a)] or [base]


def drop_placement(a: dict, phone_mac: str) -> int:
    """Take one phone off an extension (its other phones stay). Changes it in place; 1 if it was on it."""
    places = placements(a)
    rest = [p for p in places if _mac_or_none(p.get("mac")) != phone_mac]
    if len(rest) == len(places):
        return 0
    _set_placements(a, rest)
    return 1


def add_placement(a: dict, place: dict):
    """Put an extension on one more phone (or change where it is on that phone), keeping its other phones.
    Each phone signs in with it on its own, so it allows as many sign-ins as it has phones."""
    m = _mac_or_none(place.get("mac"))
    places = [p for p in placements(a) if _mac_or_none(p.get("mac")) != m] + [place]
    _set_placements(a, places)
    a["max_signins"] = max(int(a.get("max_signins") or 1), len(places))


def _set_placements(a: dict, places: list[dict]):
    for k in PLACE_KEYS:
        a.pop(k, None)
    a.pop("more_phones", None)
    if places:
        a.update(places[0])
    if len(places) > 1:
        a["more_phones"] = places[1:]


def _mac_or_none(text) -> str | None:
    try:
        return mac(text) or None
    except ValueError:
        return None


def model(agent: str) -> str:
    """The phone's model from its User-Agent, such as "T54W" from "Yealink SIP-T54W 96.86.0.100 ...", or
    "VVX 411" from "FileTransport PolycomVVX-VVX_411-UA/6.4.0.0001" and "Edge E350" from "Poly/Edge E350-UA/8.0.0"."""
    agent = agent or ""
    hit = re.search(r"Yealink\s+(?:SIP-|W\d+B-)?([A-Za-z0-9-]{2,20})", agent)
    if hit:
        return hit.group(1)
    hit = re.search(r"Poly(?:com)?[A-Za-z]*[-/]([A-Za-z]+)[_ ]?([A-Za-z]?\d{2,4}[A-Za-z]?)-UA", agent)
    if hit:
        return f"{hit.group(1)} {hit.group(2)}"
    return ""


def lines_for(cfg: dict, phone_mac: str) -> list[tuple[int, dict, dict]]:
    """(line on the phone, account, its desk phones entry) for each desk phone account with this MAC address.
    Accounts without a line take the lowest free ones, in the order they're listed."""
    found = []
    for t in cfg.get("targets", []):
        if t.get("type") != "phones":
            continue
        for a in (v for acct in t.get("accounts", []) for v in views(acct)):
            try:
                if a.get("enabled", True) and mac(a.get("mac")) == phone_mac:
                    found.append((a, t))
            except ValueError:
                continue
    taken = {int(a["line"]) for a, _ in found if str(a.get("line") or "").isdigit()}
    out, nxt = [], 1
    for a, t in found:
        line = int(a["line"]) if str(a.get("line") or "").isdigit() else 0
        if not line:
            while nxt in taken:
                nxt += 1
            line = nxt
            taken.add(line)
        out.append((line, a, t))
    return sorted(out, key=lambda x: x[0])


def keep_lines(text) -> list[int]:
    """The base's other lines that keep ringing every handset, from "1" or "1, 2" (or a list)."""
    items = text if isinstance(text, list) else re.split(r"[\s,]+", str(text or "").strip())
    out = []
    for x in items:
        if str(x).strip() == "":
            continue
        try:
            n = int(x)
        except (TypeError, ValueError):
            n = 0
        if not 1 <= n <= MAX_LINES:
            raise ValueError(f"Other lines on the base are line numbers from 1 to {MAX_LINES}, such as 1 or 1, 2")
        if n not in out:
            out.append(n)
    return sorted(out)


def _v(text) -> str:
    """A value for a phone's config file: one line, no control characters."""
    return re.sub(r"[\x00-\x1f\x7f]", "", str(text or "")).strip()


NTP_SERVERS = ("pool.ntp.org", "time.google.com")


def _offset(seconds: float) -> str:
    """A UTC offset as Yealink writes it: +0, -5, +5:30."""
    sign = "-" if seconds < 0 else "+"
    m = int(abs(seconds)) // 60
    return f"{sign}{m // 60}" + (f":{m % 60:02d}" if m % 60 else "")


def clock(cfg: dict, now: datetime | None = None) -> dict:
    """The phones' clock from AthanBox's own time zone (Prayer times page): the standard UTC offset and this
    year's daylight-saving start and end, as wall-clock times, so the phones show the same time as AthanBox."""
    from .praytimes import get_zone
    zone = get_zone((cfg.get("location") or {}).get("timezone"))
    now = now or datetime.now(timezone.utc)

    def off(t: datetime) -> timedelta:
        return t.astimezone(zone).utcoffset() if zone else t.astimezone().utcoffset()

    year = now.astimezone(zone).year if zone else now.astimezone().year
    t = datetime(year, 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
    end = datetime(year + 1, 1, 1, tzinfo=timezone.utc) + timedelta(days=1)
    changes, prev = [], off(t)
    while t < end:   # each hour of the year: where the offset changes
        nxt = t + timedelta(hours=1)
        cur = off(nxt)
        if cur != prev:
            lo, hi = t, nxt   # to the minute (a few zones change on the half hour)
            while hi - lo > timedelta(minutes=1):
                mid = lo + (hi - lo) / 2
                lo, hi = (mid, hi) if off(mid) == prev else (lo, mid)
            changes.append((hi, prev, cur))
            prev = cur
        t = nxt
    changes = [c for c in changes if (c[0] + c[1]).year == year]
    offsets = [off(datetime(year, m, 1, tzinfo=timezone.utc)) for m in range(1, 13)] + [off(now)]
    std = min(offsets)
    out = {"offset": _offset(std.total_seconds()), "seconds": int(std.total_seconds()), "dst": None}
    starts = [c for c in changes if c[2] > c[1]]
    ends = [c for c in changes if c[2] < c[1]]
    if starts and ends:
        wall = lambda c: c[0] + c[1]   # the wall clock just before the change
        a, b = wall(starts[0]), wall(ends[0])
        out["dst"] = {"start": f"{a.month}/{a.day}/{a.hour}", "end": f"{b.month}/{b.day}/{b.hour}",
                      "minutes": int((max(offsets) - std).total_seconds() // 60),
                      "starts": (a.month, a.day, a.hour), "ends": (b.month, b.day, b.hour)}
    return out


def quran_keys(cfg: dict) -> list[tuple[str, str]]:
    """(label, number) for each Quran by phone speed-dial key the desk phones get: none while "Quran keys"
    or Quran by phone is off."""
    if not settings(cfg)["keys"]:
        return []
    from . import quranline
    try:
        q = quranline.clean(cfg.get("quran_line"))
    except ValueError:
        return []
    if not q["enabled"]:
        return []
    return [("Makkah live", q["live_ext"]), ("Quran", q["playlist_ext"])]


WALLPAPERS = Path(__file__).with_name("wallpapers")
# AthanBox's own (athanbox-wallpaper-480x272.jpg), or a picture of your own (athanbox-wallpaper-<id>-480x272.jpg)
_WALLPAPER = re.compile(r"^athanbox-wallpaper-(?:([0-9a-f]{8})-)?(\d{3,4}x\d{3})\.jpg$")


def wallpaper_size(brand: str, model_: str) -> str:
    """The wallpaper's size for a phone's colour screen, such as "480x272" ("" for a phone without one, or one
    AthanBox doesn't know)."""
    m = (model_ or "").upper().replace(" ", "")
    if brand == "Yealink":
        for prefixes, size in ((("T58", "VP59"), "1024x600"), (("T48", "T57"), "800x480"),
                               (("T46", "T54", "T29", "T38", "T32"), "480x272"), (("T52", "T33", "T44", "T34"), "320x240")):
            if m.startswith(prefixes):
                return size
    elif brand == "Polycom":
        hit = re.match(r"VVX(\d{3,4})$", m)
        if hit:
            n = int(hit.group(1))
            return {450: "480x272", 1500: "800x480"}.get(n, "480x272" if 600 <= n < 700 else "320x240" if 400 <= n < 600 else "")
        hit = re.match(r"EDGEE(\d{3})$", m)
        if hit:
            return {"350": "320x240", "400": "320x240", "450": "320x240", "500": "320x240", "550": "480x272"}.get(hit.group(1), "")
    return ""


def _xml(text) -> str:
    """A value for an XML attribute or element (Polycom's files)."""
    return _v("0" if text == 0 else text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ------------------------------------------------------------------ brands
class Yealink:
    """Yealink desk phones and DECT bases (such as the W60B and W70B with W52H/W56H/W73H handsets). The phone asks for
    y0000000000XX.cfg (settings for every phone of its model) and then <mac>.cfg (its own)."""
    name = "Yealink"
    common = re.compile(r"^y0{6,}[0-9a-f]{2,4}\.cfg$")
    own = re.compile(r"^([0-9a-f]{12})\.cfg$")

    @staticmethod
    def common_file(clk: dict | None = None, name: str = "") -> str:
        return "\n".join([
            "#!version:1.0.0.1",
            "## From AthanBox: settings for every phone that uses this provisioning link.",
            "# Answer intercom (auto-answer) calls by themselves, with the microphone off",
            "features.intercom.allow = 1",
            "features.intercom.mute = 1",
            "features.intercom.tone = 1",
            "# DECT handsets: Auto Intercom on",
            "custom.handset.auto_intercom = 1",
            "# Desk phones: ringer off and locked there, so a call never rings out loud (cordless handsets ignore it)",
            "force.voice.ring_vol = 0",
            "# \"Update now\" on AthanBox's Phones page (SIP NOTIFY check-sync): download the settings again, without a restart",
            "sip.notify_reboot_enable = 0",
            "# Check for changes once a day, so a new password reaches the phone by itself",
            "auto_provision.repeat.enable = 1",
            "auto_provision.repeat.minutes = 1440",
            *(Yealink.clock_lines(clk) if clk else []),
            ""])

    @staticmethod
    def sync_lines(on: bool | None) -> list[str]:
        """"Yealink phones send back their own settings" (Link settings): keep the settings changed on the phone
        or its web page (in <mac>-local.cfg) and upload that file here each time it changes, for Download config.
        Nothing until it has been switched on once, so phones keep their own choice."""
        if on is None:
            return []
        v = 1 if on else 0
        return ["# Keep the settings changed on the phone, and send them to AthanBox (<mac>-local.cfg) each time they change",
                f"static.auto_provision.custom.protect = {v}", f"static.auto_provision.custom.sync = {v}",
                "static.auto_provision.custom.upload_method = 0"]

    @staticmethod
    def clock_lines(clk: dict) -> list[str]:
        out = ["# The clock: AthanBox's time zone, daylight saving and internet time (a time server from DHCP still comes first)",
               f"local_time.time_zone = {clk['offset']}",
               f"local_time.ntp_server1 = {NTP_SERVERS[0]}",
               f"local_time.ntp_server2 = {NTP_SERVERS[1]}",
               "local_time.interval = 3600"]
        d = clk.get("dst")
        if d:
            out += ["local_time.summer_time = 1", "local_time.dst_time_type = 0",
                    f"local_time.start_time = {d['start']}", f"local_time.end_time = {d['end']}",
                    f"local_time.offset_time = {d['minutes']}"]
        else:
            out.append("local_time.summer_time = 0")
        return out

    @staticmethod
    def phone_file(lines: list[tuple[int, dict, dict]], host: str, port: int, keys: list[tuple[str, str]] = (),
                   name: str = "", wallpaper: str = "", reboot: bool = False) -> str:
        out = ["#!version:1.0.0.1", "## From AthanBox: this phone's AthanBox lines."]
        for line, a, _t in lines:
            n = f"account.{line}"
            label = _v(a.get("name")) or "Azan"
            out += [f"# {label} (extension {_v(a.get('username'))})",
                    f"{n}.enable = 1",
                    f"{n}.label = {label}",
                    f"{n}.display_name = {label}",
                    f"{n}.user_name = {_v(a.get('username'))}",
                    f"{n}.auth_name = {_v(a.get('username'))}",
                    f"{n}.password = {_v(a.get('password'))}",
                    f"{n}.sip_server.1.address = {host}",
                    f"{n}.sip_server.1.port = {port}",
                    f"{n}.sip_server.1.transport_type = 0",
                    f"{n}.sip_server.1.expires = 300",
                    # AthanBox only ever calls this line for the azan: answer it straight away
                    f"{n}.auto_answer = 1",
                    # behind a router (a phone outside AthanBox's network): keep the way back open
                    f"{n}.nat.udp_update_enable = 1",
                    f"{n}.nat.udp_update_time = 30",
                    f"{n}.nat.rport = 1"]
        # A DECT base only auto-answers when the line rings one handset: ring each AthanBox line on its own handset
        handsets: dict[int, set[int]] = {}
        for line, a, _t in lines:
            if str(a.get("handset") or "").isdigit():
                handsets.setdefault(int(a["handset"]), set()).update([line, *keep_lines(a.get("keep_lines"))])
        if handsets:
            out.append("# Cordless handsets: each AthanBox line rings its own handset only, so it picks up by itself")
            out += [f"handset.{h}.incoming_lines = {','.join(str(x) for x in sorted(ls))}" for h, ls in sorted(handsets.items())]
            # A DECT base fits half as many calls at once on wideband (HD) audio: a W70B 5 handsets instead of 10,
            # a W60B 4 instead of 8. The azan is narrowband anyway, so its lines offer only G.711 (PCMU, PCMA)
            out.append("# Narrowband only on AthanBox's lines, so the base can play the azan on more handsets at once")
            for line in sorted({ln for ln, a, _t in lines if str(a.get("handset") or "").isdigit()}):
                out += [f"account.{line}.codec.{c}.enable = {1 if c in ('pcmu', 'pcma') else 0}"
                        for c in ("pcmu", "pcma", "g722", "opus", "amrwb", "amr", "g729", "g726_32", "ilbc")]
            # cordless bases only (desk phones keep their own speaker volume)
            out += ["# Speaker at full volume at the start of every call, so the azan plays loud",
                    "voice.handfree.autoreset_spk_vol = 15"]
        elif keys and lines:
            # Desk phones: speed-dial keys for Quran by phone, dialled on the first AthanBox line, on the line keys
            # just after the phone's AthanBox lines (keys 1 to n show the lines themselves)
            first = lines[0][0]
            key = max(n for n, _a, _t in lines)
            out.append("# Quran by phone: a key for each extension, on the line keys after AthanBox's lines")
            for label, number in keys:
                key += 1
                out += [f"linekey.{key}.type = 13", f"linekey.{key}.value = {_v(number)}",
                        f"linekey.{key}.label = {_v(label)}", f"linekey.{key}.line = {first}"]
        if wallpaper and not any(str(a.get("handset") or "").isdigit() for _n, a, _t in lines):
            out += ["# AthanBox's wallpaper, the size of this phone's screen",
                    f"wallpaper_upload.url = {_v(wallpaper)}",
                    f"phone_setting.backgrounds = Config:{_v(wallpaper.rsplit('/', 1)[-1])}"]
        return "\n".join(out) + "\n"


class Polycom:
    """Polycom / Poly desk phones (VVX, Edge E, SoundPoint IP, Trio) on UC Software 4 or later. The phone asks for
    <mac>.cfg, else 000000000000.cfg (the master file, which lists the other files to download), then those files:
    athanbox-common.cfg (every phone's settings), <mac>-athanbox.cfg (its own lines) and <mac>-directory.xml (its
    contacts, whose speed dials show on its free line keys). It also asks for files AthanBox doesn't give out,
    such as sip.ld (new software) and <mac>-phone.cfg (changes made on the phone), which answer Not found."""
    name = "Polycom"
    common = re.compile(r"^(?:0{12}\.cfg|athanbox-common\.cfg|athanbox-custom\.cfg)$")
    own = re.compile(r"^([0-9a-f]{12})(?:\.cfg|-athanbox\.cfg|-custom\.cfg|-directory\.xml)$")
    # AthanBox's calls carry "Alert-Info: <http://www.notused.com>;info=alert-autoanswer" (sip.py): Polycom phones
    # answer calls with that Alert-Info by themselves, and ring every other call as usual
    ALERT = ("http://www.notused.com", "alert-autoanswer")

    @staticmethod
    def files(phone_mac: str = "", mine: bool = False, every: bool = False) -> list[str]:
        """The files a phone's master file lists. With uploaded configs (mine: for this phone, every: for every
        Polycom phone) they go after the phone's AthanBox lines and before the shared settings, as the first file
        listed wins: so they can change AthanBox's shared settings, but not its lines."""
        if not (mine or every):
            return ["athanbox-common.cfg", f"{phone_mac}-athanbox.cfg"] if phone_mac else ["athanbox-common.cfg"]
        return ([f"{phone_mac}-athanbox.cfg"] if phone_mac else []) + ([f"{phone_mac}-custom.cfg"] if mine and phone_mac else []) \
            + (["athanbox-custom.cfg"] if every else []) + ["athanbox-common.cfg"]

    @staticmethod
    def master(files: list[str]) -> str:
        return ('<?xml version="1.0" standalone="yes"?>\n<!-- From AthanBox: the files this phone downloads -->\n'
                f'<APPLICATION APP_FILE_PATH="sip.ld" CONFIG_FILES="{", ".join(files)}" MISC_FILES="" '
                'LOG_FILE_DIRECTORY="" OVERRIDES_DIRECTORY="" CONTACTS_DIRECTORY="" LICENSE_DIRECTORY="" '
                'USER_PROFILES_HOME="" CALL_LISTS_DIRECTORY="" COREFILE_DIRECTORY="" />\n')

    @staticmethod
    def _params(comment: str, params: list[tuple[str, object]]) -> str:
        attrs = "\n  ".join(f'{k}="{_xml(v)}"' for k, v in params)
        return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<!-- {comment} -->\n<polycomConfig\n  {attrs} />\n'

    @staticmethod
    def common_file(clk: dict | None = None, name: str = "") -> str:
        if name.startswith("0"):   # the master file for a phone AthanBox doesn't know (yet): the shared settings only
            return Polycom.master(["athanbox-common.cfg"])
        p = []
        for i, value in enumerate(Polycom.ALERT, 1):   # AthanBox's calls: answered straight away, without ringing
            p += [(f"voIpProt.SIP.alertInfo.{i}.value", value), (f"voIpProt.SIP.alertInfo.{i}.class", "custom1")]
        p += [("se.rt.custom1.name", "AthanBox"), ("se.rt.custom1.type", "answer"), ("se.rt.custom1.ringer", "ringer1"),
              ("call.autoAnswer.micMute", 1),
              # Check for changes once a day, so a new password reaches the phone by itself
              ("prov.polling.enabled", 1), ("prov.polling.mode", "rel"), ("prov.polling.period", 86400),
              # behind a router (a phone outside AthanBox's network): keep the way back open
              ("nat.keepalive.interval", 30)]
        p += Polycom.clock_params(clk) if clk else []
        return Polycom._params("From AthanBox: settings for every phone that uses this provisioning link", p)

    @staticmethod
    def clock_params(clk: dict) -> list[tuple[str, object]]:
        """AthanBox's time zone, daylight saving and internet time (a time server from DHCP still comes first)."""
        p = [("tcpIpApp.sntp.address", NTP_SERVERS[0]), ("tcpIpApp.sntp.address.overrideDHCP", 0),
             ("tcpIpApp.sntp.gmtOffset", clk.get("seconds", 0)), ("tcpIpApp.sntp.gmtOffset.overrideDHCP", 1),
             ("tcpIpApp.sntp.resyncPeriod", 3600)]
        d = clk.get("dst")
        if d and d.get("starts") and d.get("ends"):
            (sm, sd, sh), (em, ed, eh) = d["starts"], d["ends"]
            p += [("tcpIpApp.sntp.daylightSavings.enable", 1), ("tcpIpApp.sntp.daylightSavings.fixedDayEnable", 1),
                  ("tcpIpApp.sntp.daylightSavings.start.month", sm), ("tcpIpApp.sntp.daylightSavings.start.date", sd),
                  ("tcpIpApp.sntp.daylightSavings.start.time", sh),
                  ("tcpIpApp.sntp.daylightSavings.stop.month", em), ("tcpIpApp.sntp.daylightSavings.stop.date", ed),
                  ("tcpIpApp.sntp.daylightSavings.stop.time", eh)]
        else:
            p.append(("tcpIpApp.sntp.daylightSavings.enable", 0))
        return p

    @staticmethod
    def phone_file(lines: list[tuple[int, dict, dict]], host: str, port: int, keys: list[tuple[str, str]] = (),
                   name: str = "", wallpaper: str = "", reboot: bool = False) -> str:
        mac_ = name[:12]
        if name.endswith("-directory.xml"):
            # Speed dials show on the phone's free line keys, and dial on its first line: only when that's AthanBox's
            items = keys if keys and lines and lines[0][0] == 1 else []
            body = "".join(f"<item><fn>{_xml(label)}</fn><ln></ln><ct>{_xml(number)}</ct><sd>{i}</sd></item>"
                           for i, (label, number) in enumerate(items, 1))
            return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<!-- From AthanBox: Quran by phone keys -->\n'
                    f"<directory><item_list>{body}</item_list></directory>\n")
        if name.endswith("-athanbox.cfg"):
            # "Update now" (SIP NOTIFY check-sync): download the settings again without a restart. Polycom has no
            # "restart now" NOTIFY, so "Reboot and update" first sends this as 1, then a second check-sync restarts it.
            # It's here, not in athanbox-common.cfg, as only this one phone restarts (and the first file listed wins)
            p = [("voIpProt.SIP.specialEvent.checkSync.alwaysReboot", 1 if reboot else 0)]
            for line, a, _t in lines:
                n = f"reg.{line}"
                label = _v(a.get("name")) or "Azan"
                p += [(f"{n}.address", a.get("username")), (f"{n}.label", label), (f"{n}.displayName", label),
                      (f"{n}.auth.userId", a.get("username")), (f"{n}.auth.password", a.get("password")),
                      (f"{n}.server.1.address", host), (f"{n}.server.1.port", port),
                      (f"{n}.server.1.transport", "UDPOnly"), (f"{n}.server.1.expires", 300), (f"{n}.lineKeys", 1)]
            if wallpaper:   # AthanBox's wallpaper, the size of this phone's screen, from this same link
                file = wallpaper.rsplit("/", 1)[-1]
                p += [("bg.color.bm.1.name", file), ("bg.color.selection", "2,1"),
                      ("bg.hiRes.color.bm.1.name", file), ("bg.hiRes.color.selection", "2,1")]
            return Polycom._params("From AthanBox: this phone's AthanBox lines", p)
        return Polycom.master(["athanbox-common.cfg", f"{mac_}-athanbox.cfg"])


BRANDS = {"yealink": Yealink, "polycom": Polycom}


# ------------------------------------------------------------------ the downloads
class Provisioner:
    def __init__(self):
        self.lock = threading.Lock()
        self.failures: dict[str, list[float]] = {}
        self.seen: dict[str, dict] = {}   # mac -> the last download, for the Phones page
        # "Reboot and update" on a Polycom: mac -> {"until": when it gives up, "sent": when the restarting
        # check-sync went (0: not yet)}. While it's here the phone's file says to restart on check-sync
        self.restarts: dict[str, dict] = {}
        self.seen_file: Path | None = None   # where `seen` is kept, so a restart doesn't forget the phones

    def attach(self, base: Path):
        """Keep the phones' last downloads in <base>/provisioning-seen.json, so after a restart (an update, say)
        the Phones page still knows which phones fetched their settings, from where, and their model."""
        self.seen_file = Path(base) / SEEN_FILE
        try:
            data = json.loads(self.seen_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            with self.lock:
                for k, v in data.items():
                    if isinstance(v, dict) and isinstance(v.get("at"), (int, float)) and k not in self.seen:
                        self.seen[k] = v

    def _save_seen(self):
        if not self.seen_file:
            return
        try:
            tmp = self.seen_file.with_name(SEEN_FILE + ".tmp")
            with self.lock:
                tmp.write_text(json.dumps(self.seen), encoding="utf-8")
            tmp.replace(self.seen_file)
        except OSError as exc:
            log.debug("Provisioning: couldn't keep the phones' downloads (%s)", exc)

    def brand_of(self, phone_mac: str, site: str = sites.MAIN) -> str:
        """The brand of a phone's last download ("Yealink", "Polycom"; "" if it hasn't asked yet)."""
        with self.lock:
            return (self.seen.get(f"{site}/{phone_mac}") or {}).get("brand", "")

    def arm_restart(self, phone_mac: str, seconds: float = 300):
        with self.lock:
            self.restarts[phone_mac] = {"until": time.time() + seconds, "sent": 0.0}

    def restart_sent(self, phone_mac: str):
        with self.lock:
            if phone_mac in self.restarts:
                self.restarts[phone_mac]["sent"] = time.time()

    def _restarting(self, phone_mac: str, name: str) -> bool:
        """Whether this phone's file should say to restart on check-sync. Ends when the phone starts again (it
        asks for its master file after the restarting check-sync went), or after a few minutes."""
        with self.lock:
            r = self.restarts.get(phone_mac)
            if not r:
                return False
            if time.time() > r["until"] or (r["sent"] and time.time() - r["sent"] > 2 and name == f"{phone_mac}.cfg"):
                del self.restarts[phone_mac]
                return False
            return True

    def _refused(self, ip: str) -> bool:
        now = time.time()
        with self.lock:
            tries = [t for t in self.failures.get(ip, []) if now - t < max(TRY_WINDOW, LOCKOUT)]
            self.failures[ip] = tries
            recent = [t for t in tries if now - t < TRY_WINDOW]
            return len(recent) >= MAX_TRIES or (len(tries) >= MAX_TRIES and now - tries[-1] < LOCKOUT)

    def _failed(self, ip: str):
        with self.lock:
            self.failures.setdefault(ip, []).append(time.time())

    def recent(self, limit: int = 20, site: str = sites.MAIN) -> list[dict]:
        """The phones that asked through one site's link, newest first."""
        with self.lock:
            items = sorted((x for x in self.seen.values() if x.get("site", sites.MAIN) == site), key=lambda x: -x["at"])[:limit]
        now = time.time()
        return [{**x, "ago": int(now - x["at"])} for x in items]

    def _site(self, cfgs: dict[str, dict], path: str, ip: str) -> tuple[str | None, list[str], tuple | None]:
        """(site, the path's parts, None) for a link with a right key from an allowed address, else
        (None, [], the answer to send)."""
        plain = "text/plain; charset=utf-8"
        on = {code: c for code, c in cfgs.items() if settings(c)["enabled"] and settings(c)["key"]}
        if not on:
            return None, [], (404, b"Not found", plain)
        if self._refused(ip):
            return None, [], (403, b"Forbidden", plain)
        parts = path[len(PREFIX):].split("/")
        key = parts[0] if parts else ""
        site = None
        for code, c in on.items():   # compare with every key, so the time taken doesn't tell which matched
            if secrets.compare_digest(key.encode(), settings(c)["key"].encode()):
                site = code
        if site is None:
            self._failed(ip)
            # Fail2ban reads this line (Security page); keep the address at the end
            log.warning("Wrong provisioning link from %s", ip)
            return None, [], (404, b"Not found", plain)
        s = settings(cfgs[site])
        if s["allow"]:
            try:
                addr = ipaddress.ip_address(ip.removeprefix("::ffff:"))
                ok = any(addr in security.parse(x) for x in s["allow"]
                         if security.parse(x).version == addr.version)
            except ValueError:
                ok = False
            if not ok:
                log.warning("Provisioning: refused %s, which isn't on the provisioning allow list", ip)
                return None, [], (403, b"Forbidden", plain)
        return site, parts, None

    def handle(self, cfgs: dict[str, dict], path: str, ip: str, host_header: str, box_ip: str,
               agent: str = "", dirs: dict[str, Path] | None = None) -> tuple[int, bytes, str]:
        """(status, body, content type) for a GET of /provision/<key>/<brand>/<file>. `cfgs`: every site's
        settings (code -> config), the first site's first; the key says whose link it is. `dirs`: each site's
        folder (code -> the folder of its config.toml), for the phone configs (phoneconfigs.py)."""
        site, parts, refused = self._site(cfgs, path, ip)
        if refused:
            return refused
        brand = BRANDS.get(parts[1].lower()) if len(parts) > 1 else None
        name = parts[2].lower() if len(parts) == 3 else ""
        if brand is None or not name:
            return 404, b"Not found", "text/plain; charset=utf-8"
        return self.file(cfgs, site, brand, name, ip, host_header, box_ip, agent,
                         path[:path.rindex("/") + 1], (dirs or {}).get(site), record=True)

    def file(self, cfgs: dict[str, dict], site: str, brand, name: str, ip: str, host_header: str, box_ip: str,
             agent: str, prefix: str, base: Path | None, record: bool = False) -> tuple[int, bytes, str]:
        """One file of a phone's settings. `prefix`: the link's path up to the file name. record: a phone asked
        (the Phones page shows it), not Download config."""
        plain = "text/plain; charset=utf-8"
        cfg, s = cfgs[site], settings(cfgs[site])
        shared = settings(next(iter(cfgs.values())))   # the port and public address: the first site's
        pic = _WALLPAPER.match(name)
        if pic:
            ident, size = pic.groups()
            f = own_wallpaper.path(base, size, ident) if ident else WALLPAPERS / name
            if s["wallpaper"] and f and f.is_file():
                return 200, f.read_bytes(), "image/jpeg"
            return 404, b"Not found", plain
        key = brand.name.lower()
        every = phoneconfigs.uploaded_text(base, f"all-{key}", key)
        if brand.common.match(name):
            if name == "athanbox-custom.cfg":   # Polycom: the config uploaded for every Polycom phone
                return (200, every.encode(), plain) if every else (404, b"Not found", plain)
            try:
                clk = clock(cfg)
            except Exception:   # never keep a phone from its lines over the clock
                log.exception("Provisioning: couldn't work out the phones' clock")
                clk = None
            if brand is Polycom and name.startswith("0"):
                return 200, Polycom.master(Polycom.files(every=bool(every))).encode(), plain
            body = brand.common_file(clk, name)
            if brand is Yealink:
                # after AthanBox's shared settings, so the uploaded config can change them
                extra = Yealink.sync_lines(s["sync"]) + (["## Uploaded on AthanBox for every Yealink phone",
                                                          every.rstrip("\n")] if every else [])
                body += "\n".join(extra) + "\n" if extra else ""
            return 200, body.encode(), plain
        back = phoneconfigs.FROM_PHONE[key].match(name) if key in phoneconfigs.FROM_PHONE else None
        if back and brand is Yealink and s["sync"] and base is not None:
            # custom.sync: the phone downloads the settings it sent last time (the server's copy is the one it keeps)
            data = phoneconfigs.read_from_phone(base, name)
            return (200, data, plain) if data is not None else (404, b"Not found", plain)
        m = brand.own.match(name)
        if not m:
            return 404, b"Not found", plain   # the other files phones ask for (contacts, -local.cfg, ...)
        phone = m.group(1)
        if phone == "0" * 12:
            # Polycom's stand-in for "any phone" (000000000000-directory.xml, asked for when a phone has no file of
            # its own yet): not a phone of its own, so it isn't put on the Phones list
            return 404, b"Not found", plain
        lines = lines_for(cfg, phone)
        if record:
            with self.lock:
                self.seen[f"{site}/{phone}"] = {"mac": pretty(phone), "key": phone, "ip": ip, "brand": brand.name, "at": time.time(),
                                    "model": model(agent), "lines": [a.get("username") for _, a, _ in lines], "site": site}
                if len(self.seen) > 200:
                    del self.seen[min(self.seen, key=lambda k: self.seen[k]["at"])]
            self._save_seen()
        if not lines:
            if record:
                log.info("Provisioning: %s phone %s (%s) asked for its settings, but no desk phone has that MAC "
                         "address on the Phones page", brand.name, pretty(phone), ip)
            return 404, b"Not found", plain
        mine = phoneconfigs.uploaded_text(base, phone, key)
        if brand is Polycom:
            if name.endswith("-custom.cfg"):   # the config uploaded for this phone
                return (200, mine.encode(), plain) if mine else (404, b"Not found", plain)
            if name == f"{phone}.cfg":
                if record:
                    self._restarting(phone, name)   # it asks for this when it has started again
                return 200, Polycom.master(Polycom.files(phone, bool(mine), bool(every))).encode(), plain
        host = shared["host"] or _host_from(host_header) or box_ip
        sip_port = int(lines[0][2].get("port", 5060) or 5060)
        # another site's phones sign in with the site code in front (wcp-201)
        lines = [(n, {**a, "username": login(site, a.get("username", ""))}, t) for n, a, t in lines]
        if record:
            log.info("Provisioning: sent %s phone %s (%s) its AthanBox line%s: %s", brand.name, pretty(phone), ip,
                     "s" if len(lines) > 1 else "", ", ".join(f"{a.get('username')} on line {n}" for n, a, _ in lines))
        wallpaper = ""
        size = wallpaper_size(brand.name, model(agent)) if s["wallpaper"] else ""
        # this phone's own picture, else the one for every phone, else AthanBox's
        own = own_wallpaper.for_phone(base, phone) if size else None
        if size and (own or (WALLPAPERS / f"athanbox-wallpaper-{size}.jpg").is_file()):
            # from the same link the phone used, so it works from outside the network too
            via = _host_from(host_header) and (host_header or "").strip()
            wallpaper = f"http://{via or f"{box_ip}:{shared['port']}"}{prefix}{own_wallpaper.file_name(size, own)}"
        reboot = self._restarting(phone, name) if record else False
        body = brand.phone_file(lines, host, sip_port, quran_keys(cfg), name, wallpaper, reboot)
        if brand is Yealink and mine:   # before AthanBox's lines, so those stay as AthanBox sets them
            head, _, rest = body.partition("\n")
            body = f"{head}\n## Uploaded on AthanBox for this phone\n{mine}{rest}"
        return 200, body.encode(), plain

    def put(self, cfgs: dict[str, dict], path: str, ip: str, data: bytes | None,
            dirs: dict[str, Path] | None = None) -> tuple[int, bytes, str]:
        """A phone sending its own settings back: an HTTP PUT of /provision/<key>/<brand>/<file> (Yealink
        <mac>-local.cfg, Polycom <mac>-phone.cfg and <mac>-web.cfg), from a phone on this site's list."""
        plain = "text/plain; charset=utf-8"
        site, parts, refused = self._site(cfgs, path, ip)
        if refused:
            return refused
        brand = parts[1].lower() if len(parts) == 3 else ""
        name = parts[2].lower() if len(parts) == 3 else ""
        base = (dirs or {}).get(site)
        if brand == "polycom" and name.endswith(".log"):
            return 204, b"", plain   # its logs: not kept, but answered so it doesn't keep trying
        m = phoneconfigs.FROM_PHONE[brand].match(name) if brand in phoneconfigs.FROM_PHONE else None
        if not m or base is None:
            return 404, b"Not found", plain
        if m.group(1) not in phones(cfgs[site]):
            log.info("Provisioning: phone %s (%s) sent its settings, but it isn't on the Phones page", pretty(m.group(1)), ip)
            return 404, b"Not found", plain
        if data is None:
            return 413, b"Too large", plain
        phoneconfigs.save_from_phone(base, name, data)
        log.info("Provisioning: %s phone %s (%s) sent its own settings (%s, %d bytes)", BRANDS[brand].name,
                 pretty(m.group(1)), ip, name, len(data))
        return 201, b"Created", plain

    def bundle_files(self, cfgs: dict[str, dict], site: str, phone: str, box_ip: str,
                     base: Path | None) -> tuple[str, dict[str, str]]:
        """Download config: (brand, {file name: text}) of what a phone downloads from AthanBox now. A phone that
        hasn't asked yet: Yealink if it's a cordless base, else both brands' files (in yealink/ and polycom/)."""
        shared = settings(next(iter(cfgs.values())))
        host_header = f"{shared['host'] or box_ip}:{shared['port']}"
        key = settings(cfgs[site])["key"]
        last = self.seen.get(f"{site}/{phone}") or {}
        agent = {"Yealink": f"Yealink SIP-{last.get('model')} ", "Polycom": f"PolycomVVX-VVX_{last.get('model', '').split(' ')[-1]}-UA"}.get(
            last.get("brand", ""), "") if last.get("model") else ""
        cordless = any(str(a.get("handset") or "").isdigit() for a in phones(cfgs[site]).get(phone, []))
        brand = last.get("brand") or ("Yealink" if cordless else "")
        out: dict[str, str] = {}
        for b in ([BRANDS[brand.lower()]] if brand else [Yealink, Polycom]):
            names = (["y000000000000.cfg", f"{phone}.cfg"] if b is Yealink else
                     [f"{phone}.cfg", f"{phone}-athanbox.cfg", f"{phone}-custom.cfg", "athanbox-custom.cfg",
                      "athanbox-common.cfg", f"{phone}-directory.xml"])
            for n in names:
                code, body, _ = self.file(cfgs, site, b, n, "", host_header, box_ip, agent,
                                          f"{PREFIX}{key}/{b.name.lower()}/", base)
                if code == 200:
                    out[n if brand else f"{b.name.lower()}/{n}"] = body.decode("utf-8")
        return brand, out


def _host_from(raw: str) -> str:
    """The name or address in a Host header, if it is one a phone can use as its SIP server."""
    raw = (raw or "").strip()
    host = raw[1:raw.index("]")] if raw.startswith("[") and "]" in raw else raw.rsplit(":", 1)[0] if raw.count(":") == 1 else raw
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        return host if _HOST.match(host) else ""


PROVISIONER = Provisioner()

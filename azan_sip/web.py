"""The azan-sip service with its built-in control panel (served on http://127.0.0.1:8765).

Runs the scheduler in the background and serves a local web page to manage everything:
location, calculation, audio, phones, tests and logs. Only reachable from this computer.

Box mode (`azan-sip run --box`, used on AthanBox): the panel is also reachable from the
network (port 8765 and port 80, e.g. http://azan.local) and changing anything needs AthanBox's
password. Viewing the prayer times does not.
"""
from __future__ import annotations

import base64
import binascii
import collections
import copy
import html
import http.cookies
import ipaddress
import json
import logging
import logging.handlers
import os
import re
import shutil
import socket
import sys
import threading
import time
import tomllib
import urllib.request
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__, cameras, crypto, gold, hijri, holidays, hostvol, kids, live, look, phoneconfigs, provision, quranline, ramadan, rtp, screens, security, sip, sipserver, sites, tomlw, updater, wallpaper
from .auth import COOKIE, SESSION_SECONDS, Auth, LoginError
from .env import app_dir
from .sipreg import Registration, RegistrationManager
from .app import ADHAN_PRAYERS, AzanApp, Clip, Shared, build_targets, load_config
from .praytimes import METHODS, PRAYERS, SHAFAQ, get_zone

log = logging.getLogger("azan-sip")

DEFAULT_PORT = 8765
# The version shown in the panel: AthanBox's own (BOX_CHANGELOG.md), or the desktop app's without it.
VERSION = updater.box_version() or __version__


def page(name: str) -> bytes:
    """A page from static/, with its own scripts and styles marked with this version (static/box.js?v=0.22.3).
    Browsers keep static files for a day, so without it a screen could go on using a script from before an
    update next to the new page (an iPad on iOS 12 then stayed on the starting screen)."""
    body = (STATIC / name).read_bytes()
    return re.sub(rb'((?:src|href)="static/[^"?]+)"', lambda m: m.group(1) + b"?v=" + VERSION.encode() + b'"', body)
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".wma", ".mp4"}
STATIC = Path(__file__).with_name("static")
STATIC_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".woff2": "font/woff2", ".svg": "image/svg+xml", ".png": "image/png"}
PAGES = {"/setup": "setup.html", "/display": "display.html", "/sites": "sites.html"}
SITE_PATH = re.compile(r"^/s/([a-z][a-z0-9]{1,11})(/.*)?$")   # Group: /s/<code>/ is that site's control panel
# Things the whole server shares, so they are changed from the first site only
SERVER_ONLY = ("/api/password", "/api/factory-reset", "/api/setup", "/api/update", "/api/quit", "/api/security",
               "/api/sites", "/sites")
USB_ROOTS = ("/media", "/run/media")  # where Debian mounts USB sticks

# The TV app's own routes. From other devices these follow "Let TV screens connect" only, so switching
# it off disconnects every TV screen. (The prayer-times screen itself stays open to everyone, as before.)
TV_PATHS = {"/tv", "/tv.webmanifest", "/api/tv", "/api/tv/star", "/apk"}
TV_PREFIXES = ("/tv/sound/", "/icons/")

# Added to the display when it is opened as the TV app (/tv): what an iPad needs to add it to the
# Home Screen as a full-screen app with its own icon. Addresses are relative, so a site's own TV page
# (/s/wcp/tv) installs as that site's app.
TV_HEAD = b"""<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover">
<link rel="manifest" href="tv.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Azan TV">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#0e4a40">
<link rel="apple-touch-icon" href="icons/tv-180.png">"""
# The Android TV app (android/, built by each release). AthanBox's Docker image carries a copy
# (static/AzanTV.apk); otherwise it comes from the copy attached to AthanBox's latest release.
APK_FILE = STATIC / "AzanTV.apk"
# The newest AthanBox Client on GitHub, for the Screen updates card (shared by every site on the server)
_CLIENT_LATEST: dict = {"lock": threading.Lock(), "at": 0.0, "version": None, "error": None}
APK_URL = "https://github.com/Fudgeamin99/AthanBox/releases/latest/download/AzanTV.apk"
TV_MANIFEST = {"name": "Azan SIP TV", "short_name": "Azan TV", "start_url": "tv", "scope": "tv",
               "display": "fullscreen", "orientation": "landscape", "background_color": "#0e4a40",
               "theme_color": "#0e4a40", "description": "Prayer times and the azan on a TV",
               "icons": [{"src": "icons/tv-192.png", "sizes": "192x192", "type": "image/png"},
                         {"src": "icons/tv-512.png", "sizes": "512x512", "type": "image/png"}]}

DEFAULT_CONFIG = {
    "general": {"configured": False, "scheduler_enabled": True, "port": DEFAULT_PORT},
    "location": {"name": "London, United Kingdom", "latitude": 51.5074, "longitude": -0.1278,
                 "timezone": "local", "elevation": 0},
    "calculation": {"method": "MWL", "asr": "standard", "high_latitude": "angle"},
    "offsets": {p: 0 for p in ADHAN_PRAYERS},
    "prayers": {"enabled": list(ADHAN_PRAYERS), "reminder_minutes": 0, "skip_days": []},
    "audio": {"azan": "tone", "volume_db": 0, "lead_in_ms": 400},
    "network": {"local_ip": "", "multicast_ttl": 4},
    # Makkah live stream (empty = Saudi Quran TV). direct: screens fetch it themselves; fallback: when a screen
    # can't, it goes through AthanBox (off: AthanBox never relays it, so it uses no data for it)
    "live": {"url": "", "direct": True, "fallback": True},
    "targets": [{"name": "All phones (multicast)", "type": "multicast", "address": "224.5.6.20:10008",
                 "codec": "PCMU", "enabled": True}],
}


TIMETABLE_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ramadan {year} timetable</title>
<style>
@page{{size:A4;margin:12mm}}
*{{box-sizing:border-box}}
body{{margin:0;background:#e9e5dc;color:#1d2622;font-family:"Segoe UI",system-ui,-apple-system,sans-serif}}
.sheet{{width:210mm;min-height:297mm;margin:16px auto;padding:12mm 13mm;background:#fff;box-shadow:0 2px 16px rgba(0,0,0,.12);display:flex;flex-direction:column}}
.head{{display:flex;justify-content:space-between;gap:20px;align-items:flex-start}}
h1{{margin:0;font-size:30px;letter-spacing:-.4px}} h1 span{{font-family:"Noto Naskh Arabic","Traditional Arabic","Segoe UI",serif;color:#146356;font-size:24px;margin-left:12px}}
.sub{{margin-top:6px;font-weight:600}} .small{{font-size:12.5px;color:#4f5a55;margin-top:2px}}
.masjid{{text-align:right;font-weight:700;font-size:16px}}
table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px;font-variant-numeric:tabular-nums}}
th{{background:#1d2622;color:#fff;font-size:12px;padding:7px 8px;text-align:right}} th:nth-child(-n+2){{text-align:left}}
th.k{{background:#146356}}
td{{padding:4px 8px;border-bottom:1px solid #ddd6c6;text-align:right}} td:nth-child(-n+2){{text-align:left}}
td.n{{font-weight:700}} td.k{{font-weight:800;background:rgba(20,99,86,.08)}}
tr:nth-child(even) td{{background-color:#faf8f3}} tr:nth-child(even) td.k{{background:rgba(20,99,86,.11)}}
tr.ten td{{background-color:#f3ecd9}} tr.ten td.k{{background:#eadfbf}}
.legend{{margin-top:10px;font-size:12px;color:#4f5a55;display:flex;gap:20px;flex-wrap:wrap}}
.legend i{{display:inline-block;width:14px;height:10px;background:#f3ecd9;border:1px solid #ddd6c6;margin-right:6px;vertical-align:-1px}}
.foot{{margin-top:auto;padding-top:10px;border-top:1px solid #ddd6c6;font-size:12px;color:#4f5a55;display:flex;justify-content:space-between;gap:16px}}
.bar{{width:210mm;margin:16px auto 0;display:flex;justify-content:flex-end;gap:10px}}
.bar button{{font:inherit;font-weight:600;padding:9px 16px;border-radius:10px;border:1px solid #146356;background:#146356;color:#fff;cursor:pointer}}
@media print{{body{{background:#fff}} .bar{{display:none}} .sheet{{margin:0;box-shadow:none;width:auto;min-height:0;padding:0}}
  th,td.k,tr.ten td{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
@media (max-width:820px){{.sheet,.bar{{width:auto;margin:10px}} .sheet{{min-height:0;padding:16px}} table{{font-size:12px}} td,th{{padding:4px 5px}}}}
</style></head><body>
<div class="bar"><button onclick="window.print()">Print</button></div>
<div class="sheet">
  <div class="head"><div>
    <h1>Ramadan {year}<span lang="ar">رمضان {arabic_year}</span></h1>
    <div class="sub">{span}{loc}</div>
    <div class="small">{method} · Sehri ends {mins} minutes before Fajr{isha_note}</div></div>
    <div class="masjid" style="{title_style}">{title}</div></div>
  <table><thead><tr><th>Ramadan</th><th>Date</th><th class="k">Sehri ends</th><th>Fajr</th><th>Sunrise</th><th>Dhuhr</th><th>Asr</th><th class="k">Iftar</th><th>Isha</th></tr></thead>
  <tbody>
{rows}
  </tbody></table>
  <div class="legend"><span><i></i>Last ten nights</span><span><b>Fri</b> in bold: Jumu'ah</span><span>Taraweeh every night after Isha</span></div>
  <div class="foot"><span>{note}</span><span>Printed from AthanBox</span></div>
</div></body></html>"""


# ------------------------------------------------------------------ logging
class RingHandler(logging.Handler):
    def __init__(self, n=3000):   # every site's lines; each control panel shows its own
        super().__init__()
        self.lines: collections.deque = collections.deque(maxlen=n)
        self.counter = 0

    def emit(self, record):
        try:
            self.counter += 1
            self.lines.append({"id": self.counter, "t": time.strftime("%Y-%m-%d %H:%M:%S",
                                                                      time.localtime(record.created)),
                               "level": record.levelname, "msg": record.getMessage(),
                               "site": sites.current() or sites.MAIN})
        except Exception:  # never let logging break the app
            pass


RING = RingHandler()


def setup_logging(base: Path, verbose: bool = False):
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    for h in list(root.handlers):
        root.removeHandler(h)
    RING.setLevel(logging.INFO)
    root.addHandler(RING)
    try:
        fh = logging.handlers.RotatingFileHandler(base / "azan.log", maxBytes=1_000_000, backupCount=3,
                                                  encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError:
        pass
    if sys.stderr:
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        root.addHandler(sh)


# ------------------------------------------------------------------ helpers
def local_ips() -> list[str]:
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    ips.add(rtp.local_ip_for())
    return sorted(ip for ip in ips if not ip.startswith("127."))



def _ip_of(text: str) -> str:
    """The IP address in "1.2.3.4", "1.2.3.4:5060", "[2001:db8::1]:5060" or a SIP URI such as sip:101@1.2.3.4:5060;transport=udp,
    or "" when there isn't one (a host name, say)."""
    t = re.sub(r"^sips?:", "", str(text or "").strip().strip("<>")).split(";", 1)[0].split("?", 1)[0]
    t = t.rsplit("@", 1)[-1]
    if t.startswith("["):
        t = t[1:t.find("]")] if "]" in t else t[1:]
    elif t.count(":") == 1:
        t = t.split(":", 1)[0]
    try:
        return str(ipaddress.ip_address(t.removeprefix("::ffff:")))
    except ValueError:
        return ""


def _is_public(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_unspecified)


def phone_addresses(mac: str, signins: list[dict], fetched_from: str = "") -> tuple[str, str]:
    """A phone's local IP (its own address on its network) and public IP (the address it reaches AthanBox from
    when it's on another network, through that network's router), for the Phones list. Either is "" when not known.
    From its SIP sign-in when it has one: the Contact it signs in with carries its own address, and the REGISTER
    comes from its router's. Otherwise from the address it last downloaded its settings from. A phone on AthanBox's
    own network has no public IP of its own here: its address is local."""
    m = re.sub(r"[^0-9a-f]", "", str(mac).lower())
    fetched = _ip_of(fetched_from)
    pick = next((s for s in signins if m and m in re.sub(r"[^0-9a-f]", "", str(s.get("device") or "").lower())), None) \
        or next((s for s in signins if fetched and _ip_of(s.get("from", "")) == fetched), None) \
        or (signins[0] if signins else None)
    local = public = ""
    for ip, own in ((_ip_of(pick.get("contact", "")), True), (_ip_of(pick.get("from", "")), False)) if pick else ():
        if not ip:
            continue
        if not _is_public(ip):
            local = local or ip
        elif not own:
            public = public or ip
    if fetched:   # the download adds what the sign-in didn't say
        if not _is_public(fetched):
            local = local or fetched
        elif not pick:
            public = fetched
    return local, public


def own_signins(phones: dict[str, list[str]], signed: dict[str, list[dict]], seen: dict[str, dict]) -> dict[tuple[str, str], list[dict]]:
    """(phone MAC, extension) -> the sign-ins that are that phone's own, for the Phones list. `phones`: MAC -> its
    extensions (lower case); `signed`: extension -> its sign-ins; `seen`: MAC -> the phone's last download.
    An extension on one phone: all its sign-ins. An extension shared by several phones: each sign-in goes to one
    phone at most: the one whose MAC address is in its User-Agent (Yealink), else one that downloaded its settings
    from the address the sign-in comes from, with the brand the sign-in names. A phone that never downloaded its
    settings, and isn't named by a sign-in, gets none of a shared extension's sign-ins."""
    on: dict[str, list[str]] = {}
    for m, users in phones.items():
        for u in users:
            on.setdefault(u, []).append(m)
    out: dict[tuple[str, str], list[dict]] = {}
    for u, macs in on.items():
        ins = signed.get(u, [])
        if len(macs) == 1:
            out[(macs[0], u)] = list(ins)
            continue
        pairs = []
        for i, b in enumerate(ins):
            ua = str(b.get("device") or "")
            hexua = re.sub(r"[^0-9a-f]", "", ua.lower())
            named = [m for m in macs if m in hexua]
            for m in macs:
                if named:
                    score = 10 if m in named else 0
                else:
                    last = seen.get(m) or {}
                    fetched = _ip_of(last.get("ip", ""))
                    if not fetched or _ip_of(b.get("from", "")) != fetched:
                        continue
                    score = 2 + (1 if last.get("brand") and last["brand"].lower() in ua.lower() else 0) \
                        - (1 if last.get("brand") and ua and last["brand"].lower() not in ua.lower() else 0)
                if score > 0:
                    pairs.append((-score, -(seen.get(m) or {}).get("at", 0), i, m))
        used, took = set(), set()
        for _s, _at, i, m in sorted(pairs):
            if i in used or m in took:
                continue
            used.add(i)
            took.add(m)
            out.setdefault((m, u), []).append(ins[i])
        # Sign-ins nothing ties to a phone (the phones are behind one router, or haven't fetched since AthanBox
        # started): to the phones that fetched their settings, newest first; and when there are as many sign-ins
        # as phones left, every phone left is signed in, whichever sign-in is whose
        left = [i for i in range(len(ins)) if i not in used and not any(m in re.sub(r"[^0-9a-f]", "", str(ins[i].get("device") or "").lower()) for m in macs)]
        rest = [m for m in macs if m not in took]
        fetched = sorted((m for m in rest if seen.get(m)), key=lambda m: -(seen[m].get("at") or 0))
        order = rest if len(left) >= len(rest) else fetched
        for i, m in zip(left, order):
            out.setdefault((m, u), []).append(ins[i])
    return out


def box_ip() -> str:
    """The address phones and PCs reach this AthanBox on (the one with the default route)."""
    ip = rtp.local_ip_for()
    return ip if not ip.startswith("127.") else (local_ips() or ["127.0.0.1"])[0]


def qr_svg(text: str) -> bytes:
    from .qrcodegen import QrCode
    qr = QrCode.encode_text(text, QrCode.Ecc.MEDIUM)
    n, b = qr.get_size(), 2
    d = "".join(f"M{x + b},{y + b}h1v1h-1z" for y in range(n) for x in range(n) if qr.get_module(x, y))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n + 2 * b} {n + 2 * b}" '
            f'shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/>'
            f'<path d="{d}" fill="#1d2622"/></svg>').encode()


def find_usb_audio(roots=USB_ROOTS, max_depth: int = 4, limit: int = 20) -> list[Path]:
    """Audio files on mounted USB sticks, leaving out hidden folders and files over 100 MB."""
    found: list[Path] = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        base_depth = root.rstrip("/").count("/")
        for folder, dirs, files in os.walk(root):
            depth = folder.rstrip("/").count("/") - base_depth
            dirs[:] = sorted(d for d in dirs if not d.startswith(".")) if depth < max_depth else []
            for f in sorted(files):
                path = Path(folder) / f
                if not f.startswith(".") and path.suffix.lower() in AUDIO_EXT:
                    try:
                        if 0 < path.stat().st_size <= 100_000_000:
                            found.append(path)
                    except OSError:
                        pass
                if len(found) >= limit:
                    return found
    return found


def deep_merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def clean_config(cfg: dict) -> dict:
    """Drop empty optional values so the TOML stays tidy."""
    out = {}
    for k, v in cfg.items():
        if isinstance(v, dict):
            out[k] = {kk: vv for kk, vv in v.items() if vv is not None and vv != ""
                      or kk in ("local_ip", "timezone")}
        elif isinstance(v, list):
            out[k] = [{kk: vv for kk, vv in t.items() if vv is not None and vv != ""} if isinstance(t, dict)
                      else t for t in v]
        else:
            out[k] = v
    return out


def write_config(path: Path, cfg: dict):
    text = tomlw.dumps(clean_config(cfg))
    tomllib.loads(text)  # round-trip check before replacing the file
    if path.exists():
        shutil.copyfile(path, path.with_suffix(".toml.bak"))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def message_box(text: str, title: str = "AthanBox"):
    if sys.stderr:
        print(text, file=sys.stderr)


# Azan recordings that come with AthanBox (azan_sip/sounds). Each is copied into audio/ once, so it can
# be picked on the Azan sound page; one the owner removes afterwards isn't added back.
SOUNDS = Path(__file__).with_name("sounds")


def add_bundled_sounds(audio_dir: Path) -> None:
    try:
        bundled = sorted(p for p in SOUNDS.glob("*") if p.suffix.lower() in AUDIO_EXT)
        if not bundled:
            return
        audio_dir.mkdir(parents=True, exist_ok=True)
        note = audio_dir / ".bundled.json"
        try:
            offered = set(json.loads(note.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            offered = set()
        added = []
        for src in bundled:
            if src.name in offered:
                continue
            if not (audio_dir / src.name).exists():
                shutil.copyfile(src, audio_dir / src.name)
                added.append(src.name)
            offered.add(src.name)
        note.write_text(json.dumps(sorted(offered)), encoding="utf-8")
        if added:
            log.info("Added %d azan recording(s) that come with AthanBox: %s", len(added), ", ".join(added))
    except OSError as exc:
        log.warning("Couldn't add the azan recordings that come with AthanBox: %s", exc)


# ------------------------------------------------------------------ service
class Service:
    """One site's control panel and scheduler. The first site (root None) also runs what the whole server
    shares: the password, updates, security, phones signing in, Quran by phone and the other sites."""

    def __init__(self, config_path: Path, root: "Service | None" = None, code: str = sites.MAIN):
        self.root = root
        self.code = code
        self.sites: sites.Sites | None = None   # the first site only
        self.config_path = Path(config_path).resolve()
        self.base = self.config_path.parent
        self.audio_dir = self.base / "audio"
        add_bundled_sounds(self.audio_dir)
        self.lock = threading.RLock()
        self.app: AzanApp | None = None
        self.thread: threading.Thread | None = None
        self.error: str | None = None
        self.cfg: dict = {}
        self.server: ThreadingHTTPServer | None = root.server if root else None
        self.shared = Shared()
        self.regs = RegistrationManager()
        self.update_info: dict | None = None
        self.update_lock = threading.Lock()
        self.restarting = False
        self.started = time.time()
        self.box = root.box if root else False
        self.auth = root.auth if root else Auth(self.base / "auth")   # one password for the whole server
        self.extra_servers: list[ThreadingHTTPServer] = root.extra_servers if root else []
        self.wizard = {"rev": 0, "state": None, "driver": ""}  # first-time setup, shared by the screen and phones
        self.live = live.LiveRelay(lambda: self.live_url)
        self.crypto = crypto.Prices()   # the Crypto view on the prayer-times screen
        self.gold = gold.Gold()   # the Gold view on the prayer-times screen
        self.cams = cameras.Relay()     # Reolink cameras on the prayer-times screen
        self.bells = cameras.Doorbells(self.doorbell)   # and the doorbells among them
        self.cam_event: dict | None = None   # the last doorbell press, for screens to show the camera
        self.tvs = screens.Screens()       # TV screens that play the azan (the TV app)
        self.sounds = screens.Sounds()
        self.shared.screens_listening = self.tvs.listening
        self.stars = kids.Stars(self.base / "kids.json")   # kids mode: "Did you pray?" stars, per screen
        self._tv_next = (0.0, None, None)
        self.security: security.Security | None = root.security if root else None   # the Security page (box mode only)
        self.provision_server: ThreadingHTTPServer | None = None   # remote provisioning's own port (box mode)
        self.provision_error = ""
        self.load()

    # -- config
    def load(self):
        if not self.config_path.exists():
            log.info("No config yet - creating %s with default settings", self.config_path.name)
            self.write(DEFAULT_CONFIG)
            cfg = copy.deepcopy(DEFAULT_CONFIG)
        else:
            cfg = load_config(self.config_path)
            cfg.setdefault("general", {}).setdefault("configured", True)
        try:
            self.apply(cfg, save=False)
        except Exception as exc:  # keep the panel usable so the user can fix it
            self.error = f"Settings problem: {exc}"
            self.cfg = cfg
            log.error(self.error)

    def write(self, cfg: dict):
        write_config(self.config_path, cfg)

    def apply(self, cfg: dict, save: bool = True):
        live.check_url((cfg.get("live") or {}).get("url", ""))   # raises with a friendly message
        if "crypto" in cfg:
            cfg["crypto"] = crypto.clean(cfg["crypto"])
        if "gold" in cfg:
            cfg["gold"] = gold.clean(cfg["gold"])
        if "calendar" in cfg:
            cfg["calendar"] = holidays.clean(cfg["calendar"])
        if "cameras" in cfg:
            cfg["cameras"] = cameras.clean(cfg["cameras"])
        if "quran_line" in cfg:
            cfg["quran_line"] = quranline.clean(cfg["quran_line"])
        look.check(cfg)
        kids.check(cfg)
        ramadan.check(cfg.get("ramadan"))
        sipserver.check_targets(cfg.get("targets", []))
        sipserver.MANAGER.check_site(cfg, self.code)
        provision.check(cfg)
        with self.lock:
            app = AzanApp(self.config_path, cfg, require_targets=False, shared=self.shared)  # raises if invalid
            if save:
                self.write(cfg)
            self._stop_scheduler(halt_audio=False)  # an azan that is playing carries on
            for x in app.targets:   # desk phones and phone systems: this site's own
                if isinstance(x, sipserver.ServerTarget):
                    x.site = self.code
            self.app, self.cfg, self.error = app, cfg, None
            self.regs.sync(cfg)  # stay registered on the phone system (shows as Idle)
            self.cams.sync(cfg.get("cameras"))
            self.bells.sync(cfg.get("cameras"))
            g = cfg.get("general", {})
            quranline.line(self.code).configure(cfg.get("quran_line"), self.audio_dir, lambda: self.live_url)  # Quran by phone
            # phones and phone systems that sign in to AthanBox (one server for every site)
            sipserver.MANAGER.sync(cfg, self.base if self.primary else None, self.code)
            if self.primary:
                self._host_volume(g.get("tv_volume", 100))
                sip.TRACE = bool(g.get("call_trace"))
            if g.get("scheduler_enabled", True) and g.get("configured", True):
                self.thread = threading.Thread(target=app.run_forever, name=f"scheduler-{self.code}", daemon=True)
                self.thread.start()
        if self.box:
            self._prov_root._sync_provision_server(self)   # a site switching provisioning on opens the shared port

    def log_lines(self) -> list[dict]:
        """This site's activity log (the first site also gets what the whole server does)."""
        return [x for x in list(RING.lines) if x.get("site", sites.MAIN) == self.code]

    @property
    def primary(self) -> bool:
        """The first site, which also runs what the whole server shares."""
        return self.root is None

    # -- sites (sites.py): Enterprise is one site, Group is many
    def make_site(self, code: str, folder: Path, cfg: dict | None) -> "Service":
        if cfg is not None:
            write_config(folder / "config.toml", cfg)
        return Service(folder / "config.toml", root=self, code=code)

    def first_settings(self, name: str, tz: str) -> dict:
        """A new site starts with the first site's settings, without its phones."""
        if tz:
            import zoneinfo
            if tz not in zoneinfo.available_timezones():
                raise sites.SiteError(f"{tz} isn't a time zone AthanBox knows")
        cfg = copy.deepcopy(self.cfg)
        for key in ("targets", "quran_line", "provisioning"):
            cfg.pop(key, None)
        cfg.setdefault("general", {})["configured"] = True
        if tz:
            cfg.setdefault("location", {})["timezone"] = tz
        return cfg

    def summary(self) -> dict:
        """How the site is doing, for the Sites page."""
        with self.lock:
            app, cfg = self.app, self.cfg
            regs = self.regs.info()
            out = {"error": self.error, "timezone": (cfg.get("location") or {}).get("timezone") or "local",
                   "location": (cfg.get("location") or {}).get("name") or "",
                   "phones": len(app.targets) if app else 0,
                   "registered": sum(r["status"] == "registered" for r in regs), "lines": len(regs),
                   "screens": len(self.tvs.info()), "playing": app.now_playing if app else None,
                   "next": None, "warnings": []}
            if app:
                out["next"] = self.next_info(app, "azan")
                out["warnings"] = self.warnings(app)
                out["timezone"] = app.times.tz_name
        return out

    # -- remote provisioning (provision.py): desk phones download their AthanBox line. Each site has its own
    # link (key), phones and allowed addresses; the port and the public address are the whole server's (first site).
    @property
    def _prov_root(self) -> "Service":
        return self.root or self

    def prov_sites(self, also: "Service | None" = None) -> dict[str, dict]:
        """Every site's settings (code -> config), for the provisioning links: the first site's first."""
        root = self._prov_root
        out = {root.code: root.cfg}
        for svc in (root.sites.all_services() if root.sites else []) + ([also] if also else []):
            out[svc.code] = svc.cfg
        return out

    def prov_dirs(self) -> dict[str, Path]:
        """Every site's folder (code -> where its config.toml is), for the phone configs (phoneconfigs.py)."""
        root = self._prov_root
        out = {root.code: root.base}
        for svc in (root.sites.all_services() if root.sites else []):
            out[svc.code] = svc.base
        return out

    def _sync_provision_server(self, changed: "Service | None" = None):
        """Remote provisioning's own port, open while any site has it on, so a router can forward just that port.
        `changed`: a site whose settings just changed (it may not be on the list of sites yet, while it starts)."""
        with PROV_PORT_LOCK:
            s = provision.settings(self.cfg)
            old = self.provision_server
            on = any(provision.settings(c)["enabled"] for c in self.prov_sites(changed).values())
            want = s["port"] if on else None
            self._sync_provision_port(old, want)

    def _sync_provision_port(self, old, want):
        if old and old.server_address[1] == want:
            return
        if old:
            old.shutdown()
            old.server_close()
            self.provision_server = None
        self.provision_error = ""
        if want is None:
            return
        try:
            srv = PanelServer(("0.0.0.0", want), ProvisionHandler)
        except OSError as exc:
            self.provision_error = f"Port {want} is used by another program, so choose another provisioning port ({exc.strerror or exc})"
            log.warning("Remote provisioning: %s", self.provision_error)
            return
        self.provision_server = srv
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.5}, name=f"provision-{want}",
                         daemon=True).start()
        log.info("Remote provisioning: phones can download their settings on port %d", want)

    def provisioning(self, page_host: str = "") -> dict:
        """The Phones page's remote provisioning card."""
        root = self._prov_root
        shared = provision.settings(root.cfg)
        s = {**provision.settings(self.cfg), "port": shared["port"], "host": shared["host"]}
        links = []
        if s["key"]:
            ip = box_ip()
            for brand, info in provision.BRANDS.items():   # each brand asks for its own files, so has its own link
                path = f"{provision.PREFIX}{s['key']}/{brand}/"
                if s["host"]:
                    links.append({"label": "From anywhere", "brand": info.name, "url": f"http://{s['host']}:{s['port']}{path}"})
                links.append({"label": "On AthanBox's network", "brand": info.name, "url": f"http://{ip}:{s['port']}{path}"})
        signed = {}
        info = sipserver.MANAGER.info(self.code)
        for acct in (info or {}).get("accounts", []):
            signed[acct["username"].lower()] = acct.get("signins", [])
        seen = {x["key"]: x for x in provision.PROVISIONER.recent(200, self.code)}
        phones = []
        listed = provision.phones(self.cfg)
        user = lambda a: str(a.get("username", "")).lower()  # noqa: E731
        mine = own_signins({m: [user(a) for a in accts] for m, accts in listed.items()}, signed,
                           {m: {**x, "at": time.time() - x.get("ago", 0)} for m, x in seen.items()})
        for m, accts in listed.items():
            lines = {a.get("username"): n for n, a, _ in provision.lines_for(self.cfg, m)}
            last = seen.get(m, {})
            local_ip, public_ip = phone_addresses(m, [s for a in accts for s in mine.get((m, user(a)), [])],
                                                  last.get("ip", ""))
            phones.append({"mac": provision.pretty(m), "key": m, "fetched": last.get("ago"), "ip": last.get("ip", ""),
                           "local_ip": local_ip, "public_ip": public_ip,
                           "model": last.get("model", ""), "brand": last.get("brand", ""), "name": next((a["phone"] for a in accts if a.get("phone")), ""),
                           "label": provision.phone_name(accts),
                           "cordless": any(str(a.get("handset") or "").isdigit() for a in accts),
                           "keep": next((a.get("keep_lines") for a in accts if a.get("keep_lines")), []),
                           "wallpaper": self._own_wallpaper(m),
                           "config": {"uploaded": phoneconfigs.uploaded(self.base, m),
                                      "from_phone": phoneconfigs.from_phone(self.base, m)},
                           "lines": [{"username": a.get("username"), "name": a.get("name", ""),
                                      "line": lines.get(a.get("username")),
                                      "handset": a.get("handset"),
                                      "signed_in": bool(mine.get((m, user(a))))}
                                     for a in sorted(accts, key=lambda a: lines.get(a.get("username")) or 99)]})
        recent = [{**x, **dict(zip(("local_ip", "public_ip"), phone_addresses(x["key"], [], x.get("ip", ""))))}
                  for x in provision.PROVISIONER.recent(site=self.code)]
        return {**s, "links": links, "running": bool(root.provision_server), "error": root.provision_error,
                "recent": recent, "ip": box_ip(), "phones": phones,
                "configs": {b: phoneconfigs.uploaded(self.base, f"all-{b}") for b in phoneconfigs.BRANDS},
                "own_wallpaper": self._own_wallpaper(),
                "shared": not self.primary}   # a site's port and public address are set in the first site

    def _own_wallpaper(self, phone: str = "") -> dict | None:
        own = wallpaper.current(self.base, phone)
        return own and {"id": own["id"], "name": own["name"], "fit": own["fit"], "ago": max(0, int(time.time() - own["at"]))}

    def set_wallpaper(self, req: dict) -> dict:
        """Phone wallpaper › Choose a picture: the picture at each screen size, made by the control panel."""
        images = req.get("images") if isinstance(req.get("images"), dict) else {}
        raw = {}
        for size in wallpaper.SIZES:
            try:
                raw[size] = base64.b64decode(str(images.get(size) or "").split(",")[-1], validate=True)
            except (ValueError, binascii.Error):
                raise ValueError("That picture didn't arrive whole. Choose it again") from None
        phone = self._wallpaper_phone(req.get("mac"))
        info = wallpaper.save(self.base, raw, str(req.get("name") or ""), str(req.get("fit") or "fill"), phone)
        log.info("Remote provisioning: the wallpaper of %s is now %s (%s)", f"phone {provision.pretty(phone)}" if phone else "every phone",
                 info["name"] or "a picture of your own", info["id"])
        return self.provisioning()

    def _wallpaper_phone(self, raw) -> str:
        """A phone's own wallpaper: its MAC address, if it's on the list ("" for every phone's)."""
        if not raw:
            return ""
        m = provision.mac(str(raw))
        if m not in provision.phones(self.cfg):
            raise ValueError("Add the phone to the list first, then choose its wallpaper")
        return m

    def reset_wallpaper(self, req: dict | None = None) -> dict:
        """Phone wallpaper › Back to AthanBox's wallpaper, or (mac) a phone back to the wallpaper for every phone."""
        phone = provision.mac(str((req or {}).get("mac") or ""))
        if wallpaper.remove(self.base, phone):
            log.info("Remote provisioning: %s", f"phone {provision.pretty(phone)} has the wallpaper for every phone again"
                     if phone else "the phones' wallpaper is back to AthanBox's own")
        return self.provisioning()

    def wallpaper_preview(self, size: str, phone: str = "") -> bytes:
        """What the phones (or one phone) show now at one screen size, for the control panel."""
        size = size if size in wallpaper.SIZES else "480x272"
        phone = provision.mac(phone) if phone else ""
        where = phone if wallpaper.current(self.base, phone) else "" if wallpaper.current(self.base) else None
        f = (wallpaper.folder(self.base, where) / f"{size}.jpg" if where is not None
             else provision.WALLPAPERS / f"athanbox-wallpaper-{size}.jpg")
        return f.read_bytes()

    def add_provision_phone(self, req: dict) -> dict:
        """Remote provisioning: add a phone in one step (its MAC address, a name and how many lines)."""
        cfg = copy.deepcopy(self.cfg)
        try:
            n, first = int(req.get("lines") or 1), int(req.get("line") or 0)
        except (TypeError, ValueError):
            raise ValueError("Lines must be a number") from None
        added = provision.add_phone(cfg, str(req.get("mac") or ""), str(req.get("name") or ""), n, first,
                                    bool(req.get("cordless")), req.get("keep") or "")
        self.apply(cfg, save=True)
        log.info("Remote provisioning: added phone %s with extension%s %s", added[0]["mac"], "s" if len(added) > 1 else "",
                 ", ".join(f"{a['username']} (line {a['line']}" + (f", handset {a['handset']})" if a.get("handset") else ")")
                           for a in added))
        return {**self.provisioning(), "added": added}

    def assign_provision_phone(self, req: dict) -> dict:
        """The Remote provisioning page's phone: save its name and which extension is on each line or handset,
        or take it off ("remove")."""
        cfg = copy.deepcopy(self.cfg)
        if req.get("remove"):
            n = provision.remove_phone(cfg, str(req.get("mac") or ""))
            phoneconfigs.forget(self.base, provision.mac(str(req.get("mac") or "")))
            self.apply(cfg, save=True)
            log.info("Remote provisioning: took phone %s off (%d extension%s kept)", req.get("mac"), n, "" if n == 1 else "s")
            return {**self.provisioning(), "added": []}
        rows = req.get("rows") if isinstance(req.get("rows"), list) else []
        added = provision.assign_phone(cfg, str(req.get("mac") or ""), str(req.get("name") or ""),
                                       bool(req.get("cordless")), req.get("keep") or "", rows,
                                       str(req.get("old_mac") or ""))
        self.apply(cfg, save=True)
        m = provision.mac(str(req.get("mac") or ""))
        log.info("Remote provisioning: phone %s now has %s", provision.pretty(m),
                 ", ".join(f"{a.get('username')} on line {n}" + (f" (handset {a['handset']})" if a.get("handset") else "")
                           for n, a, _ in provision.lines_for(cfg, m)) or "no extensions")
        return {**self.provisioning(), "added": added}

    def provision_now(self, req: dict) -> dict:
        """"Update now": ask signed-in phones to download their settings again (one phone, or all of them).
        "Reboot and update" (reboot: true) has them restart as they do it."""
        server = sipserver.MANAGER.server
        want = str(req.get("mac") or "")
        chosen = {m: accts for m, accts in provision.phones(self.cfg).items() if not want or m == provision.mac(want)}
        if not chosen:
            raise ValueError("No desk phone has a MAC address yet")
        active = server.active() if server and server.status == "running" else {}
        # one line per phone is enough: a phone (or DECT base) with three lines updates all of them at once
        login = lambda a: sipserver.login(self.code, a.get("username", "")).lower()  # noqa: E731
        signed = {m: next(u for u in map(login, accts) if u in active)
                  for m, accts in chosen.items() if any(login(a) in active for a in accts)}
        users = set(signed.values())
        reboot = bool(req.get("reboot"))
        polys = {m: u for m, u in signed.items() if reboot and provision.PROVISIONER.brand_of(m, self.code) == "Polycom"}
        for m in polys:   # Polycom has no "restart now" NOTIFY: its file says to restart on check-sync for a while
            provision.PROVISIONER.arm_restart(m)
        pick = None
        if want and any(len(provision.placements(a)) > 1 for t in self.cfg.get("targets", []) if t.get("type") == "phones"
                        for a in t.get("accounts", []) if login(a) in users):
            # an extension this phone shares with another: only this phone's sign-in, found by its MAC address in
            # its User-Agent (Yealink) or the address it downloaded its settings from
            m = provision.mac(want)
            ip = next((x["ip"] for x in provision.PROVISIONER.recent(200, self.code) if x["key"] == m), "")
            pick = lambda b: m in re.sub(r"[^0-9a-f]", "", (b.user_agent or "").lower()) or (ip and b.addr[0] == ip)  # noqa: E731
        results = server.check_sync(users, reboot=reboot, pick=pick) if users else []
        if polys and any(r["ok"] for r in results if r["username"].lower() in set(polys.values())):
            def again():   # once they've downloaded that (a few seconds), the next check-sync restarts them
                time.sleep(8)
                for m in polys:
                    provision.PROVISIONER.restart_sent(m)
                server.check_sync(set(polys.values()), reboot=True, pick=pick)
            threading.Thread(target=again, name="polycom-restart", daemon=True).start()
        if not results:
            raise ValueError("That phone isn't signed in to AthanBox, so it can't be asked. On the phone, press "
                             "Auto Provision Now (Settings → Auto Provision), or wait for its daily check")
        return {**self.provisioning(), "results": results}

    def phone_config_zip(self, phone_mac: str = "") -> tuple[str, bytes]:
        """Download config: (file name, zip) of one phone's config, or every phone's (no MAC address)."""
        want = provision.mac(phone_mac) if phone_mac else ""
        listed = provision.phones(self.cfg)
        if want and want not in listed:
            raise ValueError("That phone isn't on the Phones list any more")
        chosen = [want] if want else sorted(listed)
        if not chosen:
            raise ValueError("No phones yet")
        cfgs, base = self.prov_sites(), self.base
        out = []
        for m in chosen:
            brand, files = provision.PROVISIONER.bundle_files(cfgs, self.code, m, box_ip(), base)
            got = {}
            for b in phoneconfigs.BRANDS:
                for t in (m, f"all-{b}"):
                    text = phoneconfigs.uploaded_text(base, t, b)
                    if text and (not brand or brand.lower() == b):
                        got[f"{'this-phone' if t == m else 'every-' + b + '-phone'}.{b}.cfg"] = text
            phone_files = {x["file"]: phoneconfigs.read_from_phone(base, x["file"]) or b""
                           for x in phoneconfigs.from_phone(base, m)}
            label = re.sub(r"[^\w\-]+", "-", provision.phone_name(listed[m]) or "").strip("-")
            out.append({"folder": "-".join(x for x in (m, label) if x), "athanbox": files, "phone": phone_files,
                        "uploaded": got})
        stamp = time.strftime("%Y%m%d")
        name = f"athanbox-phone-{chosen[0]}-{stamp}.zip" if want else f"athanbox-phones-{stamp}.zip"
        log.info("Remote provisioning: downloaded the config of %s", provision.pretty(want) if want else f"{len(chosen)} phones")
        return name, phoneconfigs.bundle(out)

    def upload_phone_config(self, target: str, data: bytes, filename: str) -> dict:
        """Upload a config: for one phone (its MAC address), or every phone of a brand ("all", "all-yealink",
        "all-polycom"). The phone gets it with its settings, the next time it downloads them."""
        if target.startswith("all"):
            saved = phoneconfigs.save_upload(self.base, target, data, filename)
            who = f"every {saved['brand'].title()} phone"
        else:
            m = provision.mac(target)
            if m not in provision.phones(self.cfg):
                raise ValueError("Add the phone to the list first, then upload its config")
            want = provision.PROVISIONER.brand_of(m, self.code).lower()
            saved = phoneconfigs.save_upload(self.base, m, data, filename, want)
            who = f"phone {provision.pretty(m)}"
        log.info("Remote provisioning: uploaded a %s config (%s) for %s", saved["brand"].title(), saved["name"], who)
        return {**self.provisioning(), "uploaded": saved}

    def remove_phone_config(self, target: str) -> dict:
        t = target if target.startswith("all-") else provision.mac(target)
        if phoneconfigs.remove_upload(self.base, t):
            log.info("Remote provisioning: removed the uploaded config for %s",
                     f"every {t[4:].title()} phone" if t.startswith("all-") else f"phone {provision.pretty(t)}")
        return self.provisioning()

    # -- All sites › Find a phone: a phone by its MAC address (or name) on any site, and removing it from there
    def find_phones(self, q: str) -> list[dict]:
        text = str(q or "").strip().lower()
        hexq = re.sub(r"[\s:.\-]", "", text)
        if len(text) < 2:
            return []
        hexq = hexq if re.fullmatch(r"[0-9a-f]{2,12}", hexq) else ""
        reg, out = self._prov_root.sites, []
        for svc in (reg.all_services() if reg else [self._prov_root]):
            site = (reg.site(svc.code) if reg else None) or {}
            seen = {x["key"]: x for x in provision.PROVISIONER.recent(200, svc.code)}
            for m, accts in provision.phones(svc.cfg).items():
                name = provision.phone_name(accts)
                words = " ".join([name, *(f"{a.get('name', '')} {a.get('username', '')}" for a in accts)]).lower()
                if not ((hexq and hexq in m) or text in words):
                    continue
                lines = {a.get("username"): n for n, a, _ in provision.lines_for(svc.cfg, m)}
                out.append({"site": svc.code, "site_name": site.get("name") or svc.code, "main": svc.primary,
                            "mac": provision.pretty(m), "key": m, "name": name, "fetched": seen.get(m, {}).get("ago"),
                            "lines": [{"username": a.get("username"), "name": a.get("name", ""),
                                       "line": lines.get(a.get("username"))} for a in accts]})
        return sorted(out, key=lambda x: (x["mac"], x["site_name"]))[:100]

    def remove_phone_on(self, code: str, phone_mac: str, delete: bool) -> int:
        """Take a phone off a site's remote provisioning (its extensions stay), or remove it with its extensions."""
        reg = self._prov_root.sites
        svc = reg.get(code) if reg else (self._prov_root if code == sites.MAIN else None)
        if svc is None:
            raise ValueError("That site isn't on this server any more")
        cfg = copy.deepcopy(svc.cfg)
        n = (provision.delete_phone if delete else provision.remove_phone)(cfg, phone_mac)
        if not n:
            raise ValueError("That phone isn't on that site any more")
        svc.apply(cfg, save=True)
        phoneconfigs.forget(svc.base, provision.mac(phone_mac))
        m = provision.pretty(provision.mac(phone_mac))
        log.info("All sites: %s phone %s on site %s (%d extension%s %s)", "removed" if delete else "took off provisioning",
                 m, code, n, "" if n == 1 else "s", "removed" if delete else "kept")
        return n

    def set_provisioning(self, req: dict) -> dict:
        cfg = copy.deepcopy(self.cfg)
        p = cfg.setdefault("provisioning", {})
        # keys: the Quran by phone keys; wallpaper: the phones' wallpaper; sync: Yealink phones send back their settings
        for k in ("enabled", "keys", "wallpaper", "sync"):
            if k in req:
                p[k] = bool(req[k])
        if ("host" in req or "port" in req) and not self.primary:
            raise ValueError("The provisioning port and public address are the same for every site. "
                             "Change them in the first site's control panel")
        if "host" in req:
            p["host"] = re.sub(r"^https?://", "", str(req.get("host") or "").strip()).rstrip("/")
        if "port" in req:
            p["port"] = req.get("port")
        if "allow" in req:
            raw = req.get("allow")
            items = raw if isinstance(raw, list) else re.split(r"[\s,]+", str(raw or ""))
            p["allow"] = [security.fmt(security.parse(x)) for x in items if str(x).strip()]
        if req.get("new_key") or (p.get("enabled") and not p.get("key")):
            p["key"] = provision.new_key()
            if req.get("new_key"):
                log.info("Remote provisioning: new link made, the old one stops working")
        self.apply(cfg, save=True)
        log.info("Remote provisioning %s", "on" if p.get("enabled") else "off")
        return self.provisioning()

    def _host_volume(self, value):
        """The volume slider on the TV app page: set the computer's own volume (in the background)."""
        try:
            pct = max(0.0, min(100.0, float(value if value not in (None, "") else 100)))
        except (TypeError, ValueError):
            pct = 100.0
        if getattr(self, "_host_pct", None) == pct:
            return
        self._host_pct = pct

        def run():
            self.host_volume_set = hostvol.set_volume(pct)
        threading.Thread(target=run, name="host-volume", daemon=True).start()

    @property
    def live_url(self) -> str:
        return ((self.cfg.get("live") or {}).get("url") or "").strip() or live.DEFAULT_URL

    def live_screen(self) -> dict:
        """Where screens get Makkah live: through AthanBox, or (direct) from the stream itself, so AthanBox
        uses no data for it. The link is only shared with screens when they need it."""
        lv = self.cfg.get("live") or {}
        if lv.get("direct") is not False:   # on unless switched off
            return {"direct": True, "url": self.live_url, "fallback": lv.get("fallback") is not False}
        return {"direct": False}

    # -- Reolink cameras (cameras.py): a doorbell press shows the camera on the screens and rings the phones
    def doorbell(self, cam: dict, kind: str):
        """Called by a doorbell's watcher: its button was pressed, or (kind "person") it saw someone."""
        sites.set_current(self.code)   # its log lines go to this site's activity log
        name = cam.get("name") or "Camera"
        log.info("%s: %s", name, "doorbell pressed" if kind == "doorbell" else "a person was seen")
        if cam.get("popup", True) and cam.get("screens", True):
            seq = (self.cam_event or {}).get("seq", 0) + 1
            self.cam_event = {"seq": seq, "id": cam["id"], "name": name, "kind": kind, "at": time.time()}
        app = self.app
        if app is None or not cam.get("phones", True):
            return
        ring = set(cam.get("ring") or [])
        targets = [t for t in app.targets if not ring or t.name in ring]
        if not targets:
            log.warning("%s: none of the phones chosen to ring for it are switched on", name)
            return
        if app.now_playing:
            log.info("%s: the phones aren't rung while %s is playing", name, app.now_playing)
            return
        a, g = self.cfg.get("audio", {}), self.cfg.get("general", {})
        lead = int(a.get("lead_in_ms", 400) or 0)
        sound = str(cam.get("sound") or "")
        if sound.startswith("audio/") and (app.base / "audio" / Path(sound).name).is_file():
            clip = Clip("audio/" + Path(sound).name, app.base, float(a.get("volume_db", 0) or 0), lead, 30)
        else:
            clip = Clip("tone", app.base, float(g.get("test_chime_volume_db", 0) or 0), lead, tone_seconds=4)
        label = f"Doorbell · {name}" if kind == "doorbell" else f"{name} · person seen"
        threading.Thread(target=app.broadcast, args=(clip, label, targets, False), name="doorbell", daemon=True).start()

    def camera_event(self) -> dict | None:
        """The last doorbell press, for screens: they show it if it's new to them and recent."""
        ev = self.cam_event
        return ev and {"seq": ev["seq"], "id": ev["id"], "name": ev["name"], "kind": ev["kind"],
                       "age": round(time.time() - ev["at"], 1)}

    @property
    def relay_off(self) -> bool:
        """Screens must fetch Makkah live themselves: AthanBox doesn't relay it at all."""
        info = self.live_screen()
        return info["direct"] and not info["fallback"]

    def configured(self) -> bool:
        return bool(self.cfg.get("general", {}).get("configured", True))

    def setup_manual(self) -> bool:
        """First-time setup is being done in the control panel instead of the setup guide."""
        return not self.configured() and bool((self.wizard.get("state") or {}).get("manual"))

    def start_box(self):
        """Box mode: until first-time setup is done, a one-time code (QR on the screen) lets a phone in."""
        self.box = True
        self.security = security.Security(self.base, docker=updater.DOCKER)
        provision.PROVISIONER.attach(self.base)   # the phones that fetched their settings, kept over a restart
        with self.lock:
            self._sync_provision_server()
        if not self.configured():
            self.auth.new_setup_code()
        if not self.auth.has_password():
            log.warning("No password is set on this AthanBox - set one with: python -m azan_sip box-password --factory")
        if updater.DOCKER:
            updater.ensure_helper_token(self.base)

    def factory_reset(self):
        """Back to how AthanBox left the factory: settings, recordings, timetable and own password removed."""
        with self.lock:
            if self.app and self.app.now_playing:
                self.app.stop_audio()
            self._stop_scheduler()
            self.regs.stop_all()
            for name in ("config.toml", "config.toml.bak", "config.tmp", "timetable.csv", provision.SEEN_FILE):
                (self.base / name).unlink(missing_ok=True)
            shutil.rmtree(phoneconfigs.folder(self.base), ignore_errors=True)   # the phone configs
            if self.audio_dir.is_dir():
                for f in self.audio_dir.iterdir():
                    if f.is_file() and f.name != ".gitkeep":
                        f.unlink(missing_ok=True)
            self.auth.reset_to_factory()
            self.tvs.clear()   # TV screens can't connect until they're allowed again
            if self.security:
                self.security.reset()   # this network on the whitelist again, nothing blocked
            self.wizard = {"rev": self.wizard["rev"] + 1, "state": None, "driver": ""}
            self.app, self.cfg, self.error = None, {}, None
            self.load()
            if self.sites:
                self.sites.reset()   # the other sites are put aside in sites/.removed, and it's Enterprise again
            if self.box:
                self.auth.new_setup_code()
        log.warning("Factory reset done - settings, recordings and the owner's password were removed")

    def _stop_scheduler(self, halt_audio: bool = True):
        if self.app:
            self.app.shutdown(halt_audio)
        if self.thread:
            self.thread.join(timeout=3)
        self.thread = None

    def removed(self):
        """The site is removed: its phones can't sign in and its Quran by phone stops."""
        sipserver.MANAGER.drop(self.code)
        quranline.drop(self.code)

    def shutdown(self):
        self.bells.stop()
        self.cams.stop_all()
        if not self.primary:   # a site that is being removed, or the server stopping
            self._stop_scheduler()
            self.regs.stop_all()
            return
        if self.sites:
            self.sites.shutdown()
        if self.provision_server:
            self.provision_server.shutdown()
            self.provision_server.server_close()
        self._stop_scheduler()
        self.regs.stop_all()
        sipserver.MANAGER.stop()

    # -- TV screens (the TV app)
    @property
    def screens_on(self) -> bool:
        """Let TV screens connect: the TV app may open and play the azan, without the password."""
        return bool(self.cfg.get("general", {}).get("screens"))

    def set_screens(self, on: bool):
        cfg = copy.deepcopy(self.cfg)
        cfg.setdefault("general", {})["screens"] = bool(on)
        self.apply(cfg, save=True)
        if not on:
            self.tvs.clear()   # they can't connect any more, so don't list them
        log.info("TV screens %s", "can connect" if on else "switched off - every TV screen is disconnected")

    def tv_links(self, host: str = "") -> dict:
        """Addresses for the TV app page: the one the page was opened on first (say azan.local), then AthanBox's
        own. The Android app gets AthanBox's IP address: it adds port 8765 by itself."""
        port = self.server.server_address[1] if self.server else DEFAULT_PORT
        here = "" if self.extra_servers else f":{port}"   # with port 80 open, no port is needed
        hosts = [host] if host else []
        hosts += [ip + here for ip in dict.fromkeys([box_ip(), *local_ips()])]
        site = "" if self.primary else f"/s/{self.code}"   # Group: this site's own TV page
        urls = [f"http://{h}/" for h in dict.fromkeys(hosts)]
        on = self.screens_on
        ip = box_ip()
        return {"screens": on, "tv_urls": [u + site.lstrip("/") + ("/" if site else "") + "tv" for u in urls],
                "apk_urls": [u + "apk" for u in urls],
                "apk_here": APK_FILE.is_file(), "address": ip if port == DEFAULT_PORT else f"{ip}:{port}",
                "tv_qr": qr_svg(urls[0] + site.lstrip("/") + ("/" if site else "") + "tv").decode() if urls and on else None,
                "apk_qr": qr_svg(urls[0] + "apk").decode() if urls and on else None}

    def today(self) -> date:
        app = self.app
        return app.now().date() if app is not None else date.today()

    def kids_screen(self, sid: str) -> dict | None:
        """Kids mode for one TV screen, or None when it isn't a kids screen."""
        if not kids.is_kids(self.cfg, sid):
            return None
        k = kids.settings(self.cfg)
        del k["screens"]
        if k["stars"]:
            k["week"] = self.stars.week(sid, self.today())
            app = self.app
            if app is not None and app.ramadan.mode != "off" and app.ramadan.fasting(self.today()):
                start, n, _ = app.ramadan.period(self.today())
                k["fasts"] = {"day": app.ramadan.day_number(self.today()), "days": n,
                              "done": self.stars.fasts(sid, start, n)}
        return k

    def set_kids_screen(self, sid: str, on: bool):
        cfg = copy.deepcopy(self.cfg)
        k = cfg.setdefault("kids", {})
        ids = [s for s in kids.settings(cfg)["screens"] if s != kids.screen_id(sid)]
        if on:
            ids.append(kids.screen_id(sid))
        k["screens"] = ids
        self.apply(cfg, save=True)
        log.info("Kids mode %s on a TV screen", "switched on" if on else "switched off")

    def add_star(self, sid: str, prayer: str) -> dict:
        """A child pressed "Yes, give me my star" on a kids screen, after that prayer's time
        (or "Yes, I fasted!" at Iftar in Ramadan). Gives back the screen's chart: week, and fasts in Ramadan."""
        k = self.kids_screen(sid)
        if not k or not k["stars"]:
            raise ValueError("Stars aren't switched on for this screen")
        app = self.app
        if app is None or prayer not in kids.MARKS:
            raise ValueError("That isn't one of today's prayers")
        now = app.now()
        if prayer == "fast":
            if "fasts" not in k or now < app.day_times(now.date())["maghrib"]:
                raise ValueError("It isn't Iftar time yet")
        else:
            row = next((r for r in self.rows_for(app, now.date(), now, None) if r["name"] == prayer), None)
            if row is None or row["time"] > f"{now:%H:%M}":
                raise ValueError("It isn't time for that prayer yet")
        self.stars.add(sid, now.date(), prayer)
        k = self.kids_screen(sid)
        return {"week": k.get("week"), "fasts": k.get("fasts")}

    def tv_state(self, sid: str = "") -> dict:
        """What TV screens ask about twice a second: what's playing (and since when, so they join in at
        the right place), how the last one ended, and what plays next (to download it early)."""
        sh = self.shared
        try:  # AthanBox's own screen: the volume slider on the TV app page, 0-100 %. When the computer's
              # own volume was set instead (hostvol), the screen plays at full volume.
            vol = max(0.0, min(100.0, float(self.cfg.get("general", {}).get("tv_volume", 100)))) / 100
        except (TypeError, ValueError):
            vol = 1.0
        if getattr(self, "host_volume_set", False):
            vol = 1.0
        out = {"now": int(time.time() * 1000), "version": VERSION, "playing": None, "last": sh.last,
               "next": None, "volume": vol, "kids": self.kids_screen(sid) if sid else None,
               "camera_event": self.camera_event(),
               # the Update button for screens on the TV app page: AthanBox Client and the Android app update themselves
               "app_update": self.tvs.update_token(sid) if sid else None}
        p = sh.playing
        if p and p["screens"]:
            out["playing"] = {"seq": p["seq"], "label": p["label"], "started": int(p["started"] * 1000),
                              "sound": self.sounds.add(p["clip"])}
        app = self.app
        if app is not None and self.thread is not None and self.thread.is_alive():
            at, key, nxt = self._tv_next
            if key != id(app) or time.monotonic() - at > 15:
                try:
                    nxt = app.next_event()
                except Exception:
                    nxt = None
                self._tv_next = (time.monotonic(), id(app), nxt)
            if nxt:
                when, prayer, kind = nxt
                clip = app.event_clip(when, prayer, kind)
                if clip is not None:
                    out["next"] = {"at": int(when.timestamp() * 1000), "label": ramadan.event_label(prayer, kind),
                                   "sound": self.sounds.add(clip)}
        return out

    # -- updating the TV screens' own apps (the TV app page)
    def screen_versions(self, force: bool = False) -> dict:
        """The newest AthanBox Client (from GitHub, asked at most every half hour) and the Android app
        that comes with this AthanBox, for the Screen updates card."""
        with _CLIENT_LATEST["lock"]:
            if force or _CLIENT_LATEST["at"] == 0 or time.time() - _CLIENT_LATEST["at"] > 1800:
                try:
                    _CLIENT_LATEST.update(version=updater.latest_client(), error=None)
                except Exception as exc:
                    log.info("Checking for a new AthanBox Client failed: %s", exc)
                    _CLIENT_LATEST.update(error=f"Couldn't check GitHub for a new AthanBox Client: {exc}")
                _CLIENT_LATEST["at"] = time.time()
            client, error = _CLIENT_LATEST["version"], _CLIENT_LATEST["error"]
        return {"client": client, "android": screens.ANDROID_APP, "error": error,
                "can_update": screens.CAN_UPDATE}

    def update_screens(self, sid: str = "") -> int:
        """Update one TV screen's app, or (no sid) every connected screen with a newer version."""
        v = self.screen_versions()
        n = self.tvs.ask_update(sid or None, {"client": v["client"], "android": v["android"]})
        if sid and not n:
            raise ValueError("That screen can't be updated from here: it isn't connected, or its app is too old "
                             "(update it once on the screen itself)")
        log.info("Asked %s to update %s", f"{n} TV screen{'s' if n != 1 else ''}", "its app" if n == 1 else "their apps")
        return n

    # -- Ramadan
    @staticmethod
    def ramadan_display(app: AzanApp, now, cards_date, demo: bool = False) -> dict | None:
        """What the display shows in Ramadan: the day counter, Iftar and Suhoor countdowns, the dua at
        Iftar and the Eid screen. demo pretends today is the 13th of Ramadan (for the preview button)."""
        r = app.ramadan
        if demo:
            r = ramadan.Ramadan({**r.s, "mode": "on", "start": (now.date() - timedelta(days=12)).isoformat()})
        if r.mode == "off":
            return None
        s, today = r.s, now.date()
        tomorrow = today + timedelta(days=1)
        t = app.day_times(today)
        fast_today, fast_tomorrow, eid_today = r.fasting(today), r.fasting(tomorrow), r.eid_day(today)
        eve = not fast_today and fast_tomorrow and now >= t["maghrib"]
        if not (fast_today or eid_today or eve):
            return None
        mins = timedelta(minutes=r.num("suhoor_minutes"))
        sehri = lambda d: app.times.for_date(d)["fajr"] - mins  # noqa: E731
        hm = lambda x: f"{x:%H:%M}"  # noqa: E731
        start, n, expected = r.period(tomorrow if eve else today)
        k = r.day_number(today) if fast_today else None
        out = {"theme": bool(s["theme_on"]), "counter": bool(s["counter_on"]), "day": k, "days": n,
               "hijri": r.hijri(today), "last_ten": bool(k and k >= 21), "expected": expected,
               "starts_tomorrow": eve, "eid_in": max(0, (start + timedelta(days=n) - today).days),
               "fajr": hm(t["fajr"]), "maghrib": hm(t["maghrib"]), "isha": hm(t["isha"]),
               "sehri": hm(sehri(today)) if fast_today else None,
               "next_sehri": hm(sehri(tomorrow)) if fast_tomorrow else None,
               "cards_sehri": None, "phase": None, "seconds": None, "target": None}
        if r.fasting(cards_date):
            out["cards_sehri"] = hm(sehri(cards_date))
            out["cards_sehri_passed"] = cards_date == today and sehri(today) <= now
        phase = target = None
        if fast_today and s["countdown_on"] and sehri(today) <= now < t["maghrib"]:
            phase, target = "iftar", t["maghrib"]
        elif fast_today and s["dua_on"] and t["maghrib"] <= now < t["maghrib"] + timedelta(minutes=15):
            phase = "dua"
        elif fast_today and s["countdown_on"] and now < sehri(today):
            phase, target = "suhoor", sehri(today)
            out["target_fajr"] = hm(t["fajr"])
        elif fast_tomorrow and s["countdown_on"] and now >= t["isha"]:
            phase, target = "suhoor", sehri(tomorrow)
            out["target_fajr"] = hm(sehri(tomorrow) + mins)
        elif eid_today and s["eid_on"] and now < t["dhuhr"]:
            phase = "eid"
            out["eid"] = {"prayer1": s["eid_prayer1"], "prayer2": s["eid_prayer2"],
                          "year": r.hijri_year(today - timedelta(days=1))}
        out["phase"] = phase
        if target is not None:
            out.update(seconds=int((target - now).total_seconds()), target=hm(target))
        return out

    def ramadan_summary(self, app: AzanApp, now) -> dict:
        r, today = app.ramadan, now.date()
        start, n, expected = r.period(today)
        return {"mode": r.mode, "fasting": r.fasting(today), "day": r.day_number(today) if r.fasting(today) else None,
                "start": start.isoformat(), "days": n, "expected": expected,
                "expected_start": ramadan.expected_start(today, n, r.source, r.adjust).isoformat(),
                "moon": self.moon_status(),
                "eid": (start + timedelta(days=n)).isoformat(), "hijri_year": r.hijri_year(today),
                "today": today.isoformat()}

    def moon_status(self) -> dict:
        """The Islamic calendar this site follows and, following Saudi Arabia, what AthanBox last heard
        (hijri.py): for the Ramadan page and the Calendar card."""
        source = holidays.clean(self.cfg.get("calendar"))["source"]
        moon = hijri.SIGHTING
        if moon is None:
            return {"source": source}
        return moon.status(source)

    def follows_saudi(self) -> bool:
        """Whether any site follows Saudi Arabia's moonsighting (so AthanBox asks AlAdhan)."""
        root = self._prov_root
        svcs = [root] + (root.sites.all_services() if root.sites else [])
        return any(holidays.clean(x.cfg.get("calendar"))["source"] == "saudi" for x in svcs)

    def ramadan_timetable(self) -> str:
        """A printable A4 timetable for the month: Sehri, the five prayers and Iftar for every day."""
        app = self.app
        if app is None:
            raise RuntimeError(self.error or "Settings not loaded")
        r, today = app.ramadan, app.now().date()
        start, n, expected = r.period(today)
        year = r.hijri_year(today)
        mins = r.num("suhoor_minutes")
        esc = html.escape
        rows = []
        for i in range(n):
            d = start + timedelta(days=i)
            t = app.day_times(d)
            sehri = t["fajr"] - timedelta(minutes=mins)
            cls = " class='ten'" if i >= 20 else ""
            day = f"<b>{d:%a}</b>" if d.weekday() == 4 else f"{d:%a}"
            rows.append(f"<tr{cls}><td class='n'>{i + 1}</td><td>{day} {d.day} {d:%b}</td><td class='k'>{sehri:%H:%M}</td>"
                        + "".join(f"<td>{t[p]:%H:%M}</td>" for p in ("fajr", "sunrise", "dhuhr", "asr"))
                        + f"<td class='k'>{t['maghrib']:%H:%M}</td><td>{t['isha']:%H:%M}</td></tr>")
        end = start + timedelta(days=n - 1)
        span = f"{start:%B} – {end:%B %Y}" if start.month != end.month else f"{start:%B %Y}"
        if start.year != end.year:
            span = f"{start:%B %Y} – {end:%B %Y}"
        loc = self.cfg.get("location", {}).get("name") or ""
        title = look.display(self.cfg).get("title") or ""
        method = METHODS.get(app.settings.method, {}).get("name", app.settings.method)
        arabic_year = str(year).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
        nice = f"{start:%A} {start.day} {start:%B %Y}"
        note = (f"Ramadan is expected to begin on {nice}. Dates depend on the moonsighting."
                if expected else f"Ramadan begins on {nice}.")
        isha_note = {"fixed": f" · Isha at {r.s['isha_time']} in Ramadan",
                     "after": f" · Isha {r.num('isha_after')} minutes after Maghrib in Ramadan"}.get(r.s["isha_mode"], "")
        return TIMETABLE_HTML.format(
            year=year, arabic_year=arabic_year, span=esc(span), loc=esc((" · " + loc) if loc else ""),
            method=esc(method), mins=mins, isha_note=esc(isha_note), title=esc(title),
            title_style="" if title else "display:none", rows="\n".join(rows), note=esc(note))


    # -- the Calendar view
    def calendar(self, offset: int = 0) -> dict:
        """Today in both calendars, a month and the Islamic holidays of the year ahead (/api/calendar)."""
        with self.lock:
            app, cfg = self.app, self.cfg
        today = app.now().date() if app else date.today()
        return holidays.view(today, cfg.get("calendar"), app.ramadan if app else None, offset)

    # -- state for the panel
    def state(self, demo: bool = False) -> dict:
        """demo: the Ramadan screens as on the 13th of Ramadan (the Ramadan page's preview button)."""
        with self.lock:
            app = self.app
            ui = self.update_info or {}
            kid_ids = set(kids.settings(self.cfg)["screens"])
            st = {"version": VERSION, "error": self.error, "restarting": self.restarting,
                  "update": {"available": bool(ui.get("available")), "latest_version": ui.get("latest_version")}, "running": bool(self.thread and self.thread.is_alive()),
                  "configured": self.cfg.get("general", {}).get("configured", True),
                  "setup_manual": self.setup_manual(),
                  "look": look.display(self.cfg),  # theme and layout of the prayer-times screen
                  "live": self.live_screen(),
                  "crypto_button": crypto.clean(self.cfg.get("crypto"))["button"],   # the Crypto button on screens
                  "gold_button": gold.clean(self.cfg.get("gold"))["button"],   # the Gold button on screens
                  "calendar_button": holidays.clean(self.cfg.get("calendar"))["button"],   # the Calendar button on screens
                  "cameras": cameras.for_screens(self.cfg.get("cameras")),   # a Camera button for each (names only)
                  "camera_event": self.camera_event(),   # a doorbell press: screens show that camera
                  "quran_now": quranline.line(self.code).now_playing(),   # Quran by phone: what the playlist station is playing
                  "location": self.cfg.get("location", {}).get("name") or "", "log": self.log_lines()[-200:],
                  "log_id": RING.counter, "registrations": self.regs.info(),
                  "sipserver": sipserver.MANAGER.info(self.code),   # phones and phone systems that sign in to AthanBox
                  "screens": {"on": self.screens_on, "list": [dict(s, kids=s["id"] in kid_ids) for s in self.tvs.info()]}}
            if app is None:
                return st
            now = app.now()
            nxt = app.next_event()
            next_key = (nxt[0].date(), nxt[1]) if nxt and nxt[2] == "azan" else None
            rows = self.rows_for(app, now.date(), now, next_key)
            # After the last azan of the day the prayer-times screen shows tomorrow's times
            na = self.next_info(app, "azan")
            if na and na["day"] == "tomorrow":
                day = now.date() + timedelta(days=1)
                st["tomorrow"] = {"label": f"Tomorrow · {day:%A} {day.day} {day:%B}",
                                  "rows": self.rows_for(app, day, now, (day, na["prayer"]))}
            st.update({
                "now": now.isoformat(timespec="seconds"), "date": f"{now:%A %d %B %Y}",
                "clock": f"{now:%H:%M:%S}", "timezone": app.times.tz_name,
                "method": METHODS.get(app.settings.method, {}).get("name", app.settings.method),
                "asr": app.settings.asr, "today": rows, "playing": app.now_playing,
                "skip_today": now.strftime("%a").lower()[:3] in app.skip_days,
                "next": self.next_info(app), "next_azan": self.next_info(app, "azan"),
                "history": app.history[::-1],
                "ramadan": self.ramadan_summary(app, now),
                # what the prayer-times screen shows in Ramadan (countdowns, dua, Eid), for the day on its cards
                "ramadan_screen": self.ramadan_display(app, now, now.date() + timedelta(days=1) if "tomorrow" in st
                                                       else now.date(), demo),
                "warnings": self.warnings(app),
                "targets": len(app.targets),
            })
            return st

    # -- updates
    def check_updates(self) -> dict:
        info = updater.check(self.base)
        self.update_info = info
        if info.get("available"):
            log.info("Update available: version %s (%s)", info.get("latest_version"), info.get("latest_message", ""))
        return info

    def update_status(self) -> dict:
        info = dict(self.update_info or {"current_version": VERSION, "repo": updater.REPO_URL,
                                         "current_commit": updater._installed(self.base).get("commit")})
        info["backups"] = updater.backups(self.base)
        info["mode"] = updater.mode(self.base)
        info["auto"] = self.cfg.get("general", {}).get("check_updates", True)
        if info["mode"] == "docker":
            h = updater.docker_helper(self.base)
            info["helper"] = bool(h and h.get("ok"))
            if info["helper"]:
                info["current_version"] = h.get("current") or info.get("current_version")
                if h.get("last_error"):
                    info["error"] = f"The last update didn't work, so the old version was put back: {h['last_error']}"
            else:
                info["note"] = updater.DOCKER_NOTE
                if h and h.get("error"):
                    info["error"] = h["error"]
        return info

    def install(self, action: str, name: str | None = None) -> dict:
        if not self.update_lock.acquire(blocking=False):
            raise RuntimeError("An update is already running")
        try:
            if self.app and self.app.now_playing:
                raise RuntimeError(f"Please wait until '{self.app.now_playing}' has finished playing")
            res = updater.apply(self.base) if action == "apply" else updater.rollback(self.base, name)
        finally:
            self.update_lock.release()
        if not res.get("docker"):  # in Docker the updater container replaces this one
            self.restart()
        return res

    def restart(self):
        """Start a fresh copy of the app (which waits for our port) and stop this one."""
        self.restarting = True
        spawned = updater.spawn_replacement(self.base)
        log.info("Restarting AthanBox%s", "" if spawned else " (service manager will start it again)")
        threading.Timer(1.0, self.server.shutdown).start()

    def auto_update_checker(self):
        time.sleep(90)
        while True:
            if self.cfg.get("general", {}).get("check_updates", True) and not self.restarting:
                try:
                    self.check_updates()
                except Exception as exc:
                    log.debug("Automatic update check failed: %s", exc)
            time.sleep(24 * 3600)

    def warnings(self, app: AzanApp) -> list[str]:
        w = []
        if not self.cfg.get("general", {}).get("configured", True):
            w.append("Welcome! Check your location, calculation method and phones, then press Save.")
        if not app.targets and not (self.screens_on and self.tvs.listening()):
            w.append("No phones are switched on - add or enable one on the Phones page.")
        for c in app.all_clips():
            if c.path is not None and not c.path.is_file():
                w.append(f"Audio file missing: {c.path.name} - choose another on the Audio page.")
            elif c.path is not None and c.path.suffix.lower() != ".wav" and not shutil.which("ffmpeg"):
                w.append(f"{c.path.name} is not a WAV file and ffmpeg isn't installed. "
                         "Re-add it with the Upload button (it is converted automatically).")
        for r in self.regs.info():
            if r["status"] == "failed":
                w.append(f"Extension {r['extension']} is not registered on the phone system: {r['detail']}")
        if (self.update_info or {}).get("available"):
            w.append(f"A new version of AthanBox ({self.update_info.get('latest_version')}) is available - "
                     "install it from Settings > Updates.")
        tzname = self.cfg.get("location", {}).get("timezone", "local")
        if app.times.tz is None and str(tzname).lower() not in ("", "local", "system"):
            w.append(f"Time zone '{tzname}' isn't available on this PC, so the PC's own time zone is used.")
        return w

    def meta(self) -> dict:
        try:
            import zoneinfo
            zones = sorted(zoneinfo.available_timezones())
        except Exception:
            zones = []
        files = sorted(p.name for p in self.audio_dir.glob("*") if p.suffix.lower() in AUDIO_EXT) \
            if self.audio_dir.is_dir() else []
        def detail(v):
            if v.get("seasonal"):
                return ("Fajr and Isha follow the committee's seasonal curve for your latitude (18° limit). "
                        "Includes the method's Dhuhr +5 and Maghrib +3 minute margins - set the offsets "
                        "below to -5 / -3 to match apps that leave them out.")
            return f"Fajr {v['fajr']}°, " + (f"Isha {v['isha']}°" if "isha" in v
                                             else f"Isha {v['isha_minutes']} min after Maghrib")
        return {"methods": [{"id": k, "name": v["name"], "detail": detail(v), "seasonal": bool(v.get("seasonal"))}
                            for k, v in METHODS.items()],
                "shafaq": SHAFAQ,
                "zones": zones, "audio_files": files, "ips": local_ips(),
                "ffmpeg": bool(shutil.which("ffmpeg")), "config_path": str(self.config_path),
                "live_default": live.DEFAULT_URL,
                "crypto_popular": [{"id": i, "name": n, "symbol": s} for i, n, s in crypto.POPULAR],
                "crypto_currencies": list(crypto.CURRENCIES), "crypto_max": crypto.MAX_COINS,
                "gold_karats": list(gold.KARATS),
                "calendar_holidays": [{"id": h[0], "name": h[1], "ar": h[2],
                                       "hijri": f"{h[4]} {holidays.MONTHS[h[3] - 1]}",
                                       "disputed": h[0] in holidays.DISPUTED} for h in holidays.HOLIDAYS],
                "quran_online": quranline.ONLINE_NAME,
                "folder": str(self.base)}

    @staticmethod
    def rows_for(app: AzanApp, day, now, next_key: tuple | None) -> list[dict]:
        """One day's times for the cards: played / passed / next (next_key is (date, prayer))."""
        times = app.day_times(day)   # with the Ramadan Isha time when one is set
        azan_times = {p: w for w, p, k in app.events_for(day) if k == "azan"}
        rows = []
        for name in PRAYERS:
            t = azan_times.get(name, times[name])  # includes the Jumu'ah time on Fridays
            status = ""
            if name in ADHAN_PRAYERS:
                if (t.date(), name, "azan") in app.fired:
                    status = "played"
                elif t <= now:
                    status = "passed"
            if next_key == (t.date(), name):
                status = "next"
            rows.append({"name": name, "time": f"{t:%H:%M}", "azan": name in ADHAN_PRAYERS,
                         "enabled": name in app.enabled, "status": status,
                         "jumuah": name == "dhuhr" and day.weekday() == 4 and bool(app.jumuah_time)})
        return rows

    @staticmethod
    def next_info(app: AzanApp, kind: str | None = None) -> dict | None:
        """The next event (azan or reminder), or the next one of `kind`."""
        now = app.now()
        nxt = next((e for d in range(8) for e in app.events_for(now.date() + timedelta(days=d))
                    if e[0] > now and kind in (None, e[2])), None)
        if not nxt:
            return None
        return {"prayer": nxt[1], "kind": nxt[2], "label": ramadan.event_label(nxt[1], nxt[2]), "time": f"{nxt[0]:%H:%M}",
                "day": "today" if nxt[0].date() == now.date() else
                ("tomorrow" if nxt[0].date() == now.date() + timedelta(days=1) else f"{nxt[0]:%A}"),
                "seconds": int((nxt[0] - now).total_seconds())}

    def preview(self, cfg: dict, days: int = 7, start: str | None = None) -> dict:
        app = AzanApp(self.config_path, cfg, require_targets=False)
        first = date.fromisoformat(start) if start else app.now().date()
        rows = []
        for i in range(max(1, min(int(days), 400))):
            d = first + timedelta(days=i)
            if start and d.year != first.year:
                break
            t = app.times.for_date(d)
            rows.append({"date": f"{d:%a %d %b}", "iso": d.isoformat(), **{k: f"{v:%H:%M}" for k, v in t.items()}})
        return {"week": rows, "timezone": app.times.tz_name, "next": self.next_info(app, "azan")}

    def test(self, req: dict) -> dict:
        app = self.app
        if app is None:
            raise RuntimeError(self.error or "Settings not loaded")
        a = self.cfg.get("audio", {})
        vol, lead = float(a.get("volume_db", 0) or 0), int(a.get("lead_in_ms", 400) or 0)
        g = self.cfg.get("general", {})
        clamp = lambda v, lo, hi, d: max(lo, min(hi, float(v if v not in (None, "") else d)))  # noqa: E731
        chime_s = clamp(g.get("test_chime_seconds"), 2, 120, 6)
        chime_db = clamp(g.get("test_chime_volume_db"), -12, 12, 0)
        src = req.get("source", "tone")
        if req.get("seconds") == "default":  # Test buttons: use the length chosen in Settings (0 = whole recording)
            req["seconds"] = clamp(g.get("test_azan_seconds"), 0, 3600, 20) or None
        chime = str(g.get("test_chime_sound") or "")   # "" = the built-in chime, else "audio/<recording>"
        if src == "tone" and chime.startswith("audio/") and (app.base / "audio" / Path(chime).name).is_file():
            clip = Clip("audio/" + Path(chime).name, app.base, chime_db, lead, chime_s)
        elif src == "tone":
            clip = Clip("tone", app.base, chime_db, lead, tone_seconds=chime_s)
        elif src == "beep":
            clip = Clip("beep", app.base, vol, lead)
        elif src in ADHAN_PRAYERS:
            clip = app.clip_for(src)
        elif src == "reminder":
            clip = app.reminder_clip or Clip("tone", app.base, vol, lead)
        elif src == "jumuah":
            clip = app.jumuah_clip or app.default_clip
        elif src.startswith("file:"):
            clip = Clip("audio/" + Path(src[5:]).name, app.base, vol, lead)
        else:
            clip = app.default_clip
        if req.get("seconds") and src not in ("tone", "beep"):
            clip = Clip(clip.source, app.base, vol, lead, float(req["seconds"]))
        clip.check()
        targets, on_screens = None, None
        if req.get("screens_only"):   # TV app page: test the TV screens only
            if not self.tvs.listening():
                raise RuntimeError("No TV screen is ready to play. Open the TV app on the screen and tap it once to turn on its sound.")
            targets, on_screens = [], True
        elif req.get("target") is not None:  # test one phone entry (possibly unsaved)
            t = dict(req["target"], enabled=True)
            targets = build_targets({"network": self.cfg.get("network", {}), "targets": [t]})
            for x in targets:
                if isinstance(x, sipserver.ServerTarget):
                    x.site = self.code
            user = str(req.get("account") or "").strip()
            user = sipserver.login(self.code, user).lower() if user else ""
            if user:   # the Test button on one desk phone or SIP trunk account: ring only its sign-ins
                server = sipserver.MANAGER.server
                acct = server.accounts.get(user) if server else None
                if not (acct and server.active().get(user)):
                    raise RuntimeError(f"{(acct and acct.name) or user} isn't signed in to AthanBox"
                                       + ("" if acct else " yet - press Save changes first"))
                for x in targets:
                    if isinstance(x, sipserver.ServerTarget):
                        x.only = user
            phone = str(req.get("phone") or "")
            if phone:   # the Test button on one phone (Remote provisioning): ring the lines it's signed in with
                server = sipserver.MANAGER.server
                users = [sipserver.login(self.code, a.get("username", "")).lower()
                         for a in provision.phones(self.cfg).get(provision.mac(phone), [])]
                active = server.active() if server and server.status == "running" else {}
                if not any(u in active for u in users):
                    raise RuntimeError("That phone isn't signed in to AthanBox yet. Give it the provisioning link, or press "
                                       "Auto Provision Now on the phone")
                for x in targets:
                    if isinstance(x, sipserver.ServerTarget):
                        x.only_any = frozenset(users)
        if app.now_playing:
            raise RuntimeError(f"Already playing: {app.now_playing}")
        if req.get("wait"):  # play it now and say whether it worked (setup wizard)
            first = RING.counter
            if not app.broadcast(clip, req.get("label") or "Test", targets, on_screens):
                problems = [x["msg"] for x in self.log_lines() if x["id"] > first and x["level"] in ("WARNING", "ERROR")]
                raise RuntimeError(problems[-1] if problems else "the test chime didn't play")
            return {"ok": True}
        threading.Thread(target=app.broadcast, args=(clip, req.get("label") or "Test", targets, on_screens),
                         daemon=True).start()
        return {"ok": True}

    # -- first-time setup wizard (setup.html)
    def set_wizard(self, state, driver: str) -> int:
        with self.lock:
            self.wizard = {"rev": self.wizard["rev"] + 1, "state": state, "driver": driver}
            return self.wizard["rev"]

    def setup_usb(self) -> dict:
        """Copy azan recordings from a USB stick plugged into AthanBox."""
        if not self.box or updater.DOCKER:
            return {"available": False, "found": [], "copied": []}
        found, copied = find_usb_audio(), []
        if found:
            self.audio_dir.mkdir(exist_ok=True)
        for src in found:
            name = re.sub(r"[^\w\-. ()]+", "_", src.name).strip() or "azan.mp3"
            dest = self.audio_dir / name
            try:
                if not (dest.is_file() and dest.stat().st_size == src.stat().st_size):
                    shutil.copyfile(src, dest)
                    log.info("Copied %s from the USB stick", name)
                copied.append(name)
            except OSError as exc:
                log.warning("Couldn't copy %s from the USB stick: %s", src, exc)
        return {"available": True, "found": [str(f) for f in found], "copied": copied,
                "files": self.meta()["audio_files"]}

    def setup_connect(self, target: dict) -> dict:
        """Sign in to the phone system as the extension (if it has one), then play the test chime."""
        from .sip import parse_uri
        t = dict(target, enabled=True)
        info = None
        if t.get("type") == "sip" and t.get("username") and t.get("register", True):
            _, host, port = parse_uri(t.get("uri", ""))
            same = (host, port, t["username"], t.get("password", ""), t.get("auth_username") or t["username"])
            with self.regs.lock:
                live = [r for r in self.regs.regs.values() if r.status == "registered"
                        and (r.host, r.port, r.username, r.password, r.auth_username) == same]
            if live:  # already signed in as this extension (running the guide again): don't sign in twice
                info = live[0].info()
        if info is None and t.get("type") == "sip" and t.get("username") and t.get("register", True):
            reg = Registration(t.get("name") or "Phone system", host, port, t["username"], t.get("password", ""),
                               t.get("auth_username", ""), self.cfg.get("network", {}).get("local_ip") or None)
            reg.start()
            deadline = time.monotonic() + 12
            while reg.status == "starting" and time.monotonic() < deadline:
                time.sleep(0.2)
            info = reg.info()
            reg.stop()  # signs out again; Finish keeps it signed in for good
            if info["status"] != "registered":
                return {"ok": False, "registration": info,
                        "error": info["detail"] or f"No reply from {host} - check the address"}
        try:
            self.test({"source": "tone", "target": t, "label": "Test chime", "wait": True})
        except RuntimeError as exc:
            return {"ok": False, "registration": info, "error": (f"Signed in, but the test call didn't work: {exc}"
                                                                 if info else str(exc))}
        return {"ok": True, "registration": info}


# ------------------------------------------------------------------ HTTP
class Handler(BaseHTTPRequestHandler):
    service: Service = None  # set by serve()
    server_version = "azan-sip"

    def log_message(self, fmt, *args):  # quiet
        pass

    # -- security: local panel only, no cross-site requests
    def _host_ok(self) -> bool:
        raw = (self.headers.get("Host") or "").strip().lower()
        host = raw[1:raw.index("]")] if raw.startswith("[") and "]" in raw else raw.split(":")[0]
        if host in ("127.0.0.1", "localhost", "::1"):
            return True
        if not self.service.box:
            return False
        # Box mode: only names that can't point a web page somewhere else (DNS rebinding):
        # AthanBox's IP addresses, and .local names (mDNS, only answered on this network).
        try:
            ipaddress.ip_address(host)
            return True
        except ValueError:
            pass
        if host.endswith(".local") or host == socket.gethostname().lower():
            return True
        # a server in the cloud: the web addresses set on the Sites page (chosen by whoever runs it)
        reg = self.service.sites
        return bool(reg) and host in reg.domains

    def _token(self) -> str | None:
        try:
            c = http.cookies.SimpleCookie(self.headers.get("Cookie") or "")
        except http.cookies.CookieError:
            return None
        return c[COOKIE].value if COOKIE in c else None

    def _authed(self) -> bool:
        return not self.service.box or self.service.auth.valid(self._token())

    def _client_local(self) -> bool:
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _setup_keep(self) -> str | None:
        """Whose setup-code session survives the end of setup: a phone or PC, never AthanBox's own screen."""
        return None if self._client_local() else self._token()

    def _tv_allowed(self, p: str) -> bool:
        """The TV app follows "Let TV screens connect" (on the TV app page) on every device but AthanBox itself."""
        if not (p in TV_PATHS or p.startswith(TV_PREFIXES)):
            return True
        return self._client_local() or self.service.screens_on

    def _need_login(self):
        return self._json({"ok": False, "login": True, "error": "Please enter the password to change settings"}, 401)

    def _session_info(self) -> dict:
        svc = self.service
        return {"box": svc.box, "logged_in": self._authed(), "has_password": svc.auth.has_password() if svc.box else False,
                "custom_password": svc.auth.custom_password() if svc.box else False,
                "configured": svc.configured(), "setup": bool(svc.box and svc.auth.setup_code),
                "local": self._client_local(), "docker": updater.DOCKER, "ip": box_ip(), "version": VERSION,
                "panel": look.panel(svc.cfg), "site": self._site_info()}

    def _site_info(self) -> dict | None:
        """Group: which site this control panel is for (None in Enterprise, which has only one)."""
        reg = type(self).service.sites
        if not reg or reg.mode != "group":
            return None
        site = reg.site(self.service.code) or {}
        return {"code": self.service.code, "name": site.get("name") or self.service.code,
                "group": site.get("group_name") or "", "main": self.service.primary, "prefix": self.prefix}

    def _page_host(self) -> str:
        """The address this page was opened on (an IP address or a .local name), if it is one other devices can use."""
        raw = (self.headers.get("Host") or "").strip()
        name = raw.split(":")[0].lower()
        if not name or name in ("127.0.0.1", "localhost") or not re.fullmatch(r"[a-z0-9.\-]+(:\d+)?", raw.lower()):
            return ""
        return raw

    def _setup_urls(self) -> list[str]:
        """Links for the setup QR code: the address this page was opened on first, then AthanBox's own."""
        svc = self.service
        hostport = "" if svc.extra_servers else f":{svc.server.server_address[1]}"
        raw = (self.headers.get("Host") or "").split(":")[0]
        ips = [raw] if raw and raw != "127.0.0.1" and re.fullmatch(r"[\d.]+", raw) else []
        return [f"http://{ip}{hostport}/setup?setup={svc.auth.setup_code}"
                for ip in dict.fromkeys(ips + [box_ip(), *local_ips()])]

    def _may_see_setup_code(self) -> bool:
        """AthanBox's own screen, or someone already signed in (to carry on from their phone)."""
        svc = self.service
        return bool(svc.box and svc.auth.setup_code and (self._client_local() or self._authed()))

    def _send(self, code: int, body: bytes, ctype: str = "application/json", extra: dict | None = None,
              cache: bool | str = False, frame: str = "DENY"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache if isinstance(cache, str) else "max-age=86400" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", frame)  # the Display page previews the prayer-times screen in a frame
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode())

    def _body(self, limit=1_000_000) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            raise ValueError("Upload too large")
        return self.rfile.read(n) if n else b""

    def _camera(self, p: str):
        """A camera's live video. Home cameras aren't for everyone who can open the prayer-times screen: only
        AthanBox's own screen, someone signed in, or TV screens while "Let TV screens connect" is on."""
        svc = self.service
        if not (self._client_local() or (svc.box and self._authed()) or svc.screens_on):
            return self._json({"ok": False, "error": "Cameras show on TV screens only. In the control panel, go to "
                                                     "TV app and switch on \u201cLet TV screens connect\u201d"}, 403)
        if p == "/camera/local.json":   # for screens that read cameras themselves (the Wyse client)
            return self._json({"cameras": cameras.for_local_screens(svc.cfg.get("cameras"))})
        parts = p.split("/")
        if len(parts) != 4:
            return self._send(404, b"Not found", "text/plain")
        cid, name = parts[2], parts[3]
        if name == "stream.m3u8":
            try:
                return self._send(200, svc.cams.playlist(cid), live.M3U8)
            except KeyError:
                return self._json({"ok": False, "error": "That camera isn't set up on AthanBox any more"}, 404)
            except cameras.CameraError as exc:
                return self._json({"ok": False, "error": str(exc)}, 502)
        body = svc.cams.segment(cid, name)
        if body is None:
            return self._send(404, b"Not found", "text/plain")
        return self._send(200, body, "video/mp2t")

    def _provision(self, p: str):
        """Remote provisioning: any Host name (a phone outside the network may use a public name), as the
        link's own key is what lets a phone in."""
        svc = self.service
        try:
            code, body, ctype = provision.PROVISIONER.handle(svc.prov_sites(), p, self.client_address[0],
                                                             self.headers.get("Host") or "", box_ip(),
                                                             self.headers.get("User-Agent") or "", svc.prov_dirs())
        except Exception:
            log.exception("provisioning error")
            code, body, ctype = 500, b"Error", "text/plain"
        return self._send(code, body, ctype)

    def _provision_put(self, p: str):
        """A phone sending its own settings back to its provisioning link (Download config on the Phones page)."""
        svc = self.service
        try:
            data = self._phone_body(phoneconfigs.MAX_SIZE)
            code, body, ctype = provision.PROVISIONER.put(svc.prov_sites(), p, self.client_address[0], data, svc.prov_dirs())
        except Exception:
            log.exception("provisioning upload error")
            code, body, ctype = 500, b"Error", "text/plain"
        self.close_connection = True
        return self._send(code, body, ctype)

    def _phone_body(self, limit: int) -> bytes | None:
        """The body of a phone's PUT (with a length, or chunked), or None if it's over the limit."""
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            out = b""
            while True:
                size = int((self.rfile.readline(100).split(b";")[0].strip() or b"0"), 16)
                if size == 0:
                    self.rfile.readline(100)
                    return out
                if len(out) + size > limit:
                    return None
                out += self.rfile.read(size)
                self.rfile.readline(10)
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            return None
        return self.rfile.read(n) if n else b""

    def do_PUT(self):
        if not self._route():
            return
        if self.service.box and self.service.primary and self.path.startswith(provision.PREFIX):
            return self._provision_put(urlparse(self.path).path)
        return self._send(404, b"Not found", "text/plain")

    def _route(self) -> bool:
        """Group: /s/<code>/... is that site's own control panel, the same pages and API as the first site's
        (whose panel stays at /). False when the answer has been sent already."""
        root = type(self).service
        self.service, self.prefix = root, ""
        sites.set_current(sites.MAIN)   # a request thread is reused for the next request
        if security.FILTER.blocked(self.client_address[0]):   # on the blacklist (Security page)
            self._send(403, b"Forbidden", "text/plain")
            return False
        path, sep, query = self.path.partition("?")
        m = SITE_PATH.match(path)
        if not m:
            return True
        svc = root.sites.get(m.group(1)) if root.sites and root.sites.mode == "group" else None
        if svc is None:
            self._send(404, b"Not found", "text/plain")
            return False
        if not m.group(2):
            self._send(302, b"", "text/plain", {"Location": f"/s/{m.group(1)}/{sep}{query}"})
            return False
        self.service, self.prefix, self.path = svc, f"/s/{m.group(1)}", m.group(2) + sep + query
        sites.set_current(svc.code)   # its log lines go to its own activity log
        if not svc.primary and m.group(2).startswith(SERVER_ONLY):
            self._json({"ok": False, "error": "That is set for the whole server, in the first site's control panel"}, 404)
            return False
        return True

    def do_GET(self):
        if self._route():
            self._get()

    def do_POST(self):
        if self._route():
            self._post()

    def _get(self):
        if self.service.box and self.service.primary and self.path.startswith(provision.PREFIX):
            return self._provision(urlparse(self.path).path)
        if not self._host_ok():
            return self._send(403, b"Forbidden", "text/plain")
        svc = self.service
        url = urlparse(self.path)
        p = url.path
        if not self._tv_allowed(p):
            return self._send(403, "TV screens can't connect. In AthanBox's control panel, go to TV app and "
                                   "switch on \u201cLet TV screens connect\u201d. Then try again.".encode("utf-8"),
                              "text/plain; charset=utf-8")
        try:
            if p in ("/", "/index.html"):
                if svc.box and not svc.configured() and not svc.setup_manual():  # first-time setup (keeps ?setup=)
                    return self._send(302, b"", "text/plain", {"Location": self.prefix + "/setup" + (f"?{url.query}" if url.query else "")})
                if not self.prefix and svc.sites and svc.sites.mode == "group":
                    # Group: signing in opens the Sites page; the first site's own panel is at /s/main/
                    return self._send(302, b"", "text/plain", {"Location": "/sites" + (f"?{url.query}" if url.query else "")})
                return self._send(200, page("index.html"), "text/html; charset=utf-8")
            if p in PAGES:
                if p == "/setup" and not (svc.box and (not svc.configured() or "again" in parse_qs(url.query, keep_blank_values=True))):
                    return self._send(302, b"", "text/plain", {"Location": self.prefix + ("/display" if self._client_local() else "/")})
                return self._send(200, page(PAGES[p]), "text/html; charset=utf-8",
                                  frame="SAMEORIGIN" if p == "/display" else "DENY")
            if p.startswith("/static/"):
                f = STATIC / Path(unquote(p[8:])).name
                if f.suffix.lower() in STATIC_TYPES and f.is_file():
                    return self._send(200, f.read_bytes(), STATIC_TYPES[f.suffix.lower()], cache=True)
                return self._send(404, b"Not found", "text/plain")
            if p == "/tv":   # the TV app: the prayer-times screen, which also plays the azan
                body = re.sub(rb'<meta name="viewport"[^>]*>\s*<!--tv-->', lambda m: TV_HEAD,
                              page("display.html"), count=1)
                body = body.replace(b"<title>AthanBox \xc2\xb7 Prayer times</title>", b"<title>Azan SIP TV</title>", 1)
                return self._send(200, body, "text/html; charset=utf-8")
            if p == "/apk":   # the Android app (Azan SIP TV)
                if APK_FILE.is_file():
                    return self._send(200, APK_FILE.read_bytes(), "application/vnd.android.package-archive",
                                      extra={"Content-Disposition": 'attachment; filename="AzanTV.apk"'})
                return self._send(302, b"", "text/plain", extra={"Location": APK_URL})
            if p == "/tv.webmanifest":
                return self._send(200, json.dumps(TV_MANIFEST).encode(), "application/manifest+json",
                                  cache="public, max-age=3600")
            if p.startswith("/icons/"):
                f = STATIC / "icons" / Path(unquote(p[7:])).name
                if f.suffix == ".png" and f.is_file():
                    return self._send(200, f.read_bytes(), "image/png", cache="public, max-age=86400")
                return self._send(404, b"Not found", "text/plain")
            if p == "/api/tv":
                q = parse_qs(url.query)
                one = lambda k, n=40: q.get(k, [""])[0][:n]  # noqa: E731
                playing = one("playing", 12)
                svc.tvs.touch(one("id"), self.client_address[0], one("name"), one("sound") == "1", one("audio", 16),
                              int(playing) if playing.isdigit() else None, self.headers.get("User-Agent", ""),
                              one("update_step", 16))
                return self._json(svc.tv_state(one("id")))
            if p.startswith("/tv/sound/"):
                got = svc.sounds.body(p[10:], phone=parse_qs(url.query).get("phone", [""])[0] == "1")
                if got is None:
                    return self._send(404, b"Not found", "text/plain")
                return self._send(200, got[1], got[0], cache="private, max-age=3600")
            if p == "/ramadan/timetable":   # printable, like the prayer times themselves
                return self._send(200, svc.ramadan_timetable().encode("utf-8"), "text/html; charset=utf-8")
            if p == "/api/ping":
                return self._json({"app": "azan-sip", "version": __version__})
            if p == "/api/session":
                return self._json(self._session_info())
            if p == "/api/state":
                st = svc.state(demo=parse_qs(url.query).get("ramadan", [""])[0] == "demo")
                if not self._authed():  # prayer times are public, the log (and who is connected) is not
                    srv = st.get("sipserver")
                    st.update(log=[], history=[], screens={"on": st["screens"]["on"], "list": []},
                              sipserver=srv and {"status": srv["status"], "detail": srv["detail"],
                                                 "accounts": [{"registered": a["registered"], "kind": a["kind"]}
                                                              for a in srv["accounts"]]})
                return self._json(st)
            if p.startswith("/camera/"):   # a Reolink camera, relayed (camera/<id>/stream.m3u8 and its pieces)
                return self._camera(p)
            if p in ("/live/stream.m3u8", "/live/x") and svc.relay_off:
                return self._json({"ok": False, "error": "Makkah live through AthanBox is turned off on the Display page"}, 403)
            if p == "/live/stream.m3u8":  # Makkah live, relayed so any screen can play it
                try:
                    ctype, body = svc.live.entry(self.client_address[0])
                except Exception as exc:
                    return self._json({"ok": False, "error": live.friendly(exc)}, 502)
                return self._send(200, body, ctype)
            if p == "/live/x":  # only links the relay signed itself
                q = parse_qs(url.query)
                target, sig = q.get("u", [""])[0], q.get("k", [""])[0]
                if not svc.live.allowed(target, sig):
                    return self._send(403, b"Forbidden", "text/plain")
                try:
                    ctype, body = svc.live.get(target)
                except Exception as exc:
                    return self._json({"ok": False, "error": live.friendly(exc)}, 502)
                return self._send(200, body, ctype)
            if p == "/api/setup-code":  # for the setup QR code (box's own screen, or signed in)
                if not self._may_see_setup_code():
                    return self._send(404, b"Not found", "text/plain")
                return self._json({"code": svc.auth.setup_code, "urls": self._setup_urls()})
            if p == "/api/setup-qr.svg":
                if not self._may_see_setup_code():
                    return self._send(404, b"Not found", "text/plain")
                return self._send(200, qr_svg(self._setup_urls()[0]), "image/svg+xml")
            if p == "/api/crypto":   # the Crypto view on the prayer-times screen: public, like the prayer times
                return self._json(svc.crypto.get(svc.cfg.get("crypto")))
            if p == "/api/gold":   # the Gold view on the prayer-times screen: public, like the prayer times
                return self._json(svc.gold.get(svc.cfg.get("gold")))
            if p == "/api/calendar":   # the Calendar view on the prayer-times screen: public, like the prayer times
                try:
                    offset = int(parse_qs(url.query).get("m", ["0"])[0])
                except ValueError:
                    offset = 0
                return self._json(svc.calendar(offset))
            if not self._authed():
                return self._need_login()
            if p == "/api/crypto/search":   # the Display page: find a coin to add
                try:
                    return self._json({"ok": True, "coins": svc.crypto.search(parse_qs(url.query).get("q", [""])[0])})
                except Exception as exc:
                    return self._json({"ok": False, "error": f"Couldn't search CoinGecko ({getattr(exc, 'reason', None) or exc})"}, 502)
            if p == "/api/config":
                return self._json({"config": svc.cfg, "meta": svc.meta()})
            if p == "/api/sites":   # the Sites page: Enterprise or Group, the groups and every site
                return self._json(svc.sites.info())
            if p == "/api/sites/phones":   # the Sites page: find a phone by its MAC address on any site
                return self._json({"phones": svc.find_phones(parse_qs(url.query).get("q", [""])[0])})
            if p == "/api/setup/state":
                return self._json(svc.wizard)
            if p == "/api/update":
                return self._json(svc.update_status())
            if p == "/api/screens/versions":   # the TV app page: the newest apps for the screens
                return self._json(svc.screen_versions("check=1" in (url.query or "")))
            if p == "/api/tv-links":   # the TV app page: addresses and QR codes for TV screens
                return self._json(svc.tv_links(self._page_host()))
            if p == "/api/provisioning":   # the Phones page: remote provisioning
                if not svc.box:
                    return self._json({"ok": False, "error": "Remote provisioning is only on AthanBox"}, 404)
                return self._json(svc.provisioning())
            if p == "/api/provisioning/config":   # Download config: one phone's (mac=...) or every phone's, as a zip
                if not svc.box:
                    return self._json({"ok": False, "error": "Remote provisioning is only on AthanBox"}, 404)
                name, body = svc.phone_config_zip(parse_qs(url.query).get("mac", [""])[0])
                return self._send(200, body, "application/zip", extra={"Content-Disposition": f'attachment; filename="{name}"'})
            if p == "/api/provisioning/wallpaper.jpg":   # Phone wallpaper: what the phones get now (?size=480x272)
                if not svc.box:
                    return self._json({"ok": False, "error": "Remote provisioning is only on AthanBox"}, 404)
                q = parse_qs(url.query)
                return self._send(200, svc.wallpaper_preview(q.get("size", [""])[0], q.get("mac", [""])[0]), "image/jpeg",
                                  extra={"Cache-Control": "no-store"})
            if p == "/api/security":   # the Security page: fail2ban, whitelist and blacklist
                if not svc.security:
                    return self._json({"ok": False, "error": "Security settings are only on AthanBox"}, 404)
                return self._json(svc.security.state(self.client_address[0]))
            if p.startswith("/audio/"):
                f = svc.audio_dir / Path(unquote(p[7:])).name
                if f.is_file() and f.suffix.lower() in AUDIO_EXT:
                    ctype = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg",
                             ".m4a": "audio/mp4"}.get(f.suffix.lower(), "application/octet-stream")
                    return self._send(200, f.read_bytes(), ctype)
            return self._send(404, b"Not found", "text/plain")
        except Exception as exc:
            log.exception("panel error")
            return self._json({"ok": False, "error": str(exc)}, 500)

    def _post(self):
        if not self._host_ok() or self.headers.get("X-Azan-Panel") != "1":
            return self._send(403, b"Forbidden", "text/plain")
        svc = self.service
        url = urlparse(self.path)
        p = url.path
        try:
            if p == "/api/login":
                if not svc.box:
                    return self._json({"ok": True})
                req = json.loads(self._body(10_000) or b"{}")
                token = svc.auth.login(self.client_address[0], str(req.get("password") or ""),
                                       str(req.get("setup_code") or ""))
                log.info("Signed in to the control panel from %s", self.client_address[0])
                return self._send(200, json.dumps({"ok": True}).encode(), extra={"Set-Cookie": (
                    f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}")})
            if p == "/api/tv/star":   # kids mode: a TV screen, without the password
                if not self._tv_allowed(p):
                    return self._send(403, b"Forbidden", "text/plain")
                req = json.loads(self._body(2_000) or b"{}")
                chart = svc.add_star(str(req.get("id") or ""), str(req.get("prayer") or ""))
                return self._json({"ok": True, **chart})
            if p == "/api/logout":
                svc.auth.logout(self._token())
                return self._send(200, json.dumps({"ok": True}).encode(), extra={"Set-Cookie": (
                    f"{COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")})
            if not self._authed():
                return self._need_login()
            if p == "/api/provisioning/config":   # Upload a config: ?target=<mac>|all&name=<file name>, the file as the body
                if not svc.box:
                    raise ValueError("Remote provisioning is only on AthanBox")
                q = parse_qs(url.query)
                data = self._body(limit=phoneconfigs.MAX_SIZE + 1)
                return self._json({"ok": True, **svc.upload_phone_config(q.get("target", [""])[0], data, q.get("name", [""])[0])})
            if p == "/api/provisioning/wallpaper":   # Phone wallpaper: {name, fit, images: {"480x272": base64 JPEG, ...}}
                if not svc.box:
                    raise ValueError("Remote provisioning is only on AthanBox")
                req = json.loads(self._body(limit=len(wallpaper.SIZES) * wallpaper.MAX_SIZE * 4 // 3 + 10_000) or b"{}")
                return self._json({"ok": True, **svc.set_wallpaper(req)})
            if p == "/api/upload":
                q = parse_qs(url.query)
                name = Path(q.get("name", ["audio.wav"])[0]).name
                name = re.sub(r"[^\w\-. ()]+", "_", name).strip() or "audio.wav"
                kind = q.get("kind", ["audio"])[0]
                data = self._body(limit=200_000_000)
                if kind == "timetable":
                    dest = svc.base / "timetable.csv"
                    text = data.decode("utf-8-sig", errors="replace")
                    if "fajr" not in text.splitlines()[0].lower():
                        raise ValueError("The first line must be: date,fajr,sunrise,dhuhr,asr,maghrib,isha")
                    dest.write_text(text, encoding="utf-8")
                    log.info("Timetable uploaded (%d lines)", len(text.splitlines()) - 1)
                    return self._json({"ok": True, "name": dest.name})
                if Path(name).suffix.lower() not in AUDIO_EXT:
                    raise ValueError("Please choose an audio file (mp3, wav, m4a, ogg ...)")
                svc.audio_dir.mkdir(exist_ok=True)
                (svc.audio_dir / name).write_bytes(data)
                log.info("Audio file added: %s (%.1f MB)", name, len(data) / 1e6)
                return self._json({"ok": True, "name": name, "files": svc.meta()["audio_files"]})

            req = json.loads(self._body() or b"{}")
            if p == "/api/config":
                cfg = req["config"]
                cfg.setdefault("general", {})["configured"] = True
                svc.apply(cfg, save=True)
                svc.auth.end_setup(self._setup_keep())  # setup is finished: the QR setup code stops working
                log.info("Settings saved")
                return self._json({"ok": True, "config": svc.cfg})
            if p == "/api/password":
                if not svc.box:
                    raise ValueError("Passwords are only used on AthanBox")
                if not svc.auth.setup_code and not svc.auth.verify(str(req.get("current") or "")):
                    raise ValueError("The current password is wrong")
                svc.auth.set_password(str(req.get("new") or ""))
                svc.auth.logout_others(self._token())
                log.info("Control panel password changed")
                return self._json({"ok": True})
            if p == "/api/factory-reset":
                if not svc.box:
                    raise ValueError("Factory reset is only available on AthanBox")
                if req.get("confirm") != "RESET":
                    raise ValueError("Type RESET to confirm")
                svc.factory_reset()
                return self._send(200, json.dumps({"ok": True}).encode(), extra={"Set-Cookie": (
                    f"{COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")})
            if p == "/api/setup/state":
                return self._json({"ok": True, "rev": svc.set_wizard(req.get("state"), str(req.get("client") or ""))})
            if p == "/api/setup/password":
                if not (svc.box and svc.auth.setup_code):
                    raise ValueError("Setup is already finished - change the password under Settings")
                if req.get("sticker"):
                    svc.auth.use_factory_password()
                else:
                    svc.auth.set_password(str(req.get("new") or ""))
                log.info("First-time setup: %s", "keeping the factory password" if req.get("sticker")
                         else "own password chosen")
                return self._json({"ok": True})
            if p == "/api/setup/usb":
                return self._json({"ok": True, **svc.setup_usb()})
            if p == "/api/setup/connect":
                return self._json(svc.setup_connect(req["target"]))
            if p == "/api/setup/finish":
                again = svc.configured()
                if again and not req.get("again"):
                    raise ValueError("Setup is already finished")
                cfg = req["config"]
                cfg.setdefault("general", {})["configured"] = True
                svc.apply(cfg, save=True)
                svc.auth.end_setup(self._setup_keep())
                svc.set_wizard({"finished": True}, "")
                log.info("Setup guide finished" if again else "First-time setup finished")
                return self._json({"ok": True})
            if p == "/api/kids/screen":   # the TV app page: kids mode on one screen
                svc.set_kids_screen(str(req.get("id") or ""), bool(req.get("on")))
                return self._json({"ok": True, "screens": kids.settings(svc.cfg)["screens"]})
            if p == "/api/screens/update":   # the TV app page: update one screen's app, or all of them
                n = svc.update_screens(str(req.get("id") or "")[:40])
                return self._json({"ok": True, "asked": n})
            if p == "/api/screens":
                svc.set_screens(bool(req.get("on")))
                return self._json({"ok": True, **svc.tv_links(self._page_host())})
            if p == "/api/provisioning":
                if not svc.box:
                    raise ValueError("Remote provisioning is only on AthanBox")
                return self._json({"ok": True, **svc.set_provisioning(req), "config": svc.cfg})
            if p == "/api/sites/phones/remove":   # the Sites page: remove a phone found by its MAC address
                n = svc.remove_phone_on(str(req.get("site") or ""), str(req.get("mac") or ""), bool(req.get("delete")))
                return self._json({"ok": True, "removed": n,
                                   "phones": svc.find_phones(str(req.get("q") or ""))})
            if p.startswith("/api/sites/"):   # the Sites page
                return self._json({"ok": True, **self._sites_post(p, req)})
            if p == "/api/provisioning/add":
                return self._json({"ok": True, **svc.add_provision_phone(req), "config": svc.cfg})
            if p == "/api/provisioning/phone":
                if not svc.box:
                    raise ValueError("Remote provisioning is only on AthanBox")
                return self._json({"ok": True, **svc.assign_provision_phone(req), "config": svc.cfg})
            if p == "/api/provisioning/wallpaper/reset":
                if not svc.box:
                    raise ValueError("Remote provisioning is only on AthanBox")
                return self._json({"ok": True, **svc.reset_wallpaper(req)})
            if p == "/api/provisioning/config/remove":
                return self._json({"ok": True, **svc.remove_phone_config(str(req.get("target") or ""))})
            if p == "/api/provisioning/update":
                return self._json({"ok": True, **svc.provision_now(req)})
            if p.startswith("/api/security/") and not svc.security:
                raise ValueError("Security settings are only on AthanBox")
            if p == "/api/security/fail2ban":
                svc.security.set_fail2ban(req)
                return self._json({"ok": True, **svc.security.state(self.client_address[0])})
            if p in ("/api/security/add", "/api/security/remove"):
                which = str(req.get("list") or "")
                if p.endswith("add"):
                    svc.security.add(which, str(req.get("ip") or ""), str(req.get("note") or ""),
                                     self.client_address[0], [box_ip(), *local_ips()])
                else:
                    svc.security.remove(which, str(req.get("ip") or ""))
                return self._json({"ok": True, **svc.security.state(self.client_address[0])})
            if p == "/api/security/unban":
                ips = req.get("ips") if isinstance(req.get("ips"), list) else [req.get("ip")]
                svc.security.request(unban=[str(x) for x in ips if x])
                return self._json({"ok": True})
            if p == "/api/security/refresh":
                svc.security.request()
                return self._json({"ok": True})
            if p == "/api/cameras/test":   # the Display page: the Test button on a camera
                return self._json({"ok": True, **cameras.test(req.get("camera") or {})})
            if p == "/api/live/test":
                return self._json({"ok": True, **svc.live.test(str(req.get("url") or ""))})
            if p == "/api/preview":
                return self._json({"ok": True, **svc.preview(req["config"], req.get("days", 7), req.get("start"))})
            if p == "/api/test":
                return self._json(svc.test(req))
            if p == "/api/stop":
                if svc.app:
                    svc.app.stop_audio()
                return self._json({"ok": True})
            if p == "/api/scheduler":
                cfg = copy.deepcopy(svc.cfg)
                cfg.setdefault("general", {})["scheduler_enabled"] = bool(req.get("enabled"))
                svc.apply(cfg, save=True)
                log.info("Automatic azan %s", "switched ON" if req.get("enabled") else "PAUSED")
                return self._json({"ok": True})
            if p == "/api/prayer":
                cfg = copy.deepcopy(svc.cfg)
                pr = cfg.setdefault("prayers", {})
                enabled = [x for x in pr.get("enabled", ADHAN_PRAYERS) if x != req["prayer"]]
                if req.get("enabled"):
                    enabled.append(req["prayer"])
                pr["enabled"] = [x for x in ADHAN_PRAYERS if x in enabled]
                svc.apply(cfg, save=True)
                log.info("%s azan %s", req["prayer"].title(), "on" if req.get("enabled") else "off")
                return self._json({"ok": True})
            if p == "/api/moon/check":   # the Ramadan page's "Check now": ask about Saudi Arabia's announcements
                moon = hijri.SIGHTING
                if moon is None:
                    raise ValueError("The moonsighting check isn't running")
                moon.check()
                return self._json({"ok": True, "moon": svc.moon_status()})
            if p == "/api/update/check":
                svc.check_updates()
                return self._json({"ok": True, **svc.update_status()})
            if p == "/api/update/apply":
                return self._json(svc.install("apply"))
            if p == "/api/update/rollback":
                return self._json(svc.install("rollback", req.get("name")))
            if p == "/api/update/auto":
                cfg = copy.deepcopy(svc.cfg)
                cfg.setdefault("general", {})["check_updates"] = bool(req.get("enabled"))
                svc.apply(cfg, save=True)
                return self._json({"ok": True})
            if p == "/api/delete-audio":
                f = svc.audio_dir / Path(req["name"]).name
                in_use = [k for k, v in svc.cfg.get("audio", {}).items() if isinstance(v, str)
                          and Path(v).name == f.name]
                if in_use:
                    raise ValueError(f"{f.name} is in use ({', '.join(in_use)}); choose another file first")
                f.unlink(missing_ok=True)
                return self._json({"ok": True, "files": svc.meta()["audio_files"]})
            if p == "/api/quit":
                if svc.box:
                    raise ValueError("AthanBox can't be quit from the control panel")
                self._json({"ok": True})
                log.info("Quit requested from the control panel")
                threading.Thread(target=svc.server.shutdown, daemon=True).start()
                return
            return self._json({"ok": False, "error": "unknown action"}, 404)
        except LoginError as exc:
            return self._json({"ok": False, "login": True, "error": str(exc)}, 403)
        except Exception as exc:
            if not isinstance(exc, (ValueError, KeyError, RuntimeError, FileNotFoundError)):
                log.exception("panel error")
            return self._json({"ok": False, "error": str(exc) or exc.__class__.__name__}, 400)

    do_HEAD = do_GET


    def _sites_post(self, p: str, req: dict) -> dict:
        reg = self.service.sites
        if p == "/api/sites/mode":
            reg.set_mode(str(req.get("mode") or ""))
        elif p == "/api/sites/group":
            reg.save_group(req)
        elif p == "/api/sites/group/delete":
            reg.delete_group(str(req.get("id") or ""))
        elif p == "/api/sites/add":
            reg.add(req, self.service.first_settings)
        elif p == "/api/sites/update":
            reg.update(req)
        elif p == "/api/sites/remove":
            reg.remove(str(req.get("code") or ""))
        elif p == "/api/sites/domains":
            reg.set_domains(req.get("domains"))
        else:
            raise ValueError("Unknown request")
        return reg.info()


class ProvisionHandler(Handler):
    """Remote provisioning's own port: only the provisioning links, nothing of the control panel."""

    def do_GET(self):
        if security.FILTER.blocked(self.client_address[0]):
            return self._send(403, b"Forbidden", "text/plain")
        p = urlparse(self.path).path
        if p.startswith(provision.PREFIX):
            return self._provision(p)
        return self._send(404, b"Not found", "text/plain")

    def do_POST(self):
        return self._send(404, b"Not found", "text/plain")

    def do_PUT(self):
        if security.FILTER.blocked(self.client_address[0]):
            return self._send(403, b"Forbidden", "text/plain")
        p = urlparse(self.path).path
        if p.startswith(provision.PREFIX):
            return self._provision_put(p)
        return self._send(404, b"Not found", "text/plain")

    do_HEAD = do_GET


PROV_PORT_LOCK = threading.Lock()   # remote provisioning's own port: one for the whole server


class PanelServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
            return json.loads(r.read()).get("app") == "azan-sip"
    except Exception:
        return False


def serve(config_path: str | Path = "config.toml", open_browser: bool = True, verbose: bool = False,
          box: bool = False):
    config_path = Path(config_path).resolve()
    setup_logging(config_path.parent, verbose)
    port = DEFAULT_PORT
    try:
        if config_path.exists():
            port = int(load_config(config_path).get("general", {}).get("port", DEFAULT_PORT))
    except Exception:
        pass
    url = f"http://127.0.0.1:{port}/"
    wait_for_port = os.environ.pop("AZAN_WAIT_FOR_PORT", "") == "1"  # set when restarting after an update
    if os.environ.pop("AZAN_NO_BROWSER", "") == "1":
        open_browser = False
    server = None
    deadline = time.monotonic() + (45 if wait_for_port else 0)
    while server is None:
        try:
            server = PanelServer(("0.0.0.0" if box else "127.0.0.1", port), Handler)
        except OSError:
            if time.monotonic() < deadline:
                time.sleep(0.5)
                continue
            break
    if server is None:
        if _already_running(port):
            log.info("AthanBox is already running - opening its control panel")
            if open_browser:
                webbrowser.open(url)
            return 0
        message_box(f"AthanBox could not start: port {port} is used by another program.\n"
                    f"Change [general] port in {config_path.name}.")
        return 1

    sites.track_threads()
    svc = Service(config_path)
    svc.server = server
    Handler.service = svc
    if box:
        svc.start_box()
        try:  # port 80 as well, so http://azan.local works without a port number
            web = PanelServer(("0.0.0.0", 80), Handler)
            svc.extra_servers.append(web)
            threading.Thread(target=web.serve_forever, kwargs={"poll_interval": 0.5}, name="http-80",
                             daemon=True).start()
        except OSError as exc:
            log.warning("Could not open port 80 (%s) - the panel is on port %d only", exc, port)
        log.info("AthanBox mode: control panel open to the network, password needed to change settings")
    svc.sites = sites.Sites(svc, svc.make_site)   # Group: the other sites, each with its own settings
    # Saudi Arabia's moonsighting announcements, for every site that follows them (hijri.py)
    hijri.SIGHTING = hijri.Sighting(svc.base, wanted=svc.follows_saudi,
                                    today=lambda: svc.app.now().date() if svc.app else date.today())
    threading.Thread(target=hijri.SIGHTING.run_forever, name="moon-sighting", daemon=True).start()
    log.info("AthanBox %s - control panel at %s", VERSION, url)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    threading.Thread(target=svc.auto_update_checker, name="update-check", daemon=True).start()
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for extra in svc.extra_servers:
            extra.shutdown()
            extra.server_close()
        svc.shutdown()
        server.server_close()
        log.info("AthanBox stopped")
    return 0


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="AthanBox")
    ap.add_argument("-c", "--config", default=None)
    ap.add_argument("--background", action="store_true", help="don't open the browser")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    cfg = args.config or str(app_dir() / "config.toml")
    try:
        sys.exit(serve(cfg, open_browser=not args.background, verbose=args.verbose))
    except Exception as exc:
        logging.getLogger("azan-sip").exception("fatal error")
        message_box(f"AthanBox stopped because of an error:\n\n{exc}\n\nSee azan.log for details.")
        sys.exit(1)


if __name__ == "__main__":
    main()

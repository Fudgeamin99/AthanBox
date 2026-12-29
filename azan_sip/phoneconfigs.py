"""Phone configs on Phones › Remote provisioning: download a phone's config, and upload configs to the phones.

Download: a zip with what AthanBox sends the phone (the files it downloads from its provisioning link) and the
settings the phone sent back itself. Yealink phones upload <mac>-local.cfg, the settings changed on the phone
or its web page, each time it changes (static.auto_provision.custom.sync, in AthanBox's shared file). Polycom
phones upload <mac>-phone.cfg (changed on the phone) and <mac>-web.cfg (changed on its web page) each time they
change. Both upload with an HTTP PUT to the same link they download from (provision.Provisioner.put).

Upload: a config file for one phone, or for every Yealink or every Polycom phone. AthanBox adds it to what the
phone downloads, after AthanBox's shared settings (so the file can change them) and before the phone's AthanBox
lines (so the azan line, its password, auto-answer, the Quran keys and the wallpaper stay as AthanBox sets them).
A Yealink file is "key = value" lines; a Polycom file is the usual XML (<polycomConfig ... />).

Everything is kept in phone-configs/ next to config.toml: /opt/azan-sip on a Debian box, the /data volume in
Docker, and sites/<code>/ for another site in Group mode.
"""
from __future__ import annotations

import io
import json
import re
import shutil
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

DIR = "phone-configs"
FROM, TO = "from-phone", "to-phone"
MAX_SIZE = 256_000
BRANDS = ("yealink", "polycom")
# what the phones upload: Yealink <mac>-local.cfg, Polycom <mac>-phone.cfg and <mac>-web.cfg
FROM_PHONE = {"yealink": re.compile(r"^([0-9a-f]{12})-local\.cfg$"),
              "polycom": re.compile(r"^([0-9a-f]{12})-(?:phone|web)\.cfg$")}
_TARGET = re.compile(r"^(?:[0-9a-f]{12}|all-yealink|all-polycom)$")
_YEALINK_LINE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-\[\]]*\s*=.*$")


def folder(base: Path) -> Path:
    return Path(base) / DIR


def _write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


# ------------------------------------------------------------------ from the phones
def save_from_phone(base: Path, name: str, data: bytes):
    _write(folder(base) / FROM / name, data)


def read_from_phone(base: Path, name: str) -> bytes | None:
    f = folder(base) / FROM / name
    return f.read_bytes() if f.is_file() else None


def from_phone(base: Path, phone_mac: str) -> list[dict]:
    """The files a phone sent back, newest first: [{"file", "ago", "size"}]."""
    d = folder(base) / FROM
    if not d.is_dir():
        return []
    now = time.time()
    out = [{"file": f.name, "ago": int(now - f.stat().st_mtime), "size": f.stat().st_size}
           for f in d.glob(f"{phone_mac}-*.cfg") if f.is_file()]
    return sorted(out, key=lambda x: x["ago"])


# ------------------------------------------------------------------ to the phones
def detect(text: str) -> str:
    """"polycom" for an XML file, "yealink" for "key = value" lines."""
    return "polycom" if text.lstrip().startswith("<") else "yealink"


def check(data: bytes, want: str = "") -> tuple[str, str]:
    """(brand, text) of an uploaded config, or ValueError with a message for the person uploading it.
    `want`: the phone's brand when it's known ("yealink" or "polycom")."""
    if len(data) > MAX_SIZE:
        raise ValueError(f"That file is too big for a phone config ({len(data) // 1000} KB). The most is {MAX_SIZE // 1000} KB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("That isn't a phone config: choose a .cfg (Yealink) or .cfg / .xml (Polycom) text file") from None
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise ValueError("That file is empty")
    brand = detect(text)
    if want and brand != want:
        raise ValueError(f"That's a {brand.title()} config, but this phone is a {want.title()}. "
                         f"{'A Yealink config has key = value lines' if want == 'yealink' else 'A Polycom config is an XML file'}")
    if brand == "polycom":
        if re.search(r"<!(?:DOCTYPE|ENTITY)", text, re.I):
            raise ValueError("A Polycom config can't have a DOCTYPE or ENTITY line. Take it out and upload it again")
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            raise ValueError(f"That Polycom config isn't valid XML ({exc}). Check the file and upload it again") from None
        if not any(el.attrib for el in root.iter()):
            raise ValueError("That Polycom config has no settings in it (they're attributes, such as "
                             "<polycomConfig up.backlight.idleIntensity=\"1\" />)")
        return brand, text if text.endswith("\n") else text + "\n"
    out = []
    for i, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            if i == 1 and s.startswith("#!version"):
                continue   # AthanBox's file has its own
            out.append(s)
            continue
        if not _YEALINK_LINE.match(s):
            raise ValueError(f"Line {i} of that Yealink config isn't a setting: \u201c{s[:60]}\u201d. "
                             "Each line is key = value, or a comment starting with #")
        out.append(s)
    while out and not out[-1]:
        out.pop()
    if not any(x and not x.startswith("#") for x in out):
        raise ValueError("That Yealink config has no settings in it (lines such as phone_setting.backlight_time = 60)")
    return brand, "\n".join(out) + "\n"


def _meta_file(base: Path, target: str) -> Path:
    return folder(base) / TO / f"{target}.json"


def save_upload(base: Path, target: str, data: bytes, filename: str = "", want: str = "") -> dict:
    """Keep an uploaded config for a phone (its MAC address) or every phone of a brand ("all-yealink",
    "all-polycom"; "all" picks the brand from the file)."""
    if target == "all":
        brand, _ = check(data)
        target = f"all-{brand}"
    elif target.startswith("all-"):
        want = target[4:]
    if not _TARGET.match(target):
        raise ValueError("Choose a phone to upload the config to")
    brand, text = check(data, want)
    remove_upload(base, target)
    _write(folder(base) / TO / f"{target}.{brand}.cfg", text.encode("utf-8"))
    name = re.sub(r"[^\w\-. ()]+", "_", Path(filename or "").name)[:80] or f"{target}.cfg"
    meta = {"brand": brand, "name": name, "at": time.time(), "size": len(text.encode("utf-8"))}
    _write(_meta_file(base, target), json.dumps(meta).encode())
    return {"target": target, **meta}


def uploaded(base: Path, target: str) -> dict | None:
    """The config uploaded for a phone or every phone of a brand: {"brand", "name", "ago", "size"}."""
    try:
        meta = json.loads(_meta_file(base, target).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not (folder(base) / TO / f"{target}.{meta.get('brand')}.cfg").is_file():
        return None
    return {"brand": meta.get("brand", ""), "name": meta.get("name", ""), "size": meta.get("size", 0),
            "ago": int(time.time() - float(meta.get("at") or 0))}


def uploaded_text(base: Path | None, target: str, brand: str) -> str:
    """The uploaded config's text, if there's one for this brand ("" if not)."""
    if base is None:
        return ""
    f = folder(base) / TO / f"{target}.{brand}.cfg"
    try:
        return f.read_text(encoding="utf-8") if f.is_file() else ""
    except OSError:
        return ""


def remove_upload(base: Path, target: str) -> bool:
    if not _TARGET.match(target):
        return False
    gone = False
    for b in BRANDS:
        f = folder(base) / TO / f"{target}.{b}.cfg"
        if f.is_file():
            f.unlink(missing_ok=True)
            gone = True
    _meta_file(base, target).unlink(missing_ok=True)
    return gone


def forget(base: Path, phone_mac: str):
    """A phone taken off remote provisioning: its uploaded config goes (so a new phone with that MAC address
    doesn't get it), and so does its own wallpaper (wallpaper.py). What it sent back stays, as a backup of its
    settings."""
    remove_upload(base, phone_mac)
    if re.fullmatch(r"[0-9a-f]{12}", phone_mac or ""):
        shutil.rmtree(folder(base) / "wallpaper-phones" / phone_mac, ignore_errors=True)


# ------------------------------------------------------------------ the download
README = """Phone config from AthanBox
==========================

from-athanbox/   The files this phone downloads from AthanBox's provisioning link, exactly as AthanBox
                 sends them today (with the SIP passwords of its AthanBox lines).
from-the-phone/  Settings the phone sent back itself: the ones changed on the phone or its web page.
                 Yealink sends <mac>-local.cfg, Polycom <mac>-phone.cfg and <mac>-web.cfg, each time they
                 change. Empty until a setting has changed on the phone since AthanBox 0.19.0.
uploaded/        The config uploaded on AthanBox for this phone, or for every phone of its brand.

To send a config to a phone: Phones > Remote provisioning, open the phone, Upload a config.
"""


def bundle(phones: list[dict]) -> bytes:
    """A zip of one or more phones' configs. Each phone: {"folder", "athanbox": {name: text}, "phone": {name:
    bytes}, "uploaded": {name: text}}."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.txt", README)
        for ph in phones:
            top = f"{ph['folder']}/" if len(phones) > 1 else ""
            for part, key in (("from-athanbox", "athanbox"), ("from-the-phone", "phone"), ("uploaded", "uploaded")):
                files = ph.get(key) or {}
                if not files:
                    z.writestr(f"{top}{part}/", "")
                for name, body in files.items():
                    z.writestr(f"{top}{part}/{name}", body)
    return buf.getvalue()

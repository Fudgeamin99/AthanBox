"""The phones' wallpaper (Phones › Remote provisioning › Link settings › Phone wallpaper): AthanBox's own (the
Shahada, white on black, in azan_sip/wallpapers/) unless a picture of your own has been chosen.

The control panel makes the picture at each screen size in the browser (so AthanBox needs no image library) and
sends the four JPEGs here. They're kept in phone-configs/wallpaper/ next to config.toml: /opt/azan-sip on a Debian
box (an update keeps phone-configs/), the /data volume in Docker, and sites/<code>/ for another site. Each picture
has its own id in its file names (athanbox-wallpaper-<id>-480x272.jpg), so a phone downloads a new one as soon as it
changes. "Back to AthanBox's wallpaper" removes the folder, and the phones get AthanBox's own again.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from pathlib import Path

from . import phoneconfigs

SIZES = ("320x240", "480x272", "800x480", "1024x600")
MAX_SIZE = 1_000_000   # each picture; a 1024x600 photo is about 150 KB as the panel saves it
FIT = ("fill", "fit")   # fill: cropped to fill the screen; fit: the whole picture, with black bars
INFO = "wallpaper.json"
_ID = re.compile(r"^[0-9a-f]{8}$")


def folder(base: Path) -> Path:
    return phoneconfigs.folder(base) / "wallpaper"


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    """(width, height) of a JPEG, or None if it isn't one."""
    if not data.startswith(b"\xff\xd8\xff"):
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:   # padding
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg = int.from_bytes(data[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):   # a frame header: its size
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        if seg < 2:
            return None
        i += 2 + seg
    return None


def current(base: Path | None) -> dict | None:
    """The picture of your own, {"id", "name", "fit", "at"}, or None for AthanBox's wallpaper."""
    if base is None:
        return None
    d = folder(base)
    try:
        info = json.loads((d / INFO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(info, dict) or not _ID.match(str(info.get("id") or "")):
        return None
    if not all((d / f"{s}.jpg").is_file() for s in SIZES):
        return None
    return {"id": info["id"], "name": str(info.get("name") or ""), "fit": info.get("fit") if info.get("fit") in FIT else "fill",
            "at": float(info.get("at") or 0)}


def file_name(size: str, own: dict | None) -> str:
    """The name the phones download the wallpaper by, at one screen size."""
    return f"athanbox-wallpaper-{own['id']}-{size}.jpg" if own else f"athanbox-wallpaper-{size}.jpg"


def path(base: Path | None, size: str, ident: str) -> Path | None:
    """The picture of your own at one size, if `ident` is still the one in use (an old id: None)."""
    own = current(base)
    if not own or own["id"] != ident or size not in SIZES:
        return None
    return folder(base) / f"{size}.jpg"


def save(base: Path, images: dict[str, bytes], name: str = "", fit: str = "fill") -> dict:
    """Keep a picture of your own: `images` has a JPEG at each of SIZES, made to that size."""
    for s in SIZES:
        data = images.get(s)
        if not data:
            raise ValueError(f"The picture at {s.replace('x', ' x ')} is missing. Choose the picture again")
        if len(data) > MAX_SIZE:
            raise ValueError("The picture is too large. Choose a smaller one")
        w, h = (int(x) for x in s.split("x"))
        if jpeg_size(data) != (w, h):
            raise ValueError("That isn't a picture AthanBox can send to the phones. Choose a JPG or PNG picture")
    ident = hashlib.sha256(b"".join(images[s] for s in SIZES)).hexdigest()[:8]
    name = re.sub(r"[\x00-\x1f<>]+", "", Path(str(name or "")).name)[:120]
    d = folder(base)
    tmp = d.with_name("wallpaper.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for s in SIZES:
        (tmp / f"{s}.jpg").write_bytes(images[s])
    info = {"id": ident, "name": name, "fit": fit if fit in FIT else "fill", "at": time.time()}
    (tmp / INFO).write_text(json.dumps(info), encoding="utf-8")
    shutil.rmtree(d, ignore_errors=True)
    tmp.replace(d)
    return info


def remove(base: Path) -> bool:
    """Back to AthanBox's wallpaper. True if there was a picture of your own."""
    d = folder(base)
    had = d.exists()
    shutil.rmtree(d, ignore_errors=True)
    return had

"""The prayer-times screen on an old iPad (iOS 12, Safari 12.1): python3 -m unittest discover -s tests

An iPad Air, iPad mini 2 or 3 stays on iOS 12. One piece of JavaScript its Safari can't read stops the
whole page (it stays on the splash screen), so the screen's scripts keep to what Safari 12.1 understands.
These checks catch the usual newcomers; they can't run Safari 12 itself."""
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "azan_sip" / "static"


def scripts(html: str) -> str:
    return "\n".join(re.findall(r"<script>(.*?)</script>", html, re.S))


def styles(html: str) -> str:
    return "\n".join(re.findall(r"<style>(.*?)</style>", html, re.S))


# What Safari 12.1 can't read (each stops the page), or doesn't have (it stops the page where it's used)
JS_TOO_NEW = {
    "optional chaining ?.": r"\?\.(?!\d)",
    "?? (nullish coalescing)": r"\?\?",
    "||= / &&=": r"(\|\||&&)=",
    "numeric separator (1_000)": r"\b\d+_\d+\b",
    "regex lookbehind": r"\(\?<[=!]",
    "replaceAll()": r"\.replaceAll\(",
    "matchAll()": r"\.matchAll\(",
    ".at()": r"\.at\(",
    "structuredClone()": r"\bstructuredClone\(",
    "replaceChildren()": r"\.replaceChildren\(",
    "Promise.allSettled / any": r"Promise\.(allSettled|any)\(",
    "Object.hasOwn": r"Object\.hasOwn\(",
    "findLast()": r"\.findLast(Index)?\(",
    "toSorted / toReversed": r"\.to(Sorted|Reversed|Spliced)\(",
    "ResizeObserver": r"\bResizeObserver\b",
    "requestIdleCallback": r"\brequestIdleCallback\(",
    "matchMedia(...).addEventListener (Safari 14)": r"matchMedia\([^)]*\)\.addEventListener",
}

# CSS that Safari 12 drops, which nothing puts back (gap in flexbox and aspect-ratio are put back by legacy.js)
CSS_TOO_NEW = {
    "inset: (use top/right/bottom/left)": r"(?<![-\w])inset\s*:",
    "clamp() (use max(a, min(b, c)))": r"\bclamp\(",
    ":is() / :where() / :has()": r":(is|where|has)\(",
}


class OldIpad(unittest.TestCase):
    def setUp(self):
        self.html = (STATIC / "display.html").read_text(encoding="utf-8")
        self.js = {"display.html": scripts(self.html), "box.js": (STATIC / "box.js").read_text(encoding="utf-8"),
                   "legacy.js": (STATIC / "legacy.js").read_text(encoding="utf-8")}

    def test_scripts_safari_12_reads(self):
        for name, src in self.js.items():
            for what, pat in JS_TOO_NEW.items():
                for m in re.finditer(pat, src, re.M):
                    line = src[:m.start()].count("\n") + 1
                    self.fail(f"{name}: {what} at line {line} of its script, which an iPad on iOS 12 can't run: "
                              f"{src.splitlines()[line - 1].strip()[:120]}")

    def test_styles_safari_12_keeps(self):
        for name, css in {"display.html": styles(self.html), "box.css": (STATIC / "box.css").read_text(encoding="utf-8")}.items():
            for what, pat in CSS_TOO_NEW.items():
                self.assertIsNone(re.search(pat, css), f"{name}: {what} is ignored by an iPad on iOS 12")

    def test_color_mix_has_a_fallback(self):
        css = styles(self.html)
        for m in re.finditer(r"([\w-]+)\s*:[^;{}]*color-mix\(", css):
            rule = css[css.rfind("{", 0, m.start()):m.start()]
            self.assertRegex(rule, rf"(^|[;{{\s]){re.escape(m.group(1))}\s*:",
                             f"{m.group(1)} with color-mix() needs the same property without it first, for iOS 12")

    def test_legacy_help_loads_first(self):
        # in <head>, before the page's own script, so it's there when the page first draws itself
        self.assertLess(self.html.index('<script src="static/legacy.js"></script>'), self.html.index("<script>"))
        legacy = self.js["legacy.js"]
        self.assertNotRegex(legacy, r"\b(let|const)\b|=>|`", "legacy.js is written for old browsers: var and functions")

    def test_old_fullscreen_name(self):
        # an iPad on iOS 12 only knows the webkit names
        self.assertIn("webkitFullscreenElement", self.js["display.html"])
        self.assertIn("webkitfullscreenchange", self.js["display.html"])


class FreshFiles(unittest.TestCase):
    def test_pages_ask_for_this_versions_files(self):
        # browsers keep static files for a day: after an update a page must not use yesterday's box.js
        from azan_sip import web
        for name in ("display.html", "index.html", "setup.html", "sites.html"):
            body = web.page(name).decode("utf-8")
            refs = re.findall(r'(?:src|href)="(static/[^"]+)"', body)
            for ref in refs:
                self.assertTrue(ref.endswith("?v=" + web.VERSION), f"{name}: {ref} has no version")
        self.assertIn("static/box.js?v=", web.page("display.html").decode("utf-8"))


if __name__ == "__main__":
    unittest.main()


class KidsSmallScreens(unittest.TestCase):
    """Kids mode on an iPad or phone (Box 0.22.4)."""
    def setUp(self):
        self.html = (STATIC / "display.html").read_text(encoding="utf-8")

    def test_kids_screen_hides_crypto_and_gold(self):
        js = scripts(self.html)
        self.assertIn('noC = st.crypto_button === false || !!KIDS', js)
        self.assertIn('noG = st.gold_button === false || !!KIDS', js)

    def test_squarer_screens_have_their_own_kids_cards(self):
        self.assertIn("@media (min-aspect-ratio:1/1) and (max-aspect-ratio:16/10)", styles(self.html))

    def test_tv_app_keeps_its_buttons(self):
        self.assertNotIn('L.buttons === "auto" || TV', scripts(self.html))

    def test_ios_azan_plays_when_muted(self):
        js = scripts(self.html)
        self.assertIn("function holdSound()", js)
        self.assertIn("holdSound();", js)


class Ipad0225(unittest.TestCase):
    """Box 0.22.5: kids mode with Makkah live or the Calendar, Gold and the bottom bar on an iPad."""
    def setUp(self):
        self.html = (STATIC / "display.html").read_text(encoding="utf-8")

    def test_stars_chart_hides_with_makkah_live(self):
        css = styles(self.html)
        self.assertNotIn(".kids:not(.live)", css)   # .live is on body, .kids on html
        self.assertIn(".kids body:not(.live) .kstars.on", css)

    def test_no_grid_buttons(self):   # Safari 12 can't make a button a grid
        self.assertNotIn("place-items:center;width:calc(var(--hs)", styles(self.html))

    def test_gold_tiles_measured_from_their_parts(self):
        self.assertIn("function tileHeight(", scripts(self.html))


class Ipad0226(unittest.TestCase):
    """Box 0.22.6: no re-draw loop on an old iPad, Makkah live's sound on kids screens."""
    def setUp(self):
        self.html = (STATIC / "display.html").read_text(encoding="utf-8")
        self.legacy = (STATIC / "legacy.js").read_text(encoding="utf-8")

    def test_refit_only_refits(self):
        self.assertIn("window.legacyRefit = true", self.legacy)
        for what in ("fitGold(", "fitCrypto(", "fitCal("):
            self.assertIn("window.legacyRefit ? " + what, scripts(self.html))

    def test_kids_have_live_sound_button(self):
        self.assertNotIn(".kids .sound{display:none}", styles(self.html))
        self.assertIn('"azanKidsLiveSound"', scripts(self.html))

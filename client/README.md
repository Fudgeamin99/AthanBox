# AthanBox Client (for a Dell Wyse or a laptop)

A TV screen for AthanBox, on a Dell Wyse thin client, a laptop or any small computer running
Debian, 64-bit or 32-bit (Debian 12's i386 for a 32-bit computer).
The Wyse connects to AthanBox over the network, shows its prayer-times screen full screen on the TV,
and plays the azan through the TV's speakers at the same moment as the phones. Its volume is its
own. Install instructions for users are in the main [README](../README.md#a-tv-screen-on-a-dell-wyse-or-a-laptop).

## How it works

```
TV ── HDMI ── Wyse: Chromium (kiosk, in cage) ──> azan-sip-client on 127.0.0.1:8771 ──LAN──> AthanBox (/tv)
Phone or computer ──LAN──> azan-sip-client on port 8772 (Screen settings only)
```

- **azan-sip-client.service** runs `azan_client.py serve`. It passes the kiosk's requests on to the
  AthanBox's TV app (`/tv`, `/api/tv`, the recordings and the rest), reading only: anything that would
  change a setting is refused. It sets the azan's volume in `/api/tv` to this screen's own, and adds
  `web/screen.js` to the page (the *Screen settings* button, and *Connecting to AthanBox*
  while AthanBox can't be reached, back to the prayer times by itself when it answers).
- **From a phone or computer:** `serve` also listens on port 8772 (`AZAN_CLIENT_REMOTE_PORT`, 0 for
  none) on every network address, for Screen settings and its API only (never AthanBox's pages). A
  browser that isn't signed in gets `web/signin.html`: it asks for a code, which `web/code.js` shows
  on the TV (on the prayer times, the Connecting page and Screen settings) for 5 minutes. The right
  code sets an `HttpOnly`, `SameSite=Strict` cookie good for 90 days; only its SHA-256 is kept, in
  `/var/lib/azan-sip-client/sessions.json`. Five wrong codes end a code and ten in an hour stop new
  ones for the hour. Posts must be JSON and, when the browser says where from, from this address.
  The status a phone gets never includes the code. Only the TV can switch it off (`"remote": false`
  in `client.json`) or sign everyone out. *Play a test chime on the TV* is played by `code.js` on
  the TV.
- **azan-sip-client-screen.service** runs `kiosk.sh` in cage on the first console, like AthanBox's
  own screen (`packaging/box/screen.sh`). It picks the TV's sound output at every start, or the
  computer's own speakers when no TV is plugged in (switching a laptop's built-in speaker on).
  It runs `azan-sip-client watch-screens` alongside the browser, which keeps the list of screens
  cage shows (from `wayland-info`) in `/var/lib/azan-sip-client/screens.json`. When a screen is
  plugged in or out it stops the browser, and `kiosk.sh` picks the sound output again and starts
  a new one, which cage sizes to the screens there are now (cage before 0.2, in Debian 12, leaves
  the old window the size of both screens when one is unplugged).
- **Two screens or more** (two TVs, or a laptop and a TV): cage spreads the browser over all of
  them, and the client opens `/client/wall`, which puts a copy of the prayer times where each screen
  is. The first copy plays the azan; the others get `mirror=1` and the client answers their
  `/api/tv` with volume 0 (and Makkah live is muted in them), so it's heard once. A laptop's own
  screen is left out while its lid is closed. Unplugging a screen goes back to one by itself.
- **Volume buttons** on the prayer times (with the mouse, or **+**, **−** and a keyboard's volume
  keys) change this screen's volume in steps of 10, with a short note at the new volume. The
  volume is the azan's and Makkah live's: `screen.js` sets the live video's own volume to match.
  When the volume changes anywhere else (Screen settings, a phone, `azan-sip-client volume`),
  `screen.js` shows it at the top of the screen for a few seconds.
- **Makkah live's sound** is `"live_sound"` in `client.json`, switched in Screen settings. The TV
  app keeps its own choice (its *Sound on/off* button on the video) in the browser, as
  `azanLiveSound`, and in its `LV` object while it runs: `screen.js` sets both to match, and when
  that button is pressed it sets `"live_sound"` in turn. Until it is first set, `screen.js` sets
  it from the TV app's own choice. The TV app still keeps Makkah live quiet while the azan plays.
- **What the screen shows** (the prayer times alone, Makkah live, Crypto, Gold, Calendar, All cameras or one camera)
  is switched in Screen settings, on the TV or from a phone, under *What the TV shows*, or over SSH
  with `azan-sip-client show [what]`. `screen.js` tells the client every few seconds what the TV app
  shows and can show (`POST /client/api/showing`, from the TV only). A choice is
  `POST /client/api/view` (`{"show": "live"}`, or `times`, `crypto`, `gold`, `calendar`, `all`, `cam:<id>`); `screen.js`
  picks it up within 2 seconds and calls the TV app's own `setLive`, `setGrid`, `setCrypto`, `setGold` or `setCal`, as
  its buttons would, so the TV app keeps it for next time. Screen settings left open on the TV goes
  back to the prayer times by itself when a phone makes a choice. Nothing changes on AthanBox.
- **Updates:** *Update now* in Screen settings writes `/var/lib/azan-sip-client/update-now`;
  `azan-sip-client-update.path` sees it and starts `azan-sip-client-update.service`, which runs
  `azan_client.py update` as root. That downloads `azan-sip-client_<version>_all.deb` from the
  newest of the client's own releases on GitHub (tagged `client-v<version>`), checks GitHub's SHA-256 for it and that it is this package at that
  version, and installs it with apt, which restarts the client and the screen. It takes nothing but
  the trigger from the client's own (unprivileged) files. Progress is in
  `/var/lib/azan-sip-client-update/state.json`.
- **Update from AthanBox** (0.8.0, with AthanBox 0.14.0): *Update* on AthanBox's TV app page
  (Screen updates) puts `"app_update": <number>` in AthanBox's answers to this screen's `/api/tv`.
  The client sees it as it passes the answer on and writes `update-now`, as *Update now* does, once
  for each number (kept in `/var/lib/azan-sip-client/update-asked`). While an update runs, the client
  adds `update_step=` to `/api/tv` so the TV app page shows how it's going. AthanBox knows the
  client's version from the `User-Agent` the client already sends.
- **Shut down** in Screen settings (on the TV or from a phone) writes
  `/var/lib/azan-sip-client/shutdown-now`; `azan-sip-client-shutdown.path` sees it and starts
  `azan-sip-client-shutdown.service`, which runs `azan_client.py shutdown` as root. That runs
  `systemctl poweroff` if the file was written in the last two minutes, and reads nothing in it.
- **Laptops** keep running with the lid closed (`/etc/systemd/logind.conf.d/azan-sip-client.conf`,
  removed again when the package is removed).
- **32-bit:** the package is `Architecture: all` (Python and shell only), so the same .deb installs on
  64-bit and 32-bit Debian. CI installs it on Debian 12 and 13 (amd64) and Debian 12 (i386).
- **Screen settings** (`/client/`, or press **S** on a keyboard) chooses AthanBox (by address or by
  searching the network), the screen's name on AthanBox's TV app page, what it shows, the volume,
  Makkah live's sound, updates and shutting down. With
  several screens it opens on the first one.
- AthanBox sees the Wyse like any other TV screen: *Let TV screens connect* must be on, and the
  screen is listed on the TV app page under its name.
- Settings are kept in `/var/lib/azan-sip-client/client.json`.

It works with any AthanBox that has the TV app: AthanBox, or the desktop app 1.10.0 or newer. The
volume of its own needs AthanBox 0.4.3 or newer.

## Commands

```sh
azan-sip-client status                  # which AthanBox, connected or not, the volume
azan-sip-client search                  # find AthanBoxes on the network
azan-sip-client connect 192.168.1.20    # show this AthanBox (--name "Main hall" for its name)
azan-sip-client volume 60               # the azan's volume on this screen, 0-100
azan-sip-client update --check          # is there a newer client?
azan-sip-client update                  # install it (as root)
```

`AZAN_CHROMIUM_FLAGS` in `/etc/default/azan-sip-client` adds flags to the screen's browser, such
as `--force-device-scale-factor=1.5` to make everything bigger.

## Building and testing

```sh
sh client/build-deb.sh                  # client/dist/azan-sip-client_<version>_all.deb
python3 -m unittest discover -s client  # the tests
sh client/test-two-screens.sh           # as root in a throwaway Debian container: two screens in cage
```

The version is `__version__` in `azan_client.py`. The client has its own releases, apart from the
AthanBox's: set the new version there, add a `## x.y.z - title` section at the top of
[`CHANGELOG.md`](CHANGELOG.md), point the install link in the main README at `client-vx.y.z`, and
merge it to main. `.github/workflows/client-release.yml` then publishes release `client-vx.y.z`
with the package attached as `azan-sip-client.deb` and `azan-sip-client_x.y.z_all.deb`. It isn't
marked as the repository's latest release, which stays AthanBox's, so AthanBox and its Docker image
don't change. (AthanBox releases up to 0.7.2 carried the client, and client 0.3.0 looks for updates
there: while AthanBox's latest release still has a client package, the workflow swaps it for the new
one, so 0.3.0 screens can update from their button.)

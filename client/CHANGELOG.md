# Azan SIP Client changelog

Versions of the Azan SIP Client, the TV screen for an Azan SIP Box on a Dell Wyse or a laptop. The
client has its own releases, tagged `client-vx.y.z`, apart from the Box's (`box-vx.y.z`), so a change
to the client never makes a new Box version or Docker image. To publish a version, set
`__version__` in `azan_client.py`, add a new `## x.y.z - title` section at the top, point the
install link in the README at the new tag, and merge it to main: the release is created by itself.

## 0.8.2 - Calendar in Screen settings

- **Calendar:** **What the screen shows** in Screen settings now offers **Calendar**, the new Islamic calendar view from AthanBox 0.15.0, next to Makkah live, Crypto and Gold. `azan-sip-client show calendar` does the same over SSH. With an older AthanBox the choice isn't offered.

## 0.8.1 - Gold in Screen settings

- **Gold:** **What the screen shows** in Screen settings now offers **Gold**, the new gold prices view from AthanBox 0.14.12, next to Makkah live and Crypto. `azan-sip-client show gold` does the same over SSH. With an older AthanBox the choice isn't offered.

## 0.8.0 - Updated from AthanBox's control panel

- **Update from AthanBox:** AthanBox 0.14.0's **TV app** page has a **Screen updates** card listing each Wyse with its client version. **Update** next to it (or **Update all screens**) makes the Wyse update itself, the same as **Update now** in its Screen settings: it downloads the new client from GitHub, installs it and restarts the screen. Once for each press, even with two TVs on one Wyse.
- **AthanBox sees how it's going:** the card shows *Downloading the update*, *Installing the update* or *The last update didn't work* for that screen, and the new version once it's back.
- **Screens with 0.5.2 or newer** get this version from **Update now** in Screen settings. After that, updates can come from AthanBox.
- **Box and Docker:** the button is in AthanBox 0.14.0 (Debian: Settings → Updates; Docker: **Update** or `docker compose pull && docker compose up -d`). With an older AthanBox, the client works as before.

## 0.7.0 - Switch screens from a phone

- **What the TV shows** in Screen settings: switch the TV between the **Prayer times**, **Makkah live**, **Crypto**, **All cameras** and each camera from a phone or computer (port 8772, signed in with the code on the TV), or on the TV itself. No mouse needed on the Wyse. The TV changes within 2 seconds, with a short *Showing Makkah live* note at the top, and keeps it the next time it starts, the same as pressing its own buttons.
- **It lists what that screen can show:** Crypto only when AthanBox has it switched on, and AthanBox's cameras and the Wyse's own cameras by name. The one showing now is highlighted.
- **Screen settings left open on the TV** goes back to the prayer times by itself when a phone chooses a screen.
- **Over SSH:** `azan-sip-client show` lists them, and `azan-sip-client show "Makkah live"` (or `times`, `crypto`, `all`, or a camera's name) switches. `azan-sip-client status` says what's showing.
- **With two TVs** on one Wyse, both switch.
- **Screens with 0.5.2 or newer** get it from **Update now** in Screen settings.
- **Box and Docker:** nothing changes. It uses the TV app's own buttons, so it works with the AthanBox already installed.

## 0.6.1 - Cameras added on the screen itself

- **Cameras in Screen settings:** add Reolink cameras on the Wyse itself, on the TV or from a phone or computer signed in to Screen settings: a name, the camera's address, username and password, Fluent or Clear picture, and the channel. **Test** shows a picture from the camera. They show with **Camera** on the prayer times, next to AthanBox's own cameras (if it has any), and in **All cameras**.
- **Nothing goes through AthanBox:** the cameras, their addresses and passwords are kept on the Wyse only (its settings file is now readable by the client alone), and the Wyse reads them straight from the camera with ffmpeg. AthanBox doesn't know they exist, so the camera only has to be on the Wyse's network. A saved password is never shown again in Screen settings: leave it empty to keep it.
- **Screens with 0.5.2 or newer** get it from **Update now** in Screen settings.
- **Box and Docker:** nothing changes.

## 0.6.0 - Reads cameras itself

- **Cameras read by the screen itself:** a camera set to **Screens read it themselves** on AthanBox's Display page (AthanBox 0.13.2) is read by the Wyse from the camera, with ffmpeg, instead of through AthanBox. For AthanBox on a cloud server that can't reach the cameras at home, say. The screen shows it as before: one camera, or all of them in the grid. ffmpeg runs only while the screen shows the camera, copies the video without re-encoding it, and keeps it in memory.
- **If the Wyse can't reach the camera** (or ffmpeg isn't installed), the camera goes through AthanBox as before, and the Wyse tries it again after 5 minutes.
- **ffmpeg** is installed with this version (apt installs it with the update). On a Wyse with little room left, it can be removed (`apt remove ffmpeg`): AthanBox Client still works without it, with every camera through AthanBox.
- **Screens with 0.5.2 or newer** get it from **Update now** in Screen settings.
- **Box and Docker:** the switch is AthanBox 0.13.2.

## 0.5.4 - Stars for kids mode

- AthanBox 0.8.0's **kids mode** works on the Wyse: when a kids screen asks "Did you pray?", pressing **Yes** (a tap, or OK on the remote) now reaches AthanBox and earns the star. The client passes on only that, so the screen still can't change AthanBox's settings.
- **Screens with 0.5.2 or newer** get it from **Update now** in Screen settings.
- **Box and Docker:** kids mode itself is AthanBox 0.8.0.

## 0.5.3 - Shut down in Screen settings

- **Shut down** in Screen settings turns the Wyse (or laptop) off, on the TV or from a phone or computer. It asks *Shut down now?* first, and *Yes, shut down* turns it off. The prayer times and the azan stop on that screen until it's switched back on with its power button.
- It works like Update now: the client writes `/var/lib/azan-sip-client/shutdown-now`, and `azan-sip-client-shutdown.path` starts `azan-sip-client-shutdown.service`, which runs `systemctl poweroff` as root. It only turns the computer off if the button was pressed in the last two minutes.
- **Screens with 0.5.2** get it from Update now. Older screens need 0.5.2 installed by hand first (see 0.5.2 below).
- **Box and Docker:** nothing changes.

## 0.5.2 - Makkah live's sound on a Wyse's HDMI, and Update now works again

- **Makkah live's sound plays on the TV** of a Dell Wyse 3040 on HDMI. 0.5.1 didn't fix it: Chromium's own log showed the TV's sound was busy. The TV app keeps a sound open for the azan from the moment it starts, Makkah live opens another, and an HDMI output takes one sound at a time, so Makkah live was turned away and played silently. Now the screen mixes its sounds before they reach the TV (ALSA's dmix, at 48000 Hz), so Makkah live, the azan and the test chime all play. A sound output that can't mix plays one sound at a time, as before.
- **Update now** (and `azan-sip-client update`) installs updates again. Since the repository was renamed AthanBox, GitHub serves the packages under the new name, and the screen refused them as not AthanBox's own: *The update isn't from AthanBox's own releases, so it wasn't installed.* Now it takes them under either name.
- **Screens with 0.5.1 or older** have that check too, so they need this version installed by hand once, as root: `wget -O /tmp/azan-sip-client.deb https://github.com/Fudgeamin99/AthanBox/releases/download/client-v0.5.2/azan-sip-client.deb`, then `apt install /tmp/azan-sip-client.deb`. Updates come from the button again after that.
- **The screen stops within 15 seconds** (`systemctl stop` or `restart azan-sip-client-screen`, and while updating). The browser could take a minute and a half to stop by itself.
- **Box:** a TV plugged straight into AthanBox gets the same sound fix (and the quicker stop) by running `sudo sh packaging/box/screen.sh` again after `git pull`.
- **Docker:** nothing changes.

## 0.5.1 - Makkah live's sound on a Dell Wyse 3040's HDMI

- **Makkah live's sound plays on the TV** of a Dell Wyse 3040 on HDMI: it was silent there, while the azan and the test chime played. Chromium sends Makkah live's sound at 22050 Hz, which HDMI has no setting for, and the rate it was changed to on the way played nothing. Now every sound reaches the TV at 48000 Hz, which every TV plays.
- **Box:** a TV plugged straight into AthanBox gets the same fix by running `sudo sh packaging/box/screen.sh` again after `git pull`.
- **Docker:** nothing changes.

## 0.5.0 - Makkah live sound in Screen settings, and a note when the volume changes

- **Makkah live sound** can be switched on and off in Screen settings, on the TV or from a phone or computer. Before, it could only be changed with the *Sound on/off* button on the video itself, which needed a mouse. That button still works, and Screen settings follows it. Makkah live still goes quiet by itself while the azan plays.
- **A note on the TV** when the volume or Makkah live's sound is changed in Screen settings (from a phone, say): such as *Volume 40%* at the top of the screen for a few seconds.
- **Screen settings** says *Volume set to 40%* (or *Makkah live sound off*) when it has saved the change.
- `azan-sip-client status` says whether Makkah live's sound is on.
- **Box and Docker:** nothing changes.

## 0.4.0 - Screen settings from a phone or computer

- **Change a screen's settings from a phone or computer** on the same network: open the address shown in Screen settings on the TV, such as `http://192.168.1.31:8772`. The box, the screen's name, the volume and updates can all be changed there, and **Play a test chime on the TV** plays it through the TV's speakers.
- **Signing in:** the first time, the phone or computer asks for a 6-digit code that shows on the TV for 5 minutes. After that it stays signed in for 90 days. Five wrong codes end a code, and ten wrong codes in an hour stop new ones for the rest of the hour.
- **On the TV,** Screen settings has a new **Phones and computers** section: the address to open, how many are signed in, **Sign them all out**, and a switch to turn it off. Only the TV can turn it off or sign them out.
- Only the settings open on that port: not the Box's prayer times or anything else.
- **Box and Docker:** nothing changes.

## 0.3.1 - Makkah live follows the volume, and the client gets its own releases

- **Makkah live follows the screen's volume:** it played at full volume whatever the volume was set to. Now the volume buttons and Screen settings set Makkah live's volume as well as the azan's.
- **Updates come from the client's own releases** on GitHub (tagged `client-v...`) instead of the Box's, so updating the client no longer makes a new Box version or Docker image, and a Box no longer offers an update when only the client changed.
- **Screens with 0.3.0** get 0.3.1 from their **Update now** button as usual: 0.3.0 looks in the Box's latest release, so the 0.3.1 package is put there too. From 0.3.1 on, updates come from the client's own releases.
- **Box and Docker:** nothing changes.

## 0.3.0 - Volume buttons, Update button and two screens

Released with Box 0.7.2.

- **Volume buttons on the screen:** move the mouse over the prayer times and the volume buttons appear at the top, next to Screen settings. A keyboard's **+** and **−** (and its volume keys) work too. Each press plays a short note at the new volume.
- **Update button:** Screen settings says when a new client is out, and **Update now** downloads it from GitHub and installs it by itself.
- **Two screens or more:** with two TVs or monitors (or a laptop and a TV), every screen shows the prayer times, each laid out for its own size, and the azan plays once. Plugging a screen in or out refits the prayer times to the screens that are left, and the azan follows the TV.

## 0.2.0 - Laptops and 32-bit PCs

Released with Box 0.7.1.

- **Laptops as TV screens:** with no TV plugged in, the prayer times show on the laptop's own screen and the azan plays through its speakers. With a TV on HDMI, they go to the TV. The laptop keeps going with its lid closed.
- **64-bit and 32-bit:** the same package installs on both (Debian 12 i386 for 32-bit).

## 0.1.0 - A TV screen on a Dell Wyse

Released with Box 0.6.0.

- Shows a Box's prayer-times screen full screen on the TV plugged into a Wyse, from every boot, and plays the azan through the TV's speakers at its own volume. Finds the Box by its address or by searching the network, and reconnects by itself.

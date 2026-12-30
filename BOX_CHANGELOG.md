# AthanBox changelog

Versions of AthanBox, the plug-and-play appliance. To publish a version, add a new
`## x.y.z - title` section at the top and merge it to main: a release tagged `box-vx.y.z` is
created automatically. The desktop app's own history is in `CHANGELOG.md`.



## 0.22.6 - No more flashing on an old iPad, Makkah live's sound on a kids screen, and a smaller dua on Gold and Crypto

- **Fixed: the screen flashed every few seconds on an old iPad (iOS 12)** with Gold or Crypto open, the "Next azan" panel most of all. The helper for old iPads (`static/legacy.js`) asks the page to measure itself again after it puts the spacing back; the page answered by drawing Gold, Crypto and the Calendar anew, which needed the spacing again, round and round every few seconds. Now that re-measure only fits what's already there, and it can't repeat more than a few times in a row.
- **Fixed: the iPad screen ran off the right edge.** The buttons along the bottom go onto a second row if they don't fit on one, instead of pushing the screen wider.
- **Makkah live's sound on a kids screen:** kids screens now have Makkah live's **Sound on / Sound off** button too, on the video, separate from **Azan sound**. A kids screen keeps its own choice and starts with the sound off.
- **Gold and Crypto on an iPad:** the dua under the prices is shown in Arabic only, in smaller writing, so the prices keep their room. A TV or computer shows the dua and its English as before.
- **Debian:** update as usual in Settings → Password and updates. Only the screen's files (`azan_sip/static/display.html`, `static/legacy.js`) change; `packaging/box`, `install.sh`, `security.sh` and fail2ban don't.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The files are in the image; `compose.yaml` and the Dockerfile don't change.

## 0.22.5 - Kids mode with Makkah live or the Calendar, and Gold, Crypto and the Calendar on an iPad

- **Fixed: kids mode with Makkah live or the Calendar open.** The stars chart stayed on screen next to them, which squeezed the "Next is" card into a thin column with one word per line ("minutes / to / go!"); on a TV the words didn't show at all. Now Makkah live or the Calendar sits next to the "Next is" card, with its picture above the words, and the stars chart comes back when they're closed. The Calendar takes kids mode's colours, so it's no longer faded on the light background.
- **Back to the kids prayer-times screen:** on a kids screen the buttons along the bottom were pale on the light background, so **Hide calendar** and **Hide Makkah live**, the way back to the prayer times and the stars, were hard to see. They are white buttons now, and the one that is switched on is in the kids colour.
- **iPad: a compact bar along the bottom.** On a screen squarer than a TV (an iPad on its side) the status line and the buttons share one row, with smaller buttons, and a long status line ends in "…". Gold, Crypto and the Calendar get the room back.
- **Fixed: Gold's prices shrank to almost nothing on an iPad.** The prices were measured before the screen had settled (and Safari 12 measures the tiles' spare room as overflow), so they stayed tiny with empty room around them. They're measured from their parts, and again once the screen has settled. The Calendar is measured again too, so its Hijri dates aren't cut off.
- **Fixed on iOS 12:** the Calendar's ‹ › buttons had their arrow in a corner (Safari 12 can't lay a button out as a grid), and the button that's switched on ("Hide calendar", "Hide gold") had pale writing on its gold background. Both look as on a computer now.
- A TV or monitor (16:9) and a computer look as before.
- **Debian:** update as usual in Settings → Password and updates. Only the screen's page (`azan_sip/static/display.html`) changes; `packaging/box`, `install.sh`, `security.sh` and fail2ban don't.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The page is in the image; `compose.yaml` and the Dockerfile don't change.

## 0.22.4 - Kids mode on an iPad or phone, the azan without Makkah live's sound, and the TV app's buttons

- **Fixed: kids mode on an iPad or a phone.** On a smaller screen the prayer cards were cut short ("F…", "D…"), the countdown ran into the bar under it and the stars chart spilled over. The buttons along the bottom took the room even while they were hidden, which pushed the status line into a thin column and squeezed everything above it. Now the buttons go onto two rows when they don't fit on one, and on a screen squarer than a TV (an iPad, a 16:10 laptop) each kids card stands its picture, name and time one above the other, with the star in the corner, so nothing is cut off. On a phone the clock is smaller, the star sits in the card's corner, and the last card takes the whole row. A TV or monitor (16:9) looks as before.
- **Kids screens show only Makkah live and the Calendar.** Crypto, Gold and the Cameras button are hidden on a kids screen, and a kids screen that was showing Crypto or Gold goes back to the prayer times. A doorbell press still shows its camera.
- **Fixed: on an iPad the azan only played with Makkah live's sound on.** An iPad plays the TV app's azan only when it isn't muted, but anything playing with its sound on (Makkah live) lifts that, so the azan seemed to depend on Makkah live. The TV app now keeps a silent sound going after the first tap, so the azan plays whatever Makkah live's sound is, and even when the iPad is muted. iPhones and iPads only; Makkah live's sound button still only changes Makkah live.
- **The TV app's buttons stay on screen.** The buttons along the bottom (Makkah live, Calendar, Azan sound and the rest) no longer hide after a few seconds on the TV app, so they don't disappear and come back with a flicker. To hide them until the screen is tapped, choose **When the mouse moves or the screen is tapped** under Buttons on the Display page; that setting now applies to the TV app too.
- **Debian:** update as usual in Settings → Password and updates. Only the screen's page (`azan_sip/static/display.html`), the TV app page's help text and the README change; the firewall (`security.sh`, fail2ban) and `packaging/box` don't.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The changed files are in the image; `compose.yaml` and the Dockerfile don't change.

## 0.22.3 - No zooming on a TV screen, and new files straight after an update

- **No zooming in on the TV app:** pinching or double-tapping the TV app (`/tv`, as on an iPad on the wall) no longer zooms the page in, so a visitor can't leave it zoomed. The prayer-times screen at `/display` still zooms as before. iOS's own Zoom (three fingers, in Settings → Accessibility) is separate: switch it off there.

- **Fixed: an iPad that had opened the screen before 0.22.2 could stay on the starting screen.** Browsers keep AthanBox's script and style files for a day, so after updating, the iPad went on using yesterday's script (the one iOS 12 can't read) next to the new page. Each page now asks for the files of the version that is running (`static/box.js?v=0.22.3`), so every screen, phone and computer gets the new files as soon as AthanBox is updated.
- **Debian:** update as usual in Settings → Password and updates. Only `azan_sip/web.py` and the screen's page change; the firewall (`security.sh`, fail2ban) doesn't.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` and the Dockerfile don't change.

## 0.22.2 - The prayer-times screen on an old iPad (iOS 12)

- **Fixed: an iPad on iOS 12 stayed on the starting screen.** An iPad Air (1st generation), iPad mini 2 or 3 can't update past iOS 12, and its Safari couldn't read three small pieces of the screen's script, so nothing after them ran: no prayer times, no azan. They're written the older way now, and the prayer times, the azan, Makkah live, Ramadan, the Calendar, Gold and Crypto work on iOS 12 again, as the TV app (`/tv`, added to the Home Screen) or at `/display`.
- **The same look on iOS 12:** Safari 12 ignores a few newer layout rules, so parts touched each other and Makkah live (and the Calendar, Gold and Crypto in its place) had no width. A small helper (`static/legacy.js`) puts the spacing and the 16:9 size back, only on browsers that need it. On every current browser it stops straight away and the screen is exactly as before. Add `?legacy=1` to the address to try it on a current browser. *Full screen* also knows iOS 12's older name for it.
- **What can't work on iOS 12:** iOS 12 can't keep the screen awake by itself, so set Auto-Lock to Never. The iPad's mute switch silences the azan on iOS 12. An iPad Air (1st generation) can't play H.265 video, so a camera needs **Fluent** as its picture. The control panel itself isn't made for iOS 12; use a phone or computer for settings.
- **Set it up as a wall display:** the steps (Add to Home Screen, Auto-Lock off, Guided Access, plugged in) are in the README under *An old iPad on the wall*, and on the TV app page.
- **Debian:** update as usual in Settings → Password and updates. Only the screen's files change (`azan_sip/static/`), which the update copies like every other file; the firewall (`security.sh`, fail2ban) doesn't change, as the iPad uses the TV app's port 8765 as before.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The new file is in the image; `compose.yaml` and the Dockerfile don't change.

## 0.22.1 - Choose the default wallpaper, and give a phone the default

- **Default wallpaper:** Link settings › Phone wallpaper now says plainly which picture is the default, the one every phone gets unless it has a picture of its own: **Default wallpaper: AthanBox's** (the Shahada) or **Default wallpaper: your picture**. **Choose a default picture** makes a picture of your own the default, and **Make AthanBox's wallpaper the default** puts the Shahada back. Phones with a picture of their own keep it either way.
- **A phone back to the default:** on a phone's **Wallpaper** section, the **Use the wallpaper for every phone** button is now **Use the default wallpaper**. It removes the phone's own picture, and the phone gets the default again. Without a picture of its own, the section says **The default wallpaper** and which one that is.
- **Debian:** update as usual in Settings → Password and updates. Only the control panel changes; nothing to install, and the pictures in `phone-configs/` stay as they are.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. Only the control panel in the image changes; `compose.yaml` doesn't, and the pictures in `/data` stay.

## 0.22.0 - A wallpaper for each phone

- **A picture for one phone:** open a phone on Phones › Remote provisioning and its panel has a new **Wallpaper** section, with **Choose a picture for this phone**. It works like the picture for every phone: pick a JPG or PNG, see it on a wide and a smaller screen, choose **Fill the screen** or **Show the whole picture**, and **Send to this phone**. Only that phone gets it.
- **Falls back by itself:** a phone without a picture of its own gets the picture chosen for every phone under Link settings › Phone wallpaper, and without that, AthanBox's wallpaper, the Shahada. **Use the wallpaper for every phone** on a phone's panel removes its own picture. **Back to AthanBox's wallpaper** under Link settings only changes the picture for every phone: phones with their own keep it. Switching **Phone wallpaper** off still sends no wallpaper to any phone.
- Cordless bases have no Wallpaper section, as they get no wallpaper. Taking a phone off provisioning, or removing it, removes its picture, so a new phone with that MAC address doesn't get it.
- **Debian:** update as usual in Settings → Password and updates. A phone's picture is kept in `/opt/azan-sip/phone-configs/wallpaper-phones/<MAC>/`, inside the folder an update never touches. Nothing new to install, and the firewall (`security.sh`, fail2ban) doesn't change.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The pictures are in the `/data` volume (`/data/phone-configs/wallpaper-phones/`). `compose.yaml` and the Dockerfile don't change.

## 0.21.0 - Choose your own wallpaper for the phones

- **Your own picture:** Phones › Remote provisioning › Link settings › **Phone wallpaper** now shows the wallpaper the phones get, with **Choose a picture**. Pick a JPG or PNG and AthanBox makes it the size of each phone's screen (320×240, 480×272, 800×480 and 1024×600), shows how it looks on a wide and a smaller screen, and lets you choose **Fill the screen** (cuts off the edges) or **Show the whole picture** (black bars). **Send to the phones** keeps it and asks the signed-in phones to download it straight away. Yealink phones show it at once; Poly / Polycom phones show it after a restart (**Reboot and update**).
- **AthanBox's wallpaper stays the default:** nothing changes until you choose a picture. **Back to AthanBox's wallpaper** removes your picture and the phones get the Shahada, white on black, again. Switching **Phone wallpaper** off still sends no wallpaper at all.
- Each picture has its own file name, so the phones download a new one as soon as it changes. With several sites, each site has its own wallpaper. A factory reset removes the picture.
- **Debian:** update as usual in Settings → Password and updates. The picture is kept in `/opt/azan-sip/phone-configs/wallpaper/`, which an update never touches. Nothing new to install: the browser makes the picture at each size, so the box needs no image library, and the phones download it from the provisioning link as before, so the firewall (`security.sh`, fail2ban) doesn't change.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The picture is in the `/data` volume (`/data/phone-configs/wallpaper/`), so it's kept when the image is updated. `compose.yaml` and the Dockerfile don't change.

## 0.20.0 - Ramadan and Eid follow Saudi Arabia's moonsighting by themselves

- **Follows Saudi Arabia by itself, on to start with:** the first day of Ramadan, Eid al-Fitr, Eid al-Adha and every other Hijri date now come from Saudi Arabia, with nothing to set. AthanBox uses the **Umm al-Qura calendar**, Saudi Arabia's own official calendar, which is built in and needs no internet. When Saudi Arabia's Supreme Court announces that a month starts a day earlier or later than Umm al-Qura (as it did for Ramadan 1439 and Muharram 1443), AthanBox moves that month by itself, and every screen, phone sound, the Ramadan page, the timetable and the Calendar follow.
- **Where the announcements come from:** AthanBox asks AlAdhan's free "High Judiciary Council of Saudi Arabia" calendar, which is Umm al-Qura corrected after each of the Supreme Court's announcements. It asks every 6 hours, and every 30 minutes from the 27th of a month to its 2nd day, so an announcement reaches the box soon after AlAdhan has it. Only the month and year are sent. **Check now** on the Ramadan page asks straight away.
- **What can't be automatic:** the Supreme Court announces the sighting on the evening of the 29th, after Maghrib in Saudi Arabia, so until then the first day of Ramadan and of Eid is the Umm al-Qura date, shown as **Expected**. AthanBox follows the announcement once AlAdhan has it; it doesn't read the announcement itself. Without the internet AthanBox keeps to Umm al-Qura, which has matched Saudi Arabia's announcements in nearly every month for years.
- **Your own date still wins:** set the first day of Ramadan on the Ramadan page (or press **Start a day earlier** or **later**) for a masjid that follows another announcement, and it stays as you set it. **Follow Saudi Arabia again** puts it back. The **Hijri dates** setting under Display › Calendar still moves every date by up to 2 days.
- **Islamic calendar setting:** Display › Crypto, gold and calendar › Calendar has a new **Islamic calendar** choice: **Saudi Arabia (moonsighting)**, **Umm al-Qura calendar only** (never online), or **Arithmetical calendar**, the one AthanBox used up to 0.19. The arithmetical calendar can be a day out from Saudi Arabia: for 1448 it puts Eid al-Fitr 1448 on 10 March 2027 and Eid al-Adha on 17 May, where Umm al-Qura has 9 March and 16 May.
- **After updating:** a box that never moved its Hijri dates switches to Saudi Arabia by itself. A box that had **Hijri dates** set to a day or two ahead or back keeps the arithmetical calendar and its setting, so nothing moves; pick Saudi Arabia and set Hijri dates back to As calculated to follow Saudi Arabia. A first day of Ramadan set on the Ramadan page is kept as it is. With Saudi Arabia or Umm al-Qura, Ramadan's 29 or 30 days come from the calendar too; the 29 or 30 days on the Ramadan page apply to a first day set there.
- **Debian:** update as usual in Settings → Password and updates. What AthanBox learnt is kept in `/opt/azan-sip/moon-sighting.json`, which an update never touches. The box needs to reach `api.aladhan.com` over HTTPS, as it already reaches GitHub for updates; the firewall (`security.sh`, fail2ban) only limits connections coming in, so nothing changes there.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The file is in the `/data` volume, so it's kept when the image is updated. `compose.yaml` doesn't change: the container already reaches the internet with host networking.

## 0.19.1 - Phones that share an extension show Signed in again

- **Fixed: both phones on one extension showed Never fetched.** 0.19.0 made each sign-in of a shared extension count for one phone only, but it needed the phone to have fetched its settings since AthanBox last started, and an update restarts AthanBox. So two phones sharing an extension, both on and signed in, showed **Never fetched** after updating. Now, when the sign-ins can't be told apart, they go to the phones that fetched their settings, newest first, and when there are as many sign-ins as phones, every one of those phones shows **Signed in**. A phone that has never fetched its settings still doesn't take another phone's only sign-in.
- **Kept over a restart:** which phones fetched their settings, when, from where and their model are now kept in `provisioning-seen.json` next to AthanBox's settings, so an update or a restart no longer turns every phone into **Never fetched** until its next daily check. An update never touches the file; a factory reset removes it.
- **Debian:** update as usual in Settings → Password and updates. The file is `/opt/azan-sip/provisioning-seen.json`. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The file is in the `/data` volume. `compose.yaml` doesn't change.

## 0.19.0 - Download a phone's config, and upload configs to the phones

- **Download config:** on Phones › Remote provisioning, open a phone and press **Download config** for a zip of its config: the files it downloads from AthanBox, exactly as AthanBox sends them today (with the SIP passwords of its AthanBox lines), and the settings the phone sent back itself, the ones changed on the phone or its web page. **Download all configs**, on the new **Phone configs** card under the list, gives every phone's in one zip, a folder for each phone.
- **Settings the phone sends back:** **Poly / Polycom** phones send theirs by themselves (`<mac>-phone.cfg` and `<mac>-web.cfg`) each time one changes. **Yealink** phones send `<mac>-local.cfg` once **Link settings › Yealink phones send back their own settings** is on. It's off to start with, because with it on a Yealink phone keeps the settings changed on it even where AthanBox sends something else, so leave AthanBox's own lines alone on the phone. Either way a phone only sends them after a setting changes on it, so a phone nobody has touched has nothing to send yet. The phone's panel says what it has sent and when.
- **Upload a config:** open a phone and press **Upload a config** to send it a config of your own: a Yealink `.cfg` (`key = value` lines) or a Poly / Polycom XML file. **Upload a config for every phone** on the Phones configs card sends one to every Yealink or every Polycom phone (AthanBox tells from the file which). AthanBox checks the file first, and refuses a Polycom file for a Yealink phone and the other way round. Signed-in phones are asked to download it straight away, the others get it the next time they download their settings. **Remove** takes the uploaded file away again.
- **What wins:** an uploaded config comes after AthanBox's shared settings, so it can change them (the ringer, the clock, the daily check), but before the phone's AthanBox lines, so AthanBox's lines, their password and auto-answer, the Quran keys and the wallpaper stay as AthanBox sets them. A file for one phone comes before the one for every phone.
- Phones send their settings back to the same provisioning link they download from, with its key, so phones outside the network can too, and a wrong key is logged for fail2ban as before. Only phones on the list can send them, up to 256 KB each. Polycom's logs are answered but not kept.
- The files are kept in `phone-configs/` next to AthanBox's settings. An update never touches them; a factory reset removes them. Taking a phone off remote provisioning removes the config uploaded for it, and keeps what it sent back.
- **Fixed: a 00:00:00:00:00:00 phone on the list.** A Poly / Polycom phone also asks for `000000000000-directory.xml`, Polycom's stand-in for "any phone", and that showed up on the list as a phone of its own (a VVX 411 with MAC 00:00:00:00:00:00, "Asked"). It isn't recorded any more.
- **Fixed: a phone shown as Signed in when it isn't.** When one extension is on several phones, every one of those phones showed **Signed in** as soon as any of them signed in, even a phone that had never fetched its settings. Now each sign-in counts for one phone only: the one whose MAC address is in the sign-in (Yealink), or else the one that downloaded its settings from the address the sign-in comes from, of the brand the sign-in names. A phone that never fetched its settings shows **Never fetched**, and its Local IP and Public IP no longer show the other phone's.
- **Debian:** update as usual in Settings → Password and updates. The files are in `/opt/azan-sip/phone-configs/`. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The files are in the `/data` volume, so they're kept when the image is updated. `compose.yaml` doesn't change: the phones send their settings on the provisioning port 8766 that is already open.

## 0.18.2 - Local IP and public IP on the Phones list

- **Local IP and Public IP:** the phone list on Phones › Remote provisioning has two new columns. **Local IP** is the phone's own address on its network, such as 192.168.0.23. **Public IP** is the address it reaches AthanBox from when it's on another network (a home or a remote office), which is that network's router, such as 45.146.61.162. A phone on AthanBox's own network shows **Same network**, as it has no public IP of its own here. A phone that hasn't fetched its settings or signed in yet shows **Not yet**.
- **Where they come from:** a signed-in phone's sign-in: the phone gives its own address when it signs in, and the sign-in arrives from its router's. Before it signs in, the address it downloaded its settings from. For an extension shared by several phones, each phone shows its own addresses.
- Both show in the phone's own panel too, and the search box finds a phone by either IP. To make room, the time next to **Signed in** moves just under it.
- **Debian:** update as usual in Settings → Password and updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.18.1 - Reboot and update, and one extension on several phones

- **One extension on several phones:** on Phones › Remote provisioning, an extension that's already on one phone can now go on another phone too. Before, it was taken off the first phone ("moves here"). Now it stays on both, can be on a different line on each, and both phones sign in with it and play the azan. The list says "also on …, shared". The extension allows as many sign-ins as it has phones, and saving refuses fewer. Taking one phone off, or removing it, leaves the extension on the others. **Update now** and **Reboot and update** on one phone reach only that phone, but **Test** on one phone rings every phone that shares its extension.
- **Reboot and update:** Phones › Remote provisioning has a **Reboot and update all** button next to **Update all phones**, and a **Reboot and update** button next to **Update now** on each phone. The phone downloads its settings and restarts, so settings that only show after a restart, such as the wallpaper on Polycom phones, show straight away. You're asked first, because a phone that's restarting is off for about a minute and drops any call it's on, on any line. **Update now** still updates without a restart.
- **Yealink** restarts as soon as it's asked. **Polycom** has no "restart now" message, so AthanBox asks twice: the first time the phone downloads a setting that says to restart, and the second time it restarts. After it has started again, Update now goes back to updating without a restart.
- **Debian:** update as usual in Settings → Password and updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.18.0 - AthanBox's wallpaper on provisioned phones

- **Phone wallpaper:** Yealink and Poly / Polycom desk phones that set themselves up from **Phones › Remote provisioning** now get AthanBox's wallpaper, the Shahada in white calligraphy on black, made to the size of their screen: 320×240, 480×272, 800×480 or 1024×600. It covers Yealink T46, T48, T54, T57, T58, T29, T33, T44, T52 and VP59, and Poly VVX 400 to 600 series, VVX 1500 and Edge E350 to E550. Phones without a colour screen, models AthanBox doesn't recognise, and cordless bases are left as they are. The phone downloads the picture from its own provisioning link, so it works from outside the network too.
- It's on by default. Switch it off under **Link settings › Phone wallpaper**. Phones that already have the picture keep it until it's changed on the phone.
- **Debian:** update as usual in Settings → Password and updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.17.1 - Ramadan: Suhoor is now a last 10 minutes warning beep

- **Last 10 minutes warning:** on the Ramadan page, **Suhoor ends** is now **Last 10 minutes warning**. The phones (and TV screens) **beep** 10 minutes before Fajr starts, so everyone knows Suhoor is in its last minutes and can finish eating. The beep is three short, clear beeps, new in AthanBox and picked to start with. The minutes can still be changed, and the title follows them (for example "Last 15 minutes warning"). The time still sets the Sehri time on the display and the printed timetable, as before.
- **Beep sound:** **Beep** is also offered next to **Chime** for the other Ramadan sounds (Suhoor wake-up, Before Iftar, Taraweeh and Qiyam). **Test the Suhoor warning** under the list plays it.
- **After updating:** a box that used the Chime for the Suhoor alert now beeps. A box that picked one of its own recordings for it keeps that recording. To go back to the chime, pick **Chime** and press Save.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.17.0 - Polycom remote provisioning, Quran keys on the phones, and a shorter phone guide

- **Polycom remote provisioning:** Phones › Remote provisioning now has a **Polycom** link next to the Yealink one, for Poly / Polycom desk phones (VVX, Edge E, SoundPoint IP and Trio on UC Software 4 or later). Paste it into the phone's **Settings → Provisioning Server → Server Address** (Server Type HTTP), or hand it out with DHCP option 66. The phone downloads its AthanBox lines, auto-answer for AthanBox's calls only (other calls still ring), the clock (AthanBox's time zone, daylight saving and an internet time server) and a daily check for changes. **Update now** works on Polycom too. The phone list shows Polycom phones with their model, such as VVX 411.
- **Quran keys:** Yealink and Polycom desk phones get two speed-dial keys, **Makkah live** and **Quran**, which dial the Quran by phone extensions (700 and 701 unless changed on Your phones) on the AthanBox line. On Yealink they go on the line keys just after AthanBox's lines; on Polycom they show on the free line keys when AthanBox's line is line 1. Switch them off under **Link settings › Quran keys**. Cordless bases don't get them. The keys don't light up while the Quran is playing yet.
- **Phone setup guide:** now covers just Yealink, Poly / Polycom and the phone systems (Grandstream UCM, FreePBX / Asterisk and 3CX). The Grandstream, Fanvil, Snom and Cisco phone entries go. A new entry, **Any other SIP device**, explains how to sign in any SIP phone as a user, or any phone system as a SIP trunk. First-time setup's multicast steps change the same way.
- **Debian:** update as usual in Settings → Password and updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change: the provisioning port 8766 is already open.

## 0.16.0 - A tidier menu, Open a screen, and tabs on Display and Settings

- **Menu in groups:** the control panel's menu goes from 14 items in one list to four groups: **Azan** (Prayer times, Azan sound, Ramadan), **Phones** (Your phones, Remote provisioning), **Screens** (Display, TV app), and **Security** and **Settings** at the bottom. Settings is still the last item. Remote provisioning is now always in the menu, not only while a Phones page is open.
- **Open a screen:** Prayer times screen, Makkah live, Crypto, Gold and Calendar are no longer menu items. They're behind one **Open a screen** button at the top right of every page, each with a line on what it shows. On AthanBox's own screen they open in place, as before; on a phone or PC they open in a new tab. The row of "Open with…" buttons on the Display page goes, as the button does the same.
- **Display page in tabs:** **Look** (preview, theme, layout, what shows on the screen), **Makkah live**, **Cameras**, **Crypto, gold and calendar**, and **Kids mode**. The preview is on the Look, Makkah live and Kids mode tabs, and shows that view. Changes on several tabs are saved together with one Save changes.
- **Settings page in tabs:** **General** (automatic azan, days with no azan, appearance), **Testing and calls**, **Network and sites**, **Password and updates** (just **Updates** in the desktop app), **Activity log** and **About**. The address remembers the tab, so `http://azan.local/#settings/updates` opens Updates straight away, and **Full log** on the Today page opens the Activity log tab.
- **On a phone:** the menu no longer wraps into rows of buttons above every page. Five tabs along the bottom (Today, Azan, Phones, Screens, More) take you to each group, and the pages of the group are chips at the top. **More** has the screens to open, Security, Settings and, in Group mode, which site this is with the way back to All sites.
- **Debian:** update as usual in Settings → Password and updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- **Wyse screens and the Android app:** nothing changes, as they show the prayer-times screen, not the control panel.

## 0.15.0 - Calendar: the Western and Islamic calendars, and the holidays ahead

- **Calendar view:** a new **Calendar** button on the prayer-times screen shows the Islamic calendar in Makkah live's place, next to the prayer times. On the left is this month, with each day's **Western (Gregorian)** date in large figures and its **Islamic (Hijri)** date below it; today, Fridays and holidays stand out, and the first day of each Hijri month is named. **‹** and **›** show other months, and the screen goes back to this month after 2 minutes. On the right, **Coming up** lists the special days of the year ahead from the Quran and the authentic sunnah, with both dates and the days until each: Islamic New Year, Ashura, the start of the sacred months Rajab and Dhu al-Qadah, the first day of Ramadan, its last ten nights, Laylat al-Qadr (the 27th night), Eid al-Fitr, the first ten days of Dhu al-Hijjah, the Day of Arafah, Eid al-Adha and the days of Tashreeq. Mawlid an-Nabi, Isra and Mi'raj and Mid-Sha'ban (Shab-e-Barat) are kept by some masjids but have no set observance in the Quran or the authentic sunnah that scholars agree on, so they're listed in their own group on the Display page. They're on to start with, and a masjid that doesn't keep them can turn them off there. Holidays kept on the night before say from which evening. Press **Hide calendar**, **Makkah live**, **Crypto** or **Gold** to switch back. On a phone the month and the list stack.
- **Sunnah fasting days:** on the month, the special sunnah fasting days are in bold and underlined, with a key under the month: the white days (13, 14 and 15 of each Hijri month), Tasu'a and Ashura (9 and 10 Muharram), the first 9 days of Dhu al-Hijjah up to the Day of Arafah, and six days of Shawwal (2 to 7 Shawwal). Ramadan, the Eids and the days of Tashreeq (11 to 13 Dhu al-Hijjah, so no white day that month) are never marked. Mondays and Thursdays aren't marked, as they come every week.
- **Choose on the Display page:** a new **Calendar** card moves every Hijri date up to 2 days ahead or back to match the moonsighting, picks which days to show (in two groups: from the Quran and the authentic sunnah, and kept by some masjids), and has a switch that takes the Calendar button off every screen. Open a screen straight on the Calendar with **Calendar** in the menu or `/display?calendar=1`.
- **Where the dates come from:** the same Islamic calendar AthanBox already uses for Ramadan, worked out on AthanBox, so it needs no internet. When the first day of Ramadan is set on the Ramadan page, Ramadan, Laylat al-Qadr and Eid al-Fitr follow it.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- **Wyse screens:** the Calendar button works on them straight away. To also pick Calendar from **Screen settings**, update the Wyse to client 0.8.2.

## 0.14.13 - Gold: 1 bhori counts as 10 g, and the karat tiles show grams

- **1 bhori is 10 g:** the 1 bhori card at the top now counts **1 bhori as 10 g**, instead of the traditional 11.664 g. The card says "10 g of 22 karat gold".
- **Karat tiles in grams:** the 24, 23, 22 and 21 karat tiles now show only the **price per gram**, in large text, under the heading "Price by karat · per gram". They no longer show a price per bhori. The prices per gram don't change.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.12 - Gold prices on the prayer-times screen

- **Gold view:** a new **Gold** button on the prayer-times screen shows gold prices in Makkah live's place, next to the prayer times. At the top, a card shows the price of **1 bhori** (ভরি, 11.664 g) with today's change and a line for the last 7 days. Below it, a tile for each of **24, 23, 22 and 21 karat** shows the price per bhori and per gram. Press **Hide gold**, **Makkah live** or **Crypto** to switch back. On a phone the tiles stack in one column.
- **Choose on the Display page:** a new **Gold** card picks the currency (pounds to start with) and the karat of the 1 bhori card (22 karat to start with), and a switch takes the Gold button off every screen. Open a screen straight on the Gold view with **Gold** in the menu or `/display?gold=1`.
- **Where the price comes from:** AthanBox gets the spot price of gold from CoinGecko every 2 minutes (PAX Gold, a token backed by one troy ounce of gold each, so no API key is needed) and shares it with every screen. Each karat is that price times its purity (99.9%, 95.8%, 91.6% and 87.5%). This is the value of the gold itself: a jeweller's price adds making charges, and VAT where it applies.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- **Wyse screens:** the Gold button works on them straight away. To also pick Gold from **Screen settings**, update the Wyse to client 0.8.1.

## 0.14.11 - Cordless bases: narrowband audio for more handsets at once

- **Cordless handsets (W70B, W60B):** a DECT base fits only half as many calls at once on wideband (HD) audio. Yealink says a W70B takes 5 handsets on wideband and 10 on narrowband, and testing showed exactly 5 on a W70B and 4 on a W60B. Remote provisioning now sets AthanBox's lines on a cordless base to narrowband only (G.711, PCMU and PCMA). The azan is narrowband anyway, so it sounds the same. The base's other lines, such as your phone system's line 1, keep their codecs.
- After updating, press **Update now** for the base on the Phones page (or reboot the base) so it picks up the new settings, then try a test with all handsets on. A W70B can now try up to 10 handsets; a W60B stays at 4 until a test shows it takes more.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.10 - Yealink W70B cordless base

- **Yealink W70B:** Remote provisioning now takes up to 10 handsets on a cordless base (a W70B takes 10, a W60B 8). Add the W70B on the Remote provisioning page like the W60B: turn on Cordless, type its MAC address and pick its handsets. It gets the same settings: Auto Intercom, each AthanBox line ringing its own handset only, speaker at full volume and the clock.
- **Calls at once:** AthanBox now reads the base's model when it signs in. A W70B gets up to 10 calls at once; a W60B and any other base stay at 4. If a W70B turns down a call because it's full, AthanBox logs how many it took, so the real limit shows in the log.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.9 - Cordless handsets: at most 4 per base

- **Cordless handsets on one base (W60B with W56H):** a W60B only takes 4 calls at once, even on its newest firmware (77.85.0.160): it turns down a 5th and 6th handset, or leaves them ringing. AthanBox now stops once 4 handsets on a base are playing, instead of restarting the calls to try to reach more. The 4 handsets start the azan together as before. A handset that looks off is skipped when 4 others are already playing.
- To have more than 4 handsets play, use a second base: each base gets its own 4 calls, and AthanBox calls all bases at the same time.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.8 - Cordless handsets: more patience after a handset that's off

- **Cordless handsets on one base (W60B with W56H):** on the newer W60B firmware (77.85.0.160), the base can stay busy for up to 20 seconds after AthanBox hangs up the call to a handset that's off. AthanBox used to take a handset that rang during that time as a sign of another handset that's off, so it could call a working handset "off" and leave it out. Now a handset that already picked up before the base got stuck is never called off, and AthanBox waits longer for the base (3 seconds, then up to 5, 10 and 15) before trying again.
- The handsets hear silence while this happens and all start the azan together, as before. It only happens the first time a handset is off: after that, AthanBox calls that handset last straight away.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.7 - Cordless handsets: a handset that says no isn't mistaken for one that's off

- **Cordless handsets on one base (W60B with W56H):** when the base turns a line down straight away, AthanBox now just moves on to the next handset. It used to treat that like a handset left ringing, hang up the others, and call a handset that was fine "off". That happens with "480 Temporarily not available" (no handset for that line) and "486 Busy Here" (the base already has as many calls as it takes).
- When the base says it's busy, the Activity log now says so, with how many calls were up at the time.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.6 - Cordless handsets: the azan starts on all of them together

- **Cordless handsets on one base (W60B with W56H):** while AthanBox calls the handsets one by one and works out whether one is off, the handsets that have picked up now get silence instead of the azan. Once every handset has been called, the azan starts on all of them at the same moment. So they play in sync, and nobody hears the azan start and then restart when a handset is off.
- The azan starts a few seconds after the first handset picks up: about 4 seconds with 4 handsets, and about 12 seconds the first time a handset is off. Desk phones and phone systems start straight away, as before.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.5 - Silent desk phone ringers, loud cordless speakers

- **Yealink desk phones set up by AthanBox:** the ringer is now set to 0 and locked there, so a desk phone never rings out loud. This applies to every desk phone using AthanBox's provisioning link, at its next daily check or when you press **Update now** on the Phones page. The ringer is off for the whole phone, including any other lines on it.
- **Cordless bases (W60B), speaker at full volume:** a base whose lines are set to ring their own handsets is told to set the speaker to full volume (15) at the start of each call, so the azan plays loud. Desk phones keep their own speaker volume. Yealink documents this setting for desk phones, so a W60B may ignore it; if the handsets stay quiet, set the volume on each handset.
- **Cordless handsets (W56H on a W60B):** the ringer setting doesn't change them; set it on each handset.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.4 - Cordless handsets: remember the one that's off

- **Cordless handsets on one base (W60B with W56H):** your 0.14.3 tests showed the base can stay busy for a few seconds after AthanBox hangs up, mostly when tests run back to back. Then the handsets rang again instead of picking up, and handset 1 missed out. Now, when a handset only rings again right after the base was freed, AthanBox waits longer (5 seconds, then 10) and tries again.
- AthanBox now remembers a handset that looked off and calls it last from the start at the next azan or test, so the others pick up straight away without any restart. A handset that's back on still gets called, just last. AthanBox forgets it once a handset called after it picks up, after a day, or when AthanBox restarts.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.3 - Cordless handsets: the ones after a handset that's off pick up again

- **Cordless handsets on one base (W60B with W56H):** your recordings of 0.14.2 showed the base keeps only ringing new calls until *none* of its calls is up, so hanging up just the handset that's off wasn't enough while the first handset was still playing. Now, when a handset only rings, AthanBox hangs up every call on that base, waits a moment for it to be free, and calls them all again with the handset that's off last, where it can't hold up the others. The handsets that had already picked up start the azan again from the beginning, so they lose about 8 seconds once.
- A handset now counts as not picking up after 4 seconds instead of 5. Handsets that are on pick up in about 1 second.
- Several handsets off works the same way, one round each. With every handset on, nothing changes.
- **Debian:** update as usual in Settings → Updates. Nothing else changes, and the base needs no new settings.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.2 - Cordless handsets: one that's off no longer stops the others

- **Cordless handsets on one base (W60B with W56H):** the call recordings showed what happens when a handset is off: the base still answers that handset's call, and sends sound back as if it were there, and after that it only rings every handset called later. AthanBox now calls a base's handsets one after another, each once the one before has picked up. When a handset hasn't picked up within 5 seconds, the handset called just before it is the one that's off, so AthanBox hangs that call up and calls the waiting handset again, which then picks up by itself. If it still doesn't, the hung-up handset is called back. The Activity log says when this happens.
- With every handset on, they still all pick up, now about half a second apart.
- A call nobody answers now stops ringing on the phone when AthanBox gives up on it.
- **Debian:** update as usual in Settings → Updates. Nothing else changes, and the base needs no new settings.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.1 - Record calls in the Activity log

- **Record calls in the Activity log:** a new switch in Settings, under **Testing and calls**. With it on, every message between AthanBox and the phones during a call goes to the Activity log (what AthanBox sent, and what the phone or base answered, with its software version and sound details), plus how much sound came back from the phone. It's for finding out why a phone or a cordless handset doesn't pick up, such as a W60B handset not answering while another handset is off. Leave it off otherwise: it fills the log quickly. Calls work exactly as before.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.14.0 - Update the TV screens from the control panel

- **Screen updates:** a new card on the **TV app** page, under TV screens. It lists each Wyse screen (AthanBox Client) and each Android TV app with the version it runs and the newest one, and **Update** next to a screen, or **Update all screens** for every screen that's behind. iPads and browsers aren't listed: they get every change with AthanBox itself.
- **Wyse screens** (AthanBox Client 0.8.0 or newer) update by themselves: they download the new client from GitHub, install it and restart. The card shows how it's going, and the new version once the screen is back.
- **Android TV app** (Azan SIP TV 1.5.0 or newer, attached to this release): the app looks for a newer version and Android asks before installing it, so someone has to press **Install** on the TV with the remote. Android doesn't let an app install itself without that.
- **Older screens** say so on the card: press **Update now** in Screen settings on a Wyse with an older client, or **Back → Update the app** in an older Android app, once. After that they can be updated from AthanBox.
- **The repository is now github.com/Fudgeamin99/AthanBox:** AthanBox's updates, `/apk` and the Android app look there by its new name. (GitHub still sends the old name, azan-sip-box, to it.) The Docker image keeps its name, `ghcr.io/fudgeamin99/azan-sip-box`, so `compose.yaml` doesn't change.
- **Debian:** update as usual in Settings → Updates. Nothing new to install.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change. The image carries the Android app 1.5.0 for `/apk`.

## 0.13.2 - Screens can read the cameras themselves

- **Screens read it themselves:** a new switch for each camera on the Display page (Cameras card). With it on, Wyse screens and the Android TV app read that camera straight from the camera, not through AthanBox. It's for when AthanBox can't reach the camera but the screens can, such as AthanBox on a cloud server and the cameras and TVs at home. A screen that can't reach the camera either goes through AthanBox, as before, and tries again a few minutes later. The grid of all cameras works the same way on a Wyse.
- **Which screens:** Wyse screens with AthanBox Client 0.6.0 (Update now in Screen settings) and the Android TV app 1.4.0 (attached to this release, and installed by **Update the app** in the app's menu). A browser opening the prayer-times screen, and AthanBox's own screen, always go through AthanBox: a browser can't read a camera's RTSP stream.
- **The camera's password:** with the switch on, AthanBox gives the camera's address, username and password to TV screens (only while **Let TV screens connect** is on), so they can log in to the camera. Make a view-only user for the screens in the Reolink app (Settings, Users) and use that one here. With the switch off, nothing changes: the password stays on AthanBox.
- **Debian:** update as usual in Settings → Updates. Nothing new to install.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change. This switch is most useful with AthanBox in Docker on a server away from the cameras.

## 0.13.1 - All cameras at once

- **All cameras:** with two or more cameras, press **Camera** on a screen and pick **All cameras** to see every camera at once in a grid that uses the whole width, with the prayer times as cards below. The grid fits the screen by itself: 4 cameras in a row or 2×2, 8 as 4×2, 12 as 6×2 or 4×3, up to 16. Tap a camera to show it on its own; **All cameras** goes back to the grid. A screen showing the grid keeps showing it after a restart, and goes back to it after a doorbell press. Open `/display?camera=all` to start with it.
- **Up to 16 cameras** on the Display page (was 8).
- **Lighter on AthanBox and the TV:** the grid always uses each camera's Fluent picture, even for a camera set to Clear.
- **Debian:** update as usual in Settings → Updates. Nothing new to install.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.13.0 - Reolink cameras on the screens, and a doorbell that rings the phones

- **Cameras on the prayer-times screen:** add up to 8 Reolink cameras on the **Display** page (Cameras card): a name, the camera's address, username and password, and Fluent (lighter) or Clear picture. Press **Test** to check AthanBox can read it, with a picture from the camera. Each screen gets a **Camera** button; the picture shows in Makkah live's place, and with more than one camera their names on the picture switch between them. Each screen remembers which camera it showed.
- **How it works:** AthanBox reads each camera's RTSP stream with ffmpeg and passes it on to the screens without re-encoding it, only while a screen is watching, so it's light on AthanBox and the camera's password never leaves AthanBox. Cameras show without sound. In the Reolink app, turn on RTSP for each camera (Settings, Network, Advanced, Server settings).
- **Who can see them:** AthanBox's own screen, TV screens (the TV app, the Android app and Wyse screens) while **Let TV screens connect** is on, and anyone signed in to the control panel. Other devices opening the prayer-times screen can't.
- **Reolink doorbell:** mark a camera as a doorbell, and when someone presses its button AthanBox shows it on every screen for 30 seconds (then each screen goes back to what it showed), and rings the phones you choose with the built-in chime or one of your recordings. Not while the azan is playing. Optionally also when the doorbell sees a person. The doorbell needs firmware that reports its button to other programs; Test says if it doesn't.
- **A camera at another place:** AthanBox has to reach it, by forwarding port 554 on that router or with Tailscale. Reolink's own cloud connection only works in the Reolink app.
- **Debian:** update as usual in Settings → Updates. Nothing new to install: ffmpeg is already on the box.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The image already has ffmpeg and the container uses the computer's own network, so it reaches cameras on your network. `compose.yaml` doesn't change.

## 0.12.9 - Enterprise shows only the main site

- **Sites:** pressing **Enterprise** with other sites set up no longer stops with "Remove the other sites first". The other sites are set aside instead: they stop running and their phones can't sign in, but their folders and settings are kept. The Sites page then shows only the main site, without site counts or groups. Press **Group** and they start again, exactly as they were.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.8 - Cordless handsets: back to how 0.12.1 called them

- **Cordless handsets on one base (W60B with W52H/W56H):** the changes in 0.12.2 to 0.12.6 for a handset that's off didn't help on a real base, so they're undone. AthanBox calls a base's handsets as it did in 0.12.1: each handset's line 1.5 seconds apart, with the base's own auto-answer on. With every handset on, they all pick up by themselves. If the base got its settings from 0.12.3 (auto-answer off), press **Update now** on it in **Remote provisioning**.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.7 - Android app: portrait on phones and tablets

- **Azan SIP TV for Android 1.3.0:** the app no longer stays sideways. On a phone or tablet the prayer times now turn upright with the device (following its rotation lock), using the display's phone layout: the cards in two columns, scrolling down, with Makkah live above them at full width. Android TV and Fire TV stay landscape as before.
- **Screen choice:** press **Back** and pick **Screen** to keep it turning with the device, always sideways (landscape) or always upright (portrait), for a tablet fixed to a wall. (Not shown on a TV, which is always landscape.)
- **Sign-in screen:** fits a phone held upright, with **Connect** and **Search the network** one under the other, and adjusts when the device turns.
- **Getting it:** press **Back → Update the app** on each phone or tablet, or install it again from `http://<box address>/apk`.
- **Debian:** nothing to do on the box. Its `/apk` link hands out the newest release's app, so screens get 1.3.0 straight away. Updating in Settings → Updates is still fine but isn't needed for this.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`, so the box's `/apk` serves the new app (screens can also get it from GitHub through Update the app). `compose.yaml` doesn't change.

## 0.12.6 - Cordless handsets: both pick up again

- **Cordless handsets on one base (W60B):** 0.12.3 took the base's own auto-answer off its handset lines, and without it the base won't pick up a second handset's call while the first is playing, so with both handsets on only one answered. It's back on. A handset that's off is still dealt with: when a handset's call isn't picked up, the earlier handset's call is hung up, the unanswered handset is called again, and then the earlier handset is called back. Press **Update now** on the base in **Remote provisioning** so it gets the change straight away.
- **Debian:** update as usual in Settings → Updates, then press Update now on the base.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.5 - Cordless handsets: skip a handset that's off, even when the base sends sound

- **Cordless handsets on one base (W60B):** 0.12.4 only hung up a handset's call that sent no sound back, but a W60B sends sound even for a handset that's off. Now, whenever a handset doesn't pick up while an earlier handset on the same base did, AthanBox hangs up the earlier call and calls the unanswered handset again (and calls the earlier one back if that still doesn't help). The Activity log also shows how much sound came back on each call.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.4 - Cordless handsets: skip a handset that's off

- **Cordless handsets on one base (W60B):** a W60B still accepts a handset's azan call when that handset is off or flat, and then holds it, so the next handset only rang. Now, when a handset's call isn't picked up while an earlier handset's call on the same base was accepted with no sound coming back, AthanBox hangs up that earlier call and calls the unanswered handset again, so it picks up by itself. If it still doesn't pick up, the earlier handset is called back. The Activity log says when this happens.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.3 - Cordless handsets: the base no longer answers for a handset that's off

- **Cordless handsets on one base (W60B):** with a handset off or flat, the base still answered that handset's azan call and kept it waiting for the handset, so the next handset rang instead of picking up. A base's handset lines no longer have the base's own auto-answer: each handset answers by itself (Auto Intercom), only when it's really there, and a handset that's off is skipped after 5 seconds. Press **Update now** on the phone in **Remote provisioning** so the base gets the change straight away (otherwise it picks it up within a day). Desk phones keep auto-answer as before.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.2 - A DECT handset that's off no longer stops the others picking up

- **Cordless handsets on one base (W60B):** when one handset was off, flat or out of range, the other handsets rang for the azan instead of picking up by themselves. AthanBox now calls a base's lines one after another, and a line that hasn't picked up within 5 seconds stops ringing so the next handset still answers on its own. With every handset on, nothing changes.
- A call that nobody answers now stops ringing properly when its time is up, instead of being left to ring out on the phone.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.1 - Remote provisioning for every site, and finding a phone by MAC

- **Remote provisioning on every site:** each site's control panel now has **Phones › Remote provisioning**, with its own link, its own phones and its own allowed addresses. A site's link only gives out that site's phones, and they get the username with the site code in front (`wcp-201`), so they sign in to the right site. **Update now**, **Test** and **Phones that asked recently** work per site too.
- The **provisioning port** and the **public address** are the same for every site, so they're set in the first site's control panel. The port opens when any site switches provisioning on.
- A new site still starts with provisioning off.
- **Find a phone from All sites:** the search box on All sites now finds phones too. Type part of a MAC address (with or without colons), a phone's name or an extension, and every matching phone shows with its site and lines. **Remove** takes it off remote provisioning, either keeping its extensions or deleting them too, without opening the site.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.12.0 - Phones, Quran by phone and TV for each site

- **Each site's phones sign in to their own site:** in Group, a desk phone or phone system at another site signs in with the site code in front of its username, like wcp-201 for extension 201 at the site with code wcp. The Phones page shows what to type under each extension. All sites share one SIP server and one port, and each site's azan and Test buttons ring only its own phones. Sign-ins are kept through a restart.
- **Quran by phone for every site:** each site has its own extensions and playlist on its Phones page, and its phones hear its own.
- **TV screens for every site:** a site's TV page (/s/wcp/tv) adds to an iPad's Home Screen as that site's app, and the Android TV app (1.2.0) keeps the site when you type its TV address.
- **A web address for a server in the cloud:** on the Sites page, under Web address, type the name you open AthanBox with (like azan.example.com). AthanBox opens by that name as well as by its IP address, and keeps it after a factory reset.

## 0.11.5 - Lines ring together again

- **Back to how 0.11.3 called desk phones:** 0.11.4 rang the lines behind one base or router one at a time, which stopped other handsets, such as W56H handsets, from ringing. AthanBox calls every line together again. If a W53H that should auto-answer only rings, switch off the lines it doesn't need for the azan on the Phones page.

## 0.11.4 - Lines on one base ring in turn

- **Desk phones that share a base or router are rung one at a time:** a DECT base that was still ringing one line wouldn't auto-answer the azan on another, so a W53H on line 4 only rang. Now AthanBox rings the lines behind one address in turn: the next line rings as soon as the last one answers, or after 5 seconds. Lines that auto-answer go first, so they pick up the azan straight away; AthanBox learns which ones they are from each azan and Test call, and remembers them after a restart. SIP trunks are still all called at once.

## 0.11.3 - Turn one line off

- **An on/off switch on each line:** each desk phone and SIP trunk line on the Phones page has its own switch. A line that's off stays signed in, so its phone shows as registered and Quran by phone still works, but the azan doesn't ring it. Its Test button still rings it, so you can check it while it's off.

## 0.11.2 - DECT handsets auto-answer the azan

- **Lines on one base are called a moment apart:** when several handsets on one DECT base (like Yealink W53H handsets) sign in to AthanBox, the azan used to call them all in the same instant. The base auto-answered only the first, and the others just rang. Now each further line on the same base is called 1.5 seconds after the one before, so every handset can auto-answer. Phones on their own addresses are still called all at once.
- **One call per device:** a phone that signed in more than once from the same address is called once, not twice.

## 0.11.1 - The Sites page opens first, in dark mode

- **Sites first:** in Group, opening AthanBox (http://azan.local or the server's address) goes straight to the Sites page. The first site's own control panel is now at /s/main/, like every other site's.
- **Dark mode:** the Sites page is dark. The sun button at the top switches it to light, and the browser remembers your choice.

## 0.11.0 - Sites: one server for many mosques and homes

- **Enterprise or Group:** the new Sites page (Settings > Sites, or /sites) switches between Enterprise, which is one site as before, and Group, which runs many sites on one server. Nothing changes for an AthanBox that stays on Enterprise.
- **Groups:** file sites under groups you name, like London or Manchester. The groups are listed down the left. Pick one to see its sites with their next azan, phones, TV screens and whether anything needs a look.
- **Each site has its own settings:** each site has its own location, time zone, calculation, recordings, Ramadan times, display and TV screens, and its own control panel at /s/code/. A new site starts with the first site's settings, without its phones.
- **Own activity log:** each site's control panel shows only what that site did.
- **Shared by the whole server:** the password, updates, security and remote provisioning stay in the first site's control panel. Phones that sign in to AthanBox (and Quran by phone) still belong to the first site. Signing in with the site code, like wcp-201, comes next.
- **Removing a site** stops it and keeps its folder in sites/.removed on the server, so nothing is lost.

## 0.10.1 - The Quran playlist plays like a radio station

- **Like a radio:** extension 701 now plays all the time, from when AthanBox starts. Callers join wherever it has got to, so hanging up and calling back carries on instead of starting the playlist again, and everyone calling hears the same thing. The Phones page shows what is playing.
- **Live from Makkah:** everyone calling 700 at the same time now shares one download of the stream. AthanBox stops it 30 seconds after the last caller hangs up. If the stream can't be reached, the call ends after a few tries instead of staying silent.
- With no recordings chosen, the playlist streams the whole Quran from the internet all the time, about 1 to 1.5 GB of data a day. Choose recordings of your own to avoid it.

## 0.10.0 - Quran by phone

- **Quran by phone:** dial **700** on a phone's AthanBox line to hear the live recitation from Masjid al-Haram (the sound of Makkah live), or **701** for a Quran playlist. It plays until you hang up. Choose the extensions and the playlist on the Phones page, under Quran by phone. The playlist plays the recordings you choose from the audio folder, in order or shuffled. With none chosen, it plays the whole Quran recited by Mishary Alafasy, surah by surah, from the internet.
- Only desk phones and phone systems signed in to AthanBox can call, using their AthanBox password or the address they signed in from. A phone system registered to AthanBox needs a route that sends 700 and 701 over that trunk.

## 0.9.9 - Crypto rows fit with many coins

- **Fix:** with five or more coins on the Crypto view, each coin's change and its arrow spilled below the row's line. The text in each row now shrinks just enough to fit, on any screen size.

## 0.9.8 - A dua for provision on the Crypto view

- **Dua:** the bottom left of the Crypto view now shows the dua for provision from at-Tirmidhi 3563, in Arabic with the English underneath. The last refreshed time stays on the right.

## 0.9.7 - When the crypto prices last refreshed

- **Last refreshed:** under the coins on the Crypto view, a line now says when the prices last refreshed, to the second on AthanBox's clock, and that they come from CoinGecko every minute. If a refresh fails, it says so there.

## 0.9.6 - Live crypto prices on the prayer-times screen

- **Crypto view:** a new **Crypto** button on the prayer-times screen shows live prices in Makkah live's place, next to the prayer times. Each coin shows its price, the change over the last 24 hours and a line for the last 7 days. Press **Crypto** again, or **Makkah live**, to switch back.
- **Choose the coins:** on the **Display** page, pick up to 8 coins from the popular ones (Bitcoin, Ethereum, Solana, XRP and more) or search for any other coin, and choose the currency (pounds to start with). A switch takes the Crypto button off every screen.
- AthanBox gets the prices from CoinGecko once a minute and shares them with every screen, so TV screens need no internet of their own. Open a screen straight on the Crypto view with **Crypto** in the menu or `/display?crypto=1`.

## 0.9.5 - Phones set their clock from the provisioning link

- **Provisioned phones show the right time.** The provisioning link now also sets each Yealink phone's (and cordless base's) clock: AthanBox's time zone from the **Prayer times** page, this year's daylight-saving dates worked out from it, and internet time servers (pool.ntp.org and time.google.com). A time server handed out by your network's DHCP still comes first.
- Phones pick it up at their daily check. Press **Update all phones** on **Phones › Remote provisioning** to send it straight away.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- The Android app and the Wyse client need no update.

## 0.9.4 - Test one phone from Remote provisioning

- **Test** on each signed-in phone under **Phones › Remote provisioning**, in the list and on the phone's own page. It plays the test chime on that phone only (every line or handset it has on AthanBox), so you can check a phone without ringing the others. A phone that isn't signed in yet says so.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- The Android app and the Wyse client need no update.

## 0.9.3 - A tidier Phones page, with its own Remote provisioning page

- **Phones has a sub-menu:** **Your phones** and **Remote provisioning**. Your phones keeps the list of ways the azan reaches your phones, with the **Phone setup guide** under it.
- **Remote provisioning** is now a page of its own. The link sits at the top with **Copy**. **Public address**, **Provisioning port**, **Allowed addresses** and **New link** are under **Link settings**, out of the way day to day.
- **One list of phones by MAC address**, with a search box (MAC, name or extension) and filters: **Signed in**, **Needs numbers** and **Never fetched**. Each row shows the phone's name, model, the numbers on it and whether it's signed in. A phone that fetched the link but isn't added yet shows up by itself, highlighted, with an **Assign numbers** button.
- **Click a phone to choose its numbers:** pick an extension for each line (desk phone) or each handset (Yealink cordless base) from a list of your extensions, or **+ New extension**, which makes one with its own number and password. **Not AthanBox** leaves a line, such as your phone system's line 1, as it is. **Update now** and **Remove phone** are there too. Removing a phone keeps its extensions.
- **+ Add MAC address** opens a short window: the MAC, a name, desk phone or cordless base, and the numbers, in one go.
- Editing **Desk phones sign in to AthanBox** under Your phones now only asks for each extension's name, number, password and sign-ins. Its MAC address, line and handset are set on Remote provisioning, and each extension says which phone it's on. Existing settings carry over as they are.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- The Android app and the Wyse client need no update.

## 0.9.2 - Yealink cordless handsets picking up the azan

- **Add a cordless base in one step.** Under **Remote provisioning** on the **Phones** page, **Add a phone** has a new **Yealink cordless base** tick box. Type the base's MAC address and how many handsets: AthanBox makes one extension per handset, and the base's settings from the provisioning link set each AthanBox line to ring its own handset only, with Auto Intercom on, so every handset picks up the azan by itself. This works with AthanBox in the cloud too. **The base's other lines** (such as your phone system's line 1) keep ringing every handset.
- Each desk phone extension has a **Handset (cordless base)** and **The base's other lines** setting too, to change them later.
- **Yealink cordless phones (W52P, W56P, W60B with W52H, W56H and other handsets)** have their own entry in the **Phone setup guide** on the **Phones** page. A handset only picks up the azan by itself when **Auto Intercom** is on for that handset and the line the azan comes in on rings only that handset. When one line rings several handsets, they all just ring. The guide shows how to give each handset its own line, signed in to AthanBox. It also says where multicast paging is on these bases, and that it only works when AthanBox is on the same local network.
- The **Things to check** list in first-time setup mentions it too, when the test chime rings but isn't answered.
- AthanBox already sends the auto-answer headers Yealink looks for, so calls aren't changed.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- The Android app and the Wyse client need no update.

## 0.9.1 - Add and update provisioned phones from the Phones page

- **Add a phone** on the Remote provisioning card: type the phone's MAC address, a name and how many lines (one per handset on a DECT base), and AthanBox makes the extensions with their passwords and saves them. **From line** keeps line 1 free for your phone system. A phone that already asked for its settings has an **Add this phone** button under **Phones that asked recently**, with its MAC filled in.
- **Provisioned phones** lists each phone with its lines, which are signed in, and when it last fetched its settings.
- **Update now** (one phone) and **Update all phones** ask signed-in phones to download their settings again straight away (SIP NOTIFY check-sync), instead of waiting for the daily check. Phones provisioned by 0.9.1 are told not to restart for it. A phone that isn't signed in yet still needs **Auto Provision Now** pressed once on it.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.

## 0.9.0 - Remote provisioning for desk phones

- **Remote provisioning:** on the **Phones** page, switch on **Remote provisioning** to get a provisioning link. Paste it into a Yealink phone's **Settings → Auto Provision → Server URL** and the phone downloads its AthanBox line by itself, with **auto-answer** on, intercom answering with the microphone off, Auto Intercom on DECT handsets, and a daily check for changes. No more typing SIP details on each phone.
  - Each extension under **Desk phones sign in to AthanBox** has a new **MAC address** field, and a **Line on the phone** for when line 1 is your phone system's. Extensions with the same MAC become lines 1, 2, 3 on that phone, so a Yealink DECT base (W60B with W52H/W56H handsets) gets one line per handset.
  - **Phones outside the network:** forward TCP port **8766** and UDP port **5060** on AthanBox's router and fill in the **Public address**. The phone then signs in to that address too. Only the provisioning links answer on port 8766, not the control panel.
  - The link carries a long random key, and **New link** replaces it. A wrong key is logged and counts for fail2ban's **Control panel** jail. **Allowed addresses** can limit who may download. **Phones that asked recently** shows which phones fetched their settings, and the MAC of any phone that isn't matched yet.
  - Yealink for now. The link names the brand, so other brands can follow.
- **Debian:** update as usual in Settings → Updates. AthanBox sets up the new fail2ban rule by itself after the update. Port 8766 opens only while remote provisioning is on. No new packages or services.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. With host networking, port 8766 needs nothing in `compose.yaml`; the `security` container picks up the new fail2ban rule with the update.
- The Android app and the Wyse client need no update.

## 0.8.4 - Choose the test chime sound

- **Test chime sound:** in **Settings → Testing and calls**, choose what the **Test chime** buttons play: the built-in chime or any of your recordings. A recording plays for the **Test chime length**, at the **Test chime volume**. If the chosen recording is removed, the built-in chime plays instead.

## 0.8.3 - Test one desk phone at a time

- **Test button on each account:** under **Desk phones sign in to AthanBox** and **Register to AthanBox (SIP trunk)**, each signed-in account now has its own **Test** button. It rings only the phones signed in with that account, instead of every phone. **Test now** at the bottom still rings them all.

## 0.8.2 - Kids mode: tap a missed star, and last week's stars

- **Missed the "Did you pray?" screen?** On a kids screen, today's prayers that have passed without a star now have a glowing gold star on the **My stars** chart. Tapping it asks "Did you pray Asr?", and **Yes! Give me my star** fills it in. Only today's stars can be tapped, so earlier days stay as they were.
- **Last week's stars** show under the chart, under this week's count.
- **Debian:** update as usual in Settings → Updates. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. `compose.yaml` doesn't change.
- The Android app and the Wyse client need no update.

## 0.8.1 - Kids mode in Ramadan

- **Kids screens follow Ramadan mode** now, in their own colours:
  - **Countdowns** to Iftar through the day and to the end of Suhoor at night, with a bar that fills up.
  - **"Iftar time!"** with the dua for breaking the fast, for 15 minutes after Maghrib.
  - **"Did you fast today?"** comes up at Iftar, until Isha. **Yes, I fasted!** or **Half a fast** earns a star (half fasts count too), and the side of the screen shows **My fasts**: a star for each day of the month, the day of Ramadan and how many days to Eid.
  - **Eid Mubarak!** on Eid, with the Eid prayer times.
  - The Maghrib card says Iftar.
- The Kids mode card on the **Display** page has a **Preview** of a kids screen in Ramadan.
- Ramadan's settings on the **Ramadan** page (countdowns, dua, Eid) apply to kids screens too.
- **Debian:** update as usual in Settings → Updates. The fasts are kept in `kids.json` with the stars. Nothing else changes.
- **Docker:** press **Update**, or run `docker compose pull && docker compose up -d`. The fasts are kept in `/data`. `compose.yaml` doesn't change.
- The Android app and the Wyse client need no update (the Wyse needs 0.5.4 from AthanBox 0.8.0 for stars).

## 0.8.0 - Kids mode

- **Kids mode** gives a TV screen in a child's room a brighter prayer-times screen, in Sky, Garden or Space colours: a picture for each prayer, a big "2 hours 10 min to go!" countdown with a bar that fills up, and the five prayers as cards.
  - **"Time for wudu!"** shows the steps of wudu 10 minutes before each azan (5, 10, 15 minutes or off), with a soft chime.
  - **"Did you pray Asr?"** comes up after each azan for 20 minutes. A tap, or **OK** on a TV remote, earns a star, with a "Masha'Allah, well done!" screen. The week's stars show on the screen and start again every Monday.
  - At azan time kids screens can play the full azan, a gentle chime or nothing, up to a volume you choose, and can keep Fajr quiet so nobody is woken.
  - Switch it on and choose the colours on the **Display** page (its preview has a **Kids screen** button), then switch on **Kids** for each screen on the **TV app** page. Other screens, phones and speakers don't change.
- Kids screens work on iPads, the Android app and the Wyse client. The Android app needs no update. **The Wyse needs Azan SIP Client 0.5.4** for its stars (press **Update now** in Screen settings); with an older client it shows kids mode but can't save a star.
- Stars are kept in `kids.json` next to `config.toml`. Factory reset removes it.
- **Debian:** update as usual in Settings → Updates. The updater keeps `kids.json` when it updates. Nothing else changes: no new packages, services or ports.
- **Docker:** press **Update** in Settings → Updates, or run `docker compose pull && docker compose up -d`. Stars are kept in `/data`, so they survive updates. `compose.yaml` doesn't change.

## 0.7.8 - The Docker image is under its usual name again

- **Docker:** the 0.7.7 image was published as `ghcr.io/fudgeamin99/athanbox` after the GitHub repository was renamed to AthanBox, so Docker installs, which pull `ghcr.io/fudgeamin99/azan-sip-box`, didn't see it. Images are published under `azan-sip-box` again, whatever the repository is called. Press **Update** in Settings → Updates, or run `docker compose pull && docker compose up -d`. This brings everything in 0.7.7, including the Android app 1.1.0.
- **Debian:** nothing changes, update as usual.

## 0.7.7 - Android app: Update button and Makkah live's picture

- **Azan SIP TV 1.1.0**, the Android app for TV screens:
  - **Update the app** in its menu (press **Back**) installs the newest version from AthanBox or GitHub. Android asks before it installs it.
  - **Makkah live** now plays with Android's own video player, which fixes the black picture some TV boxes showed. The menu can switch back to the old player, and it has Makkah live's sound too.
- **Install the app again once:** the app is now signed with its permanent key, which updates need. On each Android screen, remove **Azan SIP TV** and install it again from `http://<AthanBox's address>:8765/apk`. After that, updates come from its menu.
- **The Android app lives in AthanBox now:** its code moved here from the desktop app's repository (`android/`), so each AthanBox release builds it and attaches it, and the Docker image carries it. AthanBox 0.7.5 and 0.7.6 were published without the app, and `/apk` couldn't find it; that works again.
- **No more Windows:** AthanBox is built for Debian and Docker only. The Windows launchers (`Azan SIP.pyw`, `run-azan.bat`), the AzanSIP.exe updater and the **Start with Windows** switch are removed.
- **Debian and Docker:** nothing to run, update as usual. The Docker image carries the app, so `/apk` works without internet. An AthanBox on Debian sends screens to GitHub for it, so they need internet access to download it.

## 0.7.6 - The project is now called AthanBox

- **New name:** Azan SIP Box is now **AthanBox**, across the control panel, the setup guide, the prayer-times screen, the TV screen client and the README.
- Nothing changes for installed AthanBoxes: the address (http://azan.local), the Docker image, the folders and the services keep their names, so updates carry on as before.
- **Shorter recordings list:** on the **Azan sound** page each recording is now one slim row, with a play button to listen here, **Test on phones** and **Remove**.

## 0.7.5 - Six azan recordings come with the Box

- **Azan recordings included:** AZAN 1 to AZAN 5 and Bangladeshi Village Azan now come with the Box, ready to pick on the **Azan sound** page (and in the setup guide) without uploading anything.
- A new box has them from the start. A box that updates to 0.7.5 gets them once too, next to its own recordings. A recording you remove isn't added back.
- **Debian and Docker:** nothing to run. Update as usual.

## 0.7.4 - Several desk phones on one extension, and switched-off trunks stay signed in

- **Switching off a SIP trunk or desk phones** on the Phones page now only stops the azan calls to them. Phone systems and phones can still sign in, so a phone system such as a UCM no longer keeps retrying with "wrong username or password" (which could also get it banned by fail2ban). Switch it back on and the calls start again.
- **Desk phones sign in to Azan SIP:** each extension now has **Sign-ins allowed**, like SIP trunk accounts, so several desk phones can share one extension (up to 50). They all ring for the azan.
- Each extension shows how many phones are signed in with it, and from where (for example *2 of 3 signed in*).
- **Debian and Docker:** nothing to run. Update as usual.

## 0.7.3 - Desk phones sign in to the Box, and a shorter banned list

- **Desk phones sign in to Azan SIP:** a new, sixth way to reach the phones. Each desk phone adds the Box as a line, with its own extension and password on the Box (101, 102 and so on). For the azan, the Box rings every signed-in phone with an auto-answer request, so they pick up by themselves and play it on the speaker. No phone system is needed, and it can be a second line next to the phone system's. Setup steps for Yealink, Grandstream, Fanvil, Snom and Poly are in the guide on the Phones page.
- **Register to Azan SIP (SIP trunk)** is now only for phone systems. Desk phones already set up there keep working.
- **Security, Banned right now:** the list is shorter. It shows how many are banned and why, the first five in tighter rows, and **Show all** for the rest. **Always block** is now **Block**.
- **Debian and Docker:** nothing to run. Update as usual.

## 0.7.2 - The Wyse client: volume buttons, Update button and two screens

- **Volume buttons on the Wyse's screen:** move the mouse over the prayer times and the volume buttons appear at the top, next to Screen settings. A keyboard's **+** and **−** (and its volume keys) work too. Each press plays a short note at the new volume.
- **Update button:** Screen settings on the Wyse now says when a new Azan SIP Client is out, and **Update now** downloads it from GitHub and installs it by itself. The screen restarts with the new version. Over SSH, `azan-sip-client update` as root does the same.
- **Two screens or more:** with two TVs or monitors plugged into the Wyse (or a laptop and a TV), every screen shows the prayer times, each laid out for its own size, and the azan plays once. Plug a screen in or out at any time: the screen restarts its browser by itself, so the prayer times fill the screens that are left (before, unplugging the TV from a laptop left the laptop showing only part of the page), and the azan moves to the TV's speakers or back to the laptop's own.
- To get this on a Wyse or laptop with an older client, download `azan-sip-client.deb` again and run `sudo apt install ./azan-sip-client.deb` (or `su -` first, then the same without `sudo`, where Debian has no sudo). Later versions install from the Update button.
- **Debian:** only the client package changes (Azan SIP Client 0.3.0). The Box's own Debian install is unchanged.
- **Docker:** nothing changes. The image is rebuilt with the new version number only, and the compose file stays the same.

## 0.7.1 - The Wyse client on laptops and 32-bit PCs

- **Laptops as TV screens:** the Azan SIP Client now works on an old laptop as well as a Wyse. With no TV plugged in, it shows the prayer times on the laptop's own screen and plays the azan through its built-in speakers, switching them on where a laptop starts with them off. With a TV on HDMI, the prayer times fill the TV instead of being stretched across both screens, and the azan plays through the TV. The laptop keeps going with its lid closed.
- **64-bit and 32-bit:** the same `azan-sip-client.deb` installs on 64-bit and 32-bit computers. For a 32-bit one, install Debian 12 (i386); Debian 13 no longer has a 32-bit installer. It's now checked on 32-bit Debian before each release.
- To update a Wyse or laptop already running the client, download `azan-sip-client.deb` again and run `sudo apt install ./azan-sip-client.deb`.
- **Debian:** only the client package changes. The Box's own Debian install is unchanged.
- **Docker:** nothing changes. The image and compose file stay the same.

## 0.7.0 - Fail2ban and the firewall in Docker

- **The Security page works fully in Docker.** Fail2ban bans addresses that keep guessing the control panel or SIP password, and the whitelist and blacklist go on the computer's firewall, so a banned or blocked address can't reach it on any port. Before, Docker only had the blacklist, enforced by the Box itself on the control panel and SIP.
- **NAS boxes without nftables**, such as many Synology models, use iptables instead, found by itself.
- **Docker, once:** add the new `security` part of `compose.yaml` (it's in the README's Docker section) to your compose file and run `docker compose up -d`, or redeploy the project in your NAS's Docker app. The Update button can't add a new container, but after this it updates the security container along with the Box. Until it's added, the Security page says how. SSH sign-ins aren't watched in Docker.
- **Debian:** nothing to run, and nothing changes in how it works. A minute or two after **Update now**, the box installs the new version of its security helper by itself.

## 0.6.1 - The volume slider sets the computer's own volume

- **Volume on the box's own screen:** the slider on the TV app page now sets the volume of the computer the Box runs on, such as a laptop with its screen, like its volume keys would. If that computer has no volume control (a TV on HDMI often doesn't), the box's screen turns the azan down itself, as before.
- **Debian:** nothing to run. A minute or two after **Update now**, the box sets itself up to change the volume.
- **Docker:** nothing changes. A container can't set the NAS's volume, so the slider keeps turning down the box's own screen.

## 0.6.0 - A TV screen on a Dell Wyse

- **Azan SIP Client**, a new program for a Dell Wyse (or any small PC) running Debian: it turns the Wyse into a TV screen for a Box elsewhere on the network. It shows the Box's prayer-times screen full screen on the TV plugged into it from every boot, and plays the azan through the TV's speakers at the same moment as the phones, with no tap needed.
- **Its own volume:** the Wyse's volume is set on the Wyse, so each room can be louder or quieter.
- **Finds the Box** by its address or by searching the network, and **reconnects by itself** after the Box restarts or updates, or the network drops, showing *Connecting to the Azan SIP Box* meanwhile.
- **Only shows:** the Wyse can't change the Box's settings. It needs *Let TV screens connect* on the TV app page, and shows there under its own name.
- Install it with `sudo apt install ./azan-sip-client.deb`, attached to this release. See "A TV screen on a Dell Wyse" in the README.
- **Debian:** the Box itself doesn't change. The client is a separate package for the Wyse, not part of the Box's install.
- **Docker:** nothing changes. The image and compose file are the same, and a Wyse connects to a Box in Docker the same way, on port 8765.

## 0.5.1 - Updates set up their system parts by themselves

- **On Debian, no more sudo commands after updating.** When a new version needs system changes, such as installing fail2ban, the box makes them by itself a minute or two after **Update now**. A small service that runs as root downloads that release from GitHub and runs its setup. The control panel still never gets root, and nothing that runs as root comes from files the panel can change. If it can't finish (say there's no internet), it tries again every hour, and the Security page says what went wrong.
- **One last time on a box installed earlier:** update to 0.5.1, then in the azan-sip-box folder run `git pull` and `sudo sh packaging/box/system-setup.sh`. That also sets up fail2ban and the firewall for the Security page.
- **Docker:** nothing changes. The image already carries everything, and the Update button replaces the whole container.

## 0.5.0 - Security: fail2ban, whitelist and blacklist

- **Security** in the menu, on the Box. Changes apply straight away, without a restart.
- **Fail2ban** bans an address after too many wrong passwords: SSH sign-ins to the box, the control panel's password and SIP sign-ins (Register to Azan SIP). A banned address is blocked on every port. Choose the wrong tries allowed (5 by default), over how long (10 minutes) and how long the ban lasts (1 hour, longer for repeat offenders). **Banned right now** lists who is banned, with **Unban** and **Always block**.
- **Whitelist:** addresses and ranges that are never banned or blocked. It starts with the box's own network, so you can't lock yourself out from inside the masjid.
- **Blacklist:** addresses and ranges that are always blocked, with an optional note. The Box refuses to block the address you're using, its own address or anything already covered by the whitelist.
- On Debian, `install.sh` sets this up. On a box installed earlier, update it, then run `git pull` and `sudo sh packaging/box/security.sh` once. In Docker the blacklist works for the control panel and SIP, without fail2ban.
- Wrong control panel passwords are now written to the log, with the address they came from.

## 0.4.4 - Volume for the box's own screen

- **The volume slider** on the TV app page now changes only the screen plugged into the box (a laptop or a Wyse on a TV), not iPads and other TV screens, which keep their own volume.
- **Screens update themselves:** TV screens load the new version after the Box updates, instead of carrying on with the old page until they're restarted.

## 0.4.3 - The box's own screen starts on more computers

- **Volume for TV screens:** a new slider on the TV app page sets how loud the azan plays on TV screens, including the box's own screen. Screens follow within a second, even in the middle of an azan.
- **Prayer times on the box's screen:** `screen.sh` now works on computers where the screen stayed black with a blinking cursor, such as a Lenovo IdeaPad.
- **Sound on laptops:** `screen.sh` installs the sound firmware small Intel laptops need and switches their built-in speaker on. Restart the computer once afterwards if there's no sound.
- Run `git pull` and `sudo sh packaging/box/screen.sh` again on a box with a screen to get these fixes.

## 0.4.2 - Makkah live doesn't use the box's data by default

- **Screens fetch Makkah live themselves** is now on unless you switch it off, so a box on a cloud server doesn't pay for the stream. Boxes that had it switched off keep their choice.
- **Data warning:** when Makkah live goes through the box, the Display page says it uses about 1 GB an hour for each screen and can add to the charges on a hosted server.

## 0.4.1 - Phones signed in over the internet hear the azan

- **Phones behind a router:** a phone or phone system signed in to the Box over the internet (say a Yealink at home and the Box on a cloud server) now hears the azan. The Box sends the sound to the router's public address and follows the port the phone's own audio comes from, instead of the phone's private address, which can't be reached.
- **No more "Held":** azan calls no longer show as held on Yealink and other phones.

## 0.4.0 - Ramadan mode, SIP trunk and the TV app
Brings the Box up to the desktop app's 1.11.2, with everything from its versions 1.8.0 to 1.11.2.
- **Ramadan** page in the menu. Ramadan mode switches itself on for the month and off on Eid, from the expected date (8 February 2027 for Ramadan 1448); move it a day either way after the moonsighting, or choose 29 or 30 days. On the phones: a **Suhoor ends** alert before Fajr, a different **Iftar azan** for Maghrib and a **Taraweeh** chime after Isha, with an optional wake-up, a reminder before Iftar, a Qiyam chime in the last ten nights and **takbeer** before the Eid prayer. Isha in Ramadan can be as calculated, a fixed time or a set time after Maghrib.
- **Ramadan on the prayer-times screen:** a Ramadan theme with lanterns, "Day 13 of 30" with the Hijri date, a big **Iftar** countdown in the day and a **Suhoor** countdown overnight, a Sehri card, the **dua for breaking the fast** at Maghrib, a "Last ten nights" badge and an **Eid Mubarak** screen with the Eid prayer times. **Preview on the display** shows them at any time of year, and **Print the Ramadan timetable** makes an A4 page for the month. The **Ramadan night** theme is on the Display page too.
- **Register to Azan SIP (SIP trunk)**, a fifth way to reach the phones. The Box becomes a small SIP server: a phone system such as the Grandstream UCM adds it as a **register SIP trunk** and the Box calls the number you choose over it, such as the paging group, so no extension is needed. Desk phones can add it as an extra line instead. Each account has a generated password and a number of sign-ins allowed, and the Phones page shows who is signed in. Calls into the Box are always refused, and repeated wrong passwords are blocked. It listens on UDP port 5060 of the box; choose another port if something else there uses it.
- **TV app** page in the menu: the prayer-times screen on a TV that also plays the azan through the TV's speakers, at the same moment as the phones. Use an old iPad (open the link or scan the QR code, then Add to Home Screen), the **Azan SIP TV** Android app on a phone, tablet, Android TV or Fire TV, or a smart TV's browser. The page lists the connected screens and has **Test chime** and **Test the azan** for the screens only. The azan also plays when TV screens are the only speakers.
- **Let TV screens connect**, on the TV app page, lets TV screens in without the password. It starts off; switching it off disconnects every TV screen straight away. The box's own screen and the prayer-times screen at `/display` work as before.
- **The Android app** is the desktop app's AzanTV.apk. The Docker image carries a copy, so screens can download it from the box at `/apk` even without internet; otherwise `/apk` sends them to GitHub. It's attached to each Box release too.
- **Settings** is now the last item in the menu.

## 0.3.3 - Makkah live without using the Box's data
- With **Screens fetch the stream themselves** on, a new switch on the Display page, **If a screen can't fetch it, go through the box**, can be turned off. The Box then never relays Makkah live, so it uses no data for it, and a screen that can't fetch the stream itself shows a message and keeps trying.

## 0.3.2 - Makkah live straight from the stream
- New on the Display page: **Screens fetch the stream themselves**. Each screen then downloads Makkah live over its own internet connection instead of through the Box, so a Box on a cloud server uses no data for it. If the stream doesn't allow it, screens go through the Box as before.
- **Check the stream** now also says whether screens can fetch the stream themselves.

## 0.3.1 - Updates from the control panel on Debian
- On a box installed with the Debian installer, such as a Wyse thin client, **Settings → Updates** now installs each new Box release (the same versions as the Docker image) instead of every change made on GitHub. **Check for updates** shows the new version with a **What's new** link, and **Update now** installs it and restarts. The previous version is kept, so you can go back.
- Settings shows the Box's own version number, such as 0.3.1, instead of the desktop app's.

## 0.3.0 - Setup wizard, prayer-times screen and Makkah live
- A new box opens a six-step setup wizard: password, location, prayer times, azan sound, phone system, then a test chime and Finish.
- The box's screen shows a QR code. Scan it to set up from your phone instead; the screen follows along, and you can switch back at any step.
- Azan recordings on a USB stick plugged into the box are copied over and chosen automatically. From a phone or PC you can add them directly.
- Connect and test signs in to the phone system as the extension and plays a test chime through the paging group before anything is saved, and says what went wrong if it can't.
- A full-screen prayer-times screen at `/display`: the clock, the next azan with a countdown, today's six times in English and Arabic, and whether the phones are connected. Settings opens after the password. It also works on a TV or tablet pointed at a NAS.
- After the last azan of the day, the screen shows tomorrow's times with tomorrow's Fajr highlighted. On a PC or TV browser, a Full screen button fills the screen.
- Prefer to set things up yourself? Choose "I'll set it up myself" on the welcome page and the control panel opens instead. The guide is one click away from there.
- Run the setup guide again any time from Settings. It starts from your current settings and saves nothing until you press Finish.
- Phones and PCs stay signed in for 30 days, even when the box restarts or updates. Changing the password signs every other device out.
- In Docker, **Settings → Updates** can update the Box itself: **Check for updates**, then **Update now**. It needs the new `updater` part of the compose file, a small helper that downloads the new image and restarts the Box with it. If the new version won't start, the old one is put back.
- The container now stops in a moment, signing out of the phone system first, instead of being killed after Docker's timeout.
- **Makkah live** on the prayer-times screen: the live picture from Masjid al-Haram (Saudi Quran TV) next to the next azan, the countdown and the day's times. Press **Makkah live** on the screen or in the menu, or open `/display?live=1`. The sound starts off and goes quiet by itself while your own azan plays. The Box relays the stream, so screens watching at the same time share one download, and it reconnects by itself if the stream drops or freezes.
- **Display page** in the menu: change how the prayer-times screen looks, with a live preview. Themes (Masjid green, Night, Navy and gold, Maroon, Sand, or your own colours), cards along the bottom or a list at the side, text size from 70% to 160%, a masjid name at the top, a notice line along the bottom that scrolls when it's long, and which parts to show. The buttons can show only when the screen is tapped or the mouse moves. Makkah live has its own layout, side and size, and a stream link with **Check the stream**. **Save changes** updates every screen within a few seconds.
- **Settings → Appearance:** light, dark or automatic for the control panel, and its colour (six colours or your own).

## 0.2.0 - Docker
- The Box software can run in Docker on a Linux computer, such as a home server, NAS or Raspberry Pi. See "Run it with Docker" in the README.
- Each release publishes the image `ghcr.io/fudgeamin99/azan-sip-box`, for 64-bit PCs and ARM boards.
- In Docker, Settings > Updates explains how to pull the new image. Settings, recordings and the password are kept in a volume, or in a folder you choose, such as a NAS share.
- Also includes everything in 0.1.0 below, which wasn't released on its own.

## 0.1.0 - Control panel on the network
- In Box mode the control panel can be opened from any computer or phone on the same network, at http://azan.local.
- Changing settings needs the box's password: the factory one on the sticker, or the owner's own. Viewing the prayer times doesn't.
- Factory reset puts the box back to how it left the factory.
- Updates come from the azan-sip-box repository, never from the desktop app's.

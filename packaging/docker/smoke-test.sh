#!/bin/sh
# Checks a running AthanBox container: the panel answers, a new box opens first-time setup,
# the prayer-times screen is there, settings need the password, the password works,
# Settings > Updates knows it is running in Docker, and TV screens connect only when allowed.
#   sh packaging/docker/smoke-test.sh http://127.0.0.1:8765 <password>
set -eu
url=${1:-http://127.0.0.1:8765}
password=${2:?usage: smoke-test.sh URL PASSWORD}
jar=$(mktemp)
trap 'rm -f "$jar"' EXIT

for i in $(seq 1 30); do
    curl -fsS "$url/api/ping" >/dev/null 2>&1 && break
    [ "$i" = 30 ] && { echo "FAIL: the panel did not start"; exit 1; }
    sleep 1
done
echo "ok: panel answers - $(curl -fsS "$url/api/ping")"

# Run from the repository folder (as in CI), AthanBox should say it is the newest BOX_CHANGELOG.md version
want=$(sed -n 's/^## \([0-9]*\.[0-9]*\.[0-9]*\).*/\1/p' BOX_CHANGELOG.md 2>/dev/null | head -n 1)
if [ -n "$want" ]; then
    got=$(curl -fsS "$url/api/session" | python3 -c 'import json, sys; print(json.load(sys.stdin).get("version"))')
    [ "$got" = "$want" ] || { echo "FAIL: AthanBox says it is version '$got' (expected $want)"; exit 1; }
    echo "ok: AthanBox says it is version $got"
fi

if curl -fsS "$url/api/session" | grep -q '"configured": false'; then
    loc=$(curl -s -o /dev/null -w '%{redirect_url}' "$url/")
    case "$loc" in */setup) ;; *) echo "FAIL: a new box should open first-time setup (went to '$loc')"; exit 1;; esac
fi
for page in /display /static/box.css /static/legacy.js /static/figtree.woff2 /static/naskh-arabic.woff2 /static/hls.min.js; do
    code=$(curl -s -o /dev/null -w '%{http_code}' "$url$page")
    [ "$code" = 200 ] || { echo "FAIL: $page answered $code"; exit 1; }
done
echo "ok: the setup wizard and the prayer-times screen are there"
curl -fsS "$url/api/gold" | grep -q '"karat"' || { echo "FAIL: /api/gold (the Gold view) didn't answer"; exit 1; }
echo "ok: the Gold view answers"
curl -fsS "$url/api/calendar" | grep -q '"upcoming"' || { echo "FAIL: /api/calendar (the Calendar view) didn't answer"; exit 1; }
echo "ok: the Calendar view answers"
curl -fsS "$url/api/calendar" | grep -q '"source": "saudi"' || { echo "FAIL: a new box should follow Saudi Arabia's moonsighting"; exit 1; }
echo "ok: the Islamic calendar follows Saudi Arabia"

code=$(curl -s -o /dev/null -w '%{http_code}' "$url/api/update")
[ "$code" = 401 ] || { echo "FAIL: settings answered $code without the password (expected 401)"; exit 1; }
echo "ok: settings need the password"

curl -fsS -c "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' \
     -d "{\"password\": \"$password\"}" "$url/api/login" >/dev/null \
    || { echo "FAIL: the password was refused"; exit 1; }
echo "ok: signed in"

mode=$(curl -fsS -b "$jar" "$url/api/update" | python3 -c 'import json, sys; print(json.load(sys.stdin).get("mode"))')
[ "$mode" = docker ] || { echo "FAIL: update mode is '$mode' (expected docker)"; exit 1; }
echo "ok: Settings > Updates says to pull a new image"

code=$(curl -s -o /dev/null -w '%{http_code}' "$url/ramadan/timetable")
[ "$code" = 200 ] || { echo "FAIL: the Ramadan timetable answered $code"; exit 1; }
curl -fsS "$url/api/state" | grep -q '"ramadan_screen"' || { echo "FAIL: the prayer-times screen gets no Ramadan data"; exit 1; }
echo "ok: Ramadan timetable and screens"

# From another device (here the container's host) the TV app needs "Let TV screens connect", and so do cameras
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/camera/none/stream.m3u8")
[ "$code" = 403 ] || { echo "FAIL: a camera answered $code while TV screens are switched off (expected 403)"; exit 1; }
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/camera/local.json")
[ "$code" = 403 ] || { echo "FAIL: the cameras screens read themselves were listed ($code) while TV screens are switched off"; exit 1; }
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/api/tv?id=ci")
[ "$code" = 403 ] || { echo "FAIL: a TV screen got in ($code) while TV screens are switched off"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"on": true}' "$url/api/screens" >/dev/null
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/api/tv?id=ci")
[ "$code" = 200 ] || { echo "FAIL: a TV screen couldn't connect ($code) with TV screens switched on"; exit 1; }
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/camera/none/stream.m3u8")
[ "$code" = 404 ] || { echo "FAIL: an unknown camera answered $code (expected 404)"; exit 1; }
curl -fsS "$url/camera/local.json" | grep -q '"cameras": \[\]' || { echo "FAIL: /camera/local.json didn't list the cameras screens read themselves"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"camera": {"host": "127.0.0.1", "rtsp_port": 9}}' \
     "$url/api/cameras/test" | grep -q "didn't accept the connection" || { echo "FAIL: the camera Test button didn't check the camera"; exit 1; }
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/apk")
case "$code" in 200|302) ;; *) echo "FAIL: /apk answered $code"; exit 1;; esac
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"on": false}' "$url/api/screens" >/dev/null
echo "ok: TV screens connect only when allowed (the Android app: $([ "$code" = 200 ] && echo "in the image" || echo "from GitHub"))"

# Remote provisioning: a phone downloads its settings from the link; a wrong link gets nothing
link=$(curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"enabled": true}' \
            "$url/api/provisioning" | python3 -c 'import json, sys; print([l for l in json.load(sys.stdin)["links"] if l.get("brand", "Yealink") == "Yealink"][-1]["url"])')
path=/${link#http://*/}
code=$(curl -s -o /dev/null -w '%{http_code}' "$url${path}y000000000077.cfg")
[ "$code" = 200 ] || { echo "FAIL: the provisioning link answered $code"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"mac": "80:5E:C0:00:00:01", "name": "CI"}' \
     "$url/api/provisioning/add" | grep -q '"added"' || { echo "FAIL: Add a phone didn't add it"; exit 1; }
curl -fsS "$url${path}805ec0000001.cfg" | grep -q '^account.1.auto_answer = 1' || { echo "FAIL: the added phone got no line"; exit 1; }
curl -fsS "$url${path}805ec0000001.cfg" | grep -q '^linekey.2.value = 700' || { echo "FAIL: the added phone got no Quran keys"; exit 1; }
ppath=${path%/yealink/}/polycom/
curl -fsS "$url${ppath}805ec0000001.cfg" | grep -q '805ec0000001-athanbox.cfg' || { echo "FAIL: a Polycom phone got no master file"; exit 1; }
curl -fsS "$url${ppath}805ec0000001-athanbox.cfg" | grep -q 'reg.1.auth.password=' || { echo "FAIL: a Polycom phone got no line"; exit 1; }
curl -fsS "$url${ppath}athanbox-wallpaper-480x272.jpg" -o /dev/null || { echo "FAIL: the phone wallpaper isn't in the image"; exit 1; }
# Phone wallpaper: a picture of your own (kept in /data) reaches the phones, and "Back to AthanBox's wallpaper" undoes it
python3 -c 'import base64, json, sys
def jpg(w, h):   # the smallest JPEG header with a size, as the control panel sends a real one
    return base64.b64encode(b"\xff\xd8\xff\xc0\x00\x11\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03" + bytes(9) + b"\xff\xd9").decode()
print(json.dumps({"name": "ci.png", "images": {s: jpg(*map(int, s.split("x"))) for s in ("320x240", "480x272", "800x480", "1024x600")}}))' |
    curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' --data-binary @- "$url/api/provisioning/wallpaper" \
    | grep -q '"own_wallpaper": {' || { echo "FAIL: Choose a picture didn't keep the phones' wallpaper"; exit 1; }
own=$(curl -fsS "$url${ppath}805ec0000001-athanbox.cfg" -A 'FileTransport PolycomVVX-VVX_601-UA/6.4.0.0001' | sed -n 's/.*bg\.color\.bm\.1\.name="\([^"]*\)".*/\1/p')
case "$own" in athanbox-wallpaper-????????-480x272.jpg) ;; *) echo "FAIL: the phone wasn't sent the new wallpaper ('$own')"; exit 1;; esac
curl -fsS "$url${ppath}$own" -o /dev/null || { echo "FAIL: the phone couldn't download the new wallpaper"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{}' "$url/api/provisioning/wallpaper/reset" \
    | grep -q '"own_wallpaper": null' || { echo "FAIL: Back to AthanBox's wallpaper didn't"; exit 1; }
curl -fsS "$url${ppath}805ec0000001-athanbox.cfg" -A 'FileTransport PolycomVVX-VVX_601-UA/6.4.0.0001' | grep -q 'bg.color.bm.1.name="athanbox-wallpaper-480x272.jpg"' \
    || { echo "FAIL: the phone didn't get AthanBox's wallpaper back"; exit 1; }
# A picture for one phone wins over the one for every phone, and "Use the wallpaper for every phone" undoes it
python3 -c 'import base64, json, sys
def jpg(w, h):
    return base64.b64encode(b"\xff\xd8\xff\xc0\x00\x11\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03" + bytes(9) + b"\xff\xd9").decode()
print(json.dumps({"mac": "805ec0000001", "name": "one.png", "images": {s: jpg(*map(int, s.split("x"))) for s in ("320x240", "480x272", "800x480", "1024x600")}}))' |
    curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' --data-binary @- "$url/api/provisioning/wallpaper" \
    | grep -q '"wallpaper": {' || { echo "FAIL: Choose a picture for this phone didn't keep it"; exit 1; }
one=$(curl -fsS "$url${ppath}805ec0000001-athanbox.cfg" -A 'FileTransport PolycomVVX-VVX_601-UA/6.4.0.0001' | sed -n 's/.*bg\.color\.bm\.1\.name="\([^"]*\)".*/\1/p')
case "$one" in athanbox-wallpaper-????????-480x272.jpg) ;; *) echo "FAIL: the phone wasn't sent its own wallpaper ('$one')"; exit 1;; esac
curl -fsS "$url${ppath}$one" -o /dev/null || { echo "FAIL: the phone couldn't download its own wallpaper"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"mac": "805ec0000001"}' "$url/api/provisioning/wallpaper/reset" >/dev/null
curl -fsS "$url${ppath}805ec0000001-athanbox.cfg" -A 'FileTransport PolycomVVX-VVX_601-UA/6.4.0.0001' | grep -q 'bg.color.bm.1.name="athanbox-wallpaper-480x272.jpg"' \
    || { echo "FAIL: the phone didn't go back to the wallpaper for every phone"; exit 1; }
echo "ok: the phones' wallpaper can be changed and put back, for every phone and for one phone"
curl -fsS "$url${ppath}athanbox-common.cfg" | grep -q 'tcpIpApp.sntp.gmtOffset=' || { echo "FAIL: a Polycom phone got no clock"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' \
     -d '{"mac": "80:5E:C0:00:00:02", "name": "Base", "lines": 2, "cordless": true, "keep": "1"}' \
     "$url/api/provisioning/add" | grep -q '"handset": 2' || { echo "FAIL: Add a phone didn't add a cordless base"; exit 1; }
curl -fsS "$url${path}805ec0000002.cfg" | grep -q '^handset.2.incoming_lines = 1,3' || { echo "FAIL: the cordless base got no handset lines"; exit 1; }
# Phone configs: a phone sends its own settings back, a config uploaded for it reaches it, and Download config has both
code=$(curl -s -o /dev/null -w '%{http_code}' -X PUT --data-binary '<PHONE_CONFIG><OVERRIDES up.x="1"/></PHONE_CONFIG>' "$url${ppath}805ec0000001-phone.cfg")
[ "$code" = 201 ] || { echo "FAIL: a phone sending its settings back got $code (expected 201)"; exit 1; }
# (it last asked as a Polycom phone, above, so its config is a Polycom one)
printf '<polycomConfig up.backlight.idleIntensity="1" />\n' | curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' --data-binary @- \
     "$url/api/provisioning/config?target=805ec0000001&name=ci.cfg" | grep -q '"uploaded"' || { echo "FAIL: Upload a config didn't keep it"; exit 1; }
curl -fsS "$url${ppath}805ec0000001.cfg" | grep -q '805ec0000001-custom.cfg' || { echo "FAIL: the phone's master file doesn't list the uploaded config"; exit 1; }
curl -fsS "$url${ppath}805ec0000001-custom.cfg" | grep -q 'idleIntensity' || { echo "FAIL: the uploaded config didn't reach the phone"; exit 1; }
zip=$(mktemp)
curl -fsS -b "$jar" -o "$zip" "$url/api/provisioning/config?mac=805ec0000001" || { echo "FAIL: Download config didn't answer"; exit 1; }
python3 -c 'import sys, zipfile; n = zipfile.ZipFile(sys.argv[1]).namelist(); sys.exit(0 if any(x.endswith("805ec0000001-phone.cfg") for x in n) and any("uploaded/" in x and x.endswith(".cfg") for x in n) else 1)' "$zip" \
    || { echo "FAIL: Download config is missing what the phone sent or what was uploaded"; exit 1; }
rm -f "$zip"
echo "ok: phone configs download and upload"
code=$(curl -s -o /dev/null -w '%{http_code}' "$url/provision/not-the-right-key-at-all-0000/yealink/y000000000077.cfg")
[ "$code" = 404 ] || { echo "FAIL: a wrong provisioning link answered $code (expected 404)"; exit 1; }
curl -fsS -b "$jar" -H 'X-Azan-Panel: 1' -H 'Content-Type: application/json' -d '{"enabled": false}' "$url/api/provisioning" >/dev/null
echo "ok: remote provisioning answers its link only"

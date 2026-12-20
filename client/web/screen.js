// Added by AthanBox Client to AthanBox's TV app on this screen: the volume buttons and the
// "Screen settings" button (shown when the mouse moves or a key is pressed), and "Connecting to the
// AthanBox" whenever AthanBox can't be reached (back to the prayer times by itself). The volume
// is the azan's and Makkah live's. Makkah live's sound is switched on and off in Screen settings, and
// a change made there (on a phone, say) shows here for a moment.
// What the screen shows (the prayer times alone, Makkah live, Crypto, Gold, Calendar, a camera or All cameras) can be
// switched in Screen settings, on a phone too, without a mouse: this page tells the client what it shows
// and can show, and switches when asked, the same as pressing the TV app's own buttons.
// On a second screen (a silent copy inside /client/wall), the sound is left to the first one.
(() => {
  const FRAMED = window.top !== window;
  const MIRROR = FRAMED && new URLSearchParams(location.search).get("mirror") === "1";
  if (MIRROR){   // Makkah live plays its sound once too, from the first screen
    const d = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, "muted");
    Object.defineProperty(HTMLMediaElement.prototype, "muted", {configurable: true,
      get(){ return d.get.call(this); }, set(){ d.set.call(this, true); }});
    for (const m of document.querySelectorAll("video, audio")) d.set.call(m, true);
  }
  // Settings open on the whole screen, not inside one screen's copy
  const settings = () => top.location.assign("/client/");

  const css = document.createElement("style");
  css.textContent = `
#azc-bar{position:fixed;left:50%;top:2vh;transform:translateX(-50%);z-index:9999;display:flex;gap:1vh;align-items:center;padding:.8vh;border-radius:1.6vh;
  border:1px solid rgba(255,255,255,.25);background:rgba(0,0,0,.6);color:#fff;font:600 2.2vh system-ui,"DejaVu Sans",sans-serif;
  opacity:0;pointer-events:none;transition:opacity .3s;white-space:nowrap}
#azc-bar.show{opacity:1;pointer-events:auto}
#azc-bar button{display:flex;align-items:center;gap:.8vh;padding:1vh 1.8vh;border-radius:1.1vh;border:0;background:rgba(255,255,255,.12);color:#fff;font:inherit;cursor:pointer}
#azc-bar button:hover{background:rgba(255,255,255,.24)}
#azc-bar svg{width:2.8vh;height:2.8vh}
#azc-vol{min-width:17vh;text-align:center;font-variant-numeric:tabular-nums}
#azc-vol b{display:block;font-size:1.5vh;font-weight:500;color:#cfe3dc}
#azc-note{position:fixed;left:50%;top:2vh;transform:translate(-50%,-1vh);z-index:10001;display:flex;align-items:center;gap:1.6vh;padding:1.6vh 2.6vh;
  border-radius:1.6vh;border:1px solid rgba(255,255,255,.25);background:rgba(0,0,0,.75);color:#fff;font:600 2.8vh system-ui,"DejaVu Sans",sans-serif;
  opacity:0;pointer-events:none;transition:opacity .3s,transform .3s;white-space:nowrap}
#azc-note.show{opacity:1;transform:translate(-50%,0)}
#azc-note svg{width:3.6vh;height:3.6vh;flex:none}
#azc-note i{display:block;width:24vh;height:.8vh;margin-top:.9vh;border-radius:.4vh;background:rgba(255,255,255,.2);overflow:hidden}
#azc-note i b{display:block;height:100%;background:#f3e2b4}
#azc-off{position:fixed;inset:0;z-index:9998;display:none;flex-direction:column;align-items:center;justify-content:center;gap:2vh;
  background:rgba(8,40,34,.92);color:#fff;font:500 3vh system-ui,sans-serif;text-align:center;padding:6vh}
#azc-off b{font-size:5vh}
#azc-off small{font-size:2.4vh;color:#cfe3dc;max-width:70vw}`;
  document.head.appendChild(css);
  const SPK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H2v6h4l5 4z"/>';
  const SOUND = SPK + '<path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>', QUIET = SPK + '<path d="m22 9-6 6M16 9l6 6"/></svg>';
  const bar = document.createElement("div");
  bar.id = "azc-bar";
  bar.innerHTML = `<button id="azc-down" title="Quieter (the - key)">${SPK}<path d="M15.5 12h5"/></svg></button>` +
    `<div id="azc-vol"><b>Azan volume</b><span></span></div>` +
    `<button id="azc-up" title="Louder (the + key)">${SPK}<path d="M15.5 12h5M18 9.5v5"/></svg></button>` +
    `<button id="azc-gear" title="The S key">&#9881; Screen settings</button>`;
  const off = document.createElement("div");
  off.id = "azc-off";
  off.innerHTML = "<b>Connecting to AthanBox…</b><small></small>";
  const note = document.createElement("div");
  note.id = "azc-note";
  note.setAttribute("role", "status");
  document.body.append(bar, off, note);
  const code = document.createElement("script");   // the code for phones and computers, and their test chime
  code.src = "/client/code.js";
  document.body.appendChild(code);

  let hide, noteHide;
  const show = () => { note.classList.remove("show"); bar.classList.add("show"); clearTimeout(hide); hide = setTimeout(() => bar.classList.remove("show"), 4000); };
  // A setting changed in Screen settings (on a phone, say): a short note on the TV
  function popup(icon, text, level){
    note.innerHTML = icon + "<div><span></span>" + (level === undefined ? "" : `<i><b style="width:${level}%"></b></i>`) + "</div>";
    note.querySelector("span").textContent = text;
    bar.classList.remove("show");
    note.classList.add("show"); clearTimeout(noteHide); noteHide = setTimeout(() => note.classList.remove("show"), 3500);
  }
  const post = body => fetch("/client/api/settings", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}).then(r => r.json());
  for (const ev of ["mousemove", "touchstart", "keydown"]) addEventListener(ev, show, true);

  // The volume of the azan on this screen (the TV app gets it from the client within half a second)
  let vol = null, changed = 0, ac = null;
  // Makkah live follows this volume too: the TV app only turns the azan itself down
  const liveVol = () => {
    if (vol === null) return;
    for (const m of document.querySelectorAll("video, audio")) if (Math.abs(m.volume - vol / 100) > .001) m.volume = vol / 100;
  };
  addEventListener("play", liveVol, true);   // (media events don't bubble, but they pass here first)
  const showVol = () => { bar.querySelector("#azc-vol span").textContent = vol === null ? "" : vol ? vol + "%" : "Off"; liveVol(); };
  function beep(){   // a short note at the new volume, to hear how loud the azan will be
    if (!vol) return;
    try{
      ac = ac || new (window.AudioContext || window.webkitAudioContext)();
      const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime + .03;
      o.frequency.value = 659.25; o.connect(g); g.connect(ac.destination);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.4 * vol / 100, t + .005); g.gain.exponentialRampToValueAtTime(.0001, t + .35);
      o.start(t); o.stop(t + .37);
    }catch(e){}
  }
  async function setVol(body){
    show(); changed = Date.now();
    try{
      const r = await post(body);
      if (r.ok){ vol = r.volume; showVol(); beep(); }
    }catch(e){}
  }
  let before = 50;
  const step = n => setVol({volume_step: n});
  const mute = () => { if (vol) { before = vol; setVol({volume: 0}); } else setVol({volume: before}); };
  bar.querySelector("#azc-down").onclick = () => step(-1);
  bar.querySelector("#azc-up").onclick = () => step(1);
  bar.querySelector("#azc-gear").onclick = settings;
  addEventListener("keydown", e => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const k = e.key;
    if (k === "s" || k === "S") settings();
    else if (k === "+" || k === "=" || k === "AudioVolumeUp") step(1);
    else if (k === "-" || k === "_" || k === "AudioVolumeDown") step(-1);
    else if (k === "AudioVolumeMute") mute();
    else return;
    e.preventDefault();
  }, true);

  // Makkah live's sound, from Screen settings. The TV app keeps its own choice (its Sound button on the
  // video) in azanLiveSound, and in LV while it runs: both are set here, and that button sets Screen
  // settings in turn. While the azan plays the TV app keeps Makkah live quiet either way.
  let live = null, liveChanged = 0;
  const tvLive = () => typeof LV === "object" && LV ? LV : null;   // (the TV app's own, in the page's script)
  const ownLive = () => { try{ return localStorage.getItem("azanLiveSound") === "1"; }catch(e){ return false; } };
  function liveSound(on){
    live = on;
    try{ localStorage.setItem("azanLiveSound", on ? "1" : "0"); }catch(e){}
    const L = tvLive(), v = document.getElementById("video");
    if (!L || L.want === on) return;
    L.want = on;
    if (v && L.on && !L.azanMuted){ v.muted = !on; if (on) v.play().catch(() => {}); }
  }
  const ownBtn = document.getElementById("sound");   // the TV app's Sound button on Makkah live
  if (ownBtn && !MIRROR) ownBtn.addEventListener("click", () => {   // (after the TV app's own handler)
    live = tvLive() ? tvLive().want : ownLive(); liveChanged = Date.now();
    post({live_sound: live}).catch(() => {});
  });
  function liveCheck(st){
    if (typeof st.live_sound === "boolean"){
      if (st.live_sound === live || Date.now() - liveChanged < 3000) return;
      if (live !== null) popup(st.live_sound ? SOUND : QUIET, `Makkah live sound ${st.live_sound ? "on" : "off"}`);
      liveSound(st.live_sound);
    } else if (live === null && !MIRROR){   // not chosen in Screen settings yet: it starts from this screen's own choice
      live = ownLive(); liveChanged = Date.now();
      post({live_sound: live}).catch(() => {});
    }
  }

  // ---- What the screen shows, switched from Screen settings. The TV app's own state (GR, CAM, CR, LV,
  // cams() and its set... functions) is in the page's script, so each is looked for (typeof) before it's used.
  const NAMES = {times: "Prayer times", live: "Makkah live", crypto: "Crypto", gold: "Gold", calendar: "Calendar", all: "All cameras"};
  function camList(){ try{ return typeof cams !== "undefined" ? cams() : []; }catch(e){ return []; } }
  function viewNow(){
    try{
      if (typeof GR !== "undefined" && GR.on) return "all";
      if (typeof CAM !== "undefined" && CAM.id) return "cam:" + CAM.id;
      if (typeof LV !== "undefined" && LV.on) return "live";
      if (typeof CR !== "undefined" && CR.on) return "crypto";
      if (typeof GD !== "undefined" && GD.on) return "gold";
      if (typeof HC !== "undefined" && HC.on) return "calendar";
    }catch(e){}
    return "times";
  }
  function viewOptions(){
    const o = [{id: "times", name: NAMES.times}];
    if (typeof setLive !== "undefined") o.push({id: "live", name: NAMES.live});
    const cb = document.getElementById("cryptobtn");
    if (typeof setCrypto !== "undefined" && cb && !cb.hidden) o.push({id: "crypto", name: NAMES.crypto});
    const gb = document.getElementById("goldbtn");
    if (typeof setGold !== "undefined" && gb && !gb.hidden) o.push({id: "gold", name: NAMES.gold});
    const hb = document.getElementById("calbtn");
    if (typeof setCal !== "undefined" && hb && !hb.hidden) o.push({id: "calendar", name: NAMES.calendar});
    const list = camList();
    if (list.length > 1 && typeof setGrid !== "undefined") o.push({id: "all", name: NAMES.all});
    for (const c of list) if (c && c.id) o.push({id: "cam:" + c.id, name: String(c.name || "Camera")});
    return o;
  }
  function showView(v){   // as if its button was pressed on the TV (so the TV app keeps it for next time too)
    try{
      if (v === "times"){
        if (typeof GR !== "undefined" && GR.on) setGrid(false, true);
        if (typeof LV !== "undefined" && LV.on) setLive(false, true);
        if (typeof CR !== "undefined" && CR.on) setCrypto(false, true);
        if (typeof GD !== "undefined" && GD.on) setGold(false, true);
        if (typeof HC !== "undefined" && HC.on) setCal(false, true);
      } else if (v === "live") setLive(true, true);
      else if (v === "crypto") setCrypto(true, true);
      else if (v === "gold" && typeof setGold !== "undefined") setGold(true, true);
      else if (v === "calendar" && typeof setCal !== "undefined") setCal(true, true);
      else if (v === "all"){ if (camList().length > 1) setGrid(true, true); else return false; }
      else if (v.startsWith("cam:")){ const id = v.slice(4); if (camList().some(c => c.id === id)) setLive(true, true, id); else return false; }
      else return false;
      return true;
    }catch(e){ return false; }
  }
  const EYE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8M12 18v3"/></svg>';
  let asked = null, said = "", saidAt = 0;
  function viewCheck(st){
    const a = st.view_ask || {};
    if (asked === null){   // a choice made just before this page opened (from Screen settings on the TV, say) still counts
      asked = Date.now() / 1000 - (a.at || 0) < 20 ? 0 : (a.at || 0);
    }
    if (a.view && (a.at || 0) > asked){
      asked = a.at;
      if (typeof S !== "undefined" && !S){ asked = 0; return; }   // the TV app hasn't loaded AthanBox's data yet: next time
      if (showView(a.view) && !MIRROR){
        const o = viewOptions().find(x => x.id === a.view);
        popup(EYE, "Showing " + (o ? o.name : NAMES[a.view] || "it"));
      }
    }
    if (MIRROR) return;
    const now = viewNow(), opts = viewOptions(), key = now + "|" + JSON.stringify(opts);
    if (key !== said || Date.now() - saidAt > 4000){   // (the client also takes it as "the prayer times are on")
      said = key; saidAt = Date.now();
      post0("/client/api/showing", {view: now, options: opts});
    }
  }
  const post0 = (u, body) => fetch(u, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}).catch(() => {});

  let misses = 0, gone = false;
  async function check(){
    let st = null;
    try{ st = await (await fetch("/client/api/status", {cache:"no-store"})).json(); }catch(e){}
    if (st && Date.now() - changed > 3000){
      if (vol !== null && st.volume !== vol) popup(st.volume ? SOUND : QUIET, st.volume ? `Volume ${st.volume}%` : "Volume off", st.volume);
      vol = st.volume; showVol();
    }
    if (st) liveCheck(st);
    if (st && st.state === "ok") viewCheck(st);
    if (st && st.state === "ok"){
      misses = 0;
      if (gone) return location.reload();   // back: a fresh page, in case AthanBox was updated
      // A second screen was plugged in: the prayer times on both
      if (!FRAMED && (st.outputs || []).length > 1 && (st.screens || []).length && location.pathname === "/tv") return location.replace("/");
    } else if (st && ++misses >= 2){
      gone = true;
      off.style.display = "flex";
      off.querySelector("small").textContent = st.state === "not_allowed"
        ? "AthanBox doesn't let TV screens connect. In its control panel, open TV app and switch on “Let TV screens connect”."
        : `AthanBox at ${(st.box || "").replace(/^http:\/\//, "")} isn't answering. The prayer times come back by themselves when it does.`;
    }
    setTimeout(check, 2000);
  }
  check();
})();

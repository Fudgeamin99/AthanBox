/* Help for old browsers on the prayer-times screen, such as an iPad Air or iPad mini 2 that stays on
   iOS 12. Current browsers stop at the first check and nothing here runs, so the screen looks exactly
   as it does without this file.
   - "gap" between the items of a row or column (flexbox) arrived in Safari 14.1: without it the parts
     of the screen touch each other. The same space is put back as margins.
   - "aspect-ratio" arrived in Safari 15: without it Makkah live has no width (or no height on a
     portrait screen). Its size is worked out from the other side, 16:9.
   Written for old engines on purpose: var and functions only. */
(function(){
  "use strict";
  var doc = document, root = doc.documentElement;

  // Does this browser support gap in flexbox? (the usual test: a column with a 1px gap between two boxes)
  var t = doc.createElement("div");
  t.style.cssText = "display:flex;flex-direction:column;row-gap:1px;position:absolute;visibility:hidden";
  t.appendChild(doc.createElement("div")); t.appendChild(doc.createElement("div"));
  root.appendChild(t);
  var flexGap = t.scrollHeight === 1;
  root.removeChild(t);
  var ratio = !!(window.CSS && CSS.supports && CSS.supports("aspect-ratio", "16 / 9"));
  // ?legacy=1 tries this on a current browser: it switches off gap and aspect-ratio, then puts them back
  // the old way, so the screen should look as it always does
  var EMU = /[?&]legacy=1(&|$)/.test(location.search);
  if (EMU) flexGap = ratio = false;
  if (flexGap && ratio) return;
  root.className += " legacy";

  var SET = "data-legacy-gap";   // on the items whose margin was set here, so it can be worked out again

  function px(v){ var n = parseFloat(v); return isFinite(n) ? n : 0; }

  // One flex container: the gap between each two items, as a margin on the second one (or on the first,
  // when the second is bare text, as in a button with an icon and its words)
  function gapBox(el){
    var cs = getComputedStyle(el), flex = cs.display === "flex" || cs.display === "inline-flex";
    var kids = el.children, items = [], i, k;
    for (i = 0; i < kids.length; i++){
      k = kids[i];
      if (k.hasAttribute(SET)){ k.style.marginLeft = k.style.marginTop = k.style.marginRight = k.style.marginBottom = ""; k.removeAttribute(SET); }
    }
    if (EMU){ el.style.rowGap = ""; el.style.columnGap = ""; }
    if (!flex) return;
    var dir = cs.flexDirection, col = dir.indexOf("column") === 0;
    var gap = px(col ? cs.rowGap : cs.columnGap), cross = px(col ? cs.columnGap : cs.rowGap);
    if (EMU){ el.style.rowGap = "0px"; el.style.columnGap = "0px"; }
    if (!gap && !cross) return;
    var nodes = el.childNodes, n = 0, last = null;
    for (i = 0; i < nodes.length; i++){
      k = nodes[i];
      if (k.nodeType === 3){   // words straight inside the box are an item of their own
        if (/\S/.test(k.nodeValue) && last !== "text") items.push({el: null, order: 0, i: n++}), last = "text";
        continue;
      }
      if (k.nodeType !== 1) continue;
      var ks = getComputedStyle(k);
      if (ks.display === "none" || ks.position === "absolute" || ks.position === "fixed") continue;
      items.push({el: k, cs: ks, order: px(ks.order), i: n++}); last = "el";
    }
    items.sort(function(a, b){ return a.order - b.order || a.i - b.i; });   // the order the screen shows them in
    if (dir.indexOf("reverse") > 0) items.reverse();   // now left to right, or top to bottom
    for (i = 1; i < items.length; i++){
      var it = items[i], prev = items[i - 1];
      var t = it.el ? it : prev.el ? prev : null, side = it.el ? (col ? "Top" : "Left") : (col ? "Bottom" : "Right");
      if (!t) continue;
      if (px(t.cs["margin" + side])) continue;   // the item has its own margin there: keep it
      t.el.style["margin" + side] = gap + "px";
      t.el.setAttribute(SET, "");
    }
    // a row that wraps onto more lines: the gap between the lines too (rows of buttons on a phone)
    if (col || cs.flexWrap === "nowrap" || !cross || items.length < 2) return;
    var top = null;
    for (i = 0; i < items.length; i++){
      it = items[i];
      if (!it.el) return;
      var y = it.el.offsetTop;
      if (top !== null && y > top + 1){
        if (it.el.hasAttribute(SET)) it.el.style.marginLeft = "";   // the first on its line needs no gap before it
        if (!px(it.cs.marginTop)){ it.el.style.marginTop = cross + "px"; it.el.setAttribute(SET, ""); }
        y = it.el.offsetTop;
      }
      top = y;
    }
  }

  function gaps(top){
    if (flexGap) return;
    gapBox(top);
    var all = top.getElementsByTagName("*");
    for (var i = 0; i < all.length; i++) gapBox(all[i]);
  }

  // Makkah live (and what takes its place): 16:9, as wide as the height allows, or as high as the width
  function ratio169(p){
    var b = doc.body.classList, portrait = window.innerHeight >= window.innerWidth;
    if (!p.offsetParent || b.contains("camgrid")) return;   // the camera grid fills the whole width
    if (portrait && (b.contains("crypto") || b.contains("gold") || b.contains("hcal"))) return;   // as high as what's in it
    if (p.clientWidth < 2 && p.clientHeight > 1) p.style.width = Math.round(p.offsetHeight * 16 / 9) + "px";
    else if (p.clientHeight < 2 && p.clientWidth > 1) p.style.height = Math.round(p.offsetWidth * 9 / 16) + "px";
  }
  function ratios(){
    if (ratio) return false;
    var ps = doc.querySelectorAll(".player"), moved = false;
    for (var i = 0; i < ps.length; i++){
      var p = ps[i], was = p.style.width + "x" + p.style.height;
      p.style.width = ""; p.style.height = "";
      if (EMU) p.style.aspectRatio = "auto";
      ratio169(p);
      if (p.style.width + "x" + p.style.height !== was) moved = true;
    }
    return moved;
  }

  // The page fits its text, the calendar, the prices and the camera grid to the room they have when the
  // window changes size. After the spacing or Makkah live's size changed here, it's told to fit them again.
  var mine = false;
  function refit(){
    var e = doc.createEvent("Event"); e.initEvent("resize", false, false);
    // window.legacyRefit tells the page this is only a re-measure: it fits what it shows again, without drawing
    // it anew (new parts would need their spacing again, and the screen flashed as that went round and round)
    mine = true; window.legacyRefit = true;
    try{ window.dispatchEvent(e); } finally { mine = false; window.legacyRefit = false; }
  }
  // the spacing set here, and only that: the page also changes these items' own styles as it fits (--f, --fit),
  // and comparing the whole style made each fit look like a change, so the page fitted itself again every few
  // seconds and the screen flashed (the "Next azan" panel with Gold or Crypto open)
  function marks(){
    var m = doc.querySelectorAll("[" + SET + "]"), s = "", st;
    for (var i = 0; i < m.length; i++){ st = m[i].style; s += st.marginTop + "," + st.marginRight + "," + st.marginBottom + "," + st.marginLeft + ";"; }
    return s;
  }

  var queued = [], timer = null, all = false, fits = 0, lastFit = 0;
  function run(){
    timer = null;
    var whole = all, was = whole ? marks() : "";
    if (whole) gaps(doc.body);
    else for (var i = 0; i < queued.length; i++) if (doc.body.contains(queued[i])) gaps(queued[i]);
    queued = []; all = false;
    // (only after a look at the whole screen: what the page draws again when it fits is looked at on its own)
    if (ratios() | (whole && marks() !== was)){
      // never more than a few times in a row: something that changes each time it's fitted mustn't start a loop
      var t = Date.now();
      if (t - lastFit > 3000) fits = 0;
      lastFit = t;
      if (++fits <= 3) refit();
    }
  }
  function later(el){
    if (!el || el === doc.body || el === root) all = true;
    else if (queued.indexOf(el) < 0) queued.push(el);
    if (!timer) timer = setTimeout(run, 60);
  }

  function start(){
    all = true; run();
    new MutationObserver(function(list){
      for (var i = 0; i < list.length; i++){
        var m = list[i], el = m.target.nodeType === 1 ? m.target : m.target.parentNode;
        // a new class can change the layout of everything inside, and of its neighbours
        later(m.type === "attributes" ? el && el.parentNode : el);
      }
    }).observe(doc.body, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["class", "hidden"]});
    window.addEventListener("resize", function(){ if (!mine) later(null); });
    window.addEventListener("orientationchange", function(){ later(null); });
  }
  if (doc.readyState === "loading") doc.addEventListener("DOMContentLoaded", start);
  else start();
})();

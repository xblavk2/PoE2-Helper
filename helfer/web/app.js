"use strict";
// PoE2 Helfer – Browser-Oberfläche. Holt den Zustand vom lokalen Helfer und zeichnet ihn neu,
// sobald der Server über /api/events eine Änderung meldet (Strg+D, Level-Up, neue Hinweise).

// Texte: Im Quelltext steht Deutsch. /sprache.js liefert die Übersetzung als {deutscher Text: Übersetzung}.
const { lang: LANG, texte: TEXTE } = window.SPRACHE;
const LOC = LANG === "de" ? "de-DE" : "en-GB";
function T(text, ...werte) {
  let i = 0;
  return (TEXTE[text] ?? text).replace(/\{(\d*)\}/g, (m, nr) => (nr === "" ? werte[i++] : werte[Number(nr)]) ?? (werte.length ? "" : m));
}
const zahl = (s) => (LANG === "de" ? s.replace(".", ",") : s);
document.documentElement.style.setProperty("--t-next", JSON.stringify(T("als Nächstes")));      // Texte, die style.css anzeigt
document.documentElement.style.setProperty("--t-now", JSON.stringify(T("jetzt dran")));
const pct = (v) => (LANG === "de" ? `${v} %` : `${v}%`);
const $ = (sel) => document.querySelector(sel);
let state = null;
let lastItemId = null;
const TABS = ["fahrplan", "overview", "gear", "tree", "maps", "markt", "suche", "crafting", "bosses", "begriffe"];
let tab = "fahrplan";
try { tab = localStorage.getItem("tab") || "fahrplan"; } catch (e) { /* kein Speicher – egal */ }
if (TABS.includes(location.hash.slice(1))) tab = location.hash.slice(1);
if (tab === "run") tab = "maps";                 // „Lauf“ steckt jetzt im Reiter Maps
if (!TABS.includes(tab)) tab = "fahrplan";
let liveAt = Date.now();                         // wann der Zustand geladen wurde (für die laufende Map-Uhr)

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function hm(sec) {
  const m = Math.floor(sec / 60);
  return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")} h`;
}
function kbd(s) { return s ? `<kbd>${esc(s)}</kbd>` : ""; }
function mmss(sec) {
  const s = Math.max(0, Math.round(sec || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`;
}
function clock(ts) {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}
function ago(ts) {
  if (!ts || !state) return "";
  const s = Math.max(0, (state.now || Date.now() / 1000) - ts + (Date.now() - liveAt) / 1000);
  if (s < 90) return T("gerade eben");
  if (s < 3600) return T("vor {} Min", Math.round(s / 60));
  if (s < 86400) return T("vor {} Std", Math.round(s / 3600));
  const d = Math.round(s / 86400);
  return d === 1 ? "gestern" : T("vor {} Tagen", d);
}
function num(v, d = 0) { return v == null ? "–" : zahl(Number(v).toFixed(d)); }

// Slot-Symbol im Rahmen. Bilder aus dem Spiel liefert der Helfer nicht mit.
function well(cls, slot) {
  return `<span class="well ${cls} noimg">${ic(slotIc(slot))}</span>`;
}
// Symbole aus icons.svg (game-icons.net und Lucide)
function ic(name, cls = "") { return name ? `<svg class="ic${cls ? ` ${cls}` : ""}" aria-hidden="true"><use href="/icons.svg#${name}"/></svg>` : ""; }
// Einfache Ansicht: nur das, was man in der Kampagne braucht. Baum erst mit einem Ziel-Build, Maps erst im Endgame.
const easy = () => !!(state && state.settings.einsteiger);
function tabOn(t) {
  if (!easy()) return true;
  if (t === "tree") return !!state.build.target;
  if (t === "maps") return state.act >= 99;
  return ["fahrplan", "gear", "bosses", "begriffe"].includes(t);
}
const curTab = () => (tabOn(tab) ? tab : "fahrplan");
const SLOT_IC = { ring1: "ring", ring2: "ring", farming: "farmen", ascendancy: "krone", atlas: "maps" };
const SLOT_OWN = ["bow", "quiver", "helmet", "body", "gloves", "boots", "amulet", "ring", "belt", "life_flask", "mana_flask", "charm", "jewel", "gem", "weapon", "offhand",
  "level", "waffen", "buch", "suche", "maps", "tod", "schild", "kaufen", "spirit", "krone", "bosses"];
function slotIc(slot) { return SLOT_IC[slot] || (SLOT_OWN.includes(slot) ? slot : "item"); }
const CLASS_IC = { Bows: "bow", Quivers: "quiver", Helmets: "helmet", "Body Armours": "body", Gloves: "gloves", Boots: "boots", Amulets: "amulet",
  Rings: "ring", Belts: "belt", Jewels: "jewel", Charms: "charm", Waystones: "waystone", "Life Flasks": "life_flask", "Mana Flasks": "mana_flask",
  Crossbows: "crossbow", Spears: "spear", Quarterstaves: "staff", Staves: "staff", Wands: "spell", Sceptres: "minion", Daggers: "dagger", Traps: "trap",
  Talismans: "talisman", "Two Hand Maces": "twohand", "Two Hand Swords": "twohand", "One Hand Maces": "onehand", "One Hand Swords": "onehand",
  Shields: "offhand", Bucklers: "offhand", Foci: "offhand" };
const ACT_IC = { 0: "buch", 99: "maps" };
const VERDICT_IC = { upgrade: "u-arrow-up", first: "u-arrow-up", sidegrade: "u-equal-approximately", worse: "u-x", unsuitable: "u-x", info: "u-info" };
// Überschrift mit Symbol; aside darf HTML enthalten
function hd(icon, title, aside = "") { return `<h3>${ic(icon)}<span>${esc(title)}</span>${aside ? `<span class="aside">${aside}</span>` : ""}</h3>`; }
// Auf- und Zugeklapptes bleibt so, auch wenn der Helfer die Seite neu zeichnet
const OPEN = new Map();
function dt(key, def) { return `data-d="${esc(key)}"${(OPEN.has(key) ? OPEN.get(key) : def) ? " open" : ""}`; }
document.addEventListener("toggle", (e) => {
  if (e.target.dataset && e.target.dataset.d) OPEN.set(e.target.dataset.d, e.target.open);
}, true);
function fold(key, icon, title, side, body) {
  return `<details class="fold" ${dt(key, false)}><summary>${ic(icon)}<span class="f-t">${esc(title)}</span>${side ? `<span class="f-s">${esc(side)}</span>` : ""}${ic("u-chevron-down", "chev")}</summary><div class="f-b">${body}</div></details>`;
}
// Begriffe aus der Liste im Text: Punkt darauf zeigt einen Satz Erklärung (auch mit Tastatur und Touch)
let TERM_RE = null, TERMS = null;
function gl(text) {
  const out = esc(text || "");
  if (!state || !state.terms || !easy()) return out;
  if (!TERM_RE) {
    TERMS = new Map();
    state.terms.forEach((t) => t.t.replace(/ \(.*\)$/, "").split(" / ").forEach((w) => TERMS.set(esc(w), t)));
    const names = [...TERMS.keys()].map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length);
    TERM_RE = new RegExp(`(^|[^\\w;&])(${names.join("|")})(?![\\w-])`, "g");
  }
  const seen = new Set();
  return out.replace(TERM_RE, (m, pre, w) => {
    if (seen.has(w)) return m;
    seen.add(w);
    return `${pre}<span class="term" tabindex="0" data-term="${w}">${w}</span>`;
  });
}
let gearSel = "";                                // gewählter Platz im Reiter Gear
// Beträge hervorheben, der Rest bleibt normaler Text
const PRICE_RE = /(<?\d[\d,.]*)\s*(Div|Chaos|Exalted|Ex)\b/g;
function price(text) {
  return esc(text || "").replace(PRICE_RE, (m) => `<span class="price">${m}</span>`);
}
// "Bogen: +2 Attack-Level …" → Kopf "Bogen" und Titel "+2 Attack-Level …"
function splitTitle(x) {
  const m = /^([^:]{2,28}):\s+(.+)$/.exec(x.title || "");
  if (!m) return [x.slot_label, x.title];
  return [m[1], m[2].charAt(0).toUpperCase() + m[2].slice(1)];
}

// ------------------------------------------------------------ Verbindung
async function post(action, extra = {}) {
  try {
    const r = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Helfer": "1" },
      body: JSON.stringify({ action, ...extra }),
    });
    return await r.json();
  } catch (e) {
    showOffline(true);
    return { ok: false };
  }
}

async function load() {
  try {
    const r = await fetch("/api/state", { cache: "no-store" });
    state = await r.json();
    if (state.lang !== LANG) { location.reload(); return; }      // Helfer läuft jetzt in einer anderen Sprache
    liveAt = Date.now();
    showOffline(false);
    render();
  } catch (e) {
    showOffline(true);
  }
}

let offlineTimer = null;
function showOffline(on) {
  if (!on) { clearTimeout(offlineTimer); offlineTimer = null; $("#offline").hidden = true; return; }
  if (!offlineTimer) offlineTimer = setTimeout(() => { $("#offline").hidden = false; }, 2500);
}

function connect() {
  const es = new EventSource("/api/events");
  es.addEventListener("update", (e) => {
    try {
      const d = JSON.parse(e.data);
      const rs = d.reasons || (d.reason ? [d.reason] : []);
      const go = rs.filter((r) => r && r.startsWith("goto:")).pop();
      if (go && TABS.includes(go.slice(5))) {
        tab = go.slice(5);
        try { localStorage.setItem("tab", tab); } catch (err) { /* egal */ }
        window.focus();
        setTimeout(() => window.scrollTo(0, 0), 50);
      }
    } catch (err) { /* alte Meldung ohne Grund */ }
    load();
  });
  es.onerror = () => showOffline(true);
  es.onopen = () => showOffline(false);
}

// ------------------------------------------------------------- Zeichnen
function render() {
  const st = state;
  if (!st) return;
  document.title = curTab() === "fahrplan" ? T("PoE2 Helfer – Fahrplan") : `PoE2 Helfer – ${(st.build && st.build.name) || "Path of Exile 2"}`;
  document.body.classList.toggle("easy", easy());
  document.documentElement.style.setProperty("--scale", st.settings.web_scale || 1);
  renderTop(st);
  renderItem(st.last, st);
  renderCraft(easy() ? null : st.last);
  renderSeason(st);
  renderTabs();
  renderPanel(st);
  if (!ART || (st.tree_art && st.tree_art.ready && SHEET.frame === undefined) || (st.tree_art && !st.tree_art.ready && !artAsked)) loadArt();
  if ($("#treeview").open) renderTree();
  renderImportStatus();
  renderSetup();
  if (dlg.open) renderSetLive();
}

function resClass(v, target) {
  if (v >= target) return "good";
  return v >= target - 20 ? "warn" : "bad";
}

function renderTop(st) {
  $("#lvl").textContent = st.level;
  $("#lvl").title = `Level ${st.level}`;
  const who = st.char || {};
  $("#whoname").textContent = who.name || "PoE2 Helfer";
  $("#buildname").textContent = [who.class || st.settings.klasse, (st.build && st.build.name) || ""].filter(Boolean).join(", ");
  $("#lvlsrc").textContent = "";
  $("#lvlbtns").hidden = !st.manual_level;
  $("#lvlbtns").title = st.level_source || "";
  $("#zone").textContent = st.zone || "";
  const s = st.stats;
  // wie im Charakterfenster: Gear und Belohnungen minus Kampagnen-Abzug
  const t = s.res_goal;
  const known = st.gear.some((g) => g.title) || !easy();
  $("#res").hidden = !known;
  $("#stats").hidden = !known;
  $("#topnote").hidden = known;
  $("#topnote").innerHTML = known ? "" : `${ic("u-lightbulb")}<span>${T("Drück im Spiel auf jedes Teil, das du trägst, einmal {}. Dann stehen hier deine Werte.", kbd(st.hotkeys.save))}</span>`;
  const res = [["fire", T("Feuer")], ["cold", T("Kälte")], ["lightning", T("Blitz")]].map(([k, de]) => {
    const v = Math.round(s.res_net[k]);
    return [k, de, v, t, resClass(v, t)];
  });
  const ch = Math.round(s.res_net.chaos);
  const ct = s.chaos_target || 0;
  res.push(["chaos", "Chaos", ch, ct || 75, ct ? (ch >= ct ? "good" : "warn") : ""]);
  $("#res").innerHTML = res.map(([k, de, v, goal, c]) =>
    `<div class="rm ${k} ${c}" title="${T("{}-Resistenz {} %{}, Ziel {} %. Gerechnet aus gespeichertem Gear und Quest-Belohnungen{}.", esc(de), v, v > 75 ? T(", davon zählen 75 %") : "", goal, s.res_penalty ? T(", abzüglich {} % durch die Kampagne", s.res_penalty) : "")}">${ic(k)}
      <span class="rm-v"><span class="sr">${T("{}-Resistenz", esc(de))} </span><b>${pct(Math.min(75, v))}</b>
      <span class="bar"><i style="--v:${Math.max(0, Math.min(100, Math.round(v / goal * 100)))}%"></i></span></span></div>`).join("");
  const mv = Math.round(s.move);
  const parts = [
    ["life", T("Leben"), `+${Math.round(s.life)}`, "", T("Leben aus dem Gear")],
    ["spirit", "Spirit", Math.round(s.spirit), st.level >= 60 && s.spirit < 30 ? "warn" : "", T("Spirit aus dem Gear")],
    ["move", T("Tempo"), `${pct(mv)}`, s.boots_saved && mv <= 0 ? "bad" : "", T("Bewegungstempo")],
  ];
  if (s.armour) parts.push(["schild", "Armour", Math.round(s.armour).toLocaleString(LOC), "", T("Rüstung aus dem Gear")]);
  if (s.evasion) parts.push(["evasion", "Evasion", Math.round(s.evasion).toLocaleString(LOC), "", T("Evasion aus dem Gear")]);
  if (s.es) parts.push(["es", "Energy Shield", Math.round(s.es).toLocaleString(LOC), "", T("Energy Shield aus dem Gear")]);
  $("#stats").innerHTML = parts.map(([i, k, v, c, tip]) => `<div title="${esc(tip)}">${ic(i)}<dt>${esc(k)}</dt><dd class="${c}">${esc(v)}</dd></div>`).join("")
    + [["str", T("Stärke")], ["dex", T("Geschick")], ["int", T("Intelligenz")]].map(([k, de]) =>
      `<div class="attr ${k}" title="${T("{} aus dem Gear", de)}">${ic(k)}<dt>${de.slice(0, 3)}</dt><dd>${Math.round(s.attr[k])}</dd></div>`).join("");
  $("#hkinfo").innerHTML = [[st.hotkeys.evaluate, T("Item bewerten")], [st.hotkeys.save, T("als getragen speichern")], [st.hotkeys.plan, T("Fahrplan zeigen")]]
    .filter((x) => x[0]).map(([k, l]) => `<li>${kbd(k)}<span>${l}</span></li>`).join("");

  const xp = $("#xp");
  xp.hidden = !st.xp;
  if (st.xp) {
    xp.innerHTML = `${ic("u-triangle-alert")} ${esc(st.xp.text)}`;
    xp.className = "xp" + (st.xp.mult < 0.6 || st.xp.diff < -4 ? " bad" : "");
  }
  const hf = $("#hkfail");
  hf.hidden = !st.hotkeys_failed.length;
  hf.innerHTML = T("{} Taste belegt: {}. Ändern kannst du sie in den Einstellungen.", ic("u-triangle-alert"), esc(st.hotkeys_failed.join(", ")));

  const n = $("#notices");
  n.hidden = !st.notices.length;
  if (st.notices.length) {
    const items = st.notices.slice(-6);
    const more = st.notices.length > 6 ? `<p class="muted small">${T("… und {} ältere", st.notices.length - 6)}</p>` : "";
    n.innerHTML = `<h2>${T("{} Jetzt erledigen", ic("u-triangle-alert"))}</h2>${more}<ul>${items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      <button type="button" data-act="ack_notices">${T("{} Verstanden", ic("u-check"))}</button>`;
  }
  const m = $("#message");
  m.hidden = !st.message;
  if (st.message) m.innerHTML = `<span class="grow">${esc(st.message)}</span><button type="button" class="ghost icon" data-act="clear_message" aria-label="${T("Meldung schließen")}">${ic("u-x")}</button>`;
}

const RARITY = { normal: "r-normal", magic: "r-magic", rare: "r-rare", unique: "r-unique", gem: "r-gem", currency: "r-currency" };
const MAP_SYM = { d: "tod", w: "u-triangle-alert", g: "u-check", s: "u-minus", "": "u-circle" };
function mapSym(r) { return `<span class="mc-sym" aria-hidden="true">${ic(MAP_SYM[r || ""])}</span>`; }
const MAP_VERDICT = { run: "v-upgrade", careful: "v-sidegrade", avoid: "v-worse", info: "v-info" };
const PROP_DE = { "Item Rarity": T("Seltenheit"), "Pack Size": T("Gruppengröße"), "Waystone Drop Chance": "Waystones",
  "Monster Rarity": T("Monster-Seltenheit"), "Rare Monsters": T("Rare Monster"), "Magic Monsters": T("Magische Monster"),
  "Revives Available": T("Wiederbelebungen"), "Item Quantity": T("Menge") };

function mapBlock(mp) {
  const props = Object.entries(mp.props || {}).filter(([k]) => PROP_DE[k]).map(([k, v]) =>
    `<span>${esc(PROP_DE[k])} <b>${k === "Revives Available" ? v : (v >= 0 ? "+" : "") + pct(v)}</b></span>`).join("");
  const mods = (mp.mods || []).map((m) => `<li class="mc-${m.rating || "n"}">
      <button type="button" class="mc-btn" data-act="rate_mod" data-key="${esc(m.key)}" title="${T("Wertung ändern: tödlich, Vorsicht, gut, gesehen")}">
        ${mapSym(m.rating)}<span class="mc-t">${esc(m.text)}</span>
        ${m.label ? `<span class="mc-l">${esc(m.label)}${m.default ? T(" (Vorschlag)") : ""}</span>` : ""}</button></li>`).join("");
  return `<div class="verdict ${MAP_VERDICT[mp.verdict] || "v-info"}">${ic({ run: "u-check", careful: "u-triangle-alert", avoid: "tod" }[mp.verdict] || "u-info")}${esc(mp.headline)}</div>
    ${props ? `<div class="tt-meta mc-props">${props}</div>` : ""}
    <hr class="tt-sep"><ul class="mapmods">${mods}</ul>
    <p class="muted small" style="margin:.4rem 0 0">${T("Klick auf einen Mod ändert die Wertung. Sie gilt ab jetzt für alle Waystones.")}</p>`;
}

function renderItem(ev, st) {
  const el = $("#item");
  if (!ev) {
    el.className = "tooltip empty";
    el.innerHTML = `${ic("item", "big-ic")}<div class="big">${T("Im Spiel die Maus über ein Item halten und {} drücken", kbd(st.hotkeys.evaluate))}</div>
      <div>${easy() ? T("Dann steht hier und neben dem Inventar, ob es gut für dich ist.") : T("Dann steht hier und neben dem Inventar, ob es ein Upgrade ist und was es wert ist.")}</div>`;
    lastItemId = null;
    $("#layout").classList.remove("has-item");
    return;
  }
  const rk = (ev.rarity || "normal").toLowerCase();
  const showBase = ev.base && ev.name && ev.base !== ev.name;
  const sm = ev.simple;
  const mp = st.mapcheck && st.mapcheck.last;
  const meta = [];
  if (ev.slot_label && !mp) meta.push(esc(ev.slot_label));
  if (ev.item_level) meta.push(T("Item-Level <b>{}</b>", esc(ev.item_level)));
  if (ev.quality) meta.push(T("Qualität <b>{} %</b>", esc(ev.quality)));
  if (ev.sockets) meta.push(T("<b>{}</b> Sockel", esc(ev.sockets)));
  if (ev.corrupted) meta.push(`<span class="corr">${T("Korrumpiert")}</span>`);

  let match = "";
  if (ev.match && !mp) {
    const m = ev.match;
    const col = m.missing_must ? "bad" : (m.hits >= Math.max(m.total - 1, 1) ? "good" : "warn");
    match = `<hr class="tt-sep"><div class="match-head ${col}">${esc(m.summary)}</div>
      <ul class="checks">${m.checks.map(([ok, t]) => `<li class="${ok === true ? "ok" : ok === false ? "no" : "na"}">${ic(ok === true ? "u-check" : ok === false ? "u-x" : "u-minus")}<span>${esc(t)}</span></li>`).join("")}</ul>`;
  }
  const reasons = mp ? "" : [
    ...ev.pros.map((t) => `<li class="pro">${ic("u-plus")}<span>${esc(t)}</span></li>`),
    ...ev.cons.map((t) => `<li class="con">${ic("u-minus")}<span>${esc(t)}</span></li>`),
    ...ev.warnings.map((t) => `<li class="wrn">${ic("u-triangle-alert")}<span>${esc(t)}</span></li>`),
  ].join("");
  const tips = ev.tips.length && !mp ? `<hr class="tt-sep"><ul class="reasons">${ev.tips.map((t) => `<li class="tip">${ic("u-lightbulb")}<span>${esc(t)}</span></li>`).join("")}</ul>` : "";
  const verdict = mp ? mapBlock(mp) : sm ? `<div class="easy-v t-${esc(sm.tone)}"><div class="ev-w">${ic({ good: "u-check", warn: "u-info" }[sm.tone] || "u-x")}${esc(sm.word)}</div>
      <p>${gl(sm.reason)}</p>${sm.hint ? `<p class="muted small">${gl(sm.hint)}</p>` : ""}</div>` : `${ev.headline ? `<div class="verdict v-${esc(ev.verdict)}">${ic(VERDICT_IC[ev.verdict] || "u-info")}${esc(ev.headline)}</div>` : ""}
      ${ev.compared_with ? `<div class="compared">${T("statt: {}", esc(ev.compared_with))}${ev.value_note ? `<br>${esc(ev.value_note)}` : ""}</div>` : ""}`;

  const more = `${reasons ? `<ul class="reasons">${reasons}</ul>` : ""}${match}${tips}`;
  el.className = `tooltip t-${rk}`;
  $("#layout").classList.add("has-item");
  el.innerHTML = `
    <div class="tt-band">
      <div class="tt-name">${esc(ev.name || ev.title)}</div>
      ${showBase ? `<div class="tt-base">${esc(ev.base)}</div>` : ""}
    </div>
    <div class="tt-head">
      ${well("", ev.slot)}
      <div class="tt-meta">${meta.map((x) => `<span>${x}</span>`).join("")}</div>
    </div>
    <div class="tt-body">
      ${verdict}
      ${priceBox(st.price, st)}
      ${sm && !mp ? (reasons || match ? `<details class="tipps ev-more" ${dt("item-mehr", false)}><summary>${ic("u-info")}${T("Genauer ansehen")}</summary>${more}</details>` : "") : more}
    </div>`;
  if (lastItemId !== null && lastItemId !== ev.id) {
    el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
  }
  lastItemId = ev.id;
}

// ------------------------------------------- Marktwert
function priceBox(pr, st) {
  if (!st || st.settings.price_check === false || !pr) return "";
  const loading = pr.status === "loading";
  const conv = pr.conv && pr.conv.length ? `<div class="price-conv">${pr.conv.map((c) => price(c)).join(" = ")}</div>` : "";
  const lines = (pr.lines || []).map((t) => `<li>${price(t)}</li>`).join("");
  const link = pr.url ? `<a class="price-link" href="${esc(pr.url)}" target="_blank" rel="noopener noreferrer">${ic("u-external-link")}${T("Im Trade öffnen")}</a>` : "";
  const src = pr.source === "feed" ? "Currency Exchange" : "";
  return `<div class="price-box p-${esc(pr.status)}" aria-live="polite">
      <div class="pb-head">
        <span class="price-lbl">${ic("markt")}${T("Marktwert")}</span>
        <span class="price-val">${loading ? esc(pr.title || "") : price(pr.title || "")}</span>
        ${loading ? "" : `<button type="button" class="ghost icon price-again" data-act="price_refresh" title="${T("Preis neu abfragen")}" aria-label="${T("Preis neu abfragen")}">${ic("u-refresh-cw")}</button>`}
      </div>
      <div class="pb-body">
        ${conv}
        ${lines ? `<ul class="price-lines">${lines}</ul>` : ""}
        ${link || src ? `<div class="price-foot">${link}${src ? `<span class="price-src">${esc(src)}</span>` : ""}</div>` : ""}
      </div>
    </div>`;
}

const POT_TEXT = { Hoch: T("Lohnt sich"), Mittel: T("Kann sich lohnen"), Gering: T("Lohnt kaum"), Kaum: T("Nicht lohnenswert"),
  Keins: T("Kein Crafting möglich"), Fertig: T("Fertig ausgebaut"), Unique: "Unique", "?": T("Erweiterte Kopie nötig") };

const Q = { top: "q-top", gut: "q-gut", ok: "q-ok", schwach: "q-schwach", "unnötig": "q-none" };
function pips(rows, used, max, side) {
  const r = rows.filter((x) => x.side === side);
  const out = [];
  for (let i = 0; i < 3; i++) {
    if (i < r.length) out.push(`<span class="pip ${Q[r[i].rating] || ""}" title="${esc(r[i].label)}${r[i].tier ? T(" – Stufe {}", r[i].tier) : ""}"></span>`);
    else if (i < max) out.push(`<span class="pip empty" title="${T("frei")}"></span>`);
    else out.push(`<span class="pip empty locked" title="${T("erst als Rare")}"></span>`);
  }
  return out.join("");
}

function renderCraft(ev) {
  const el = $("#craft");
  const c = ev && ev.craft;
  el.hidden = !c;
  if (!c) return;
  const pcls = "p-" + String(c.potential).toLowerCase().replace("?", "q");
  const rows = c.rows || [];
  const score = c.score == null ? "" : `<div class="meter" aria-hidden="true"><span style="width:${Math.max(3, c.score)}%"></span></div>`;
  const slots = rows.length || c.prefixes[0] || c.suffixes[0] ? `
    <div class="slots">
      <div class="slotgroup"><b>Prefixes ${c.prefixes[0]}/${c.prefixes[1]}</b>${pips(rows, c.prefixes[0], c.prefixes[1], "P")}</div>
      <div class="slotgroup"><b>Suffixes ${c.suffixes[0]}/${c.suffixes[1]}</b>${pips(rows, c.suffixes[0], c.suffixes[1], "S")}</div>
    </div>` : "";
  const table = rows.length ? `<table class="affixes"><tbody>${rows.map((r) => {
    const tag = r.side === "I" ? "Impl." : `${r.side}${r.tier ?? ""}`;
    const src = r.source ? `<span class="src ${esc(r.source)}">${{ crafted: T("Essenz"), fractured: "Fractured", desecrated: "Desecrated" }[r.source] || esc(r.source)}</span>` : "";
    const roll = r.roll == null ? "" : `<div class="bar" title="${T("Wert liegt bei {} % seiner Spanne", Math.round(r.roll * 100))}"><span style="width:${Math.max(4, Math.round(r.roll * 100))}%"></span></div>`;
    return `<tr class="${r.side === "I" ? "implicit" : ""}">
      <td><span class="tag ${esc(r.side)}">${esc(tag)}</span></td>
      <td><div class="modtext">${esc(r.text)}</div><div class="modlabel">${esc(r.label)}${src}</div></td>
      <td class="roll">${roll}</td>
      <td class="rating ${r.side === "I" ? "" : Q[r.rating] || ""}">${r.side === "I" ? "" : esc(T(r.rating))}</td></tr>`;
  }).join("")}</tbody></table>` : "";
  const steps = c.steps.length ? `<ol class="steps">${c.steps.map((s) => `<li><div class="st">${esc(s.title)}</div>
      ${s.detail ? `<div class="sd">${esc(s.detail)}</div>` : ""}
      ${s.currency.length ? `<div>${s.currency.map((x) => `<span class="cur">${esc(x)}</span>`).join("")}</div>` : ""}</li>`).join("")}</ol>` : "";
  const notes = c.notes.length ? `<ul class="craft-notes">${c.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";
  const worth = ["Hoch", "Mittel", "?"].includes(c.potential);
  el.innerHTML = `<details ${dt(`item-craft-${worth}`, worth)}>
    <summary class="sec">${ic("crafting")}<span class="sec-t">Crafting</span><span class="sec-n ${pcls}">${esc(POT_TEXT[c.potential] || c.potential)}</span></summary>
    ${c.headline ? `<div class="craft-head">${esc(c.headline)}</div>` : ""}${score}
    ${steps}
    ${slots}${table}${notes}
    ${c.facts.length ? `<ul class="facts">${c.facts.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>` : ""}</details>`;
}

function renderTabs() {
  const cur = curTab();
  document.querySelectorAll("#tabs button[data-tab]").forEach((b) => {
    b.hidden = !tabOn(b.dataset.tab);
    b.setAttribute("aria-selected", String(b.dataset.tab === cur));
  });
  document.querySelectorAll("#tabs .rail-g").forEach((g) => { g.hidden = !g.querySelector("button:not([hidden])"); });
  $("#tab-more").hidden = !easy();
}

function verdictClass(v) { return "v-" + v; }

function renderPanel(st) {
  const p = $("#panel");
  const fn = { fahrplan: panelFahrplan, overview: panelOverview, gear: panelGear, tree: panelTree, bosses: panelBosses,
    maps: panelMaps, markt: panelMarkt, suche: panelSuche, crafting: panelCrafting, begriffe: panelBegriffe }[curTab()] || panelOverview;
  p.innerHTML = fn(st);
  const badge = $("#tab-markt-badge");
  if (badge) {
    const n = st.maps && st.maps.trades ? st.maps.trades.filter((t) => (st.now - t.ts) < 900).length : 0;
    badge.hidden = !n;
    badge.textContent = n;
  }
}

// ------------------------------------------------------------- Heute (aus der Client.txt)
function todayBlock(st, title = T("Heute")) {
  const m = st.maps;
  if (!m) return "";
  const s = m.session;
  const cells = [["maps", "Maps", s.maps], ["zeit", T("je Map"), s.avg_secs ? mmss(s.avg_secs) : "–"],
    ["tempo", T("Maps je Stunde"), s.per_hour != null ? num(s.per_hour, 1) : "–"], ["level", "Level-ups", s.levels],
    ["tod", T("Tode"), s.deaths], ["spielzeit", T("gespielt"), hm(s.active)]];
  return `${hd("", title, s.start ? T("seit {} Uhr", clock(s.start)) : "")}
    <dl class="today">${cells.map(([i, k, v]) => `<div>${ic(i)}<dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
}

function recordsBlock(st, title = T("Bestwerte")) {
  const r = st.maps && st.maps.records;
  if (!r || !r.length) return "";
  return `${hd("trophae", title)}
    <ul class="records">${r.map((x) => `<li class="${x.got ? "got" : ""}">${ic("trophae")}<span class="r-name">${esc(x.name)}${x.detail ? ` <span class="muted small">${esc(x.detail)}</span>` : ""}</span>
      <span class="r-when">${x.when ? esc(ago(x.when)) : x.progress != null ? `${pct(Math.round(x.progress * 100))}` : ""}</span></li>`).join("")}</ul>`;
}

function panelOverview(st) {
  const next = [];
  const fp = st.fahrplan;
  if (fp && fp.next) {
    const [h, t] = splitTitle(fp.next);
    next.push(["fahrplan", "fahrplan", h, esc(t), ""]);
  }
  if (st.weakest.length) next.push(["gear", "gear", T("Schwächster Slot"), esc(st.weakest[0]), ""]);
  if (st.tree.next.length) next.push(["tree", "tree", T("Nächster Passivpunkt"), esc(st.tree.next[0].name), setChip(st.tree.next[0].tree)]);
  const nb = (st.bosses.zones || []).flatMap((z) => z.bosses.filter((b) => !b.done).map((b) => [z, b]))[0];
  if (nb) next.push(["bosses", "bosses", T("Nächster Boss"), `${esc(nb[1].name)} <span class="muted small">${esc(nb[0].name)}</span>`, ""]);
  const nextList = next.length ? `<ul class="plain jump">${next.map(([to, i, k, t, side]) => `<li><button type="button" data-tab="${to}">${ic(i)}
      <span class="j-b"><span class="j-k">${esc(k)}</span><span class="j-t">${t}</span></span><span class="j-s">${side}</span>${ic("u-chevron-down", "go")}</button></li>`).join("")}</ul>`
    : `<p class="muted">${T("Gerade nichts Dringendes. Weiter farmen.")}</p>`;
  const up = st.upgrades.length ? `${hd("level", "Upgrades")}
    <ol class="up-list">${st.upgrades.map((u) => `<li class="${u.priority >= 80 ? "prio-hi" : u.priority >= 55 ? "prio-mid" : ""}">${esc(u.text)}</li>`).join("")}</ol>` : "";
  const hist = st.history.length ? `${hd("u-history", T("Zuletzt geprüft"), T("Klick zeigt das Item rechts"))}
    <ul class="plain hist">${st.history.map((h) => `<li data-hist="${h.id}" tabindex="0" role="button">${well("s", h.slot)}
      <span class="h-b"><span class="hist-title ${RARITY[(h.rarity || "").toLowerCase()] || ""}">${esc(h.name || h.title)}</span>
        <span class="hist-slot">${esc(h.slot_label)}</span></span>
      <span class="h-v ${verdictClass(h.verdict)}">${h.best ? `<span title="${T("Bestes je Slot")}">${ic("u-star")}</span>` : ""}${ic(VERDICT_IC[h.verdict] || "u-minus")}<span>${esc(h.headline.split(/\(| – /)[0].trim())}</span></span></li>`).join("")}</ul>` : "";
  const ph = st.phase;
  return `${todayBlock(st)}
    ${hd("overview", T("Als Nächstes"))}${nextList}${up}
    ${hist}
    ${recordsBlock(st)}
    ${ph.tips.length ? `${hd("u-lightbulb", ph.name)}<ul class="plain icl">${ph.tips.map((g) => `<li>${ic("u-lightbulb")}${esc(g)}</li>`).join("")}</ul>` : ""}`;
}

// ------------------------------------------------------------- Fahrplan
function fpLinks(links, cls = "") {
  if (!links || !links.length) return "";
  return `<div class="fp-links ${cls}">${links.map((l) => `<a class="fp-btn" href="${esc(l.url)}" target="_blank" rel="noopener" title="${T("Öffnet die Trade-Seite im Browser")}">${ic("suche")}${esc(l.label)}</a>`).join("")}</div>`;
}
function fpList(items, cls) {
  return items && items.length ? `<ul class="plain ${cls}">${items.map((x) => `<li>${gl(x)}</li>`).join("")}</ul>` : "";
}
function fpHero(n, st) {
  if (!n) return `<section class="fp-hero text-only"><div><h2>${T("Alles auf dem Fahrplan ist erledigt")}</h2>
    <p class="muted">${T("Im Reiter Gear steht zu jedem Slot das nächste große Ziel.")}</p></div></section>`;
  const [head, title] = splitTitle(n);
  const extra = n.how && n.how.length;
  return `<section class="fp-hero" aria-label="${T("Nächster Schritt")}">
    <div class="niche noimg">${ic(slotIc(n.slot))}</div>
    <div>
      <p class="hero-head">${T("Als Nächstes: {}", esc(head))}</p>
      <h2>${esc(title)}</h2>

      ${n.why ? `<p>${gl(n.why)}</p>` : ""}
      ${extra ? `<details class="tipps" ${dt(`hero-${n.id}`, true)}><summary>${ic("u-lightbulb")}${T("So geht es")}</summary>
        ${fpList(n.how, "fp-how")}</details>` : ""}
      <div class="hero-actions">${fpLinks(n.links)}
        <button type="button" class="fp-done" data-act="fp_toggle" data-id="${esc(n.id)}" title="${T("Mit {} gespeichertes Gear hakt der Helfer selbst ab", esc(st.hotkeys.save))}">${ic("u-check")}${T("Erledigt")}</button></div>
    </div>
  </section>`;
}
function fpStep(x, nextId) {
  const chip = x.status === "done" ? `<span class="fp-chip done">${esc(x.done_how || T("erledigt"))}</span>`
    : x.status === "locked" ? `<span class="fp-chip">${ic("u-lock")}${T("ab Level {}", x.min_level)}</span>`
    : x.status === "wait" ? `<span class="fp-chip">${ic("u-lock")}${T("nach dem Schritt davor")}</span>`
    : "";
  const open = x.status !== "done";
  const [head, title] = splitTitle(x);
  const more = open && (x.why || (x.how || []).length || (x.links || []).length);
  const name = `<span class="fp-slot">${esc(head)}</span><span class="fp-title">${esc(title)}</span>`;
  return `<li class="fp-step ${x.status}${x.id === nextId ? " is-next" : ""}">
    <button type="button" class="fp-box" data-act="fp_toggle" data-id="${esc(x.id)}" aria-label="${open ? T("Abhaken") : T("Wieder öffnen")}: ${esc(x.title)}">${open ? "" : ic("u-check")}</button>
    ${well("t", x.slot)}
    ${more ? `<details class="fp-body" ${dt(`step-${x.id}`, false)}><summary>${name}${ic("u-chevron-down", "chev")}</summary>
      ${x.why ? `<div class="fp-why">${gl(x.why)}</div>` : ""}${fpList(x.how, "fp-how")}${fpLinks(x.links, "small")}</details>` : `<div class="fp-body">${name}</div>`}
    <div class="fp-side">${chip}</div></li>`;
}
function panelFahrplan(st) {
  const fp = st.fahrplan;
  if (!fp) return `<p class="muted">${T("Der Fahrplan konnte nicht geladen werden. Details stehen in fehler.log im Datenordner.")}</p>`;
  const nextId = fp.next && fp.next.id;
  const warn = fp.warnings.length ? `<ul class="plain fp-tip icl">${fp.warnings.map((w) => `<li class="bad">${ic("u-triangle-alert")}${esc(w)}</li>`).join("")}</ul>` : "";
  const total = fp.phases.reduce((a, p) => a + p.total, 0);
  const done = fp.phases.reduce((a, p) => a + p.done, 0);
  const phases = fp.phases.map((ph, i) => {
    const complete = ph.done === ph.total;
    const cur = ph.act === fp.act;
    const todo = ph.steps.filter((x) => x.status !== "done");
    const old = ph.steps.filter((x) => x.status === "done");
    const oldList = old.length ? `<details class="done-fold" ${dt(`ph-old-${i}`, false)}><summary>${ic("u-check")}${T("{} erledigt", old.length)}</summary>
      <ul class="fp-steps">${old.map((x) => fpStep(x, nextId)).join("")}</ul></details>` : "";
    return `<li class="fp-phase${cur ? " current" : ""}${complete ? " complete" : ""}"><details ${dt(`ph-${i}-${cur}`, cur)}>
      <summary>${ic(ACT_IC[ph.act] || "kampagne", "ph-ic")}<span class="ph-title">${esc(ph.title)}</span>
        <span class="ph-count" aria-label="${T("{} von {} erledigt", ph.done, ph.total)}">${complete ? ic("u-check") : `${ph.done}/${ph.total}`}</span>
        <span class="ph-bar" aria-hidden="true"><i style="--v:${Math.round(ph.done / Math.max(ph.total, 1) * 100)}%"></i></span>${ic("u-chevron-down", "chev")}</summary>
      ${ph.sum || ph.note ? `<p class="ph-note">${ph.sum ? `<b>${esc(ph.sum.charAt(0).toUpperCase() + ph.sum.slice(1))}.</b> ` : ""}${esc(ph.note || "")}</p>` : ""}
      ${todo.length ? `<ul class="fp-steps">${todo.map((x) => fpStep(x, nextId)).join("")}</ul>` : ""}${oldList}</details></li>`;
  }).join("");
  const wissen = fp.wissen.map((w, i) => fold(`wissen-${i}`, "", w.title, "", `${fpList(w.points, "fp-how")}${fpLinks(w.links || [], "small")}`)).join("");
  return `${warn}
    ${fpHero(fp.next, st)}
    ${st.act < 99 ? styleRow(st) : ""}
    ${hd("", T("Der ganze Weg"), T("{} von {} Schritten erledigt", done, total))}
    <ol class="fp-route">${phases}</ol>
    ${wissen ? `${hd("buch", T("Zum Nachschlagen"))}<div class="folds">${wissen}</div>` : ""}
    <p class="fp-foot">${T("Stand {}, Liga {}. Was der Helfer im Log erkennt, hakt er selbst ab. Den Rest hakst du mit einem Klick auf das Kästchen ab.", esc(fp.version), esc(fp.league))}</p>`;
}

function panelGear(st) {
  const goals = new Map(((st.fahrplan && st.fahrplan.slots) || []).map((s) => [s.slot, s]));
  const slots = st.gear.map((g) => ({ ...g, goal: goals.get(g.slot.replace(/\d$/, "")) }));
  ["charm", "jewel"].forEach((k) => { const s = goals.get(k); if (s) slots.push({ slot: k, label: s.label, goalOnly: true, goal: s, checks: [] }); });
  const has = (k) => slots.some((s) => s.slot === k);
  if (!has(gearSel)) gearSel = (slots.find((g) => g.weak) || slots.find((g) => g.title) || slots[0]).slot;
  const cls = (g) => (g.goalOnly ? "goal" : !g.title ? "none" : !g.total ? "plain" : g.missing_must ? "bad" : g.total && g.hits === g.total ? "good" : g.weak ? "bad" : "warn");
  const doll = slots.map((g) => `<button type="button" class="slotbtn ${cls(g)}" style="grid-area:${esc({ weapon: "bow", offhand: "quiver" }[g.slot] || g.slot)}" data-act="gear_sel" data-slot="${esc(g.slot)}" aria-pressed="${g.slot === gearSel}"
      title="${esc(g.label)}${g.title ? `: ${esc(g.title)}` : g.goalOnly ? "" : T(": noch nicht gespeichert")}">
      ${well("", g.slot)}
      <span class="sr">${esc(g.label)}${g.total ? T(", {} von {} Werten", g.hits, g.total) : ""}</span>${g.title && g.total ? `<span class="sl-n">${g.hits}/${g.total}</span>` : ""}</button>`).join("");
  const g = slots.find((x) => x.slot === gearSel);
  const go = g.goal;
  const checks = (g.checks || []).length ? `<ul class="plain icl ckl">${g.checks.map(([ok, t]) => `<li class="${ok ? "ok" : "no"}">${ic(ok ? "u-check" : "u-x")}${esc(t)}</li>`).join("")}</ul>` : "";
  const stage = go ? [["now", T("Gut sind hier"), go.now], ["next", T("Nächste Stufe"), go.next], ["later", "Endgame", go.later]].filter((x) => x[2] && (!easy() || x[0] === "now"))
    .map(([c, l, t]) => `<div class="${c}"><dt>${l}</dt><dd>${easy() ? gl(t) : price(t)}</dd></div>`).join("") : "";
  const detail = `<section class="slot-detail" aria-live="polite">
      <p class="sd-slot">${ic(slotIc(g.slot))}${esc(g.label)}</p>
      <h2 class="${g.title ? RARITY[(g.rarity || "").toLowerCase()] || "" : "muted"}">${esc(g.name || g.title || (g.goalOnly ? T("Ziele") : T("Noch nicht gespeichert")))}</h2>
      ${g.base && g.name && g.base !== g.name ? `<p class="muted small">${esc(g.base)}</p>` : ""}
      ${!g.title && !g.goalOnly ? `<p class="muted small">${T("Im Inventar über das Teil fahren und {} drücken.", kbd(st.hotkeys.save))}</p>` : ""}
      ${checks}
      ${stage ? `<dl class="stages">${stage}</dl>` : ""}
      ${go && !(easy() && st.act < 99) ? fpLinks(go.links, "small") : ""}
      ${g.title ? `<button type="button" class="link small entf" data-act="clear_slot" data-slot="${esc(g.slot)}">${ic("u-trash-2")}${T("Aus dem Helfer entfernen")}</button>` : ""}</section>`;
  const weak = st.weakest.length ? `${hd("level", T("Hier lohnt das nächste Upgrade am meisten"))}
    <ul class="plain jump">${st.weakest.map((w) => {
      const m = /^([^:]+):\s*(.*)$/.exec(w) || [w, w, ""];
      const s = slots.find((x) => x.label === m[1]);
      return `<li><button type="button" ${s ? `data-act="gear_sel" data-slot="${esc(s.slot)}"` : "disabled"}>${ic(slotIc(s ? s.slot : ""))}
        <span class="j-b"><span class="j-k">${esc(m[1])}</span><span class="j-t">${T("Es fehlt: {}", esc(m[2]))}</span></span></button></li>`;
    }).join("")}</ul>` : "";
  return `${hd("", T("Dein Gear"))}${styleRow(st)}
    <div class="gearview"><div class="doll" role="group" aria-label="${T("Ausrüstung")}">${doll}</div>${detail}</div>
    <ul class="plain legend"><li class="good">${T("passt")}</li><li class="warn">${T("geht besser")}</li><li class="bad">${T("zuerst ersetzen")}</li><li class="none">${T("nicht gespeichert")}</li></ul>
    ${weak}`;
}

// Womit spielst du? Steht über Gear und Fahrplan
function styleRow(st) {
  const b = st.build;
  const kl = st.settings.klasse || b.klass;
  return `<div class="style-row">${ic(b.arch === "bow" ? "bow" : b.arch)}<span><b>${esc([kl, b.name].filter(Boolean).join(", "))}</b>${b.target ? ` <span class="muted small">${T("Ziel: {}", esc(b.target.title))}</span>` : ""}</span>
    <button type="button" class="ghost small" data-act="setup_open">${ic("u-pencil")}${T("Ändern")}</button>
    <button type="button" class="ghost small" data-act="open_import">${ic("tree")}${b.target ? T("Anderen Build laden") : T("Build aus einem Guide laden")}</button></div>`;
}

function targetCard(st) {
  const b = st.build;
  const t = b.target;
  const imp = b.import || {};
  const status = imp.running ? `<p class="zap small">${esc(imp.info || T("Lade …"))}</p>`
    : imp.error ? `<p class="bad small">${esc(imp.error)}</p>` : imp.info ? `<p class="good small">${esc(imp.info)}</p>` : "";
  if (!t) {
    return `<div class="target-card"><b>${T("Noch kein Ziel-Build")}</b>
      <p class="small" style="margin:.3rem 0">${T("Lade eine Build-Datei oder einen Path-of-Building-Link aus einem Guide. Dann zeigt dir der Helfer Punkt für Punkt, was du im Skillbaum setzt, und die Gems dazu. Das geht mit jeder Klasse.")}</p>
      ${status}<div class="acts"><button type="button" data-act="open_import">${T("Ziel-Baum importieren")}</button></div></div>`;
  }
  const sp = t.specs[b.spec] || t.specs[0];
  const specs = t.specs.length > 1 ? `<div class="specs" role="radiogroup" aria-label="${T("Baum aus dem Import")}">${t.specs.map((x, i) =>
    `<button type="button" class="ghost small" role="radio" aria-checked="${i === b.spec}" data-act="set_import_spec" data-index="${i}">${esc(x.title)} (${x.points})</button>`).join("")}</div>` : "";
  return `<div class="target-card"><b>${esc(t.title)}</b>
    <div class="meta">${T("{}, importiert {}", esc(t.origin || ""), esc(t.imported || ""))}</div>
    <div class="meta">${T("{} Punkte im Hauptbaum, {} und {} in den Waffensets", sp.points, sp.sets[0], sp.sets[1])}</div>
    ${specs}${status}
    <div class="acts"><button type="button" data-act="open_tree">${ic("tree")}${T("Skillbaum öffnen")}</button>
      <button type="button" class="ghost" data-act="export_planner" title="${T("Speichert den Baum in Dokumente/My Games/Path of Exile 2/BuildPlanner")}">${ic("u-save")}${T("Im Build Planner des Spiels speichern")}</button>
      <button type="button" class="ghost" data-act="open_import">${ic("u-clipboard-paste")}${T("Anderen Build importieren")}</button>
      <button type="button" class="ghost" data-act="clear_import">${ic("u-trash-2")}${T("Entfernen")}</button></div></div>`;
}

function gemLinks(st) {
  const t = st.build.target;
  if (!t || !t.skills.length) return "";
  const rows = t.skills.map((g) => {
    const act = g.gems.filter((_, i) => !g.supports[i]);
    const sup = g.gems.filter((_, i) => g.supports[i]);
    return `<li class="${g.enabled ? "" : "off"}">${ic("gem")}<span><span class="act">${esc(act.join(" + ") || T("Ohne Skill"))}</span>${g.label ? ` <span class="muted small">(${esc(g.label)})</span>` : ""}
      ${sup.length ? `<span class="sup">${esc(sup.join(", "))}</span>` : ""}</span></li>`;
  }).join("");
  return fold("gems", "gem", T("Gems aus dem Ziel-Build"), T("{} Skills", t.skills.length), `<ul class="gemlinks">${rows}</ul>`);
}

function panelBosses(st) {
  const b = st.bosses;
  const icon = { akt: "krone", pflicht: "bosses", bonus: "u-plus", optional: "u-circle" };
  const res = b.act || Object.keys(b.res).length ? `<div class="chips">${[["res_fire", "fire", T("Feuer")], ["res_cold", "cold", T("Kälte")], ["res_lightning", "lightning", T("Blitz")]]
    .map(([k, i, de]) => { const v = b.res[k] || 0; return `<span class="chip ${i} ${v >= b.res_target ? "good" : "warn"}" title="${T("{}, Ziel {} %", de, b.res_target)}">${ic(i)}${pct(v)}</span>`; }).join("")}</div>` : "";
  const zones = b.zones.map((z) => `<section class="zone-b${z.current ? " current" : ""}"><h4>${esc(z.name)} <span class="muted small">Level ${z.level}${z.current ? T(", du bist hier") : ""}</span></h4>
    <ul class="plain icl">${z.bosses.map((x) => `<li class="boss ${x.done ? "done" : esc(x.kind)}">${ic(x.done ? "u-check" : icon[x.kind] || "bosses")}<span>${esc(x.name)}${x.hint && !x.done ? `<span class="muted small">, ${esc(x.hint)}</span>` : ""}</span></li>`).join("")}</ul></section>`).join("");
  return `${hd("bosses", b.act ? T("Akt {}", b.act) : T("Kampagne"), b.area_level ? T("Gebiet-Level {}", b.area_level) : "")}
    ${b.zone ? `<p style="margin:0"><b>${T("Du bist in: {}", esc(b.zone))}</b></p>` : ""}
    ${res}
    ${b.level_warning ? `<p class="warn icl1">${ic("u-triangle-alert")}<span>${esc(b.level_warning)}</span></p>` : ""}
    ${b.note ? `<p class="muted">${esc(b.note)}</p>` : ""}
    ${zones}
    ${b.zones.length && !easy() ? `<ul class="plain icl legend-ic"><li class="boss akt">${ic("krone")}${T("Aktboss")}</li><li class="boss">${ic("bosses")}${T("Pflicht")}</li><li class="boss bonus">${ic("u-plus")}${T("dauerhafte Belohnung")}</li><li class="boss optional">${ic("u-circle")}optional</li></ul>` : ""}
    ${campaignList(st)}
    <div class="row" style="margin-top:1.2rem"><button type="button" data-act="copy_regex">${ic("u-copy")}${T("Händler-Suchtext kopieren")}</button>
      <span class="muted small">${T("beim Händler mit Strg+V ins Suchfeld")}</span></div>`;
}

// Alles, was dauerhaft stärker macht. Erkanntes hakt der Helfer selbst ab.
function campaignList(st) {
  const all = st.campaign || [];
  if (!all.length) return "";
  const now = st.act >= 99 ? 0 : st.act || 1;
  const done = all.filter((x) => x.done).length;
  const acts = [...new Set(all.map((x) => x.act))].map((a) => {
    const xs = all.filter((x) => x.act === a);
    const n = xs.filter((x) => x.done).length;
    return `<details class="fold" ${dt(`kamp-${a}-${a === now}`, a === now)}><summary>${ic(n === xs.length ? "u-check" : "kampagne")}<span class="f-t">${T("Akt {}", a)}</span><span class="f-s">${T("{} von {}", n, xs.length)}</span>${ic("u-chevron-down", "chev")}</summary>
      <ul class="plain camp">${xs.map((x) => `<li class="${x.done ? "done" : x.seen && a < now ? "late" : ""}">
        <button type="button" class="fp-box" data-act="fp_toggle" data-id="${esc(x.id)}" aria-pressed="${!!x.done}" aria-label="${x.done ? T("Erledigt") : T("Abhaken")}: ${esc(x.name)}">${x.done ? ic("u-check") : ""}</button>
        <span><b>${esc(x.name)}</b> <span class="muted small">${T("{}, Level {}", esc(x.zone), x.level)}</span><span class="c-rew">${esc(x.reward)}</span></span></li>`).join("")}</ul></details>`;
  }).join("");
  return `${hd("trophae", T("Nicht verpassen"), T("{} von {}", done, all.length))}
    <p class="muted">${T("Diese Bosse und Aufgaben machen deinen Charakter dauerhaft stärker. Was im Log steht, hakt der Helfer selbst ab.")}</p>
    <div class="folds camp-folds">${acts}</div>`;
}

// ------------------------------------------------------------- Begriffe
let termQ = "";
function termRows(st) {
  const q = termQ.trim().toLowerCase();
  const hit = st.terms.filter((t) => !q || `${t.t} ${t.d}`.toLowerCase().includes(q));
  const groups = [...new Set(hit.map((t) => t.g))];
  return groups.length ? groups.map((g) => `<h4>${esc(g)}</h4><dl class="names">${hit.filter((t) => t.g === g).map((t) =>
    `<div><dt>${esc(t.t)}</dt><dd>${esc(t.d)}${t.ab ? ` <span class="muted small">${T("Ab {}", esc(t.ab))}</span>` : ""}</dd></div>`).join("")}</dl>`).join("")
    : `<p class="muted">${T("Kein Begriff mit „{}“. Versuch es mit dem englischen Wort aus dem Spiel.", esc(termQ))}</p>`;
}
function panelBegriffe(st) {
  return `${hd("begriffe", T("Begriffe"), T("{} erklärt", st.terms.length))}
    <label class="term-q">${ic("suche")}<span class="sr">${T("Begriff suchen")}</span><input id="term-q" type="search" autocomplete="off" placeholder="${T("Englisches Wort aus dem Spiel")}" value="${esc(termQ)}"></label>
    <div id="term-list">${termRows(st)}</div>
    <div class="folds">${fold("currency-b", "markt", T("Welcher Orb macht was"), T("{} erklärt", st.currency_help.length), `<dl class="names">${st.currency_help.map(([k, w, v]) => `<div><dt>${esc(k)}</dt><dd><b class="${w === T("Aufheben") ? "warn" : "good"}">${esc(w)}.</b> ${esc(v)}</dd></div>`).join("")}</dl>`)}</div>`;
}

// ------------------------------------------------------------- Maps: Tracker, Map-Check, Kampagne
function panelMaps(st) {
  const m = st.maps;
  if (!m) {
    return `<div class="empty-state">${ic("maps", "big-ic")}${T("<b>Client.txt nicht gefunden</b>Der Map-Tracker liest die Log-Datei des Spiels mit. Den Pfad trägst du in den Einstellungen ein, zum Beispiel …\\Path of Exile 2\\logs\\Client.txt.")}</div>${mapCheckBlock(st)}`;
  }
  const c = m.cur;
  const now = c ? `<section class="run-now${c.inside ? " live" : ""}">
      <div class="rn-tier">${c.tier ? `T${c.tier}` : "–"}</div>
      <div class="rn-main"><div class="rn-name">${esc(c.name)}</div>
        <div class="muted small">${c.inside ? T("läuft gerade") : T("pausiert, du bist im Versteck")}${c.deaths ? `, ${c.deaths} ${c.deaths === 1 ? T("Tod") : T("Tode")}` : ""}${c.levels ? T(", Level-ups: {}", c.levels) : ""}</div></div>
      <div class="rn-time" id="run-timer" data-secs="${c.secs}" data-live="${c.inside ? 1 : 0}">${mmss(c.secs)}</div>
    </section>` : `<p class="muted icl1">${ic("maps")}<span>${T("Gerade in keiner Map. Sobald du eine betrittst, läuft hier die Uhr.")}</span></p>`;
  const runs = m.runs.length ? `<table class="simple runs"><thead><tr><th>Map</th><th>Tier</th><th class="r">${ic("zeit")}${T("Zeit")}</th><th class="r">${ic("tod")}${T("Tode")}</th><th class="r">${T("Wann")}</th></tr></thead>
    <tbody>${m.runs.slice(0, 10).map((r) => `<tr><td>${esc(r.name)}</td><td>${r.tier ? `T${r.tier}` : "–"}</td><td class="r">${mmss(r.secs)}</td>
      <td class="r ${r.deaths ? "warn" : "muted"}">${r.deaths || "–"}</td><td class="r muted">${esc(ago(r.started))}</td></tr>`).join("")}</tbody></table>`
    : `<p class="muted">${T("Noch keine abgeschlossenen Maps gezählt.")}</p>`;
  return `${now}
    ${todayBlock(st, T("Diese Sitzung"))}
    ${mapCheckBlock(st)}
    ${hd("u-history", T("Letzte Maps"), T("{} gezählt", m.total))}${runs}
    ${recordsBlock(st)}
    <div class="folds">${fold("kampagne", "tod", T("Kampagne: Zeiten und Tode je Akt"), "", campaignBlock(st))}
    ${fold("zaehlung", "u-info", T("Wie gezählt wird"), "", `<p class="muted small">${T("Ein Lauf ist eine Map-Instanz: Versteck und Wiedereinstieg durchs Portal zählen zum selben Lauf. Pausen über 40 Minuten am Stück zählen nicht mit.")}</p>`)}</div>`;
}

function mapCheckBlock(st) {
  const mc = st.mapcheck || {};
  const own = (mc.ratings || []).filter((r) => r.rating && r.rating !== "s");
  const list = own.length ? `<ul class="mapmods">${own.map((r) => `<li class="mc-${r.rating}">
      <button type="button" class="mc-btn" data-act="rate_mod" data-key="${esc(r.key)}">${mapSym(r.rating)}
      <span class="mc-t">${esc(r.key)}</span><span class="mc-l">${esc(r.label)}</span></button></li>`).join("")}</ul>`
    : `<p class="muted small">${T("Noch keine eigenen Wertungen. Als tödlich vorgeschlagen: {}. Flüche, Chaos-Schaden und Projektile stehen auf Vorsicht.", (mc.defaults || []).filter((d) => d.rating === "d").map((d) => esc(d.text)).join(", "))}</p>`;
  return `${hd("waystone", T("Map-Check"), T("{} auf einen Waystone", kbd(st.hotkeys.evaluate)))}
    <ul class="plain icl legend-ic"><li class="bad">${ic("tod")}${T("tödlich")}</li><li class="warn">${ic("u-triangle-alert")}${T("Vorsicht")}</li><li class="good">${ic("u-check")}${T("gut")}</li><li class="muted">${T("Klick auf einen Mod schaltet um")}</li></ul>
    ${list}
    ${mc.regex ? `<div class="regex-row"><code>${esc(mc.regex)}</code><button type="button" class="small" data-act="copy_text" data-text="${esc(mc.regex)}">${ic("u-copy")}${T("Kopieren")}</button></div>
      <p class="muted small">${T("In der Truhe Strg+F, dann einfügen: zeigt nur Waystones ohne deine tödlichen Mods.")}</p>` : ""}`;
}

function campaignBlock(st) {
  const r = st.run;
  if (!r) return `<p class="muted">${T("Noch keine Daten – die Statistik entsteht aus der Client.txt, sobald du spielst.")}</p>`;
  const lph = r.lvl_per_h ? T("{} Level pro Stunde", num(r.lvl_per_h, 1)) : "";
  const acts = r.acts.length ? `<table class="simple"><thead><tr><th>${T("Abschnitt")}</th><th>${T("Zeit")}</th><th>${T("Tode")}</th></tr></thead><tbody>
    ${r.acts.map((a) => `<tr><td>${esc(a.label)}</td><td class="${a.running ? "zap" : ""}">${hm(a.seconds)}${a.running ? T(" (läuft)") : ""}</td><td class="${a.deaths ? "warn" : "muted"}">${a.deaths || "–"}</td></tr>`).join("")}
    </tbody></table>` : "";
  const deaths = r.death_log.length ? `<h3>${T("Zuletzt gestorben")}</h3><ul>${r.death_log.slice().reverse().map((d) => `<li class="warn">${esc(d.zone)} <span class="muted">${T("({}, Level {})", d.act >= 99 ? "Endgame" : d.act ? T("Akt ") + d.act : "", d.level)}</span></li>`).join("")}</ul>
    ${r.deaths >= 3 ? `<p class="muted small">${T("Mehrere Tode? Im Reiter Gear und oben bei den Werten nach Leben und Resistenzen schauen.")}</p>` : ""}` : "";
  return `<p style="margin:.6rem 0">${T("<b>{}: Spielzeit {}</b>, Level {}{}, {} {}", esc(r.char), hm(r.active_s), r.level, lph ? `, ${lph}` : "", r.deaths, r.deaths === 1 ? T("Tod") : T("Tode"))}</p>
    ${acts}${deaths}
    <p class="muted small" style="margin-top:.8rem">${T("Gezählt wird nur aktive Zeit, Pausen über 5 Minuten fallen raus.")}</p>`;
}

// ------------------------------------------------------------- Markt: Preis-Verlauf und Kaufanfragen
function panelMarkt(st) {
  const hist = st.market || [];
  const list = hist.length ? `<ul class="plain hist market">${hist.map((h, i) => {
      const it = h.item || {};
      const rc = RARITY[(it.rarity || "").toLowerCase()] || "";
      return `<li data-act="eval_raw" data-idx="${i}" tabindex="0" role="button">${ic(CLASS_IC[it.class] || "markt")}
        <span class="h-b"><span class="hist-title ${rc}">${esc(it.name || it.base || "Item")}</span>
        <span class="hist-slot">${esc([it.base !== it.name ? it.base : "", ago(h.checked_at)].filter(Boolean).join(", "))}</span></span>
        <span class="hist-price">${h.status === "ok" ? price(h.title) : `<span class="muted">${esc(h.title)}</span>`}</span></li>`; }).join("")}</ul>`
    : `<div class="empty-state">${ic("markt", "big-ic")}${T("<b>Noch nichts geprüft</b>Im Spiel die Maus über ein Item halten und {} drücken. Der Preis erscheint im Fenster neben dem Inventar und hier in der Liste.", kbd(st.hotkeys.evaluate))}</div>`;
  const sum = hist.filter((h) => h.status === "ok" && h.value_div).reduce((a, h) => a + h.value_div, 0);
  const trades = (st.maps && st.maps.trades) || [];
  const tradeList = trades.length ? `<ul class="plain trades">${trades.map((t) => `<li>
      <div><b>${esc(t.buyer)}</b> <span class="muted small">${esc(ago(t.ts))}</span></div>
      <div>${esc(t.item)}${t.price ? ` ${T("für {}", price(`${t.price} ${CUR_ID[t.currency] || t.currency}`))}` : ""}</div>
      ${t.tab ? `<div class="muted small icl1">${ic("truhe")}<span>${T("Truhe „{}“, links {}, oben {}", esc(t.tab), esc(t.left), esc(t.top))}</span></div>` : ""}
      <div class="row" style="margin-top:.3rem"><button type="button" class="small" data-act="copy_text" data-text="/invite ${esc(t.buyer)}">${T("{}/invite kopieren", ic("u-copy"))}</button>
        <button type="button" class="ghost small" data-act="copy_text" data-text="@${esc(t.buyer)} ">${ic("u-message-circle")}${T("Antwort kopieren")}</button></div></li>`).join("")}</ul>`
    : `<p class="muted small">${T("Keine Kaufanfragen. Wenn dich jemand über die Trade-Seite anschreibt, steht es hier mit Truhe und Position.")}</p>`;
  return `${hd("markt", T("Zuletzt geprüft"), sum ? T("zusammen etwa {}", price(fmtDiv(sum))) : "")}${list}
    ${hd("u-message-circle", T("Kaufanfragen"))}${tradeList}`;
}
const CUR_ID = { divine: "Div", exalted: "Ex", chaos: "Chaos" };
function fmtDiv(v) {
  return `${num(v, v >= 10 ? 0 : v >= 1 ? 1 : 2)} Div`;
}

// ------------------------------------------------------------- Suche: Texte für Truhe und Händler
function panelSuche(st) {
  const rx = st.regex || [];
  return `${hd("suche", T("Suchtexte für Truhe und Händler"))}
    <ol class="how3"><li>${ic("u-copy")}${T("Hier kopieren")}</li><li>${T("{} im Spiel", kbd(T("Strg+F")))}</li><li>${T("{} einfügen", kbd(T("Strg+V")))}</li></ol>
    <ul class="plain regex-list">${rx.map((r) => `<li>
      ${ic(/^Händler/.test(r.where) ? "kaufen" : /Waystone/.test(r.title) ? "waystone" : /Stiefel/.test(r.title) ? "boots" : "truhe", "rx-ic")}
      <div class="rx-b"><b>${esc(r.title)}</b><span class="muted small">${esc(r.why)}</span>${r.text ? `<code>${esc(r.text)}</code>` : ""}</div>
      ${r.text ? `<button type="button" data-act="copy_text" data-text="${esc(r.text)}">${ic("u-copy")}${T("Kopieren")}</button>` : ""}
    </li>`).join("")}</ul>
    <p class="muted small icl1">${ic("u-lightbulb")}<span>${T("„|“ heißt oder, „!“ am Anfang heißt ohne. Der Waystone-Text richtet sich nach deinen Wertungen im Map-Check.")}</span></p>`;
}

function panelCrafting(st) {
  const g = st.craft_guide;
  return `${hd("crafting", g.title)}
    <ol class="steps">${g.steps.map(([t, d]) => `<li><div class="st">${esc(t)}</div><div class="sd">${esc(d)}</div></li>`).join("")}</ol>
    <div class="folds">${fold("craft-regeln", "regeln", T("Regeln"), "", `<ul class="plain icl">${g.rules.map((r) => `<li>${ic("u-info")}<span>${esc(r)}</span></li>`).join("")}</ul>`)}
    ${fold("craft-namen", "buch", T("Welche Currency macht was"), "", `<dl class="names">${g.names.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>`)}</div>
    <p class="muted small icl1">${ic("u-lightbulb")}<span>${T("{} auf ein Item zeigt rechts die Schritte für genau dieses Item.", kbd(st.hotkeys.evaluate))}</span></p>`;
}

// ------------------------------------------------------------- Skillbaum
// Der Baum wird auf ein <canvas> gezeichnet, mit den Symbolen und Rahmen aus GGGs offiziellem Export
// (der Helfer lädt die Bilder einmal nach daten\baum-grafik). Ohne Bilder: einfache Kreise wie früher.
let TREE = null;          // Knoten und Verbindungen (einmal von /api/tree)
let ART = null;           // Symbole, Rahmen, Deadeye (einmal von /api/tree-art)
let artAsked = false;
const SHEET = {};         // geladene Sprite-Bilder
let treeKey = "";         // welcher Plan gerade vorbereitet ist
let vb = null;            // aktueller Ausschnitt {x, y, w, h}
let treeHl = null;        // hervorgehobener Knoten
let stepIdx = 0;          // Schritt im Navigator oben links
let PLAN = null;          // vorbereitete Zustände für das Zeichnen
const KIND_NO = { klein: 0, Notable: 1, Keystone: 2, Juwelsockel: 3, Start: 4, Attribut: 5 };
const SZ = { 0: 102, 5: 102, 1: 152, 2: 218, 3: 152, 4: 110 };             // Rahmenbreite in Baum-Einheiten (Pixel ÷ 0,5)
const FRAME = {
  0: ["PSSkillFrame", "PSSkillFrameHighlighted", "PSSkillFrameActive"],
  1: ["NotableFrameUnallocated", "NotableFrameCanAllocate", "NotableFrameAllocated"],
  2: ["KeystoneFrameUnallocated", "KeystoneFrameCanAllocate", "KeystoneFrameAllocated"],
  3: ["JewelFrameUnallocated", "JewelFrameCanAllocate", "JewelFrameAllocated"],
  a0: ["AscendancyFrameNormalUnallocated", "AscendancyFrameNormalCanAllocate", "AscendancyFrameNormalAllocated"],
  a1: ["AscendancyFrameNotableUnallocated", "AscendancyFrameNotableCanAllocate", "AscendancyFrameNotableAllocated"],
  a4: ["AscendancyStartNode", "AscendancyStartNode", "AscendancyStartNode"],
};
FRAME[5] = FRAME[0];
const ST_IDX = { u: 0, c: 1, a: 2 };
const SET_COL = { 1: "#dd0022", 2: "#33ff77" };            // Waffenset I rot, II grün (wie im Spiel und in PoB)
const artReady = () => !!(ART && state && state.tree_art && state.tree_art.ready);
const ver = () => (ART ? ART.version : "");

let artLoading = null;
async function loadArt() {
  if (!ART) {
    if (!artLoading) artLoading = fetch("/api/tree-art").then((r) => r.json()).catch(() => null);
    const a = await artLoading;
    if (!a) { artLoading = null; return; }
    if (ART) return;
    ART = a;
    if (state) render();
  }
  if (!state || !state.tree_art) return;
  if (!state.tree_art.ready) {
    if (!state.tree_art.loading && !artAsked) { artAsked = true; post("tree_art"); }
    return;
  }
  for (const f of ["skills", "skills-disabled", "frame"]) {
    if (SHEET[f] !== undefined) continue;
    SHEET[f] = null;
    const im = new Image();
    im.onload = () => { SHEET[f] = im; if ($("#treeview").open) redraw(); };
    im.src = `/baum/${f}.webp?v=${ver()}`;
  }
}
const sheetsOn = () => !!(SHEET.skills && SHEET["skills-disabled"] && SHEET.frame);

// Knoten-Symbol mit Spiel-Rahmen als HTML (für Listen und Karten). st: u = frei, c = geplant, a = verteilt
function nodeArt(kind, icon, st = "a", size = 40, asc = false) {
  const fk = asc ? `a${kind === 1 ? 1 : kind === 4 ? 4 : 0}` : (FRAME[kind] ? kind : 0);
  if (!artReady()) return `<span class="nart fb k${kind}${asc ? " asc" : ""} ${st}" style="width:${size}px;height:${size}px" aria-hidden="true"></span>`;
  const fr = ART.frames[FRAME[fk][ST_IDX[st] ?? 2]];
  const k = size / fr[2];
  const [FW, FH] = ART.sheets.frame;
  const h = fr[3] * k;
  let ic = "";
  if (icon != null && ART.icons[icon]) {
    const dis = st === "u";
    const r = ART.icons[icon];
    const [x, y, w, hh] = dis ? r.slice(4) : r.slice(0, 4);
    const sh = dis ? "skills-disabled" : "skills";
    const [SW, SH] = ART.sheets[sh];
    ic = `<i style="width:${w * k}px;height:${hh * k}px;background:url(/baum/${sh}.webp?v=${ver()}) ${-x * k}px ${-y * k}px/${SW * k}px ${SH * k}px no-repeat"></i>`;
  }
  return `<span class="nart" style="width:${size}px;height:${h}px" aria-hidden="true">${ic}<b style="background:url(/baum/frame.webp?v=${ver()}) ${-fr[0] * k}px ${-fr[1] * k}px/${FW * k}px ${FH * k}px no-repeat"></b></span>`;
}
function stepArt(x, st, size) {
  const kind = KIND_NO[x.kind] ?? 0;
  return nodeArt(kind, ART ? ART.node[String(x.id)] : null, st, size);
}

// Die Schritte des Plans in Klick-Reihenfolge: erst zurückgeben, dann verteilen, dann die letzten zurück
function planSteps(rp) {
  const out = [];
  rp.remove.forEach((x) => out.push({ ...x, op: "r" }));
  rp.add.forEach((x) => out.push({ ...x, op: "a" }));
  rp.remove_last.forEach((x) => out.push({ ...x, op: "l" }));
  return out;
}
const SET_NAME = { 1: T("Waffenset I"), 2: T("Waffenset II") };
function setChip(tree) {
  const n = SET_NAME[tree];
  return n ? `<span class="set-chip s${tree.endsWith("1") ? 1 : 2}">${n}</span>` : "";
}
function goldText(g) {
  return T("{} Gold", Math.round(g).toLocaleString(LOC));
}

// ------------------------------------------------------------- Reiter „Baum“
function treeHero(st) {
  const rp = st.respec;
  if (!rp || rp.need_import) return "";
  if (!rp.tracked) {
    return `<section class="fp-hero text-only tree-hero"><div>
      <p class="hero-head">${T("Dein aktueller Baum fehlt noch")}</p>
      <h2>${T("Setz im Spiel einen Passivpunkt oder gib einen zurück")}</h2>
      <p>${rp.scan_running ? T("Die Client.txt wird gerade nach deinen Punkten durchsucht. Das kann bei großen Logs eine Minute dauern.") :
        rp.log ? T("Der Helfer liest deine Punkte aus der Client.txt. Sobald das Spiel dort einen Punkt meldet, steht hier der nächste Schritt.") :
        T("Ohne Client.txt kennt der Helfer deine Punkte nicht. Den Pfad prüfst du in den Einstellungen.")}</p>
      <p class="muted">${T("Bis dahin zeigt der Baum den kompletten Weg vom Start aus.")}</p>
      <div class="hero-actions"><button type="button" class="fp-done" data-act="open_tree">${ic("tree")}${T("Baum öffnen")}</button></div></div></section>`;
  }
  const steps = planSteps(rp);
  if (!steps.length) {
    return `<section class="fp-hero text-only tree-hero"><div><p class="hero-head">${T("Fertig")}</p>
      <h2>${T("Dein Baum entspricht dem Ziel-Baum")}</h2><p class="muted">${T("Neue Punkte gibt es erst wieder mit dem nächsten Level.")}</p></div></section>`;
  }
  const x = steps[0];
  const refund = x.op !== "a";
  const goal = !refund && rp.goals.find((g) => g.nodes.includes(x.id));
  const left = goal ? goal.nodes.length - goal.nodes.indexOf(x.id) : 0;
  const goalLine = goal && goal.id !== null && goal.id !== x.id ? `<span>${T("Weg zu <b>{}</b>, noch {} {}", esc(goal.name), left, left === 1 ? T("Punkt") : T("Punkte"))}</span>` : "";
  const stats = (x.stats || []).length ? `<ul class="node-stats">${x.stats.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : "";
  const attr = x.attr ? `<p class="hero-attr">${T("Beim Setzen <b>{}</b> wählen.", esc({ int: T("Intelligenz"), dex: T("Geschick"), str: T("Stärke") }[x.attr] || T("Geschick")))}</p>` : "";
  const setHint = SET_NAME[x.tree] ? `<p class="hero-attr">${T("Im Spiel oben rechts im Baum auf <b>{}</b> schalten, dann klicken.", x.tree.endsWith("1") ? "I" : "II")}</p>` : "";
  let refundBox = "";
  if (rp.remove.length || rp.remove_last.length) {
    const all = [...rp.remove, ...rp.remove_last];
    refundBox = `<div class="refund-box"><p>${all.length === 1 ? T("<b>Einen Punkt zurückgeben</b>, ca. {}.", goldText(rp.gold.per_point)) : T("<b>{} Punkte zurückgeben</b>, ca. {} pro Punkt, zusammen ca. {}. Je höher dein Level, desto teurer – am besten alles auf einmal.", all.length, goldText(rp.gold.per_point), goldText(rp.gold.total))}</p>
      <div class="refund-row">${all.slice(0, 18).map((r) => `<span title="${esc(r.name)}">${stepArt(r, "a", 30)}</span>`).join("")}${all.length > 18 ? `<span class="muted small">+${all.length - 18}</span>` : ""}</div></div>`;
  }
  return `<section class="fp-hero tree-hero" aria-label="${T("Nächster Passivpunkt")}">
    <div class="niche tree-niche">${stepArt(x, refund ? "a" : "c", (KIND_NO[x.kind] || 0) === 0 || KIND_NO[x.kind] === 5 ? 84 : 112)}${refund ? `<span class="refund-mark">${T("zurück")}</span>` : ""}</div>
    <div>
      <p class="hero-head">${refund ? T("Als Nächstes zurückgeben") : T("Als Nächstes setzen")}</p>
      <h2>${esc(x.name)}</h2>
      <div class="hero-facts"><span>${T("Schritt 1 von {}", steps.length)}</span>${goalLine}${setChip(x.tree)}</div>
      ${stats}${attr}${setHint}${refundBox}
      <div class="hero-actions"><button type="button" class="fp-done" data-act="open_tree">${ic("tree")}${T("Im Baum zeigen")}</button>
        <button type="button" class="ghost" data-act="export_planner_next" title="${T("Speichert deinen Baum plus die nächsten Schritte in Dokumente/My Games/Path of Exile 2/BuildPlanner")}">${ic("spielzeit")}${T("Nächste Schritte ins Spiel")}</button></div>
      <details class="tipps" ${dt("tree-hilfe", false)}><summary>${ic("u-lightbulb")}${T("So zeigt das Spiel den nächsten Klick")}</summary>
        <p class="muted small">${T("„Nächste Schritte ins Spiel“ schreibt eine Datei für den Build Planner. Im Spiel P drücken, oben links das blaue Planer-Symbol wählen, dann führt eine blaue Linie zum nächsten Klick. Setzt du den Punkt, steht hier sofort der nächste.")}</p></details>
    </div></section>`;
}

function treeRoute(st) {
  const rp = st.respec;
  if (!rp || rp.need_import || !rp.goals) return "";
  const first = rp.add[0] && rp.add[0].id;
  const row = (g, i) => {
    const node = g.id !== null ? { id: g.id, kind: g.kind } : null;
    return `<li class="goal${g.nodes.includes(first) ? " is-next" : ""}"><span class="gn">${i + 1}</span>
      ${node ? stepArt(node, "c", 44) : `<span class="nart fb k0 c" style="width:30px;height:30px"></span>`}
      <div><span class="g-name">${esc(g.name)}</span> ${setChip(g.tree)}</div>
      <div class="g-side"><span class="g-pts">${g.points} ${g.points === 1 ? T("Punkt") : T("Punkte")}</span>
        ${node ? `<button type="button" class="link small" data-act="open_tree" data-node="${g.id}">${T("im Baum")}</button>` : ""}</div></li>`;
  };
  const NOW = 8;
  const rows = rp.goals.map(row);
  return `${hd("", T("Der Weg zum Ziel-Baum"), T("{} von {} Punkten passen schon", rp.counts.keep, rp.counts.target))}
    <ol class="goal-list">${rows.slice(0, NOW).join("")}</ol>
    ${rows.length > NOW ? `<div class="folds">${fold("tree-rest", "tree", T("Alle weiteren Ziele"), `${rows.length - NOW}`, `<ol class="goal-list">${rows.slice(NOW).join("")}</ol>`)}</div>` : ""}`;
}

function ascRow(st) {
  const t = st.tree;
  if (!t.asc.length) return "";
  return `${hd("krone", T("Aufstieg: {}", st.build.asc || T("Ziel")), T("2 Punkte pro Prüfung"))}
    <ol class="asc-row">${t.asc.map((a, i) => {
      const s = a.done ? "a" : a.next ? "c" : "u";
      return `<li class="${a.done ? "done" : a.next ? "next" : ""}">${nodeArt(1, null, s, 56, true)}
        <span class="a-name">${i + 1}. ${esc(a.name)}</span><span class="a-where">${a.done ? `${ic("u-check")}${T("verteilt")}` : esc(a.where)}</span></li>`;
    }).join("")}</ol>`;
}

function adoptNote(st) {
  const rp = st.respec;
  if (!rp || !rp.adopted) return "";
  return `<div class="adopt-note"><p>${T("Dein Charakter heißt jetzt <b>{}</b>. Unter dem neuen Namen stehen im Log nur die Punkte seit der Umbenennung, deshalb rechnet der Helfer mit dem Baum von <b>{}</b> plus diesen Punkten.", esc(rp.character || ""), esc(rp.adopted))}</p>
    <button type="button" class="ghost small" data-act="tree_alias" data-source="">${T("Stimmt nicht – das ist ein anderer Charakter")}</button></div>`;
}

function panelTree(st) {
  const head = `<div class="tree-head">${!st.build.target ? "" : `<button type="button" data-act="open_tree">${ic("tree")}${T("Ganzen Baum öffnen")}</button>`}</div>`;
  const artNote = st.tree_art && st.tree_art.error ? `<p class="muted small">${esc(st.tree_art.error)}</p>`
    : st.tree_art && st.tree_art.loading ? `<p class="muted small">${T("Die Symbole aus dem Spiel werden einmalig geladen …")}</p>` : "";
  if (!st.build.target) return `${head}${targetCard(st)}`;
  return `${head}${artNote}${adoptNote(st)}
    ${treeHero(st)}
    ${treeRoute(st)}
    ${ascRow(st)}
    <div class="folds">${gemLinks(st)}
    ${fold("ziel", "trophae", T("Ziel-Baum wechseln oder speichern"), st.build.target.title, targetCard(st))}</div>
    <p class="fp-foot">${T("Symbole und Baum-Daten: offizieller Passivbaum-Export von Grinding Gear Games. Die Reihenfolge ist eine Empfehlung: Was nah am Start liegt, kommt zuerst.")}</p>`;
}

// ------------------------------------------------------------- Baum-Fenster
async function openTree(focusId) {
  const dlg = $("#treeview");
  if (!TREE) {
    try {
      const t = await fetch("/api/tree").then((r) => r.json());
      const byId = new Map();
      t.nodes.forEach((n) => byId.set(n[0], { id: n[0], x: n[1], y: n[2], kind: n[3], name: n[4], sid: n[5] }));
      TREE = { raw: t, byId, edges: t.edges.map(([ia, ib, r, sw]) => edgeGeom(byId.get(t.nodes[ia][0]), byId.get(t.nodes[ib][0]), r, sw)) };
    } catch (e) { showOffline(true); return; }
  }
  await loadArt();
  treeKey = "";
  vb = null;
  dlg.showModal();
  renderTree(focusId);
}

// Kreisbogen zwischen zwei Knoten derselben Bahn (SVG-Bogen in Mittelpunkt-Form umgerechnet)
function edgeGeom(a, b, r, sweep) {
  const e = { a, b, arc: null };
  if (!r) return e;
  const x1p = (a.x - b.x) / 2, y1p = (a.y - b.y) / 2;
  const d2 = x1p * x1p + y1p * y1p;
  if (!d2) return e;
  const coef = (sweep ? 1 : -1) * Math.sqrt(Math.max(0, (r * r - d2) / d2));
  const cx = coef * y1p + (a.x + b.x) / 2, cy = -coef * x1p + (a.y + b.y) / 2;
  e.arc = { cx, cy, r, a0: Math.atan2(a.y - cy, a.x - cx), a1: Math.atan2(b.y - cy, b.x - cx), ccw: !sweep };
  return e;
}

function preparePlan(rp, st) {
  const nst = new Map();             // k verteilt, a neu, r zurück, l zum Schluss zurück
  const tgt = new Map();
  for (const [k, ids] of Object.entries(rp.target)) ids.forEach((i) => tgt.set(i, k));
  rp.have.forEach((i) => { if (tgt.has(i)) nst.set(i, "k"); });
  const num = new Map();
  const steps = planSteps(rp);
  let ra = 0, aa = 0;
  steps.forEach((x) => {
    nst.set(x.id, x.op);
    num.set(x.id, x.op === "a" ? String(++aa) : `R${++ra}`);
  });
  const next = steps[0] ? steps[0].id : null;
  return { nst, tgt, num, steps, next };
}

function renderTree(focusId) {
  const st = state;
  const rp = st && st.respec;
  if (!rp || !TREE) return;
  if (rp.need_import) { $("#treeview").close(); openImport(); return; }
  $("#tv-title").textContent = T("Skillbaum: {}", rp.variant);
  const specs = st.build.target.specs;
  $("#tv-variants").innerHTML = specs.length > 1 ? specs.map((x, i) => `<button type="button" role="radio" aria-checked="${i === st.build.spec}" data-act="set_import_spec" data-index="${i}">${esc(x.title)}</button>`).join("") : "";
  const c = rp.counts;
  $("#tv-counts").innerHTML = rp.tracked
    ? `<span><b class="bad">${c.remove}${T("</b> zurückgeben")}</span><span><b class="plan">${c.add}${T("</b> setzen")}</span><span>${T("<b>{}</b> passen", c.keep)}</span>`
    : `<span>${T("Ziel: {} Punkte im Hauptbaum, je {} in Waffenset I und II", c.main, c.sets)}</span>`;
  const key = rp.vid + "|" + rp.have.join(",") + "|" + st.tree.asc.map((a) => +a.done).join("");
  const map = $("#tv-map");
  if (key !== treeKey) {
    const firstDraw = !vb || treeKey.split("|")[0] !== rp.vid;
    treeKey = key;
    PLAN = preparePlan(rp, st);
    stepIdx = 0;
    if (firstDraw) fitView(rp, map);
    renderSide(rp);
    if (firstDraw && !focusId && PLAN.next != null) focusNode(PLAN.next, 7000);
  }
  if (focusId) focusNode(Number(focusId), 6000);
  renderNav();
  $("#tv-legend").innerHTML = [["#c9a35a", T("verteilt, bleibt")], ["#4b9dff", T("neu setzen")], ["#e2574c", T("zurückgeben")],
    ["transparent;box-shadow:inset 0 0 0 2px #dd0022", T("Waffenset I")], ["transparent;box-shadow:inset 0 0 0 2px #33ff77", T("Waffenset II")]]
    .map(([col, l]) => `<li><i style="background:${col}"></i>${l}</li>`).join("");
  redraw();
}

function fitView(rp, map) {
  const ids = [...rp.have, ...Object.values(rp.target).flat()];
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const i of ids) {
    const n = TREE.byId.get(i);
    if (!n) continue;
    x0 = Math.min(x0, n.x); y0 = Math.min(y0, n.y); x1 = Math.max(x1, n.x); y1 = Math.max(y1, n.y);
  }
  x0 = Math.min(x0, -1300); y0 = Math.min(y0, -1300); x1 = Math.max(x1, 1300); y1 = Math.max(y1, 1300);
  if (!isFinite(x0)) { [x0, y0, x1, y1] = TREE.raw.bounds; }
  const pad = 600;
  x0 -= pad; y0 -= pad; x1 += pad; y1 += pad;
  const aspect = map.clientWidth / Math.max(1, map.clientHeight);
  let w = x1 - x0, h = y1 - y0;
  if (w / h < aspect) { const nw = h * aspect; x0 -= (nw - w) / 2; w = nw; } else { const nh = w / aspect; y0 -= (nh - h) / 2; h = nh; }
  vb = { x: x0, y: y0, w, h };
}
function applyView() { redraw(); }

let drawQueued = false;
function redraw() {
  if (drawQueued) return;
  drawQueued = true;
  requestAnimationFrame(() => { drawQueued = false; drawCanvas(); });
}

function ascPos(n) { return { x: n[1], y: n[2] }; }

function drawCanvas() {
  const cv = $("#tv-canvas");
  const map = $("#tv-map");
  if (!cv || !vb || !TREE || !PLAN || !$("#treeview").open) return;
  const W = map.clientWidth, H = map.clientHeight, dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
  vb.h = vb.w * H / Math.max(1, W);
  const ctx = cv.getContext("2d");
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = "#0a0907";
  ctx.fillRect(0, 0, cv.width, cv.height);
  const s = W / vb.w;
  const PX = (px) => px / s;                                  // Pixel in Baum-Einheiten
  ctx.setTransform(dpr * s, 0, 0, dpr * s, -vb.x * dpr * s, -vb.y * dpr * s);
  const vx0 = vb.x - 300, vy0 = vb.y - 300, vx1 = vb.x + vb.w + 300, vy1 = vb.y + vb.h + 300;
  const inView = (n) => n.x > vx0 && n.x < vx1 && n.y > vy0 && n.y < vy1;
  const { nst, tgt, num } = PLAN;
  const deco = ART ? new Set(ART.deco) : new Set();
  const art = sheetsOn();

  // Mitte
  ctx.beginPath(); ctx.arc(0, 0, 1260, 0, Math.PI * 2);
  ctx.fillStyle = "#080706"; ctx.fill();
  ctx.lineWidth = Math.max(PX(1.5), 10); ctx.strokeStyle = "rgba(201,163,90,.45)"; ctx.stroke();

  // Verbindungen
  const groups = { base: [], k: [], a: [], r: [] };
  for (const e of TREE.edges) {
    if (!inView(e.a) && !inView(e.b)) continue;
    if (deco.has(e.a.id) || deco.has(e.b.id) || e.a.kind === 4 || e.b.kind === 4) continue;
    const sa = nst.get(e.a.id) || "", sb = nst.get(e.b.id) || "";
    const fin = (x) => x === "k" || x === "a";
    let g = "base";
    if (fin(sa) && fin(sb)) g = sa === "a" || sb === "a" ? "a" : "k";
    else if ((sa === "r" || sa === "l") && sb) g = "r";
    else if ((sb === "r" || sb === "l") && sa) g = "r";
    groups[g].push(e);
  }
  const strokeEdges = (list, color, width, dash) => {
    if (!list.length) return;
    ctx.beginPath();
    for (const e of list) {
      if (e.arc) { ctx.moveTo(e.a.x, e.a.y); ctx.arc(e.arc.cx, e.arc.cy, e.arc.r, e.arc.a0, e.arc.a1, e.arc.ccw); }
      else { ctx.moveTo(e.a.x, e.a.y); ctx.lineTo(e.b.x, e.b.y); }
    }
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.setLineDash(dash ? dash.map(T) : []);
    ctx.stroke();
  };
  strokeEdges(groups.base, "#35312a", Math.max(PX(1), 20));
  strokeEdges(groups.k, "#c9a35a", Math.max(PX(2), 32));
  strokeEdges(groups.a, "#4b9dff", Math.max(PX(2), 32));
  strokeEdges(groups.r, "#e2574c", Math.max(PX(2), 28), [6, 5]);
  ctx.setLineDash([]);

  // Knoten
  const drawNode = (x, y, kind, icon, vis, ascNode) => {
    const fk = ascNode ? `a${kind === 1 ? 1 : kind === 4 ? 4 : 0}` : (FRAME[kind] ? kind : 0);
    const fr = ART ? ART.frames[FRAME[fk][ST_IDX[vis]]] : null;
    const size = fr ? fr[2] * 2 : (SZ[kind] || 102);
    if (art) {
      const k = 2;
      if (icon != null && ART.icons[icon]) {
        const r = ART.icons[icon];
        const off = vis === "u" ? 4 : 0;
        const iw = r[off + 2] * k, ih = r[off + 3] * k;
        ctx.drawImage(vis === "u" ? SHEET["skills-disabled"] : SHEET.skills, r[off], r[off + 1], r[off + 2], r[off + 3], x - iw / 2, y - ih / 2, iw, ih);
      }
      ctx.drawImage(SHEET.frame, fr[0], fr[1], fr[2], fr[3], x - size / 2, y - fr[3] * k / 2, size, fr[3] * k);
    } else {
      ctx.beginPath(); ctx.arc(x, y, size * 0.36, 0, Math.PI * 2);
      ctx.fillStyle = vis === "a" ? "#c9a35a" : vis === "c" ? "#4b9dff" : "#3a3f45"; ctx.fill();
    }
    return size;
  };
  const rings = [];
  for (const n of TREE.byId.values()) {
    if (!inView(n) || deco.has(n.id)) continue;
    if (n.kind === 4) {
      ctx.beginPath(); ctx.arc(n.x, n.y, 90, 0, Math.PI * 2);
      ctx.fillStyle = n.sid === "ranger596" ? "#6d5a33" : "#22262a"; ctx.fill();
      continue;
    }
    const s0 = nst.get(n.id);
    const vis = s0 === "k" || s0 === "r" || s0 === "l" ? "a" : s0 === "a" ? "c" : "u";
    const size = drawNode(n.x, n.y, n.kind, ART ? ART.node[String(n.id)] : null, vis, false);
    const set = tgt.get(n.id);
    if (set === "1" || set === "2") rings.push([n.x, n.y, size / 2 + 10, SET_COL[set], 12]);
    if (s0 === "r" || s0 === "l") rings.push([n.x, n.y, size / 2 + 4, "#e2574c", 16]);
  }
  for (const [x, y, r, col, w] of rings) {
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.strokeStyle = col; ctx.lineWidth = Math.max(PX(1.5), w); ctx.stroke();
  }

  // Bildschirm-Ebene: nächster Schritt, Nummern, Namen
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const scr = (x, y) => [(x - vb.x) * s, (y - vb.y) * s];
  const nxt = PLAN.next != null ? TREE.byId.get(PLAN.next) : null;
  const hl = treeHl != null ? (TREE.byId.get(treeHl) || null) : null;
  for (const [n, col] of [[nxt, "#e9d687"], [hl && hl !== nxt ? hl : null, "#ffffff"]]) {
    if (!n) continue;
    const [px, py] = scr(n.x, n.y);
    const r = Math.max(14, (SZ[n.kind] || 102) * s / 2 + 8);
    ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI * 2); ctx.strokeStyle = col; ctx.lineWidth = 3; ctx.stroke();
    ctx.beginPath(); ctx.arc(px, py, r + 6, 0, Math.PI * 2); ctx.strokeStyle = col + "66"; ctx.lineWidth = 2; ctx.stroke();
  }
  const showNums = s >= 0.09;
  const showNames = s >= 0.045;
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (showNames) {
    ctx.font = `500 ${s >= 0.12 ? 13 : 11}px "Alegreya Sans", "Segoe UI", sans-serif`;
    for (const n of TREE.byId.values()) {
      if ((n.kind !== 1 && n.kind !== 2 && n.kind !== 3) || !inView(n)) continue;
      const s0 = nst.get(n.id);
      if (!s0) continue;
      const [px, py] = scr(n.x, n.y);
      const y = py + (SZ[n.kind] * s) / 2 + 11;
      ctx.lineWidth = 4; ctx.strokeStyle = "#0a0907"; ctx.strokeText(n.name, px, y);
      ctx.fillStyle = s0 === "a" ? "#a9d4ff" : s0 === "r" || s0 === "l" ? "#ffb0a6" : "#e8d9b5";
      ctx.fillText(n.name, px, y);
    }
  }
  if (showNums) {
    ctx.font = `700 11px "Alegreya Sans", "Segoe UI", sans-serif`;
    const badge = (px, py, txt, bg) => {
      const w = Math.max(18, ctx.measureText(txt).width + 8);
      ctx.fillStyle = bg; ctx.strokeStyle = "#0a0907"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.roundRect ? ctx.roundRect(px - w / 2, py - 8, w, 16, 8) : ctx.rect(px - w / 2, py - 8, w, 16);
      ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#0a0907"; ctx.fillText(txt, px, py + 0.5);
    };
    for (const [id, txt] of num) {
      const n = TREE.byId.get(id), kind = n ? n.kind : 0;
      if (!n || !inView(n)) continue;
      const [px, py] = scr(n.x, n.y);
      const off = (SZ[kind] || 102) * s / 2;
      badge(px + off * 0.8, py - off * 0.8, txt, txt[0] === "R" ? "#e2574c" : txt[0] === "A" ? "#c9a35a" : "#e9d687");
    }
  }
}

function renderNav() {
  const nav = $("#tv-nav");
  if (!PLAN || !PLAN.steps.length) { nav.hidden = true; return; }
  nav.hidden = false;
  stepIdx = Math.max(0, Math.min(PLAN.steps.length - 1, stepIdx));
  const x = PLAN.steps[stepIdx];
  const rp = state.respec;
  const goal = x.op === "a" && rp.goals.find((g) => g.nodes.includes(x.id));
  const verb = x.op === "a" ? T("setzen") : T("zurückgeben");
  nav.innerHTML = `<div class="nav-art">${stepArt(x, x.op === "a" ? "c" : "a", 56)}</div>
    <div class="nav-body"><div class="nav-step">${T("Schritt {} von {}", stepIdx + 1, PLAN.steps.length)}${stepIdx === 0 ? T(", als Nächstes") : ""}</div>
      <div class="nav-name">${esc(x.name)} <span class="nav-verb ${x.op === "a" ? "plan" : "bad"}">${verb}</span> ${setChip(x.tree)}</div>
      ${goal && goal.id !== x.id && goal.id !== null ? `<div class="nav-goal">${T("Weg zu {}", esc(goal.name))}</div>` : ""}
      ${x.attr ? `<div class="nav-goal">${T("Attribut: {} wählen", esc({ int: T("Intelligenz"), dex: T("Geschick"), str: T("Stärke") }[x.attr] || T("Geschick")))}</div>` : ""}</div>
    <div class="nav-btns"><button type="button" data-nav="-1" aria-label="${T("Schritt zurück")}" ${stepIdx === 0 ? "disabled" : ""}>‹</button>
      <button type="button" data-nav="1" aria-label="${T("Nächster Schritt")}" ${stepIdx >= PLAN.steps.length - 1 ? "disabled" : ""}>›</button></div>`;
}

function stepItem(x, idx) {
  const notable = x.kind === "Notable" || x.kind === "Keystone" || x.kind === "Juwelsockel";
  const sub = [];
  if (SET_NAME[x.tree]) sub.push(SET_NAME[x.tree]);
  if (x.attr) sub.push(T("Attribut: {}", { int: T("Intelligenz"), dex: T("Geschick"), str: T("Stärke") }[x.attr] || T("frei, meist Geschick")));
  else if (x.stats && x.stats.length && !notable) sub.push(x.stats[0]);
  return `<li><button type="button" data-node="${x.id}" data-step="${idx}" class="${x.op === "a" ? "" : "rem"}${idx === 0 ? " now" : ""}">
    <span class="tv-n">${x.op === "a" ? "" : "R"}${PLAN.num.get(x.id) ? PLAN.num.get(x.id).replace("R", "") : idx + 1}</span>
    ${stepArt(x, x.op === "a" ? "c" : "a", notable ? 34 : 26)}
    <span><span class="nm${notable ? " notable" : ""}">${esc(x.name)}</span>${sub.length ? `<span class="sub">${esc(sub.join(", "))}</span>` : ""}</span></button></li>`;
}

function renderSide(rp) {
  const side = $("#tv-side");
  const parts = [];
  if (!rp.log) parts.push(`<p class="warn small">${T("Ohne Client.txt kennt der Helfer deine Punkte nicht. Pfad in den Einstellungen prüfen.")}</p>`);
  else if (rp.scan_running) parts.push(`<p class="zap small">${T("Die Client.txt wird gerade einmalig nach deinen Punkten durchsucht. Das kann bei großen Logs eine Minute dauern.")}</p>`);
  else if (!rp.tracked) parts.push(`<p class="muted small">${T("Noch keine Punkte gefunden. Sobald du im Spiel einen Punkt setzt oder entfernst, erscheint dein Baum hier.")}</p>`);
  const steps = PLAN.steps;
  let i = 0;
  if (rp.remove.length) {
    parts.push(`<h3>${T("Zurückgeben")}<span class="n">${rp.remove.length}</span></h3>
      <p class="small muted">${T("Von außen nach innen, ca. {} pro Punkt.", goldText(rp.gold.per_point))}</p>
      <ol class="tv-steps">${rp.remove.map(() => stepItem(steps[i], i++)).join("")}</ol>`);
  }
  if (rp.add.length) {
    let lastGoal;
    const items = [];
    rp.add.forEach(() => {
      const x = steps[i];
      const g = rp.goals.find((gg) => gg.nodes.includes(x.id));
      const gid = g ? g.name : "";
      if (gid !== lastGoal) {
        items.push(`<li class="goalhead">${g && g.id !== null ? T("Weg zu <b>{}</b>", esc(g.name)) : T("Restliche Punkte")}</li>`);
        lastGoal = gid;
      }
      items.push(stepItem(x, i++));
    });
    parts.push(`<h3>${T("Setzen")}<span class="n">${rp.add.length}</span></h3><ol class="tv-steps">${items.join("")}</ol>`);
  } else parts.push(`<p class="good small">${ic("u-check")}${T("Alles verteilt")}</p>`);
  if (rp.remove_last.length) {
    parts.push(`<h3>${T("Zum Schluss zurückgeben")}<span class="n">${rp.remove_last.length}</span></h3>
      <p class="small muted">${T("Daran hängen noch Knoten, oder sie helfen, bis ihr Punkt gebraucht wird.")}</p>
      <ol class="tv-steps">${rp.remove_last.map(() => stepItem(steps[i], i++)).join("")}</ol>`);
  }
  if (rp.other) parts.push(`<p class="small muted">${T("{} weitere Punkte (Aufstieg u. Ä.) zählen hier nicht mit.", rp.other)}</p>`);
  side.innerHTML = parts.join("");
}

function showTip(hit, ev) {
  const tip = $("#tv-tip");
  const n = hit.node;
  let stats, what = null, set = null, title = n.name || T("Knoten"), kind = n.kind;
  {
    stats = TREE.raw.stats[n.id] || [];
    const s0 = PLAN.nst.get(n.id);
    what = { k: ["good", T("verteilt, bleibt")], a: ["plan", T("setzen, Schritt {}", PLAN.num.get(n.id) || "")], r: ["bad", T("zurückgeben ({})", PLAN.num.get(n.id) || "")], l: ["bad", T("zum Schluss zurückgeben")] }[s0] || null;
    set = { 1: T("Waffenset I"), 2: T("Waffenset II") }[PLAN.tgt.get(n.id)];
  }
  const attr = state.respec.attr[String(n.id)];
  const clean = (x) => String(x).replace(/\[([^\]|]*\|)?([^\]]*)\]/g, "$2").replace(/<[^>]*>|[{}]/g, "");
  tip.className = `tv-tip k${kind}`;
  tip.innerHTML = `<div class="nm">${esc(title)}</div>
    ${stats.length ? `<ul>${stats.map((x) => `<li>${esc(clean(x))}</li>`).join("")}</ul>` : ""}
    ${what || set || attr ? `<div class="stt ${what ? what[0] : ""}">${[what && what[1], set, attr && attr !== "any" ? T("{} wählen", { int: T("Intelligenz"), dex: T("Geschick"), str: T("Stärke") }[attr]) : ""].filter(Boolean).join(", ")}</div>` : ""}`;
  tip.hidden = false;
  const box = $("#tv-map").getBoundingClientRect();
  let x = ev.clientX - box.left + 18, y = ev.clientY - box.top + 18;
  if (x + 300 > box.width) x -= 320;
  if (y + 160 > box.height) y -= 180;
  tip.style.left = x + "px";
  tip.style.top = y + "px";
}

function hitTest(p) {
  let best = null, bd = Infinity;
  const deco = ART ? new Set(ART.deco) : new Set();
  for (const n of TREE.byId.values()) {
    if (n.kind === 4 || deco.has(n.id)) continue;
    const d = Math.hypot(n.x - p.x, n.y - p.y);
    if (d < (SZ[n.kind] || 102) * 0.55 && d < bd) { bd = d; best = { node: n }; }
  }
  return best;
}

function focusNode(id, width) {
  const n = TREE.byId.get(id);
  if (!n || !vb) return;
  const w = width || Math.min(vb.w, 5200), h = w * (vb.h / vb.w);
  vb = { x: n.x - w / 2, y: n.y - h / 2, w, h };
  treeHl = id;
  document.querySelectorAll("#tv-side button.on").forEach((e) => e.classList.remove("on"));
  const b = document.querySelector(`#tv-side button[data-node="${id}"]`);
  if (b) { b.classList.add("on"); b.scrollIntoView({ block: "nearest" }); }
  redraw();
}

(function treeControls() {
  const map = $("#tv-map");
  let drag = null;
  const toTree = (ev) => {
    const r = map.getBoundingClientRect();
    return { x: vb.x + (ev.clientX - r.left) / r.width * vb.w, y: vb.y + (ev.clientY - r.top) / r.height * vb.h };
  };
  const zoom = (f, at) => {
    const p = at || { x: vb.x + vb.w / 2, y: vb.y + vb.h / 2 };
    const w = Math.max(1200, Math.min(46000, vb.w * f));
    const k = w / vb.w;
    vb = { x: p.x - (p.x - vb.x) * k, y: p.y - (p.y - vb.y) * k, w, h: vb.h * k };
    redraw();
  };
  map.addEventListener("wheel", (ev) => { if (!vb) return; ev.preventDefault(); zoom(ev.deltaY > 0 ? 1.18 : 1 / 1.18, toTree(ev)); }, { passive: false });
  map.addEventListener("pointerdown", (ev) => {
    if (!vb || ev.target.closest("button, .tv-nav")) return;
    drag = { x: ev.clientX, y: ev.clientY, vb: { ...vb }, moved: false };
    map.setPointerCapture(ev.pointerId);
  });
  map.addEventListener("pointermove", (ev) => {
    if (!vb || !TREE) return;
    if (drag) {
      const r = map.getBoundingClientRect();
      const dx = (ev.clientX - drag.x) / r.width * drag.vb.w, dy = (ev.clientY - drag.y) / r.height * drag.vb.h;
      if (Math.abs(ev.clientX - drag.x) + Math.abs(ev.clientY - drag.y) > 3) { drag.moved = true; map.classList.add("drag"); }
      vb = { ...drag.vb, x: drag.vb.x - dx, y: drag.vb.y - dy };
      redraw();
      $("#tv-tip").hidden = true;
      return;
    }
    if (ev.target.closest(".tv-nav, .tv-zoom, .tv-legend")) { $("#tv-tip").hidden = true; return; }
    const hit = hitTest(toTree(ev));
    map.style.cursor = hit ? "pointer" : "";
    if (hit) showTip(hit, ev); else $("#tv-tip").hidden = true;
  });
  const end = (ev) => {
    if (!drag) return;
    const click = !drag.moved;
    drag = null;
    map.classList.remove("drag");
    if (click) {
      const hit = hitTest(toTree(ev));
      if (hit) {
        const i = PLAN.steps.findIndex((x) => x.id === hit.node.id);
        if (i >= 0) { stepIdx = i; renderNav(); }
        focusNode(hit.node.id, vb.w);
      }
    }
  };
  map.addEventListener("pointerup", end);
  map.addEventListener("pointercancel", end);
  map.addEventListener("pointerleave", () => { $("#tv-tip").hidden = true; });
  $("#tv-in").addEventListener("click", () => zoom(1 / 1.4));
  $("#tv-out").addEventListener("click", () => zoom(1.4));
  $("#tv-fit").addEventListener("click", () => { fitView(state.respec, map); treeHl = null; redraw(); });
  $("#tv-close").addEventListener("click", () => $("#treeview").close());
  $("#tv-side").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-node]");
    if (!b) return;
    stepIdx = Number(b.dataset.step) || 0;
    renderNav();
    focusNode(Number(b.dataset.node), 5200);
  });
  $("#tv-nav").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-nav]");
    if (!b || !PLAN) return;
    stepIdx += Number(b.dataset.nav);
    renderNav();
    focusNode(PLAN.steps[Math.max(0, Math.min(PLAN.steps.length - 1, stepIdx))].id, Math.min(vb.w, 6000));
  });
  document.addEventListener("keydown", (ev) => {
    if (!$("#treeview").open || !PLAN || !vb || (ev.target.closest && ev.target.closest("input, textarea"))) return;
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
      ev.preventDefault();
      stepIdx += ev.key === "ArrowRight" ? 1 : -1;
      renderNav();
      focusNode(PLAN.steps[Math.max(0, Math.min(PLAN.steps.length - 1, stepIdx))].id, Math.min(vb.w, 6000));
    }
  });
  window.addEventListener("resize", () => { if ($("#treeview").open) redraw(); });
})();

// ------------------------------------------------------------- Season und Liga
let updLater = "";
try { updLater = localStorage.getItem("updLater") || ""; } catch (e) { /* egal */ }
function renderSeason(st) {
  const L = st.league || {};
  const el = $("#season");
  const ask = (L.ask || []).length > 1;
  const D = st.data || {};
  const U = st.update || {};
  el.hidden = !(ask || L.old || D.new || (U.new && U.new !== updLater));
  if (ask) {
    el.innerHTML = `<p>${T("<b>Welche Liga spielst du?</b> Danach richten sich Preise und die Links zur Trade-Seite.")}</p>
      <div class="row">${L.ask.map((x) => `<button type="button" class="ghost" data-act="set_league" data-league="${esc(x)}">${esc(x)}</button>`).join("")}</div>`;
  } else if (L.old) {
    el.innerHTML = `<p>${T("<b>Jetzt läuft {}.</b> Dein Gear und deine Haken hier stammen aus {}. Fängst du neu an, legt der Helfer alles ins Archiv.", esc(L.current), esc(L.old))}</p>
      <div class="row"><button type="button" data-act="new_season">${T("Neue Season starten")}</button><button type="button" class="ghost" data-act="league_keep">${T("Alles behalten")}</button></div>`;
  } else if (D.new) {
    el.innerHTML = `<p>${T("<b>Nach einem Patch gibt es neue Spieldaten.</b> Damit kennt der Helfer die neuen Mods, Gems und Klassen.")}</p>
      <div class="row"><button type="button" data-act="data_install"${D.running ? " disabled" : ""}>${T("Jetzt laden")}</button></div>`;
  } else if (U.new && U.new !== updLater) {
    el.innerHTML = `<p>${T("<b>Version {} ist da.</b> Du benutzt {}.", esc(U.new.replace(/^v/, "")), esc(U.version))}</p>
      <div class="row"><a class="fp-btn" href="${esc(U.url)}" target="_blank" rel="noopener noreferrer">${ic("u-external-link")}${T("Auf GitHub ansehen")}</a>
        <button type="button" class="ghost" data-act="update_later">${T("Später")}</button></div>`;
  }
}
// Bereich in den Einstellungen, der sich ändert, während das Fenster offen ist
let seasonAsk = false;
function renderSetLive() {
  const st = state, L = st.league || {}, D = st.data || {}, S = D.stand || {};
  $("#set-style").innerHTML = `<b>${esc([st.settings.klasse, st.build.name].filter(Boolean).join(", "))}</b>`;
  const U = st.update || {};
  const home = (U.url || "").replace(/\/releases\/latest$/, "");
  $("#set-version").innerHTML = `PoE2-Helfer ${esc(U.version || "")}, MIT${home ? `, <a href="${esc(home)}" target="_blank" rel="noopener noreferrer">${T("Quellcode und Hilfe")}</a>` : ""}`;
  const sel = $("#set-league");
  const opts = [["", T("Automatisch ({})", L.current || T("wird gesucht"))], ...[...new Set([...(L.known || []), st.settings.league].filter(Boolean))].map((x) => [x, x])];
  if (document.activeElement !== sel) {
    const v = sel.dataset.dirty ? sel.value : st.settings.league || "";
    sel.innerHTML = opts.map(([k, l]) => `<option value="${esc(k)}">${esc(l)}</option>`).join("");
    sel.value = v;
  }
  $("#set-league-info").textContent = L.ended ? T("{} ist vorbei. Es gilt {}.", L.ended, L.current) : L.error || "";
  $("#set-data").innerHTML = `<span>${esc(D.running ? T("Lädt …") : D.error || D.info || (D.new ? T("Es gibt neue Spieldaten.") : T("Stand {}, Path of Building {}", S.geladen || "?", S.pob || "?")))}</span>
    <button type="button" class="ghost small" data-act="${D.new ? "data_install" : "data_check"}"${D.running ? " disabled" : ""}>${ic("u-refresh-cw")}${D.new ? T("Jetzt laden") : T("Nach neuen Daten sehen")}</button>`;
  $("#set-season").innerHTML = seasonAsk ? `<p>${T("Gear, Fahrplan-Haken, Preise und der importierte Baum wandern ins Archiv. Tasten und Map-Wertungen bleiben.")}</p>
      <div class="row"><button type="button" class="danger" data-act="new_season_yes">${T("Ja, neu anfangen")}</button><button type="button" class="ghost" data-act="new_season_no">${T("Abbrechen")}</button></div>`
    : `<button type="button" class="ghost" data-act="new_season">${T("Neue Season starten")}</button>`;
}

// ------------------------------------------------------------- Start-Assistent: höchstens vier kurze Fragen
const setupDlg = $("#setup");
let SU = null;                                    // Antworten, bis der letzte Schritt sie speichert
let suLater = false;
function openSetup() {
  const st = state;
  SU = { step: 0, easy: st.settings.eingerichtet ? !!st.settings.einsteiger : null, klasse: st.settings.klasse || "", arch: st.settings.spielweise || "", element: st.settings.element || "any", all: false };
  drawSetup();
  if (!setupDlg.open) setupDlg.showModal();
  const f = setupDlg.querySelector(".pick");
  if (f) f.focus();
}
function renderSetup() {
  if (!state.settings.eingerichtet && !suLater && !setupDlg.open) openSetup();
}
const pickBtn = (k, v, on, icon, title, text, tag = "") => `<button type="button" class="pick" data-su="${k}" data-v="${esc(v)}" aria-pressed="${!!on}">${ic(icon)}<span><b>${esc(title)}</b>${tag ? `<em class="lv-${esc(tag)}">${esc(T(tag))}</em>` : ""}<span>${esc(text)}</span></span></button>`;
function drawSetup() {
  const st = state, C = st.setup;
  const dots = `<ol class="su-dots" aria-label="${T("Schritt {} von 4", SU.step + 1)}">${[0, 1, 2, 3].map((i) => `<li class="${i === SU.step ? "on" : i < SU.step ? "old" : ""}"></li>`).join("")}</ol>`;
  let body = "", next = "";
  if (SU.step === 0) {
    body = `<div class="su-lang" role="group" aria-label="Sprache / Language">${[["de", "Deutsch"], ["en", "English"]].map(([k, l]) => `<button type="button" class="ghost small" data-su="lang" data-v="${k}" lang="${k}" aria-pressed="${LANG === k}">${l}</button>`).join("")}</div>
      <h2>${T("Spielst du Path of Exile zum ersten Mal?")}</h2>
      <p>${T("Das Spiel ist riesig. Am Anfang brauchst du davon nur einen kleinen Teil.")}</p>
      <div class="picks two">${pickBtn("easy", "1", SU.easy === true, "kampagne", T("Ja, zum ersten Mal"), T("Zeig mir immer nur den nächsten Schritt und erklär die Begriffe."))}
      ${pickBtn("easy", "0", SU.easy === false, "gear", T("Nein, ich kenne mich aus"), T("Zeig mir alles: Preise, Crafting, Skillbaum, Maps und Suchtexte."))}</div>`;
  } else if (SU.step === 1) {
    const order = { leicht: 0, mittel: 1, anspruchsvoll: 2 };
    const cl = C.classes.slice().sort((a, b) => (order[a.ease] ?? 1) - (order[b.ease] ?? 1));
    body = `<h2>${T("Welche Klasse spielst du?")}</h2>
      <p>${SU.easy ? T("Unsicher? Nimm Ranger oder Witch: Beide kämpfen aus der Entfernung, das verzeiht Fehler. ") : ""}${T("Die Klasse steht im Spiel fest, sobald du den Charakter erstellst. Hier kannst du sie jederzeit ändern.")}</p>
      <div class="picks">${cl.map((c) => pickBtn("klasse", c.name, SU.klasse === c.name || c.asc.includes(SU.klasse), c.arch[0], c.name, c.about, c.ease)).join("")}</div>`;
  } else if (SU.step === 2) {
    const c = C.classes.find((x) => x.name === SU.klasse || x.asc.includes(SU.klasse));
    const mine = c ? c.arch : [];
    if (!SU.arch || (!mine.includes(SU.arch) && !SU.all)) SU.arch = mine[0] || "bow";
    const list = C.arch.filter((a) => SU.all || !mine.length || mine.includes(a.id));
    body = `<h2>${T("Womit willst du kämpfen?")}</h2>
      <p>${T("Danach entscheidet der Helfer, ob ein Item gut für dich ist.")}</p>
      <div class="picks">${list.map((a) => pickBtn("arch", a.id, SU.arch === a.id, a.id, a.name, a.about)).join("")}</div>
      ${!SU.all && list.length < C.arch.length ? `<button type="button" class="link small" data-su="all" data-v="1">${T("Andere Waffen zeigen")}</button>` : ""}
      ${SU.arch === "minion" ? "" : `<h3>${T("Weißt du schon, welchen Schaden du machst?")}</h3>
      <div class="els" role="group" aria-label="${T("Schadensart")}">${Object.entries(C.elements).map(([k, l]) => `<button type="button" class="ghost small" data-su="element" data-v="${k}" aria-pressed="${SU.element === k}">${["fire", "cold", "lightning", "chaos"].includes(k) ? ic(k) : ""}${esc(l)}</button>`).join("")}</div>
      <p class="muted small">${T("Steht auf deinem Hauptskill. „Noch offen“ ist am Anfang richtig.")}</p>`}`;
    next = T("Weiter");
  } else {
    const row = (icon, ok, html) => `<li class="${ok === false ? "bad" : ""}">${ic(icon)}<span>${html}</span></li>`;
    body = `<h2>${T("So benutzt du den Helfer")}</h2>
      <ul class="plain icl su-how">
        ${row("suche", null, T("Maus im Spiel über ein Item halten und {} drücken: Ein kleines Fenster sagt dir, ob es gut für dich ist.", kbd(st.hotkeys.evaluate)))}
        ${row("gear", null, T("Trägst du es, einmal {} drücken. Dann vergleicht der Helfer künftig damit.", kbd(st.hotkeys.save)))}
        ${row("overview", null, T("Das Spiel muss auf Englisch laufen und unter Options, Graphics auf „Windowed Fullscreen“ stehen. Sonst erscheint das Fenster nicht."))}
        ${st.log_path ? row("u-check", true, T("Die Log-Datei des Spiels ist gefunden. Level und Gebiet erkennt der Helfer selbst."))
          : row("u-triangle-alert", null, T("Die Log-Datei des Spiels fehlt noch. Starte das Spiel einmal. Bleibt sie verschwunden, trägst du den Pfad in den Einstellungen ein."))}
      </ul>
      <div class="su-note"><p>${T("<b>Was der Helfer liest:</b> die Log-Datei des Spiels (Client.txt) und bei jedem Tastendruck einmal den kopierten Item-Text. Beides bleibt auf deinem PC. Er klickt nichts und ändert nichts am Spiel. Aus dem Internet holt er die stündlichen Kurse von Grinding Gear Games, neue Spieldaten und einmal am Tag die Versionsnummer von GitHub.")}</p>
      <p>This product isn't affiliated with or endorsed by Grinding Gear Games in any way.</p></div>`;
    next = T("Los geht es");
  }
  setupDlg.innerHTML = `<div class="su-top">${dots}<button type="button" class="link small" data-su="later">${T("Später")}</button></div>${body}
    <div class="su-foot">${SU.step ? `<button type="button" class="ghost" data-su="back">${T("Zurück")}</button>` : ""}<span class="grow"></span>${next ? `<button type="button" data-su="next">${next}</button>` : ""}</div>`;
}
setupDlg.addEventListener("cancel", () => { suLater = true; });
setupDlg.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-su]");
  if (!b) return;
  const k = b.dataset.su, v = b.dataset.v;
  if (k === "later") { suLater = true; setupDlg.close(); return; }
  if (k === "back") SU.step -= 1;
  else if (k === "lang") { if (v !== LANG) await post("save_settings", { settings: { sprache: v } }); return; }
  else if (k === "easy") { SU.easy = v === "1"; SU.step = 1; }
  else if (k === "klasse") { if (SU.klasse !== v) { SU.klasse = v; SU.arch = ""; SU.all = false; } SU.step = 2; }
  else if (k === "arch" || k === "element") SU[k] = v;
  else if (k === "all") SU.all = true;
  else if (k === "next" && SU.step === 2) SU.step = 3;
  else if (k === "next") {
    suLater = true;
    setupDlg.close();
    const s = state.settings;
    await post("set_style", { klasse: SU.klasse, spielweise: SU.arch, element: SU.arch === "minion" ? "any" : SU.element });
    await post("setup_done", { einsteiger: SU.easy !== false });
    suLater = false;
    tab = "fahrplan";
    renderTabs();
    renderPanel(state);
    return;
  }
  const y = setupDlg.scrollTop, same = k === "arch" || k === "element";
  drawSetup();
  setupDlg.scrollTop = same ? y : 0;
  const f = same ? setupDlg.querySelector(`[data-su="${k}"][data-v="${v}"]`) : setupDlg.querySelector(".pick, [data-su=next]");
  if (f) f.focus({ preventScroll: true });
});

// ------------------------------------------------------------- Bedienung
// Begriff erklären: Maus, Tastatur-Fokus und Antippen
const termTip = $("#term-tip");
function showTerm(el) {
  const t = TERMS && TERMS.get(esc(el.dataset.term));
  if (!t) return;
  termTip.innerHTML = `<b>${esc(t.t)}</b>${esc(t.d)}`;
  termTip.hidden = false;
  const r = el.getBoundingClientRect(), w = termTip.offsetWidth, h = termTip.offsetHeight;
  termTip.style.left = `${Math.max(8, Math.min(innerWidth - w - 8, r.left))}px`;
  termTip.style.top = `${r.bottom + h + 12 > innerHeight ? r.top - h - 6 : r.bottom + 6}px`;
}
["mouseover", "focusin"].forEach((n) => document.addEventListener(n, (e) => {
  const el = e.target.closest && e.target.closest(".term");
  if (el) showTerm(el); else termTip.hidden = true;
}));
document.addEventListener("scroll", () => { termTip.hidden = true; }, true);
document.addEventListener("input", (e) => {
  if (e.target.id === "term-q") { termQ = e.target.value; $("#term-list").innerHTML = termRows(state); }
  if (e.target.id === "set-league") e.target.dataset.dirty = "1";
});
document.addEventListener("click", async (e) => {
  const t = e.target.closest("[data-act], [data-tab], [data-hist]");
  if (!t) return;
  if (t.dataset.tab) {
    tab = t.dataset.tab;
    try { localStorage.setItem("tab", tab); } catch (err) { /* egal */ }
    renderTabs();
    renderPanel(state);
    window.scrollTo(0, 0);
    return;
  }
  if (t.dataset.hist) { await post("show_history", { id: Number(t.dataset.hist) }); return; }
  const act = t.dataset.act;
  if (act === "gear_sel") {
    gearSel = t.dataset.slot;
    renderPanel(state);
    const b = document.querySelector(`.slotbtn[data-slot="${gearSel}"]`);
    if (b) b.focus({ preventScroll: true });
    return;
  }
  if (act === "setup_open") { if (dlg.open) dlg.close(); suLater = false; openSetup(); return; }
  if (act === "set_league") { await post(act, { league: t.dataset.league }); return; }
  if (act === "new_season") { seasonAsk = true; if (!dlg.open) $("#btn-settings").click(); renderSetLive(); $("#set-season").scrollIntoView({ block: "center" }); return; }
  if (act === "new_season_no") { seasonAsk = false; renderSetLive(); return; }
  if (act === "new_season_yes") { seasonAsk = false; dlg.close(); suLater = false; await post("new_season", { sure: true }); return; }
  if (act === "update_later") { updLater = state.update.new; try { localStorage.setItem("updLater", updLater); } catch (e) { /* egal */ } renderSeason(state); return; }
  if (act === "show_all") { await post("set_view", { einsteiger: false }); return; }
  if (act === "open_tree") { openTree(t.dataset.node); return; }
  if (act === "tree_alias") { treeKey = ""; await post(act, { source: t.dataset.source }); return; }
  if (act === "fp_toggle") { await post(act, { id: t.dataset.id }); return; }
  if (act === "set_import_spec") { treeKey = ""; await post(act, { index: Number(t.dataset.index) }); return; }
  if (act === "open_import") { openImport(); return; }
  if (act === "import_planner") { await post(act, { name: t.dataset.name }); impDlg.close(); return; }
  if (act === "rate_mod") { await post(act, { key: t.dataset.key }); return; }
  if (act === "copy_text") {
    const text = t.dataset.text || "";
    if (navigator.clipboard) navigator.clipboard.writeText(text).catch(() => {});
    await post(act, { text });
    t.innerHTML = `${ic("u-check")}${T("Kopiert")}`;
    return;
  }
  if (act === "eval_raw") {
    const h = (state.market || [])[Number(t.dataset.idx)];
    if (h && h.raw) await post("eval_text", { text: h.raw });
    return;
  }
  if (act === "bump_level") await post(act, { delta: Number(t.dataset.delta) });
  else if (act === "clear_slot") await post(act, { slot: t.dataset.slot });
  else if (act === "copy_regex") {
    const r = await post(act);
    if (r.text && navigator.clipboard) navigator.clipboard.writeText(r.text).catch(() => {});
  } else await post(act);
});

// Listenzeilen, die sich wie Knöpfe verhalten, auch mit der Tastatur
document.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches('li[role="button"]')) { e.preventDefault(); e.target.click(); }
});

// ------------------------------------------------------------- Ziel-Baum importieren
const impDlg = $("#importdlg");
let impWait = false;

function openImport() {
  if (!state) return;
  if (!impDlg.open) impDlg.showModal();
  renderImportStatus();
  scanPlanner();
}

function renderImportStatus() {
  if (!state || !impDlg.open) return;
  const imp = state.build.import || {};
  const el = $("#imp-status");
  el.className = "small " + (imp.running ? "zap" : imp.error ? "bad" : imp.info ? "good" : "muted");
  el.textContent = imp.running ? (imp.info || T("Lade …")) : imp.error || imp.info || "";
  $("#imp-go").disabled = !!imp.running;
  if (impWait && !imp.running) {
    impWait = false;
    if (!imp.error) { impDlg.close(); tab = "tree"; renderTabs(); renderPanel(state); }
  }
}

async function startImport(action, data) {
  impWait = true;
  const r = await post(action, data);
  if (r && r.ok === false) { impWait = false; $("#imp-status").textContent = r.error || T("Fehler"); $("#imp-status").className = "small bad"; }
}

$("#imp-go").addEventListener("click", () => {
  const text = $("#imp-text").value.trim();
  if (!text) { $("#imp-status").textContent = T("Erst einen Code oder Link einfügen"); return; }
  startImport("import_build", { text });
});
async function scanPlanner() {
  const r = await post("list_planner");
  $("#imp-dir").textContent = r.dir ? T("Ordner: {}", r.dir) : "";
  const files = r.files || [];
  $("#imp-files").innerHTML = files.length ? files.map((f) => `<div class="file"><span class="nm" title="${esc(f.name)}">${esc(f.name)}</span>
    <button type="button" class="ghost small" data-act="import_planner" data-name="${esc(f.name)}">${T("Laden")}</button></div>`).join("")
    : `<p class="muted small">${T("Keine .build-Dateien gefunden.")}</p>`;
}
$("#imp-scan").addEventListener("click", scanPlanner);

$("#btn-eval").addEventListener("click", () => post("eval_text", { text: $("#paste-text").value }));
$("#btn-save").addEventListener("click", () => post("save_text", { text: $("#paste-text").value }));

const dlg = $("#settings");
$("#btn-settings").addEventListener("click", () => {
  if (!state) return;
  const f = $("#settings-form");
  for (const [k, v] of Object.entries(state.settings)) {
    const inp = f.elements[k];
    if (!inp) continue;
    if (inp.type === "checkbox") inp.checked = !!v; else inp.value = v ?? "";
  }
  delete $("#set-league").dataset.dirty;
  renderSetLive();
  $("#log-found").textContent = state.log_path ? T("Gefunden: {}", state.log_path) : T("Client.txt wurde noch nicht gefunden.");
  dlg.showModal();
});
dlg.addEventListener("close", async () => {
  seasonAsk = false;
  if (dlg.returnValue !== "save") return;
  const f = $("#settings-form");
  const out = {};
  for (const el of f.elements) {
    if (!el.name) continue;
    out[el.name] = el.type === "checkbox" ? el.checked : el.value;
  }
  await post("save_settings", { settings: out });
});
$("#btn-quit").addEventListener("click", async () => {
  dlg.close();
  await post("quit");
});

document.addEventListener("change", (e) => {
});

// laufende Map-Uhr im Reiter Maps
setInterval(() => {
  const el = document.getElementById("run-timer");
  if (!el || el.dataset.live !== "1") return;
  el.textContent = mmss(Number(el.dataset.secs) + (Date.now() - liveAt) / 1000);
}, 1000);

load();
connect();

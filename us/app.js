// The national map: panels, search and tools. store.js reads the data, view.js draws the map.
import * as D from "./store.js";
import * as V from "./view.js";
const $ = id => document.getElementById(id), root = document.documentElement, esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const store = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { } } };
if (store.get("azmap-theme")) root.dataset.theme = store.get("azmap-theme");
const isDark = () => root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
const S = { lv: "st", col: "margin_pres24", want: "margin_pres24", sel: null, tab: "overview", maps: {} }; let sc = null, I = null, X = null;   // I: names of the open level, X: the colored statistic

// ---------- words and numbers ----------
const cat = id => D.stat[id], when = p => /^\d{4}-\d\d$/.test(p) ? new Date(p + "-15T12:00").toLocaleString("en-US", { month: "long", year: "numeric" }) : p;
const fmt = (v, id) => {
  if (v == null || v !== v) return "–"; const c = cat(id), n = (x, d = c.dec) => Number(x).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }), sg = /growth/.test(id) && v > 0 ? "+" : "";
  if (c.unit === "party") return ["Republican", "Democrat", "Split or other"][v];
  if (c.unit === "margin") return Math.abs(v) < .05 ? "Even" : `${v > 0 ? "D" : "R"}+${n(Math.abs(v), 1)}`;
  return sg + (c.unit.startsWith("percent") ? n(v) + "%" : c.unit === "dollars" ? "$" + n(v) : c.unit === "minutes" ? n(v) + " min" : c.unit === "people per square mile" ? n(v, v < 10 ? 1 : 0) : n(v));
};
const nice = (lv, i, J = I) => { const g = J.g[i], n = J.n[i]; return lv === "st" ? n : lv === "cd" ? /at Large/i.test(n) || /(00|98)$/.test(g) ? `${D.state(g)} at-large district` : `${D.state(g)} District ${+g.slice(2)}` : `${n.replace(/^State (?=House|Senate)/, "")}, ${D.abbr(g)}`; };
const short = (lv, i, J = I) => lv === "st" || lv === "city" ? J.n[i].replace(/ \(.*\)$/, "") : lv === "co" ? J.n[i].replace(/ (County|Parish|Borough|Census Area|Municipality|City and Borough|Planning Region|Municipio)$/, "") : lv === "cd" ? `${D.abbr(J.g[i])}-${/(00|98)$/.test(J.g[i]) ? "AL" : +J.g[i].slice(2)}` : J.g[i].slice(2).replace(/^0+/, "");
const party = p => p ? `<span class="pt p${p}">${esc({ D: "Democrat", R: "Republican", I: "Independent", L: "Libertarian", G: "Green", FWD: "Forward" }[p] || p)}</span>` : "";
const link = (lv, g, t) => `<button class="lnk" data-go="${lv}" data-k="${g}">${esc(t)}</button>`;
const statOpts = (lv, cur) => { const T = {}; for (const c of D.cat.stats) if (c.in.includes(lv)) (T[c.topic] ||= []).push(c); return Object.entries(T).map(([t, L]) => `<optgroup label="${esc(t)}">${L.map(c => `<option value="${c.id}"${c.id === cur ? " selected" : ""}>${esc(c.label)}</option>`).join("")}</optgroup>`).join(""); };
const lvOpts = cur => D.cat.levels.map(l => `<option value="${l.id}"${l.id === cur ? " selected" : ""}>${esc(l.plural)}</option>`).join("");
const srcLine = ids => `<p class="mut sm">Sources: ${esc([...new Set(ids.map(i => `${cat(i).source}, ${when(cat(i).period)}`))].join("; "))}.</p>`;

// ---------- color ----------
const mix = (a, b, t) => { const h = x => [1, 3, 5].map(i => parseInt(x.slice(i, i + 2), 16)), A = h(a), B = h(b); return "#" + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, "0")).join(""); };
const ramp = (n, margin) => { const dk = isDark(); if (n === 3 && margin === "party") return [dk ? "#d9675a" : "#cd5a4d", dk ? "#5b9bdc" : "#4a86c5", dk ? "#8a7bb5" : "#9a8bc4"]; if (!margin) return Array.from({ length: n }, (_, i) => mix(dk ? "#1d3347" : "#e3eef9", dk ? "#5db3ff" : "#15589f", n > 1 ? i / (n - 1) : .5)); const m = dk ? "#39434c" : "#f1f1f1", R = dk ? "#e0685b" : "#c0392b", B = dk ? "#5b9bdc" : "#2f6fb0"; return [mix(m, R, 1), mix(m, R, .68), mix(m, R, .4), mix(m, R, .16), mix(m, B, .16), mix(m, B, .4), mix(m, B, .68), B]; };
const colors = () => { const dk = isDark(), r = ramp(sc?.n || 5, sc?.margin); return { ramp: r, none: dk ? "#2a333b" : "#d5dadf", sea: dk ? "#0b1015" : "#e9edf1", bg: dk ? "#10161c" : "#ffffff", ink: dk ? "#e6ebef" : "#13202b", line: dk ? "#0b1015" : "#ffffff", state: dk ? "#8d9aa5" : "#4a5863", pick: dk ? "#ffb27d" : "#8a3b12" }; };
const PARTY = [-30, -15, -5, 0, 5, 15, 30], PL = ["R by 30 or more", "R by 15 to 30", "R by 5 to 15", "R by less than 5", "D by less than 5", "D by 5 to 15", "D by 15 to 30", "D by 30 or more"];
function scale(v, o, id) {   // cut points, and a class for every place
  if (cat(id).unit === "party") return { k: Uint8Array.from(v, x => x !== x ? 255 : x), rows: ["Republican", "Democrat", "Split or other"], margin: "party", n: 3 };
  const margin = cat(id).unit === "margin"; let cut = PARTY, rows = PL;
  if (!margin) { const at = q => v[o[o.length - 1 - Math.min(o.length - 1, Math.floor(o.length * q))]]; cut = [...new Set([.2, .4, .6, .8].map(at))].filter(c => c > at(0)); const lo = [at(0), ...cut]; rows = lo.map((x, i) => { const hi = i + 1 < lo.length ? lo[i + 1] : v[o[0]]; return x === hi ? fmt(x, id) : i + 1 < lo.length ? `${fmt(x, id)} to under ${fmt(hi, id)}` : `${fmt(x, id)} to ${fmt(hi, id)}`; }); }
  const k = new Uint8Array(v.length); for (let i = 0; i < v.length; i++) { const x = v[i]; if (x !== x) { k[i] = 255; continue; } let c = 0; while (c < cut.length && x >= cut[c]) c++; k[i] = c; }
  return { k, rows, margin, n: rows.length };
}

// ---------- drawing ----------
let turn = 0;
async function draw() {
  const me = ++turn, lv = S.lv, id = S.col; busy(true); let J, v, o, pop;
  try { [J, v, o, pop] = await Promise.all([D.index(lv), D.has(lv, id) ? D.column(lv, id) : null, D.has(lv, id) ? D.order(lv, id) : null, D.column(lv, "population")]); } catch (e) { if (me === turn) fail(); return; }
  if (me !== turn) return; I = J; X = v && { v, o, id }; sc = v ? scale(v, o, id) : { k: new Uint8Array(J.g.length).fill(255), rows: [], n: 5 };
  V.show(lv); V.theme(colors); V.paint(lv, sc.k); legend(); busy(false);
  V.names(J.g.map((g, i) => ({ type: "Feature", properties: { n: short(lv, i), o: -(lv === "city" || lv === "co" || lv === "st" ? pop[i] || 0 : J.sqmi[i]) }, geometry: { type: "Point", coordinates: [J.lon[i], J.lat[i]] } })).filter((f, i) => lv !== "st" || J.sqmi[i] > 1000), { st: 0, city: 3.5, cd: 4 }[lv] ?? 5);
}
const busy = on => { $("status").hidden = !on; }, fail = () => { $("status").hidden = false; $("status").textContent = "The map couldn't be loaded. Check your connection and reload the page."; };
function legend() {
  const c = cat(S.col), P = colors().ramp, miss = sc.k.reduce((a, x) => a + (x === 255), 0), L = D.level(S.lv);
  $("legend").innerHTML = X ? `<details${$("legend").querySelector("details")?.open ?? innerWidth > 900 ? " open" : ""}><summary><b>${esc(c.label)}</b><span class="mut">${esc(when(c.period))}</span><span class="strip">${P.map(x => `<i style="background:${x}"></i>`).join("")}</span></summary>${sc.rows.map((l, i) => `<div class="r"><i style="background:${P[i]}"></i>${esc(l)}</div>`).reverse().join("")}${miss ? `<div class="r"><i style="background:${colors().none}"></i>${S.col === "seat" ? "New lines or vacant" : "No figure"} (${miss.toLocaleString("en-US")})</div>` : ""}</details>` : `<b>${esc(c.label)}</b>Not available for ${esc(L.plural.toLowerCase())}. <button class="lnk" data-lv="${c.in[0]}">Show ${esc(D.level(c.in[0]).plural.toLowerCase())}</button>`;
}
// a statistic that isn't kept for a level gives way to one that is, and comes back when the level does
const FALL = { cd: "seat", upper: "seat", lower: "seat", city: "median_household_income" };
async function setLevel(lv) { S.col = D.has(lv, S.want) ? S.want : FALL[lv] || "margin_pres24"; if (lv !== S.lv) { S.lv = lv; if (S.sel && S.sel.lv !== lv) { S.sel = null; V.pick(); } } [...$("lvl").children].forEach(b => b.setAttribute("aria-pressed", b.dataset.lv === lv)); $("col").innerHTML = statOpts(lv, S.col); await draw(); }
const hash = () => { const h = new URLSearchParams(); h.set(S.lv, S.sel ? S.sel.g : ""); if (S.sel && S.tab !== "overview") h.set("tab", S.tab); if (S.want !== "margin_pres24") h.set("c", S.want); const u = "#" + h; if (location.hash !== u) history.pushState(null, "", u); };
async function go(lv, g, o = {}) {
  if (S.lv !== lv || !I) await setLevel(lv); const i = I.row.get(g); if (i == null) return home(); if (o.tab) S.tab = o.tab; S.sel = { lv, g, i }; V.pick(lv, i); if (o.zoom !== false) V.fit(I.box[i]);
  hash(); await profile(); $("panel").scrollTop = 0; if (innerWidth <= 900 && !o.quiet) $("panel").scrollIntoView({ behavior: "smooth", block: "start" });
}
function home() { S.sel = null; S.tab = "overview"; V.pick(); mark(); hash(); overview(); $("panel").scrollTop = 0; }
let pin = null; const mark = at => { pin?.remove(); pin = at ? new V.Marker({ color: "#8a3b12" }).setLngLat(at).addTo(V.map) : null; };
async function route(first) {
  const h = new URLSearchParams(location.hash.slice(1)), lv = D.cat.levels.find(l => h.has(l.id))?.id || "st", g = h.get(lv), c = h.get("c"); S.want = D.stat[c] ? c : "margin_pres24"; S.tab = h.get("tab") || "overview"; await setLevel(lv);
  const i = g ? I.row.get(g) : null; if (i != null) { S.sel = { lv, g, i }; V.pick(lv, i); V.fit(I.box[i], first ? { duration: 0 } : {}); await profile(); } else { S.sel = null; V.pick(); overview(); }
}

// ---------- panel ----------
const HEAD = ["population_latest", "median_household_income", "median_age", "home_value", "median_home_value", "median_rent", "poverty_pct", "bachelors_pct", "homeowners_pct", "unemployment_rate", "unemployment_5yr", "margin_pres24"], ALT = { median_home_value: "home_value", unemployment_5yr: "unemployment_rate" }, COUNT = /^(population|population_latest|citizens_18_plus|jobs)$/;
const kv = f => { const L = HEAD.map(i => i === "population_latest" && f(i) == null ? "population" : i).filter(i => D.stat[i] && f(i) != null && !(ALT[i] && f(ALT[i]) != null)); return [`<div class="kv">${L.map(i => `<div><b>${esc(fmt(f(i), i))}</b><span>${esc(cat(i).label)}</span></div>`).join("")}</div>`, L]; };
const bars = v => { const t = v[0] + v[1] + v[2]; return [["Kamala Harris", "D", v[0]], ["Donald Trump", "R", v[1]], ["Others", "", v[2]]].map(r => `<div class="bar"><div class="t"><span>${r[0]}${party(r[1])}</span><span class="num"><b>${(100 * r[2] / t).toFixed(1)}%</b> <span class="mut">${r[2].toLocaleString("en-US")}</span></span></div><div class="b"><i class="p${r[1]}" style="width:${(100 * r[2] / t).toFixed(1)}%"></i></div></div>`).join(""); };
const web = u => /^https?:/.test(u || ""), memCard = (m, role) => { const ini = m.name.split(/\s+/).map(w => w[0]).filter((_, i, a) => !i || i === a.length - 1).join("");
  return `<div class="mem">${web(m.img) ? `<img src="${esc(m.img)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" data-ini="${esc(ini)}">` : `<span class="ph" aria-hidden="true">${esc(ini)}</span>`}<div><b>${esc(m.name)}</b>${party(m.party)}<p class="mut">${esc(m.post || role)}</p>${m.phone ? `<p><a href="tel:${esc(m.phone.replace(/[^\d+]/g, ""))}">${esc(m.phone)}</a></p>` : ""}${m.email ? `<p><a href="${web(m.email) ? `${esc(m.email)}" target="_blank" rel="noopener` : `mailto:${esc(m.email)}`}">${web(m.email) ? "Contact form" : esc(m.email)}</a></p>` : ""}${web(m.url) ? `<p><a href="${esc(m.url)}" target="_blank" rel="noopener">Website</a></p>` : ""}</div></div>`; };
addEventListener("error", e => { const i = e.target; if (i.tagName === "IMG" && i.dataset.ini) { const s = document.createElement("span"); s.className = "ph"; s.textContent = i.dataset.ini; i.replaceWith(s); } }, true);
const ROLE = { cd: "U.S. representative", upper: "State senator", lower: "State representative" };
function overview() {
  document.title = "Map of the United States"; const C = D.cat, [k, ids] = kv(i => C.us[i]), l = D.level(S.lv);
  $("panel").innerHTML = `<h2>United States</h2><p class="mut">Click the map or search for an address to see who represents it, how it voted and what it's like.</p>${k}
    <h3>Who holds the seats</h3><table><thead><tr><th>Chamber</th><th class="num">Democrats</th><th class="num">Republicans</th><th class="num">Other</th></tr></thead><tbody>${Object.entries(C.seats).map(([n, p]) => `<tr><td>${esc(n)}</td><td class="num">${p.D.toLocaleString("en-US")}</td><td class="num">${p.R.toLocaleString("en-US")}</td><td class="num">${p.I.toLocaleString("en-US")}</td></tr>`).join("")}</tbody></table><p class="mut sm">Vacant seats, and districts with new lines whose members haven't taken office, are left out. New Hampshire's overlapping floterial districts aren't drawn.</p>
    <h3>President, 2024</h3>${bars(C.votes)}<h3>${esc(l.plural)}</h3><div id="lst"></div>
    <h3>About these figures</h3><p class="mut sm">Alaska reports no results by borough. The 2024 vote isn't shown by district, because no public national file adds it up on current lines. Where districts have new lines, their figures are added up from census tracts.</p>${srcLine([...ids, "health_obesity_pct"].filter(i => D.stat[i]))}<p class="mut sm">Data built ${C.generated}.</p>`;
  if (X && S.col === "seat") { const n = [0, 1, 2].map(p => X.v.reduce((a, x) => a + (x === p), 0)); $("lst").innerHTML = `<p>${n[1].toLocaleString("en-US")} held by Democrats, ${n[0].toLocaleString("en-US")} by Republicans, ${n[2].toLocaleString("en-US")} split or other.</p>`; } else if (X) $("lst").innerHTML = `<table><thead><tr><th>${esc(l.name)}</th><th class="num">${esc(cat(S.col).label)}</th></tr></thead><tbody>${[...X.o.slice(0, 12)].map(i => `<tr><td>${link(S.lv, I.g[i], nice(S.lv, i))}</td><td class="num">${esc(fmt(X.v[i], S.col))}</td></tr>`).join("")}</tbody></table><p><button class="pbtn" data-tool="rank">Show the full ranking</button></p>`;
}
async function profile() {
  const { lv, g, i } = S.sel, n = nice(lv, i), l = D.level(lv); document.title = `${n}, map of the United States`;
  const T = [["overview", "Overview"], ["stats", "Statistics"], ...(lv === "st" || lv === "city" ? [] : [["inside", "Inside"]])]; if (!T.some(t => t[0] === S.tab)) S.tab = "overview";
  $("panel").innerHTML = `<p style="margin:0 0 6px"><button class="lnk" id="back">← United States</button></p><h2>${esc(n)}</h2><p class="mut" style="margin:4px 0 0">${I.sqmi[i].toLocaleString("en-US", { maximumFractionDigits: 1 })} square miles</p>
    <div class="act"><button class="pbtn" id="aCmp">Compare</button><button class="pbtn" id="aZoom">Zoom to it</button><button class="pbtn" id="aShare">Copy link</button><button class="pbtn" id="aPrint">Print</button></div>${detail(lv, g, i)}<div class="tabs" role="tablist">${T.map(([i, l]) => `<button role="tab" data-tab="${i}" aria-selected="${S.tab === i}" tabindex="${S.tab === i ? 0 : -1}">${l}</button>`).join("")}</div><div id="tb" role="tabpanel"><p class="mut">Loading…</p></div>`;
  $("back").onclick = () => { home(); V.fit([-125, 24.3, -66.7, 49.6], { padding: 12 }); }; $("aCmp").onclick = () => compare([[lv, g]]); $("aZoom").onclick = () => V.fit(I.box[i], { maxZoom: 13 }); $("aPrint").onclick = () => print();
  $("aShare").onclick = async e => { const b = e.currentTarget; try { await navigator.clipboard.writeText(location.href); b.textContent = "Link copied"; } catch (x) { b.textContent = "Copy the address bar"; } }; await tab();
}
// states with a map of their own have more: results by district, weather, ballot measures
function detail(lv, g, i) {
  const st = D.abbr(g).toLowerCase(), m = S.maps[st]; if (!m && st !== "az") return ""; let h = st === "az" ? "../" : `../states/?s=${st}`;
  if (st !== "az" && lv !== "st") h += `#${lv}=${encodeURIComponent(lv === "co" || lv === "city" ? short(lv, i) : /(00|98)$/.test(g) && lv === "cd" ? "At-large" : g.slice(2).replace(/^0+/, ""))}`;
  return `<p class="sm"><a href="${h}">Open the ${esc(D.state(g))} map</a></p>`;
}
async function tab() {
  const { lv, g, i } = S.sel, b = $("tb"), still = () => S.sel?.g === g && S.sel.lv === lv && $("tb") === b; let R, M;
  try { [R, M] = await Promise.all([D.rows(lv, g), D.members(g)]); } catch (e) { if (still()) b.innerHTML = `<p class="mut">This couldn't be loaded. Check your connection and try again.</p>`; return; } if (!still()) return;
  const r = R.rows[g], at = Object.fromEntries(R.cols.map((c, n) => [c, n])), val = id => at[id] == null ? null : r.v[at[id]];
  if (S.tab === "overview") {
    const P = lv === "st" ? M.st : M[lv]?.[g] || [], [k, ids] = kv(val), out = R.cols.map((c, n) => ({ c, v: r.v[n], n: r.r[n], of: R.of[n] })).filter(x => x.v != null && x.of > 5 && !/margin|party/.test(cat(x.c).unit) && !COUNT.test(x.c) && x.c !== "people_per_sq_mi").sort((a, b) => Math.abs((b.n - .5) / b.of - .5) - Math.abs((a.n - .5) / a.of - .5)).slice(0, 5);
    b.innerHTML = (P.length ? `<h3>${lv === "st" ? "Statewide officials and U.S. senators" : P.length > 1 ? "Who represents it" : ROLE[lv]}</h3>${P.map(m => memCard(m, ROLE[lv])).join("")}` : ROLE[lv] ? `<div class="card">${I.fresh.has(i) ? "This district has new lines, so its current member isn't listed. New members take office after the November 2026 election." : "This seat is listed as vacant."}</div>` : "") + `<h3>At a glance</h3>${k}${r.votes ? `<h3>President, 2024</h3>${bars(r.votes)}` : ""}<h3>Where it stands out</h3><ul class="pl">${out.map(({ c, v, n, of }) => { const hi = n <= of / 2, m = hi ? n : of - n + 1; return `<li>${esc(cat(c).label)}: <b>${esc(fmt(v, c))}</b>, ${m === 1 ? "the " : ord(m) + " "}${hi ? "highest" : "lowest"} of ${of.toLocaleString("en-US")}</li>`; }).join("")}</ul>${I.fresh.has(i) ? `<p class="mut sm">Census figures here are added up from census tracts, because the Census hasn't published them for the new lines. Medians are estimates.</p>` : ""}${srcLine(ids)}`;
  } else if (S.tab === "stats") {
    const T = {}, mine = Object.keys(R.rows).length > 1 && lv !== "st", Z = Object.values(R.rows); R.cols.forEach((c, n) => { if (r.v[n] != null) (T[cat(c).topic] ||= []).push([c, n]); });
    b.innerHTML = Object.entries(T).map(([t, L]) => `<h3>${esc(t)}</h3><table><thead><tr><th></th><th class="num">Here</th><th class="num">U.S.</th>${mine ? `<th class="num">Rank in ${D.abbr(g)}</th>` : ""}<th class="num">U.S. rank</th></tr></thead><tbody>${L.map(([c, n]) => { const m = /margin|party/.test(cat(c).unit), have = mine && Z.filter(z => z.v[n] != null); return `<tr><td><button class="lnk" data-col="${c}" title="Color the map by this">${esc(cat(c).label)}</button></td><td class="num"><b>${esc(fmt(r.v[n], c))}</b></td><td class="num">${COUNT.test(c) || c === "seat" ? "" : esc(fmt(D.cat.us[c], c))}</td>${mine ? `<td class="num mut">${m ? "" : `${1 + have.filter(z => z.v[n] > r.v[n]).length} of ${have.length}`}</td>` : ""}<td class="num mut">${m ? "" : `${r.r[n].toLocaleString("en-US")} of ${R.of[n].toLocaleString("en-US")}`}</td></tr>`; }).join("")}</tbody></table>${srcLine(L.map(x => x[0]))}`).join("") + `<p class="mut sm">Rank 1 is the highest figure. Choose a statistic to color the map by it.</p>`;
  } else {
    const L = ["co", "cd", "upper", "lower"].filter(j => r.in?.[j]), N = Object.fromEntries(await Promise.all(L.map(async j => [j, await D.index(j)]))); if (!still()) return;
    b.innerHTML = L.map(j => `<h3>${esc(D.level(j).plural)}</h3><table><thead><tr><th></th><th class="num">Share of its people</th></tr></thead><tbody>${[...r.in[j]].sort((a, b) => b[1] - a[1]).map(([q, s]) => `<tr><td>${link(j, q, nice(j, N[j].row.get(q), N[j]))}${(M[j]?.[q] || []).length ? `<br><span class="mut">${M[j][q].map(m => `${esc(m.name)}${m.party ? ` (${esc(m.party)})` : ""}`).join(", ")}</span>` : ""}</td><td class="num">${s >= .995 ? "All" : Math.round(s * 100) + "%"}</td></tr>`).join("")}</tbody></table>`).join("") + `<p class="mut sm">Shares use 2020 Census block groups. Slivers under 1% are left out.</p>`;
  }
}
const ord = n => n.toLocaleString("en-US") + (n % 100 > 10 && n % 100 < 14 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");

// ---------- tools ----------
const dlg = (t, h) => { $("dlgT").textContent = t; $("dlgB").innerHTML = h; if (!$("dlg").open) $("dlg").showModal(); $("dlg").scrollTop = 0; };
const csv = (name, R) => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([R.map(r => r.map(c => /[",\n]/.test(c ?? "") ? `"${String(c).replaceAll('"', '""')}"` : c ?? "").join(",")).join("\r\n")], { type: "text/csv" })); a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5e3); };
async function ranking(lv = S.lv, id = S.col, up = false, st = "") {
  if (!D.has(lv, id) || id === "seat") id = "population"; const [J, v, all] = await Promise.all([D.index(lv), D.column(lv, id), D.order(lv, id)]); let o = [...all]; if (st) o = o.filter(i => J.g[i].startsWith(st)); if (up) o.reverse(); const m = cat(id).unit === "margin"; let shown = 0; const num = new Map(), asc = [...o]; if (up) asc.reverse(); asc.forEach((i, n) => num.set(i, n && v[asc[n - 1]] === v[i] ? num.get(asc[n - 1]) : n + 1));
  dlg("Rank places", `<div class="flds"><label>Places<select id="rL">${lvOpts(lv)}</select></label><label>Statistic<select id="rS">${statOpts(lv, id).replace(/<option value="seat".*?<\/option>/, "")}</select></label>${lv === "st" ? "" : `<label>State<select id="rA"><option value="">All states</option>${Object.entries(D.cat.states).map(([f, s]) => `<option value="${f}"${f === st ? " selected" : ""}>${esc(s[1])}</option>`).join("")}</select></label>`}<label>Order<select id="rO"><option value="">${m ? "Most Democratic first" : "Highest first"}</option><option value="1"${up ? " selected" : ""}>${m ? "Most Republican first" : "Lowest first"}</option></select></label></div><p class="act"><button class="pbtn" id="rC">Download CSV</button><button class="pbtn" id="rM">Color the map by this</button></p><div class="tw"><table><thead><tr><th class="num">#</th><th>Place</th><th class="num">${esc(cat(id).label)}</th></tr></thead><tbody id="rT"></tbody></table><p id="rN" class="act"></p></div>${srcLine([id])}`);
  const more = () => { $("rT").insertAdjacentHTML("beforeend", o.slice(shown, shown + 200).map(i => `<tr${S.sel?.lv === lv && S.sel.i === i ? ' aria-current="true"' : ""}><td class="num mut">${num.get(i).toLocaleString("en-US")}</td><td>${link(lv, J.g[i], nice(lv, i, J))}</td><td class="num">${esc(fmt(v[i], id))}</td></tr>`).join("")); shown += 200; $("rN").innerHTML = shown < o.length ? `<button class="pbtn">Show 200 more</button>` : ""; }; more(); $("rN").onclick = e => e.target.closest("button") && more();
  const again = () => ranking($("rL").value, $("rS").value, !!$("rO").value, $("rL").value === "st" ? "" : $("rA")?.value || ""); for (const x of ["rL", "rS", "rO", "rA"]) if ($(x)) $(x).onchange = again; $("rC").onclick = () => csv(`us-${lv}-${id}.csv`, [["rank", "geoid", "place", cat(id).label], ...o.map(i => [num.get(i), J.g[i], nice(lv, i, J), +v[i].toFixed(cat(id).dec)])]); $("rM").onclick = async () => { S.want = id; $("dlg").close(); await setLevel(lv); hash(); if (!S.sel) overview(); };
}
async function compare(P = []) {
  P = P.slice(0, 4); const A = await Promise.all(P.map(async ([lv, g]) => { const [J, R] = await Promise.all([D.index(lv), D.rows(lv, g)]); return { n: nice(lv, J.row.get(g), J), f: Object.fromEntries(R.cols.map((c, n) => [c, R.rows[g].v[n]])) }; })), T = {}; for (const c of D.cat.stats) if (A.some(a => a.f[c.id] != null)) (T[c.topic] ||= []).push(c.id);
  dlg("Compare places", `<label class="sm mut">Add a place <input id="cQ" type="search" autocomplete="off" placeholder="Place or district"${P.length >= 4 ? " disabled" : ""}></label><p id="cH" class="act"></p>${P.length ? `<div class="tw"><table><thead><tr><th></th>${A.map((a, i) => `<th class="num">${esc(a.n)}<br><button class="lnk sm" data-rm="${i}">Remove</button></th>`).join("")}<th class="num">U.S.</th></tr></thead><tbody>${Object.entries(T).map(([t, L]) => `<tr><th colspan="${P.length + 2}" style="color:var(--ink);padding-top:14px">${esc(t)}</th></tr>${L.map(i => `<tr><td>${esc(cat(i).label)}</td>${A.map(a => `<td class="num">${esc(fmt(a.f[i], i))}</td>`).join("")}<td class="num mut">${esc(fmt(D.cat.us[i], i))}</td></tr>`).join("")}`).join("")}</tbody></table></div><p class="act"><button class="pbtn" id="cC">Download CSV</button></p>` : `<p class="mut">Choose up to four places.</p>`}`);
  $("cQ").oninput = async e => { const q = e.target.value, H = await find(q); if ($("cQ")?.value !== q) return; $("cH").innerHTML = H.slice(0, 6).map((h, i) => `<button class="pbtn" data-add="${i}">${esc(h.t)}</button>`).join(""); $("cH").onclick = x => { const b = x.target.closest("[data-add]"); if (b) compare([...P, H[b.dataset.add].go]); }; };
  $("dlgB").querySelectorAll("[data-rm]").forEach(b => b.onclick = () => compare(P.filter((_, i) => i !== +b.dataset.rm))); if ($("cC")) $("cC").onclick = () => csv("us-compare.csv", [["statistic", ...A.map(a => a.n), "United States"], ...D.cat.stats.map(c => [c.label, ...A.map(a => a.f[c.id]), D.cat.us[c.id]])]);
}
function locate() { if (!navigator.geolocation) return dlg("Use my location", "<p>This browser can't share a location.</p>"); navigator.geolocation.getCurrentPosition(p => at(p.coords.latitude, p.coords.longitude, "Your location"), () => dlg("Use my location", "<p>Your location wasn't shared. You can type an address in the search box instead.</p>"), { timeout: 12000 }); }
const TOOLS = [["rank", "Rank places", "any statistic, high to low", () => ranking()], ["cmp", "Compare places", "up to four, side by side", () => compare(S.sel ? [[S.sel.lv, S.sel.g]] : [])], ["me", "Use my location", "who represents where you are", locate], ["west", "State maps", "more detail for 13 Western states", () => { location.href = "../states/"; }], ["lang", "Español", "the map in Spanish", () => $("lang").click()], ["theme", "Light or dark", "switch the colors", () => $("theme").click()]];

// ---------- search and addresses ----------
async function at(la, lo, name) {   // everything that covers one point
  busy(true); const LV = ["st", "cd", "upper", "lower", "co", "city"], [hit, ...X] = await Promise.all([V.covering([lo, la], LV), ...LV.map(l => D.index(l))]); busy(false); const H = LV.map((lv, n) => [lv, X[n], hit[lv]]).filter(h => h[2] != null); if (!H.length) return dlg("Outside the map", "<p>That spot isn't in the 50 states or D.C.</p>");
  S.sel = null; V.pick(); mark([lo, la]); document.title = "Who represents this address"; const M = await D.members(H[0][1].g[H[0][2]]);
  $("panel").innerHTML = `<p style="margin:0 0 6px"><button class="lnk" id="back">← United States</button></p><h2>Who represents this address</h2><p>${esc(name)}</p>${H.map(([lv, J, i]) => `<h3>${link(lv, J.g[i], nice(lv, i, J))}</h3>${(lv === "st" ? M.st : M[lv]?.[J.g[i]] || []).map(m => memCard(m, ROLE[lv])).join("")}`).join("")}<p class="mut sm">Outlines are simplified, so check with your election office if the address is right on a line. Address search: Photon, from OpenStreetMap.</p>`; $("back").onclick = () => { home(); V.fit([-125, 24.3, -66.7, 49.6], { padding: 12 }); }; $("panel").scrollTop = 0; if (innerWidth <= 900) $("panel").scrollIntoView({ block: "start" });
}
const fold = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f.,']/g, ""); let book = null, hits = [], hi = -1, qT;
const names = () => book ||= Promise.all(["st", "co", "cd", "city"].map(async lv => { const [J, p] = await Promise.all([D.index(lv), D.column(lv, "population")]); return J.g.map((g, i) => { const t = nice(lv, i, J); return { t, f: fold(t) + (lv === "cd" ? ` ${fold(short(lv, i, J))}` : ""), s: lv === "city" ? `City, ${Math.round(p[i] || 0).toLocaleString("en-US")} people` : D.level(lv).name, go: [lv, g], p: lv === "st" ? 1e9 : p[i] || 0 }; }); })).then(L => L.flat());
async function find(q) {
  const f = fold(q.trim().replace(/^condado de /i, "")); if (f.length < 2) return []; const B = await names(), out = [];
  for (const b of B) if (b.f.startsWith(f) || f.length > 3 && b.f.includes(" " + f)) out.push(b); return out.sort((a, b) => (b.f.startsWith(f) - a.f.startsWith(f)) || b.p - a.p).slice(0, 8);
}
function showHits() { const u = $("hits"); u.hidden = !hits.length; $("q").setAttribute("aria-expanded", !!hits.length); u.innerHTML = hits.map((h, i) => `<li role="option" id="h${i}" aria-selected="${i === hi}" data-i="${i}">${esc(h.t)}<small>${esc(h.s)}</small></li>`).join(""); hi >= 0 ? $("q").setAttribute("aria-activedescendant", "h" + hi) : $("q").removeAttribute("aria-activedescendant"); }
const pickHit = h => { hits = []; hi = -1; showHits(); $("q").blur(); mark(); if (h.go) go(...h.go, { tab: "overview" }); else at(h.la, h.lo, h.t); };
$("q").onfocus = () => { names().catch(() => { book = null; }); };
$("q").oninput = async e => { const q = e.target.value; clearTimeout(qT); hi = -1; try { hits = await find(q); } catch (x) { hits = []; } if ($("q").value !== q) return; showHits(); if (q.trim().length > 4 && (/\d+\s+\D/.test(q) || !hits.length)) qT = setTimeout(async () => { try { const r = await fetch(`https://photon.komoot.io/api/?limit=6&lang=en&q=${encodeURIComponent(q)}&bbox=-180,18,-66,72`), J = await r.json(); if ($("q").value !== q) return; const A = J.features.filter(f => f.properties.countrycode === "US").map(({ properties: p, geometry: g }) => ({ t: [[p.housenumber, p.street].filter(Boolean).join(" ") || p.name, p.city || p.county, p.state, p.postcode].filter(Boolean).join(", "), s: p.housenumber ? "Address" : "Place on the street map", la: g.coordinates[1], lo: g.coordinates[0] })); hits = [...hits, ...A.filter((h, i) => A.findIndex(x => x.t === h.t) === i)].slice(0, 10); if (!hits.length) hits = [{ t: "No match", s: "Try a full street address with the city", none: 1 }]; showHits(); } catch (x) { } }, 350); };
$("q").onkeydown = e => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (hits.length) hi = (hi + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length; showHits(); } else if (e.key === "Enter") { const h = hits[Math.max(hi, 0)]; if (h && !h.none) pickHit(h); } else if (e.key === "Escape") { hits = []; showHits(); } };
$("hits").onmousedown = e => { const li = e.target.closest("li"); if (li && !hits[li.dataset.i].none) { e.preventDefault(); pickHit(hits[li.dataset.i]); } }; $("q").onblur = () => setTimeout(() => { $("hits").hidden = true; }, 150);

// ---------- wiring ----------
document.addEventListener("click", e => {
  const t = e.target, g = t.closest("[data-go]"), c = t.closest("[data-col]"), tb = t.closest("[data-tab]"), l = t.closest("[data-lv]"), m = t.closest("[data-menu]"), tool = t.closest("[data-tool]"), j = t.closest("[data-jump]");
  if (g) { if ($("dlg").open) $("dlg").close(); mark(); go(g.dataset.go, g.dataset.k, { tab: "overview" }); }
  else if (c) { S.want = c.dataset.col; setLevel(S.lv).then(hash); }
  else if (tb) { S.tab = tb.dataset.tab; hash(); document.querySelectorAll(".tabs button").forEach(b => { const on = b === tb; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; }); tab(); }
  else if (l) setLevel(l.dataset.lv).then(() => { hash(); if (!S.sel) overview(); });
  else if (j) V.fit(V.HOME[j.dataset.jump].flat(), { padding: 12 });
  for (const b of document.querySelectorAll("[data-menu]")) { const d = $(b.dataset.menu), on = m === b ? d.hidden : !d.hidden && d.contains(t) && !tool; d.hidden = !on; b.setAttribute("aria-expanded", on); }
  if (tool) TOOLS.find(x => x[0] === tool.dataset.tool)[3]();
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") document.querySelectorAll(".drop").forEach(d => { if (!d.hidden) { d.hidden = true; const b = document.querySelector(`[data-menu=${d.id}]`); b.setAttribute("aria-expanded", false); b.focus(); } });
  const tb = e.target.closest?.("[role=tab]"); if (tb && /Arrow(Left|Right)/.test(e.key)) { const T = [...tb.parentNode.children], n = T[(T.indexOf(tb) + (e.key === "ArrowRight" ? 1 : -1) + T.length) % T.length]; n.click(); n.focus(); }
  if (e.key === "/" && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName) && !$("dlg").open) { e.preventDefault(); $("q").focus(); }
});
$("dlgX").onclick = () => $("dlg").close(); $("dlg").onclick = e => { if (e.target === $("dlg")) $("dlg").close(); };
$("col").onchange = e => { S.want = S.col = e.target.value; draw().then(() => { hash(); if (!S.sel && !pin) overview(); }); };
$("lang").onclick = () => { store.set("azmap-lang", root.lang === "es" ? "en" : "es"); location.reload(); };
const recolor = () => { V.theme(colors); legend(); }; $("theme").onclick = () => { root.dataset.theme = isDark() ? "light" : "dark"; store.set("azmap-theme", root.dataset.theme); recolor(); };
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => root.dataset.theme || recolor()); addEventListener("popstate", () => D.cat && route());

(async () => {
  try { const c = document.createElement("canvas"); if (!c.getContext("webgl2")) throw 0; } catch (e) { $("status").innerHTML = `<div><p>This map needs WebGL, which this browser has turned off.</p><p><a href="../states/">Open the state maps instead</a></p></div>`; return; }
  const [, L] = await Promise.all([D.load(), fetch("../states/states.json").then(r => r.json()).catch(() => []), V.start($("map"), colors)]); S.maps = Object.fromEntries(L.filter(s => !s.region).map(s => [s.id, s]));
  $("stateSel").innerHTML = `<option value="">United States</option>` + Object.entries(D.cat.states).map(([f, s]) => `<option value="${f}">${esc(s[1])}</option>`).join(""); $("stateSel").onchange = async e => { const f = e.target.value; if (!f) return $("back") ? $("back").click() : V.fit([-125, 24.3, -66.7, 49.6], { padding: 12 }); const J = await D.index("st"); S.lv === "st" ? go("st", f) : V.fit(J.box[J.row.get(f)]); };
  $("lvl").innerHTML = D.cat.levels.map(l => `<button data-lv="${l.id}" aria-pressed="false">${esc(l.button)}</button>`).join(""); $("tools").innerHTML = TOOLS.map(([i, n, s]) => `<button data-tool="${i}">${n}<small>${s}</small></button>`).join(""); $("sub").textContent = D.cat.levels.filter(l => ["cd", "co", "upper", "lower"].includes(l.id)).map(l => `${l.n.toLocaleString("en-US")} ${l.plural.toLowerCase()}`).join(" · ");
  await route(true); const tip = $("tip"), M = V.map; let ev = null, queued = false;
  const look = () => { queued = false; if (!ev || M.isMoving()) { tip.hidden = true; return; } const i = V.under(ev); V.over(i == null ? null : [S.lv, i]); M.getCanvas().style.cursor = i == null ? "" : "pointer"; tip.hidden = i == null || !I.g[i]; if (tip.hidden) return; tip.innerHTML = `<b>${esc(nice(S.lv, i))}</b><br>${esc(cat(S.col).label)}: <b>${esc(X ? fmt(X.v[i], S.col) : "–")}</b>`; const W = M.getContainer().clientWidth, x = ev.x + 14 + tip.offsetWidth > W ? ev.x - tip.offsetWidth - 12 : ev.x + 14; tip.style.transform = `translate(${Math.max(4, x)}px,${Math.max(4, ev.y - tip.offsetHeight - 8)}px)`; };
  if (matchMedia("(hover: hover)").matches) { M.on("mousemove", e => { ev = e.point; if (!queued) { queued = true; requestAnimationFrame(look); } }); M.on("mouseout", () => { ev = null; look(); V.over(null); }); }
  M.on("click", e => { const i = V.under(e.point); if (i != null) { mark(); go(S.lv, I.g[i], { zoom: false }); } });
})().catch(e => { console.error(e); fail(); });
window.usMap = { S, D, V, go, ranking, compare, at, find, setLevel };

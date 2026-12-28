// Data for the national map. Nothing is read until it's needed, and nothing is read twice:
//   catalog.json              levels, states and statistics (first load)
//   <level>/index.json        names, centers and extents (when a level is opened or searched)
//   <level>/<statistic>.bin   one number per place (when a level is colored or ranked by it)
//   <level>/rows/<ST>.json    everything about one state's places (when a place is opened)
//   members/<ST>.json         who holds each seat (when a place is opened)
const kept = new Map(), D = new URL("data/", import.meta.url);
const once = (k, f) => { if (!kept.has(k)) kept.set(k, f().catch(e => { kept.delete(k); throw e; })); return kept.get(k); };
const read = async (p, how) => { const r = await fetch(new URL(p, D)); if (!r.ok) throw new Error(`${p}: ${r.status}`); return r[how](); };
export const json = p => once(p, () => read(p, "json"));
export let cat = null, stat = {};
export const load = async () => { cat = await json("catalog.json"); stat = Object.fromEntries(cat.stats.map(s => [s.id, s])); return cat; };
export const level = id => cat.levels.find(l => l.id === id);
export const index = lv => once(`i ${lv}`, async () => { const I = await json(`${lv}/index.json`); I.row = new Map(I.g.map((g, i) => [g, i])); I.fresh = new Set(I.new || []); return I; });
export const column = (lv, id) => once(`c ${lv} ${id}`, async () => new Float32Array(await read(`${lv}/${id}.bin`, "arrayBuffer")));
export const abbr = g => cat.states[g.slice(0, 2)][0], state = g => cat.states[g.slice(0, 2)][1];
export const rows = (lv, g) => json(`${lv}/rows/${abbr(g)}.json`), members = g => json(`members/${abbr(g)}.json`);
export const has = (lv, id) => stat[id]?.in.includes(lv);
// row numbers from highest to lowest, places without a figure left out
export const order = (lv, id) => once(`o ${lv} ${id}`, async () => { const v = await column(lv, id), o = []; for (let i = 0; i < v.length; i++) if (v[i] === v[i]) o.push(i); return Uint32Array.from(o).sort((a, b) => v[b] - v[a]); });

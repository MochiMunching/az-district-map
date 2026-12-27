// The map itself. Shapes come as vector tiles, so only what's on screen is read, and the graphics card draws them.
// Color is a small class number set on each shape: a new statistic changes the numbers, a new theme changes the palette, and the shapes stay put.
import * as gl from "./lib/maplibre-gl.mjs";
const KEEP = 3;   // levels held in memory besides the state lines
gl.addProtocol("pmtiles", new pmtiles.Protocol().tile);
const tiles = lv => "pmtiles://" + new URL(`tiles/${lv}.pmtiles`, import.meta.url).href;
export const HOME = { us: [[-125, 24.3], [-66.7, 49.6]], ak: [[-180, 51], [-129.5, 71.6]], hi: [[-160.6, 18.7], [-154.6, 22.4]] };
export let map; let cls = {}, open = [], cur = null, hover = null, picked = -1, C = null;
const id = f => f?.id;

export function start(el, colors, bounds) {
  C = colors();
  map = new gl.Map({ container: el, bounds: bounds || HOME.us, fitBoundsOptions: { padding: 12 }, minZoom: 1.6, maxZoom: 15, dragRotate: false, pitchWithRotate: false, touchPitch: false, fadeDuration: 0, maxTileCacheZoomLevels: 3, pixelRatio: Math.min(devicePixelRatio, 2), canvasContextAttributes: { antialias: false }, attributionControl: { compact: true, customAttribution: "Outlines: U.S. Census Bureau" },
    style: { version: 8, sources: { st: { type: "vector", url: tiles("st") }, names: { type: "geojson", data: { type: "FeatureCollection", features: [] }, buffer: 0, tolerance: 0, maxzoom: 10 } },
      layers: [{ id: "bg", type: "background", paint: { "background-color": C.sea } },
        { id: "stl", type: "line", source: "st", "source-layer": "a", paint: { "line-color": C.state, "line-width": ["interpolate", ["linear"], ["zoom"], 3, .7, 8, 2] } },
        { id: "names", type: "symbol", source: "names", layout: { "text-field": ["get", "n"], "text-font": ["Public Sans", "sans-serif"], "text-size": 12, "symbol-sort-key": ["get", "o"], "text-padding": 4 }, paint: { "text-color": C.ink, "text-halo-color": C.bg, "text-halo-width": 1.4 } }] } });
  map.touchZoomRotate.disableRotation(); map.addControl(new gl.NavigationControl({ showCompass: false }), "top-left");
  return new Promise(r => map.once("load", () => { if (innerWidth <= 900) el.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show"); r(); }));
}
const fill = () => ["match", ["feature-state", "c"], ...C.ramp.flatMap((c, i) => [i, c]), C.none];
const edge = () => ["case", ["boolean", ["feature-state", "h"], false], C.ink, C.line];
const wide = lv => { const w = lv === "st" ? .8 : lv === "co" || lv === "cd" ? .25 : .15, on = ["case", ["boolean", ["feature-state", "h"], false], 2]; return ["interpolate", ["linear"], ["zoom"], 3, [...on, w], 7, [...on, .7], 11, [...on, 1.4]]; };

// put a level on the map, and drop the ones not looked at lately
export function show(lv) {
  if (cur && cur !== lv) for (const l of ["f-", "l-"]) map.setLayoutProperty(l + cur, "visibility", "none");
  if (!map.getSource(lv)) map.addSource(lv, { type: "vector", url: tiles(lv) });
  if (!map.getLayer("f-" + lv)) {
    map.addLayer({ id: "f-" + lv, type: "fill", source: lv, "source-layer": "a", paint: { "fill-color": fill(), "fill-antialias": false } }, "stl");
    map.addLayer({ id: "l-" + lv, type: "line", source: lv, "source-layer": "a", paint: { "line-color": edge(), "line-width": wide(lv) } }, "stl");
  } else for (const l of ["f-", "l-"]) map.setLayoutProperty(l + lv, "visibility", "visible");
  if (cur !== lv) { if (map.getLayer("pick")) map.removeLayer("pick"); map.addLayer({ id: "pick", type: "line", source: lv, "source-layer": "a", filter: ["==", ["id"], -1], layout: { "line-join": "round" }, paint: { "line-color": C.pick, "line-width": 3 } }, "names"); }   // the chosen place is drawn over its neighbors
  cur = lv; open = [lv, ...open.filter(x => x !== lv)];
  for (const old of open.splice(KEEP)) { map.removeLayer("f-" + old); map.removeLayer("l-" + old); if (old !== "st") map.removeSource(old); else map.removeFeatureState({ source: "st", sourceLayer: "a" }); delete cls[old]; }
}
// classes: one small number per place, 255 where there's no figure. Only shapes whose number changed are touched.
export function paint(lv, k) {
  const was = cls[lv];
  for (let i = 0; i < k.length; i++) if (!was || was[i] !== k[i]) map.setFeatureState({ source: lv, sourceLayer: "a", id: i }, { c: k[i] === 255 ? null : k[i] });
  cls[lv] = k;
}
export function theme(colors) {
  C = colors(); map.setPaintProperty("bg", "background-color", C.sea); map.setPaintProperty("stl", "line-color", C.state); map.setPaintProperty("names", "text-color", C.ink); map.setPaintProperty("names", "text-halo-color", C.bg);
  if (map.getLayer("pick")) map.setPaintProperty("pick", "line-color", C.pick);
  for (const lv of open) { map.setPaintProperty("f-" + lv, "fill-color", fill()); map.setPaintProperty("l-" + lv, "line-color", edge()); }
}
const flag = (at, k, on) => at && map.getSource(at[0]) && map.setFeatureState({ source: at[0], sourceLayer: "a", id: at[1] }, { [k]: on });
export function pick(lv, i) { const to = i ?? -1; if (to !== picked || lv) { picked = to; if (map.getLayer("pick")) map.setFilter("pick", ["==", ["id"], to]); } }
export function names(F, z) { map.setLayerZoomRange("names", z, 24); map.getSource("names").setData({ type: "FeatureCollection", features: F }); }
export function over(at) { if (at?.[0] === hover?.[0] && at?.[1] === hover?.[1]) return; flag(hover, "h", false); hover = at; flag(hover, "h", true); }
export const under = p => cur && map.getLayer("f-" + cur) ? id(map.queryRenderedFeatures(p, { layers: ["f-" + cur] })[0]) : undefined;
export function fit(box, o = {}) { map.fitBounds([[box[0], box[1]], [box[2], box[3]]], { padding: 40, maxZoom: 11, duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 700, ...o }); }

// which place of every level covers a point: the levels are drawn invisibly for a moment, so only the tiles around the point are read
export async function covering(lngLat, levels) {
  map.jumpTo({ center: lngLat, zoom: Math.max(map.getZoom(), 10.5) }); const added = [];
  for (const lv of levels) { if (!map.getSource(lv)) { map.addSource(lv, { type: "vector", url: tiles(lv) }); added.push(lv); } map.addLayer({ id: "q-" + lv, type: "fill", source: lv, "source-layer": "a", paint: { "fill-opacity": 0 } }); }
  await new Promise(r => { const t = setTimeout(r, 9000); map.once("idle", () => { clearTimeout(t); r(); }); }); const p = map.project(lngLat), out = {};
  for (const lv of levels) { const f = map.queryRenderedFeatures(p, { layers: ["q-" + lv] })[0]; if (f) out[lv] = id(f); map.removeLayer("q-" + lv); } for (const lv of added) map.removeSource(lv);
  return out;
}
export const Marker = gl.Marker;

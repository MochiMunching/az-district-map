"""Checks before anything is saved: the figures add up, and the files stay small enough for phones."""
import json, struct, sys
from common import *
from pmtiles.reader import MmapSource, Reader, all_tiles
D = OUT; bad = 0
def ok(c, *m):
    global bad; bad += not c; print("ok  " if c else "BAD ", *m)
C = json.load(open(D / "catalog.json")); I = {l["id"]: json.load(open(D / l["id"] / "index.json")) for l in C["levels"]}; col = lambda lv, i: struct.unpack(f"<{len(I[lv]['g'])}f", (D / lv / f"{i}.bin").read_bytes()); us = C["us"]
for lv, n in (("st", (51, 51)), ("cd", (436, 436)), ("co", (3144, 3144)), ("upper", (1935, 1960)), ("lower", (4780, 4880)), ("city", (9500, 11500))): ok(n[0] <= len(I[lv]["g"]) <= n[1], lv, len(I[lv]["g"]), "places"); ok(I[lv]["g"] == sorted(set(I[lv]["g"])), lv, "rows in order, no repeats")
for lv in ("st", "co", "cd"): t = sum(v for v in col(lv, "population") if v == v); ok(abs(t / us["population"] - 1) < .001, lv, "population adds up", round(t), us["population"])
for lv in ("upper", "lower"):
    p = col(lv, "population"); ok(all(v == v and v > 0 for v in p), lv, "every district has people", min(p))
ok(120e6 < sum(C["votes"]) < 170e6 and abs(us["margin_pres24"] + 1.5) < .15, "2024 vote", C["votes"], us["margin_pres24"])
s = C["seats"]; ok(sum(s["Governors"].values()) == 50, "governors", s["Governors"]); ok(98 <= sum(s["U.S. senators"].values()) <= 100, "senators", s["U.S. senators"]); print("    ", s)
# speed limits: sizes before the web server compresses them
KB = lambda p: p.stat().st_size / 1024
for l in C["levels"]:
    lv = l["id"]; big = {}
    with open(D.parent / f"tiles/{lv}.pmtiles", "rb") as f:
        for (z, x, y), d in all_tiles(MmapSource(f)): big[z] = max(big.get(z, 0), len(d) / 1024)
    ok(max(big.values()) < 420, lv, "largest tile by zoom, KB", {z: round(v) for z, v in sorted(big.items())}); ok(max(KB(p) for p in (D / lv).glob("*.bin")) < 64, lv, "statistic files"); ok(KB(D / lv / "index.json") < 1100, lv, "names", round(KB(D / lv / "index.json")), "KB"); m = max((D / lv / "rows").glob("*.json"), key=KB); ok(KB(m) < 700, lv, "largest state file", m.name, round(KB(m)), "KB")
ok(KB(D / "catalog.json") < 40, "catalog", round(KB(D / "catalog.json")), "KB"); print("problems:", bad); sys.exit(bool(bad))

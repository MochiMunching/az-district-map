"""List every data file with its size, for the app's offline pack. Writes data/files.json: {"files": [{"f": path, "kb": size}]}."""
import json, os, re

def main():
    out = []
    for root, _, names in os.walk("data"):
        for n in sorted(names):
            if not n.endswith(".json") or n in ("files.json", "changelog_state.json"): continue
            p = os.path.join(root, n); row = {"f": os.path.relpath(p, "data").replace(os.sep, "/"), "kb": round(os.path.getsize(p) / 1024)}
            try:   # the file's own "updated" date, where it has one
                d = json.load(open(p, encoding="utf-8"))
                u = next((str(d.get(k))[:10] for k in ("updated", "checked", "retrieved", "as_of", "generated") if isinstance(d, dict) and d.get(k)), None)
                if not u and isinstance(d, dict) and isinstance(d.get("meta"), dict): u = next((str(v.get("retrieved"))[:10] for v in d["meta"].values() if isinstance(v, dict) and v.get("retrieved")), None)
                if u and re.match(r"\d{4}-\d{2}-\d{2}", u): row["u"] = u
            except Exception: pass
            out.append(row)
    json.dump({"files": sorted(out, key=lambda x: x["f"])}, open("data/files.json", "w"), separators=(",", ":"))
    print(len(out), "files,", sum(x["kb"] for x in out) // 1024, "MB")

if __name__ == "__main__":
    main()

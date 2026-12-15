"""List every data file with its size, for the app's offline pack. Writes data/files.json: {"files": [{"f": path, "kb": size}]}."""
import json, os

def main():
    out = []
    for root, _, names in os.walk("data"):
        for n in sorted(names):
            if not n.endswith(".json") or n == "files.json": continue
            p = os.path.join(root, n); out.append({"f": os.path.relpath(p, "data").replace(os.sep, "/"), "kb": round(os.path.getsize(p) / 1024)})
    json.dump({"files": sorted(out, key=lambda x: x["f"])}, open("data/files.json", "w"), separators=(",", ":"))
    print(len(out), "files,", sum(x["kb"] for x in out) // 1024, "MB")

if __name__ == "__main__":
    main()

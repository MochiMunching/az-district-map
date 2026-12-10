"""Checks the official websites in data/localgov.json and reports any that no longer answer.
Run by the hearings workflow once a week; it only prints a report and never edits the file."""
import json, sys
from pathlib import Path
import requests
D = json.loads((Path(__file__).resolve().parent.parent / "data" / "localgov.json").read_text())
bad = []
for kind in ("cities", "counties"):
    for name, v in D[kind].items():
        u = v.get("website")
        if not u:
            continue
        try:
            r = requests.get(u, timeout=30, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
            if r.status_code >= 400: bad.append(f"{name}: HTTP {r.status_code} {u}")
            elif r.url.split("/")[2] != u.split("/")[2]: print(f"moved  {name}: {u} -> {r.url}")
        except requests.RequestException as e:
            bad.append(f"{name}: {type(e).__name__} {u}")
print("\n".join(bad) or "All websites answered.")

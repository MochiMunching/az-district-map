import sys, re, json, requests
sys.path.insert(0, "scripts")
import registration as R
html = requests.get(R.PAGE, headers=R.UA, timeout=60).text
links = sorted(set(re.findall(r'https?://apps\.azsos\.gov/election/VoterReg/\d{4}/[^"\'<> ]+?\.(?:csv|xlsx|pdf)', html, re.I)) | {"https://apps.azsos.gov" + x for x in re.findall(r'"(/election/VoterReg/\d{4}/[^"]+?\.(?:csv|xlsx|pdf))"', html, re.I)})
out = {"links": [l for l in links if re.search(r"/(2021|2022|2023|2024)/", l)]}
for l in out["links"]:
    if l.endswith(".csv") and re.search(r"(?i)(oct|nov|general)", l):
        try:
            t = requests.get(l, headers=R.UA, timeout=60).content.decode("utf-8-sig", "replace")
            a, o = R.parse(t); out[l] = {"as_of": a, "n": {k: len(v) for k, v in o.items() if isinstance(v, dict)}, "state": o.get("state"), "head": t[:600]}
        except Exception as e: out[l] = repr(e)
json.dump(out, open("probe/out.json", "w"), indent=1)

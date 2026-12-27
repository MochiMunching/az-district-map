"""Shared helpers: downloads with a cache, point-in-polygon weights, small formatting."""
import io, os, re, subprocess, time, zipfile
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path(os.environ.get("STATES_CACHE", "/tmp/states-cache")); CACHE.mkdir(parents=True, exist_ok=True)
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (az-district-map; github.com/MochiMunching/az-district-map)"


def get(url, tries=4, **kw):
    for i in range(tries):
        try:
            r = S.get(url, timeout=180, **kw)
            if r.status_code == 200: return r
            err = f"HTTP {r.status_code}"
            if r.status_code in (401, 403, 404): break
        except requests.RequestException as e: err = str(e)
        time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {err}")


def cached(url, name=None):
    p = CACHE / (name or re.sub(r"[^\w.-]+", "_", url)[-150:])
    if not p.exists():
        r = get(url, stream=True)
        with open(str(p) + ".part", "wb") as f:
            for c in r.iter_content(1 << 20): f.write(c)
        os.replace(str(p) + ".part", p)
    return p


def unzip(url):
    p = cached(url); d = p.with_suffix("")
    if not d.exists():
        with zipfile.ZipFile(p) as z: z.extractall(d)
    return next(d.glob("*.shp"))


def openelections(st, paths):
    """A sparse checkout of openelections-data-XX with only the folders needed."""
    d = CACHE / f"oe-{st}"
    if not d.exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", f"https://github.com/openelections/openelections-data-{st}", str(d)], check=True)
    subprocess.run(["git", "-C", str(d), "checkout", "-q", "HEAD", "--", *paths], check=True)
    return d


num = lambda s: int(float(re.sub(r"[^\d.-]", "", str(s)) or 0)) if s not in (None, "") else 0

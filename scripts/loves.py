"""Collect 😂 ❤️ 🔥 counts from the Abacus counter API into loves.json (for the 'Most loved' view)."""
import json, os, time, urllib.error, urllib.request

ROOT = os.path.join(os.path.dirname(__file__), "..")
NS, API = "friends-gallery-am", "https://abacus.jasoncameron.dev"  # must match index.html


def count(key, retry=True):
    try:
        with urllib.request.urlopen(f"{API}/get/{NS}/{key}", timeout=20) as r:
            return json.load(r).get("value", 0)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # nobody reacted yet
            return 0
        if e.code == 429 and retry:  # rate limited: wait out the 10 s window once
            time.sleep(11)
            return count(key, False)
        raise


def main():
    items = json.load(open(os.path.join(ROOT, "photos.json")))["items"]
    out_path = os.path.join(ROOT, "loves.json")
    old = json.load(open(out_path)) if os.path.exists(out_path) else {}
    out = {}
    for p in items:
        try:
            c = [count(f"{p['id']}_{i}") for i in range(3)]
        except Exception as e:  # API hiccup: keep the last known counts
            print("skip", p["name"], e)
            c = old.get(p["id"], [0, 0, 0])
        if any(c):
            out[p["id"]] = c
        time.sleep(1.6)  # ~19 requests / 10 s, safely under the 30 / 10 s limit
    json.dump(out, open(out_path, "w"))
    print(f"{len(out)} items with reactions")


if __name__ == "__main__":
    main()

"""Collect 😂 ❤️ 🔥 counts from the Abacus counter API into loves.json (for the 'Most loved' view)."""
import json, os, time, urllib.error, urllib.request

ROOT = os.path.join(os.path.dirname(__file__), "..")
NS, API = "friends-gallery-am", "https://abacus.jasoncameron.dev"  # must match index.html


def count(key):
    try:
        with urllib.request.urlopen(f"{API}/get/{NS}/{key}", timeout=20) as r:
            return json.load(r).get("value", 0)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # nobody reacted yet
            return 0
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
        time.sleep(1.1)  # 3 calls per ~1.1s stays under 30 requests / 10s
    json.dump(out, open(out_path, "w"))
    print(f"{len(out)} items with reactions")


if __name__ == "__main__":
    main()

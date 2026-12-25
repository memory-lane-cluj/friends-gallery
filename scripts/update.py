"""Refresh photos.json from the public Google Drive folder.

Runs in GitHub Actions. Lists the folder (Drive API if GOOGLE_API_KEY is set,
otherwise the public embedded folder view), reads each NEW photo's taken-date
and size from its EXIF header, and keeps already-known items cached.
"""
import io, json, os, re, sys, urllib.parse, urllib.request
from html import unescape

FOLDER = "1uy8_jL7iXoFoKtyEumdJhEPcxWlpHP3g"
OUT = os.path.join(os.path.dirname(__file__), "..", "photos.json")
IMG = {"jpg", "jpeg", "png", "heic", "heif", "webp", "gif"}
VID = {"mp4", "mov", "m4v", "3gp", "webm", "avi", "mkv"}


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def kind(name):
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return "image" if ext in IMG else "video" if ext in VID else None


def list_api(key, folder=FOLDER, hint=""):
    items, token = [], ""
    while True:
        q = urllib.parse.quote(f"'{folder}' in parents and trashed=false")
        f = "nextPageToken,files(id,name,mimeType,imageMediaMetadata(time,width,height,rotation),videoMediaMetadata(width,height))"
        data = json.loads(get(f"https://www.googleapis.com/drive/v3/files?q={q}&fields={f}&pageSize=1000&key={key}&pageToken={token}"))
        for x in data["files"]:
            if x["mimeType"] == "application/vnd.google-apps.folder":
                items += list_api(key, x["id"], x["name"])
            else:
                items.append({**x, "hint": hint})
        token = data.get("nextPageToken")
        if not token:
            return items


def parse_embedded(html):
    # Each entry: id="entry-<ID>"><a href="...">...class="flip-entry-title">NAME<
    return [{"id": i, "name": unescape(n), "folder": "/folders/" in h} for i, h, n in
            re.findall(r'id="entry-([\w-]+)".*?href="([^"]*)".*?class="flip-entry-title">([^<]*)<', html, re.S)]


def list_public(folder=FOLDER, hint=""):
    # shortcut: embedded view may cap very large folders, set GOOGLE_API_KEY secret if items go missing
    out = []
    for x in parse_embedded(get(f"https://drive.google.com/embeddedfolderview?id={folder}").decode("utf-8", "replace")):
        out += list_public(x["id"], x["name"]) if x["folder"] else [{**x, "hint": hint}]
    return out


def date_from_folder(name):
    # subfolder named "2010", "2010-07" or "2010 Summer trip" dates its undated photos
    m = re.match(r"\s*((?:19|20)\d\d)(?:[-_. ](\d\d))?", name or "")
    return m and f"{m[1]}-{m[2] or '01'}-01T00:00:00"


def date_from_name(name):
    m = re.search(r"(20\d\d|19\d\d)[-_.]?(\d\d)[-_.]?(\d\d)", name)
    if m and 1 <= int(m[2]) <= 12 and 1 <= int(m[3]) <= 31:
        return f"{m[1]}-{m[2]}-{m[3]}T12:00:00"
    return None


def exif_info(fid):
    from PIL import Image  # header only: EXIF sits in the first bytes of a JPEG
    raw = get(f"https://drive.usercontent.google.com/download?id={fid}&export=download", {"Range": "bytes=0-262143"})
    im = Image.open(io.BytesIO(raw))
    w, h = im.size
    ex = im.getexif()
    sub = ex.get_ifd(0x8769)
    taken = sub.get(36867) or sub.get(36868) or ex.get(306)
    if ex.get(274) in (5, 6, 7, 8):
        w, h = h, w
    if taken:
        taken = taken.strip().replace(":", "-", 2).replace(" ", "T")
    return taken, w, h


def main():
    old = {}
    if os.path.exists(OUT):
        old = {p["id"]: p for p in json.load(open(OUT))["items"]}
    key = os.environ.get("GOOGLE_API_KEY")
    files = list_api(key) if key else list_public()
    items = []
    for f in files:
        t = kind(f["name"])
        if not t:
            continue
        o = old.get(f["id"])
        if o and o.get("src") == "exif":
            items.append(o)
            continue
        if o:  # no EXIF before, so only the name/folder date can change
            d = date_from_name(f["name"]) or date_from_folder(f["hint"]) or ""
            items.append({**o, "date": d, "src": "name" if d else ""})
            continue
        meta = f.get("imageMediaMetadata") or f.get("videoMediaMetadata") or {}
        taken, w, h = meta.get("time"), meta.get("width"), meta.get("height")
        if taken:
            taken = taken.replace(":", "-", 2).replace(" ", "T")
        if meta.get("rotation") in (1, 3) and w:
            w, h = h, w
        if t == "image" and not (taken and w):
            try:
                taken, w, h = exif_info(f["id"])
            except Exception as e:  # unreadable header: fall back to name/first-seen date
                print("no exif:", f["name"], e, file=sys.stderr)
        d = taken or date_from_name(f["name"]) or date_from_folder(f["hint"]) or ""
        items.append({"id": f["id"], "name": f["name"], "type": t, "date": d,
                      "src": "exif" if taken else "name" if d else "",
                      "w": w or 16, "h": h or (9 if t == "video" else 12)})
    if not files and old:
        sys.exit("folder listing came back empty, keeping the old photos.json")
    items.sort(key=lambda p: (not p["date"], p["date"], p["name"]))  # undated last
    json.dump({"folder": FOLDER, "items": items}, open(OUT, "w"), indent=1)
    print(f"{len(items)} items ({len(items) - len(set(old) & {i['id'] for i in items})} new)")


def selftest():
    html = ('<div class="flip-entry" id="entry-AbC_1-x"><a href="https://drive.google.com/file/d/AbC_1-x/view"><div class="flip-entry-title">IMG_20210704_1.jpg</div></a></div>'
            '<div class="flip-entry" id="entry-F1"><a href="https://drive.google.com/drive/folders/F1"><div class="flip-entry-title">2010 Party</div></a></div>')
    assert parse_embedded(html) == [{"id": "AbC_1-x", "name": "IMG_20210704_1.jpg", "folder": False},
                                    {"id": "F1", "name": "2010 Party", "folder": True}]
    assert date_from_folder("2010 Party") == "2010-01-01T00:00:00" and date_from_folder("2012-07") == "2012-07-01T00:00:00"
    assert not date_from_folder("") and not date_from_folder("Party")
    assert date_from_name("VID_20190312_101010.mp4") == "2019-03-12T12:00:00"
    assert date_from_name("DSC03299.JPG") is None
    assert kind("a.MOV") == "video" and kind("a.JPG") == "image" and kind("notes.txt") is None
    print("selftest ok")


if __name__ == "__main__":
    selftest() if "--test" in sys.argv else main()

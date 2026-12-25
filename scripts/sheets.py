# Temporary: numbered contact sheets of every item, used once to sort them into categories.
import io, json, urllib.request
from PIL import Image, ImageDraw
items = json.load(open("photos.json"))["items"]
T, C, N = 240, 6, 30
for s in range(0, len(items), N):
    chunk = items[s:s + N]
    sheet = Image.new("RGB", (C * T, ((len(chunk) + C - 1) // C) * T), "#222")
    d = ImageDraw.Draw(sheet)
    for k, p in enumerate(chunk):
        x, y = (k % C) * T, (k // C) * T
        try:
            req = urllib.request.Request(f"https://lh3.googleusercontent.com/d/{p['id']}=w{T * 2}", headers={"User-Agent": "Mozilla/5.0"})
            im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=60).read())).convert("RGB")
            im.thumbnail((T - 6, T - 6)); sheet.paste(im, (x + 3 + (T - 6 - im.width) // 2, y + 3 + (T - 6 - im.height) // 2))
        except Exception:
            d.text((x + 10, y + 110), "no thumb", fill="white")
        d.rectangle((x + 3, y + 3, x + 58, y + 24), fill="black")
        d.text((x + 8, y + 7), f"{s + k}{' V' if p['type'] == 'video' else ''}", fill="yellow")
    sheet.save(f"sheet_{s // N:02d}.jpg", quality=82)

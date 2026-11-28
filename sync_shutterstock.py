import os
import json
import time
import urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from PIL import Image, ImageOps

PORTFOLIO_URL = "https://shutterstock.com"
SITE_URL = "https://github.io"

PINS_PER_DAY = 5
FRAME_BOX = (250, 220, 500, 650)
DB_FILE = "posted.json"

os.makedirs("mockups", exist_ok=True)
os.makedirs("go", exist_ok=True)
posted = json.load(open(DB_FILE)) if os.path.exists(DB_FILE) else {}

headers = {"User-Agent": "Mozilla/5.0"}
found_items = []

for page in range(1, 5):
    url = f"{PORTFOLIO_URL}?page={page}"
    req = urllib.request.Request(url, headers=headers)
    try:
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
    except Exception:
        break

    soup = BeautifulSoup(html, "html.parser")
    links = soup.select("a[href*='/image-']")
    if not links:
        break

    for a in links:
        href = "https://shutterstock.com" + a["href"].split("?")
        img = a.find("img")
        if img and img.get("src") and href not in posted:
            title = img.get("alt") or "Wall Art Design"
            found_items.append((href, img["src"], title))

room_bg = Image.open("room.jpg").convert("RGBA")
added_today = 0

for href, img_src, title in found_items:
    if added_today >= PINS_PER_DAY:
        break

    asset_id = href.split("-")[-1]
    out_path = f"mockups/ss_{asset_id}.jpg"
    go_path = f"go/{asset_id}.html"

    try:
        req = urllib.request.Request(img_src, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            art = Image.open(resp).convert("RGBA")

        canvas = room_bg.copy()
        art_fitted = ImageOps.contain(art, (FRAME_BOX, FRAME_BOX), Image.Resampling.LANCZOS)
        framed = ImageOps.expand(art_fitted, border=14, fill="#4A3520")

        paste_x = FRAME_BOX + (FRAME_BOX - framed.width) // 2
        paste_y = FRAME_BOX + (FRAME_BOX - framed.height) // 2
        canvas.paste(framed, (paste_x, paste_y), framed)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92)

        with open(go_path, "w", encoding="utf-8") as gf:
            gf.write(f"""<!DOCTYPE html><html><head>
<meta http-equiv="refresh" content="0; url={href}">
<script>window.location.replace("{href}");</script>
<title>{title[:90]}</title></head>
<body><p>Opening design on Shutterstock... <a href="{href}">Click here</a>.</p></body></html>""")

        posted[href] = {
            "title": title[:95],
            "mockup": f"{SITE_URL}/{out_path}",
            "pin_link": f"{SITE_URL}/{go_path}",
            "date": datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
        }
        added_today += 1
        time.sleep(1)
    except Exception:
        continue

json.dump(posted, open(DB_FILE, "w"), indent=2)

rss_items = []
for href, data in list(posted.items())[-50:]:
    rss_items.append(f"""
    <item>
      <title>{data['title']}</title>
      <link>{data['pin_link']}</link>
      <description>{data['title']} - Available for download & print licensing on Shutterstock.</description>
      <enclosure url="{data['mockup']}" type="image/jpeg" />
      <guid isPermaLink="false">{data['mockup']}</guid>
      <pubDate>{data['date']}</pubDate>
    </item>""")

with open("rss.xml", "w", encoding="utf-8") as f:
    f.write(f"""<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0"><channel>
  <title>Shutterstock Art Portfolio</title>
  <link>{SITE_URL}</link>
  <description>Curated Wall Art & Illustrations</description>
  {''.join(rss_items)}
</channel></rss>""")

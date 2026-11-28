import os
import json
import time
import urllib.request
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright
from PIL import Image, ImageOps

PORTFOLIO_URL = "https://shutterstock.com"
SITE_URL = "https://github.io"

PINS_PER_DAY = 2
FRAME_BOX = (250, 220, 500, 650)
DB_FILE = "posted.json"

os.makedirs("mockups", exist_ok=True)
os.makedirs("go", exist_ok=True)
posted = json.load(open(DB_FILE)) if os.path.exists(DB_FILE) else {}

found_items = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    for page_num in range(1, 5):
        url = f"{PORTFOLIO_URL}?page={page_num}"
        page.goto(url, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(3000)

        links = page.query_selector_all("a[href*='/image-']")
        if not links:
            break

        for a in links:
            raw_href = a.get_attribute("href")
            if not raw_href:
                continue
            href = "https://shutterstock.com" + raw_href.split("?")[0]
            img = a.query_selector("img")
            if img:
                img_src = img.get_attribute("src")
                title = img.get_attribute("alt") or "Wall Art Design"
                if img_src and href not in posted:
                    found_items.append((href, img_src, title))

        if len(found_items) >= PINS_PER_DAY:
            break

    browser.close()

print(f"Found {len(found_items)} new designs.")

room_bg = Image.open("room.jpg.png").convert("RGBA")
added_today = 0
headers = {"User-Agent": "Mozilla/5.0"}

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
        art_fitted = ImageOps.contain(art, (FRAME_BOX[2], FRAME_BOX[3]), Image.Resampling.LANCZOS)
        framed = ImageOps.expand(art_fitted, border=14, fill="#4A3520")

        paste_x = FRAME_BOX[0] + (FRAME_BOX[2] - framed.width) // 2
        paste_y = FRAME_BOX[1] + (FRAME_BOX[3] - framed.height) // 2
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
    except Exception as e:
        print(f"Error on {href}: {e}")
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

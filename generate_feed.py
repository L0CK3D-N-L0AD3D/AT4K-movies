import os
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

OMDB_KEY = os.environ.get("OMDB_API_KEY", "").strip()
MDBLIST_KEY = os.environ.get("MDBLIST_API_KEY", "").strip()
MDBLIST_JSON_URL = "https://mdblist.com/lists/sood.dev.007/top-90-movies/json"

raw_data = requests.get(MDBLIST_JSON_URL, timeout=20).json()
if isinstance(raw_data, list):
    items = raw_data[:30]
elif isinstance(raw_data, dict):
    items = next((v for v in raw_data.values() if isinstance(v, list)), [])[:30]
else:
    items = []

if items and isinstance(items[0], dict):
    print("Sample list entry:", str(items[0])[:300])

rss = ET.Element("rss", version="2.0", **{"xmlns:media": "http://search.yahoo.com/mrss/"})
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = "Top 90%+ Movies (RT & IMDb)"
ET.SubElement(channel, "link").text = "https://mdblist.com/lists/sood.dev.007/top-90-movies"
ET.SubElement(channel, "description").text = "Top 90%+ rated movies with Rotten Tomatoes, IMDb ratings, and posters"


def clean_val(val):
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s.upper() in ("N/A", "NONE", "NULL"):
        return None
    return s


for idx, entry in enumerate(items):
    if not isinstance(entry, dict):
        continue
    imdb_id = clean_val(entry.get("imdb_id") or entry.get("imdbid"))
    if not imdb_id:
        continue

    omdb = {}
    if OMDB_KEY:
        try:
            o = requests.get(
                "https://www.omdbapi.com/",
                params={"i": imdb_id, "apikey": OMDB_KEY, "plot": "short"},
                timeout=15,
            )
            if o.ok and isinstance(o.json(), dict):
                omdb = o.json()
        except Exception as e:
            print(f"[{idx}] OMDB {imdb_id} EXC: {e}")

    rt_score = None
    if isinstance(omdb.get("Ratings"), list):
        for r_item in omdb["Ratings"]:
            if isinstance(r_item, dict) and "rotten tomatoes" in str(r_item.get("Source", "")).lower():
                rt_score = clean_val(r_item.get("Value"))
                break

    if not rt_score:
        for k in ("tomatoes", "tomato_meter", "rt_score", "rating"):
            rt_score = clean_val(entry.get(k))
            if rt_score:
                if not rt_score.endswith("%"):
                    rt_score = f"{rt_score}%"
                break

    rt_display = rt_score or "N/A"
    imdb_display = (
        clean_val(omdb.get("imdbRating"))
        or clean_val(entry.get("imdb_rating") or entry.get("imdbrating") or entry.get("score"))
        or "N/A"
    )

    title = clean_val(omdb.get("Title")) or clean_val(entry.get("title")) or "Untitled"
    year = clean_val(omdb.get("Year")) or clean_val(entry.get("release_year") or entry.get("year")) or ""
    poster = clean_val(omdb.get("Poster")) or clean_val(entry.get("poster"))
    plot = clean_val(omdb.get("Plot")) or clean_val(entry.get("description")) or ""

    year_part = f" ({year})" if year else ""
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"{title}{year_part} • 🍅 {rt_display} | ⭐ {imdb_display}"
    ET.SubElement(item, "description").text = plot
    ET.SubElement(item, "link").text = f"https://www.imdb.com/title/{imdb_id}/"
    ET.SubElement(item, "guid", isPermaLink="false").text = imdb_id
    ET.SubElement(item, "pubDate").text = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000"
    )
    if poster:
        ET.SubElement(item, "enclosure", url=poster, type="image/jpeg")
        ET.SubElement(item, "media:content", url=poster, medium="image")

tree = ET.ElementTree(rss)
ET.indent(tree, space="  ")
tree.write("feed.xml", encoding="utf-8", xml_declaration=True)
print("Wrote feed.xml")

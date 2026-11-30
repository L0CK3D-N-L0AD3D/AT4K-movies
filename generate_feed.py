import os
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

OMDB_KEY = os.environ.get("OMDB_API_KEY", "").strip()
MDBLIST_KEY = os.environ.get("MDBLIST_API_KEY", "").strip()
MDBLIST_JSON_URL = "https://mdblist.com/lists/sood.dev.007/top-90-movies/json"

raw_data = requests.get(MDBLIST_JSON_URL, timeout=20).json()
if isinstance(raw_data, list):
    items = raw_data[:25]
elif isinstance(raw_data, dict):
    items = next((v for v in raw_data.values() if isinstance(v, list)), [])[:25]
else:
    items = []

rss = ET.Element("rss", version="2.0", **{"xmlns:media": "http://search.yahoo.com/mrss/"})
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = "Top 90%+ Movies (RT Critics & Audience)"
ET.SubElement(channel, "link").text = "https://mdblist.com/lists/sood.dev.007/top-90-movies"
ET.SubElement(channel, "description").text = "Top 90%+ rated movies with RT Critics, RT Audience, and posters"

for idx, entry in enumerate(items):
    imdb_id = entry.get("imdb_id") or entry.get("imdbid")
    if not imdb_id:
        continue

    mdb = {}
    if MDBLIST_KEY:
        r = requests.get(
            f"https://api.mdblist.com/imdb/{imdb_id}",
            params={"apikey": MDBLIST_KEY},
            timeout=15,
        )
        if idx < 2:
            print(f"MDB {imdb_id} [{r.status_code}]: {r.text[:250]}")
        if r.ok:
            mdb = r.json() if isinstance(r.json(), dict) else {}

    omdb = {}
    if OMDB_KEY:
        o = requests.get(
            "https://www.omdbapi.com/",
            params={"i": imdb_id, "apikey": OMDB_KEY, "plot": "short"},
            timeout=15,
        )
        if idx < 2:
            print(f"OMDb {imdb_id} [{o.status_code}]: {o.text[:250]}")
        if o.ok:
            omdb = o.json() if isinstance(o.json(), dict) else {}

    rt_critic = None
    rt_audience = None
    imdb_score = None

    for item_r in (mdb.get("ratings") or []):
        if not isinstance(item_r, dict):
            continue
        src = str(item_r.get("source") or item_r.get("name") or "").lower()
        val = item_r.get("value")
        if val is None:
            continue
        if "tomato" in src and not rt_critic:
            rt_critic = f"{val}%" if "%" not in str(val) else str(val)
        elif ("popcorn" in src or "audience" in src) and not rt_audience:
            rt_audience = f"{val}%" if "%" not in str(val) else str(val)
        elif src == "imdb" and not imdb_score:
            imdb_score = str(val)

    if not rt_critic:
        for r_omdb in (omdb.get("Ratings") or []):
            if isinstance(r_omdb, dict) and r_omdb.get("Source") == "Rotten Tomatoes":
                rt_critic = r_omdb.get("Value")
                break

    rt_critic_text = rt_critic or "N/A"
    if not imdb_score:
        imdb_score = omdb.get("imdbRating") if omdb.get("imdbRating") not in (None, "", "N/A") else "N/A"

    title = omdb.get("Title") or mdb.get("title") or entry.get("title") or "Untitled"
    year = omdb.get("Year") or mdb.get("year") or entry.get("release_year", "")
    poster = omdb.get("Poster") if omdb.get("Poster") not in (None, "", "N/A") else mdb.get("poster")

    parts = [f"🍅 {rt_critic_text}"]
    if rt_audience:
        parts.append(f"🍿 {rt_audience}")
    parts.append(f"⭐ {imdb_score}")

    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"{title} ({year}) • {' | '.join(parts)}"
    ET.SubElement(item, "description").text = omdb.get("Plot") or mdb.get("description") or ""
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

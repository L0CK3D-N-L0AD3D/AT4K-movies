import os
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

OMDB_KEY = os.environ["OMDB_API_KEY"]
MDBLIST_KEY = os.environ["MDBLIST_API_KEY"]
MDBLIST_JSON_URL = "https://mdblist.com/lists/sood.dev.007/top-90-movies/json"

raw_data = requests.get(MDBLIST_JSON_URL, timeout=20).json()
if isinstance(raw_data, list):
    items = raw_data[:30]
elif isinstance(raw_data, dict):
    items = next((v for v in raw_data.values() if isinstance(v, list)), [])[:30]
else:
    items = []

rss = ET.Element("rss", version="2.0", **{"xmlns:media": "http://search.yahoo.com/mrss/"})
channel = ET.SubElement(rss, "channel")
ET.SubElement(channel, "title").text = "Top 90%+ Movies (RT Critics & Audience)"
ET.SubElement(channel, "link").text = "https://mdblist.com/lists/sood.dev.007/top-90-movies"
ET.SubElement(channel, "description").text = "Top 90%+ rated movies with RT Critics, RT Audience, and posters"

for entry in items:
    imdb_id = entry.get("imdb_id") or entry.get("imdbid")
    if not imdb_id:
        continue

    # 1. Fetch exact RT Critics & Audience scores from MDBList API
    mdb = requests.get(
        f"https://api.mdblist.com/imdb/{imdb_id}",
        params={"apikey": MDBLIST_KEY},
        timeout=15,
    ).json()

    ratings_map = {
        r.get("source"): r.get("value")
        for r in mdb.get("ratings", [])
        if r.get("value") is not None
    }
    rt_critic = f"{ratings_map['tomatoes']}%" if "tomatoes" in ratings_map else None
    rt_audience = f"{ratings_map['popcorn']}%" if "popcorn" in ratings_map else None

    # 2. Fetch poster, plot & fallback RT score from OMDb
    omdb = requests.get(
        "https://www.omdbapi.com/",
        params={"i": imdb_id, "apikey": OMDB_KEY, "plot": "short"},
        timeout=15,
    ).json()

    if not rt_critic:
        omdb_rt = next(
            (r["Value"] for r in omdb.get("Ratings", []) if r["Source"] == "Rotten Tomatoes"),
            None,
        )
        rt_critic = omdb_rt or "N/A"

    title = omdb.get("Title") or mdb.get("title") or entry.get("title")
    year = omdb.get("Year") or mdb.get("year") or entry.get("release_year", "")
    imdb_score = ratings_map.get("imdb") or omdb.get("imdbRating", "N/A")
    poster = omdb.get("Poster") if omdb.get("Poster") not in (None, "N/A") else mdb.get("poster")

    score_parts = [f"🍅 {rt_critic}"]
    if rt_audience:
        score_parts.append(f"🍿 {rt_audience}")
    score_parts.append(f"⭐ {imdb_score}")

    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"{title} ({year}) • {' | '.join(score_parts)}"
    ET.SubElement(item, "description").text = omdb.get("Plot") or mdb.get("description", "")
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

import os
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

OMDB_KEY = os.environ["OMDB_API_KEY"]
MDBLIST_JSON_URL = "https://mdblist.com/lists/sood.dev.007/top-90-movies/json"

raw_data = requests.get(MDBLIST_JSON_URL, timeout=20).json()

# Extract list items regardless of whether MDBList wraps them in an object or array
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
ET.SubElement(channel, "description").text = "Top 90%+ rated movies with OMDb ratings and posters"

for entry in items:
    imdb_id = entry.get("imdb_id") or entry.get("imdbid")
    if not imdb_id:
        continue

    omdb = requests.get(
        "https://www.omdbapi.com/",
        params={"i": imdb_id, "apikey": OMDB_KEY, "plot": "short"},
        timeout=15,
    ).json()

    title = omdb.get("Title") or entry.get("title")
    year = omdb.get("Year") or entry.get("release_year") or entry.get("year", "")
    imdb_score = omdb.get("imdbRating", "N/A")
    rt_critic = next(
        (r["Value"] for r in omdb.get("Ratings", []) if r["Source"] == "Rotten Tomatoes"),
        "N/A",
    )
    poster = omdb.get("Poster") if omdb.get("Poster") not in (None, "N/A") else None

    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"{title} ({year}) • 🍅 {rt_critic} | ⭐ {imdb_score}"
    ET.SubElement(item, "description").text = omdb.get("Plot", "")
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

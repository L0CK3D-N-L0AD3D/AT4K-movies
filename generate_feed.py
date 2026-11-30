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


def parse_rt(val):
    if val is None or val == "":
        return None
    s = str(val).strip()
    if s.upper() in ("N/A", "NONE", "NULL"):
        return None
    return s if s.endswith("%") else f"{s}%"


for idx, entry in enumerate(items):
    imdb_id = entry.get("imdb_id") or entry.get("imdbid")
    if not imdb_id:
        continue

    mdb = {}
    if MDBLIST_KEY:
        try:
            r = requests.get(
                f"https://api.mdblist.com/imdb/{imdb_id}",
                params={"apikey": MDBLIST_KEY},
                timeout=15,
            )
            if idx < 5:
                print(f"[{idx}] MDB {imdb_id} ({r.status_code}): {r.text[:300]}")
            if r.ok:
                data = r.json()
                if isinstance(data, dict):
                    mdb = data
        except Exception as e:
            print(f"[{idx}] MDB {imdb_id} EXC: {e}")

    omdb = {}
    if OMDB_KEY:
        try:
            o = requests.get(
                "https://www.omdbapi.com/",
                params={"i": imdb_id, "apikey": OMDB_KEY, "plot": "short"},
                timeout=15,
            )
            if idx < 5:
                print(f"[{idx}] OMDB {imdb_id} ({o.status_code}): {o.text[:300]}")
            if o.ok:
                odata = o.json()
                if isinstance(odata, dict):
                    omdb = odata
        except Exception as e:
            print(f"[{idx}] OMDB {imdb_id} EXC: {e}")

    rt_critic = None
    rt_audience = None
    imdb_score = None

    # Check ratings array from MDBList
    ratings = mdb.get("ratings")
    if isinstance(ratings, list):
        for r_item in ratings:
            if not isinstance(r_item, dict):
                continue
            source = str(r_item.get("source") or r_item.get("name") or "").lower()
            val = r_item.get("value")
            if val is None:
                continue
            if ("tomato" in source or "rt" == source) and not rt_critic:
                rt_critic = parse_rt(val)
            elif ("popcorn" in source or "audience" in source) and not rt_audience:
                rt_audience = parse_rt(val)
            elif source == "imdb" and not imdb_score:
                imdb_score = str(val)

    # Check top-level fields if MDBList returns flat keys
    if not rt_critic:
        for k in ("tomatoes", "tomatoes_score", "rt_critic", "critic_score"):
            if mdb.get(k) is not None:
                rt_critic = parse_rt(mdb.get(k))
                if rt_critic:
                    break

    if not rt_audience:
        for k in ("popcorn", "popcorn_score", "rt_audience", "audience_score"):
            if mdb.get(k) is not None:
                rt_audience = parse_rt(mdb.get(k))
                if rt_audience:
                    break

    # Fallback to OMDb Ratings list
    if not rt_critic and isinstance(omdb.get("Ratings"), list):
        for r_omdb in omdb["Ratings"]:
            if isinstance(r_omdb, dict) and "rotten tomatoes" in str(r_omdb.get("Source", "")).lower():
                rt_critic = parse_rt(r_omdb.get("Value"))
                break

    rt_critic_final = rt_critic or "N/A"
    if not imdb_score:
        raw_imdb = omdb.get("imdbRating") or mdb.get("imdbrating") or mdb.get("score")
        imdb_score = str(raw_imdb) if raw_imdb not in (None, "", "N/A") else "N/A"

    title = omdb.get("Title") or mdb.get("title") or entry.get("title") or "Untitled"
    year = omdb.get("Year") or mdb.get("year") or entry.get("release_year", "")
    poster = (
        omdb.get("Poster")
        if omdb.get("Poster") not in (None, "", "N/A")
        else (mdb.get("poster") or mdb.get("poster_url"))
    )

    parts = [f"🍅 {rt_critic_final}"]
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
print("Wrote feed.xml")

#!/usr/bin/env python3
"""연합뉴스 RSS 최신기사 8건을 hub/news.json으로 발행 (10분 간격 LaunchAgent)."""
import json, os, subprocess, time, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

os.chdir(os.path.expanduser("~/us-top15-perps"))
subprocess.run(["git", "pull", "-q"])

MEDIA = "{http://search.yahoo.com/mrss/}content"
req = urllib.request.Request(
    "https://www.yna.co.kr/rss/news.xml",
    headers={"User-Agent": "Mozilla/5.0"},
)
root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())

items, seen = [], set()
for it in root.iter("item"):
    title = (it.findtext("title") or "").strip()
    link = (it.findtext("link") or "").strip()
    if not title or not link or title in seen:
        continue
    seen.add(title)
    pub = parsedate_to_datetime(it.findtext("pubDate"))
    thumb = ""
    for m in it.findall(MEDIA):
        if m.get("url"):
            thumb = m.get("url")
            break
    items.append({
        "title": title,
        "link": link,
        "pubDate": pub.isoformat(),
        "description": (it.findtext("description") or "").strip(),
        "thumbnail": thumb,
    })
    if len(items) >= 8:
        break

if len(items) < 4:
    print("too few", len(items))
    raise SystemExit(1)

path = "hub/news.json"
now_ms = int(time.time() * 1000)
try:
    old = json.load(open(path))
except Exception:
    old = {}
# 기사 목록이 같고 파일이 25분 이내면 커밋 생략 (허브 폴백 기준 30분보다 짧게 유지)
if old.get("items") == items and now_ms - old.get("updated", 0) < 25 * 60 * 1000:
    print("unchanged, skip")
    raise SystemExit(0)

json.dump(
    {"updated": now_ms, "source": "연합뉴스", "items": items},
    open(path, "w"), ensure_ascii=False, indent=1,
)
subprocess.run(["git", "add", path])
subprocess.run(["git", "commit", "-qm", "data: hub news 갱신"])
subprocess.run(["git", "push", "-q"])
print("pushed", len(items), "newest", items[0]["pubDate"])

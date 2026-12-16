#!/usr/bin/env python3
"""Collect YouTube search results per topic into data.json (no API key)."""
import json, os, re, sys, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

TOPICS = [
    {"id": "tesla", "label": "🚗 테슬라·FSD", "query": "테슬라 FSD 로보택시"},
    {"id": "us-stock", "label": "📈 미국증시·배당", "query": "미국주식 배당 ETF 시황"},
    {"id": "realestate", "label": "🏢 부동산·수지·판교", "query": "용인 수지 판교 광교 부동산"},
    {"id": "ai", "label": "🤖 AI·테크", "query": "AI 에이전트 오픈소스 최신"},
    {"id": "english", "label": "🎧 영어듣기", "query": "초등 영어 듣기 회화"},
]
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
           "Accept-Language": "ko-KR,ko;q=0.9"}

def runs_text(obj):
    if not obj: return ""
    if "simpleText" in obj: return obj["simpleText"]
    return "".join(r.get("text", "") for r in obj.get("runs", []))

def walk(o, key, out):
    if isinstance(o, dict):
        if key in o: out.append(o[key])
        for v in o.values(): walk(v, key, out)
    elif isinstance(o, list):
        for v in o: walk(v, key, out)

def search(query, sort):
    # sp: CAISBAgCEAE= upload date; default relevance
    sp = "&sp=CAISBAgCEAE%253D" if sort == "date" else ""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query) + sp
    req = urllib.request.Request(url, headers=HEADERS)
    html = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html, re.S)
    if not m: return []
    data = json.loads(m.group(1))
    vids = []
    walk(data, "videoRenderer", vids)
    items, seen = [], set()
    for v in vids:
        vid = v.get("videoId")
        if not vid or vid in seen: continue
        seen.add(vid)
        views = runs_text(v.get("viewCountText", {})).replace("조회수 ", "").replace("회", "")
        items.append({
            "id": vid,
            "title": runs_text(v.get("title", {})),
            "channel": runs_text(v.get("ownerText", {}) or v.get("longBylineText", {})),
            "published": runs_text(v.get("publishedTimeText", {})),
            "duration": runs_text(v.get("lengthText", {})),
            "views": views,
            "url": "https://www.youtube.com/watch?v=" + vid,
        })
        if len(items) >= 12: break
    return items

def main():
    feeds, total = {}, 0
    for t in TOPICS:
        feeds[t["id"]] = {}
        for sort in ("date", "relevance"):
            try:
                items = search(t["query"], sort)
            except Exception as e:
                print(t["id"], sort, "FAIL", e, file=sys.stderr); items = []
            feeds[t["id"]][sort] = items
            total += len(items)
            print(t["id"], sort, len(items))
    if total < 20:
        print("too few videos:", total, file=sys.stderr); return 1
    kst = datetime.now(timezone(timedelta(hours=9)))
    out = {"updated_at": kst.strftime("%Y-%m-%d %H:%M KST"), "topics": TOPICS, "feeds": feeds}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("wrote", path, total)
    return 0

if __name__ == "__main__":
    sys.exit(main())

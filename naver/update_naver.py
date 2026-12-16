#!/usr/bin/env python3
"""Collect Naver hub data: indices, FX, stocks, Google News RSS per topic."""
import json, os, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

TOPICS = [
    {"id": "tesla", "label": "🚗 테슬라·FSD", "query": "테슬라 FSD 로보택시"},
    {"id": "realestate", "label": "🏢 수지·판교·광교", "query": "용인 수지 성복동 판교 광교 부동산"},
    {"id": "transfer", "label": "🎓 2027 편입", "query": "대학 편입 원서접수 이화여대 건국대"},
    {"id": "semi", "label": "📈 증시·반도체", "query": "삼성전자 SK하이닉스 미국증시"},
    {"id": "all", "label": "📰 종합", "query": ""},
]
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

def get_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    return json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore"))

def pct_str(v):
    try: f = float(str(v).replace(",", ""))
    except Exception: return str(v), "flat"
    return ("%+.2f%%" % f), ("up" if f > 0 else "down" if f < 0 else "flat")

def markets():
    out = []
    d = get_json("https://polling.finance.naver.com/api/realtime/domestic/index/KOSPI,KOSDAQ")
    for it in d.get("datas", []):
        pct, direction = pct_str(it.get("fluctuationsRatio", "0"))
        out.append({"code": it["itemCode"], "name": it["stockName"],
                    "price": it.get("closePrice", ""), "pct": pct, "dir": direction})
    fx = get_json("https://api.stock.naver.com/marketindex/exchange/FX_USDKRW")
    info = fx.get("exchangeInfo", {})
    pct, direction = pct_str(info.get("fluctuationsRatio", "0"))
    out.append({"code": "USDKRW", "name": "원/달러",
                "price": info.get("closePrice", ""), "pct": pct, "dir": direction})
    return out

def stocks():
    out = []
    d = get_json("https://polling.finance.naver.com/api/realtime/domestic/stock/005930,000660")
    for it in d.get("datas", []):
        pct, direction = pct_str(it.get("fluctuationsRatio", "0"))
        out.append({"code": it["itemCode"], "name": it["stockName"],
                    "price": it.get("closePrice", "") + "원", "pct": pct, "dir": direction,
                    "url": "https://finance.naver.com/item/main.naver?code=" + it["itemCode"]})
    return out

def news(query):
    if query:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(query)
               + "&hl=ko&gl=KR&ceid=KR:ko")
    else:
        url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    req = urllib.request.Request(url, headers=HEADERS)
    root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        source = ""
        src = it.find("source")
        if src is not None: source = (src.text or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(" - " + source)]
        items.append({"title": title, "source": source,
                      "link": (it.findtext("link") or "").strip()})
        if len(items) >= 8: break
    return items

def main():
    try:
        m, s = markets(), stocks()
    except Exception as e:
        print("market fetch FAIL", e, file=sys.stderr); return 1
    feed, total = {}, 0
    for t in TOPICS:
        try:
            feed[t["id"]] = news(t["query"])
        except Exception as e:
            print(t["id"], "news FAIL", e, file=sys.stderr); feed[t["id"]] = []
        total += len(feed[t["id"]])
        print(t["id"], len(feed[t["id"]]))
    if total < 15 or len(m) < 3:
        print("too little data", total, len(m), file=sys.stderr); return 1
    kst = datetime.now(timezone(timedelta(hours=9)))
    out = {"updated_at": kst.strftime("%Y-%m-%d %H:%M KST"),
           "markets": m, "stocks": s, "topics": TOPICS, "news": feed}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("wrote", path, m)
    return 0

if __name__ == "__main__":
    sys.exit(main())

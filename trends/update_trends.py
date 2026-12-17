#!/usr/bin/env python3
"""실시간 인기 검색어 30 수집: 시그널(실검) + 네이트(실검) + 구글트렌드.

GitHub Actions가 매시간 실행해 trends/data.json을 갱신한다.
표준 라이브러리만 사용한다.
"""
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
KST = timezone(timedelta(hours=9))


def fetch(url, encoding="utf-8"):
    # Retry: Nate intermittently closes the connection (2026-12-17/18).
    import time
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as res:
                return res.read().decode(encoding, errors="ignore")
        except Exception as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise last


def from_signal():
    data = json.loads(fetch("https://api.signal.bz/news/realtime"))
    return [item["keyword"].strip() for item in data.get("top10", [])
            if item.get("keyword")]


def from_nate():
    text = fetch("https://www.nate.com/js/data/jsonLiveKeywordDataV1.js",
                 encoding="euc-kr")
    rows = json.loads(text)
    return [row[1].strip() for row in rows if len(row) > 1 and row[1]]


def from_google_trends():
    text = fetch("https://trends.google.co.kr/trending/rss?geo=KR")
    root = ET.fromstring(text)
    keywords = []
    for item in root.iter("item"):
        title = item.findtext("title")
        if title and title.strip():
            keywords.append(title.strip())
    return keywords


def from_major_news():
    text = fetch("https://www.yonhapnewstv.co.kr/category/news/headline/feed/")
    root = ET.fromstring(text)
    titles = []
    for item in root.iter("item"):
        title = item.findtext("title")
        if title and title.strip():
            titles.append(title.strip())
    return titles


def main():
    sources = [
        ("시그널(실검)", from_signal),
        ("네이트(실검)", from_nate),
        ("구글트렌드", from_google_trends),
        ("실시간 주요뉴스", from_major_news),
    ]
    fetched = []
    for label, fn in sources:
        try:
            fetched.append((label, fn()))
        except Exception as e:  # 한 출처가 실패해도 나머지로 구성
            print(f"{label} 수집 실패: {e}")
    collected = []
    seen = set()
    # 1차: 출처별 최대 10개씩, 2차: 남은 검색어로 30개까지 채움
    for cap in (10, None):
        for label, keywords in fetched:
            added = 0
            for kw in keywords:
                key = re.sub(r"\s+", "", kw).lower()
                if key in seen:
                    continue
                if cap is not None and added >= cap:
                    break
                seen.add(key)
                collected.append((kw, label))
                added += 1
                if len(collected) >= 30:
                    break
            if len(collected) >= 30:
                break
        if len(collected) >= 30:
            break
    print(f"총 {len(collected)}개 수집")

    if len(collected) < 10:
        raise SystemExit(f"수집된 검색어가 너무 적습니다: {len(collected)}개")

    now = datetime.now(KST)
    payload = {
        "updated_at": now.strftime("%Y-%m-%d %H:%M KST"),
        "note": ("네이버 공식 실시간 급상승 검색어(실검)는 2021년 종료되어, "
                 "국내 실시간 검색 트렌드(시그널·네이트·구글트렌드)를 종합해 "
                 "30개를 구성했습니다. 매시간 자동 갱신됩니다."),
        "count": len(collected[:30]),
        "keywords": [
            {
                "rank": i + 1,
                "keyword": kw,
                "source": label,
                "url": ("https://search.naver.com/search.naver?query=" +
                        urllib.parse.quote(kw)),
            }
            for i, (kw, label) in enumerate(collected[:30])
        ],
    }
    out = Path(__file__).with_name("data.json")
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(f"{out} 갱신: {payload['count']}개, {payload['updated_at']}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Refresh hub/newsstand.json from direct Korean news RSS feeds."""
import html
import json
import os
import subprocess
import sys
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
NS = {
    "media": "http://search.yahoo.com/mrss/",
    "content": "http://purl.org/rss/1.0/modules/content/",
}

OUTLETS = [
    ("001", "연합뉴스", "종합", "https://www.yna.co.kr/rss/news.xml"),
    ("032", "경향신문", "종합", "https://www.khan.co.kr/rss/rssdata/total_news.xml"),
    ("028", "한겨레", "종합", "https://www.hani.co.kr/rss/"),
    ("023", "조선일보", "종합", "https://www.chosun.com/arc/outboundfeeds/rss/?outputType=xml"),
    ("055", "SBS", "방송", "https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=01&plink=RSSREADER"),
    ("437", "JTBC", "방송", "https://news-ex.jtbc.co.kr/v1/get/rss/issue"),
    ("030", "전자신문", "IT", "https://rss.etnews.com/Section901.xml"),
    ("008", "머니투데이", "경제", "https://rss.mt.co.kr/mt_news.xml"),
    ("014", "파이낸셜뉴스", "경제", "https://www.fnnews.com/rss/r20/fn_realnews_all.xml"),
    ("079", "노컷뉴스", "종합", "https://rss.nocutnews.co.kr/nocutnews.xml"),
]


def clean_title(t):
    return html.unescape((t or "").strip())


def find_thumb(item):
    enc = item.find("enclosure")
    if enc is not None and enc.get("url", "").startswith("http"):
        return enc.get("url")
    for tag in ("media:thumbnail", "media:content"):
        el = item.find(tag, NS)
        if el is not None and el.get("url", "").startswith("http"):
            return el.get("url")
    desc = (item.findtext("description") or "") + (
        item.findtext("content:encoded", default="", namespaces=NS) or ""
    )
    m = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', desc, re.I)
    return m.group(1) if m else ""


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(here, "newsstand.json")
    prev = {}
    if os.path.exists(out_path):
        try:
            with open(out_path, "r", encoding="utf-8") as f:
                for o in json.load(f).get("outlets", []):
                    prev[o["id"]] = o
        except Exception:
            pass

    outlets = []
    ok_count = 0
    for oid, name, cat, url in OUTLETS:
        items_out = []
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = r.read()
            root = ET.fromstring(data)
            for it in root.findall(".//item")[:7]:
                title = clean_title(it.findtext("title"))
                link = (it.findtext("link") or "").strip()
                if title and link:
                    items_out.append({
                        "title": title,
                        "url": link,
                        "thumb": find_thumb(it),
                    })
            if items_out:
                ok_count += 1
        except Exception as e:
            print(f"WARN {name}: {e}")

        if items_out:
            outlets.append({
                "id": oid,
                "name": name,
                "cat": cat,
                "press_url": f"https://media.naver.com/press/{oid}",
                "items": items_out,
            })
        elif oid in prev:
            outlets.append(prev[oid])

    result = {
        "updated_at": datetime.now(KST).strftime("%m월 %d일 %H:%M"),
        "outlets": outlets,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"UPDATED {ok_count}/{len(OUTLETS)} outlets -> {out_path}")
    if "--push" in sys.argv and ok_count:
        repo = os.path.dirname(here)
        def run(*a): subprocess.run(a, cwd=repo, check=False)
        run("git", "pull", "--rebase", "--autostash")
        run("git", "add", "hub/newsstand.json")
        r = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo)
        if r.returncode != 0:
            run("git", "commit", "-m", "hub: 뉴스스탠드 헤드라인 갱신")
            run("git", "push")


if __name__ == "__main__":
    main()

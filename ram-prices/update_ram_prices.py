#!/usr/bin/env python3
"""램 가격 주간 갱신: DDRWatcher 주간 브리프에서 DDR5/DDR4/GDDR6/모듈 주간 평균을 수집해 data.json에 병합한다.

사용법:
  python3 update_ram_prices.py            # 최근 6주 브리프 수집·병합
  python3 update_ram_prices.py --push     # 병합 후 git commit/push (변경 있을 때만)

DDRWatcher 브리프 URL: https://ddrwatcher.com/briefs/week-YYYY-WW (ISO 주차)
HBM/LPDDR/NAND 지표(segments)와 계약가(contract)는 자동 수집 대상이 아니며,
새 발표가 있을 때 data.json을 수동으로 갱신한다. (README.md 참조)
"""
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                         "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
SERIES = [("DDR5 Module", "module"), ("DDR5", "ddr5"), ("DDR4", "ddr4"), ("GDDR6", "gddr6")]


def fetch_brief(year, week):
    url = f"https://ddrwatcher.com/briefs/week-{year}-{week:02d}"
    req = urllib.request.Request(url, headers=HEADERS)
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    m = re.search(r"Week of ([A-Za-z]+ \d+, \d+)", text)
    if not m:
        raise ValueError(f"week label not found: {url}")
    label = m.group(1)
    date = datetime.datetime.strptime(label, "%b %d, %Y").strftime("%Y-%m-%d")
    row = {"week": week, "label": label, "url": url, "date": date}
    for name, key in SERIES:
        mm = re.search(r"(?<!\w)" + re.escape(name) +
                       r"\s+\$([\d.]+)\s+([+-]?[\d.]+%)\s+([+-]?[\d.]+%)", text)
        if not mm:
            raise ValueError(f"{name} row not found: {url}")
        row[key] = float(mm.group(1))
        row[key + "_wow"] = mm.group(2)
        row[key + "_4w"] = mm.group(3)
    return row


def main():
    push = "--push" in sys.argv
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    by_date = {r["date"]: r for r in data.get("weekly", [])}

    today = datetime.date.today()
    added = 0
    # 최근 6주(이번 주 포함) 브리프를 시도한다. 아직 없는 주는 건너뛴다.
    for back in range(6):
        d = today - datetime.timedelta(weeks=back)
        iso = d.isocalendar()
        try:
            row = fetch_brief(iso[0], iso[1])
        except Exception as e:
            print(f"skip {iso[0]}-W{iso[1]:02d}: {e}")
            continue
        if by_date.get(row["date"]) != row:
            if row["date"] not in by_date:
                added += 1
            by_date[row["date"]] = row
        print(f"ok {row['date']} DDR5 ${row['ddr5']} DDR4 ${row['ddr4']}")

    data["weekly"] = [by_date[k] for k in sorted(by_date)]
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    data["updated_at"] = now.isoformat(timespec="seconds")
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"weekly rows={len(data['weekly'])} added={added} updated_at={data['updated_at']}")

    if push:
        repo = os.path.dirname(HERE)
        def git(*args):
            return subprocess.run(["git", "-C", repo, *args],
                                  capture_output=True, text=True)
        git("add", "ram-prices/data.json")
        if git("diff", "--cached", "--quiet").returncode == 0:
            print("no change to commit")
            return
        msg = f"ram-prices: weekly update {data['weekly'][-1]['date']}"
        print(git("commit", "-m", msg).stdout)
        r = git("push")
        print(r.stdout, r.stderr)


if __name__ == "__main__":
    main()

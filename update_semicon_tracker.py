#!/usr/bin/env python3
"""삼성전자·SK하이닉스 추적 대시보드 데이터 갱신.

- 주가·외국인 보유율: 네이버페이 증권 종목 통합 JSON에서 수집
- 실적·배당: 공식 발표 확인 후 data.json을 직접 수정하거나
  --official-file 로 검증된 JSON 조각을 병합 (자동 수집하지 않음)
- 수집/검증 실패 시 기존 data.json을 건드리지 않고 종료 코드 1
- 성공 시 data.json만 커밋·푸시 (--no-push 로 생략 가능)
"""
import argparse
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(ROOT, "semicon-tracker", "data.json")
COMPANIES = {"samsung": "005930", "hynix": "000660"}


def fetch_json(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15",
        "Referer": "https://m.stock.naver.com/",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def num(s):
    return float(str(s).replace(",", "").replace("%", "").replace("+", "").strip())


def collect(code):
    basic = fetch_json(f"https://m.stock.naver.com/api/stock/{code}/basic")
    integ = fetch_json(f"https://m.stock.naver.com/api/stock/{code}/integration")
    trends = integ.get("dealTrendInfos") or []
    if not trends:
        raise ValueError(f"{code}: dealTrendInfos 없음")
    latest = trends[0]
    biz = str(latest["bizdate"])
    date = f"{biz[:4]}-{biz[4:6]}-{biz[6:8]}"
    price = int(num(basic["closePrice"]))
    change = int(num(basic["compareToPreviousClosePrice"]))
    # 하락이면 부호 보정
    direction = (basic.get("compareToPreviousPrice") or {}).get("name", "")
    if direction == "FALLING" and change > 0:
        change = -change
    pct = num(basic["fluctuationsRatio"])
    if direction == "FALLING" and pct > 0:
        pct = -pct
    foreign = num(latest["foreignerHoldRatio"])
    if not (1000 < price < 10000000):
        raise ValueError(f"{code}: 주가 범위 이상 {price}")
    if not (0 < foreign < 100):
        raise ValueError(f"{code}: 외국인 보유율 범위 이상 {foreign}")
    if abs(pct) > 35:
        raise ValueError(f"{code}: 등락률 범위 이상 {pct}")
    return {"date": date, "price": price, "change": change,
            "changePct": round(pct, 2), "foreignRatio": round(foreign, 2)}


def upsert_series(series, date, values):
    for row in series:
        if row[0] == date:
            row[1:] = values
            return
    series.append([date] + values)
    series.sort(key=lambda r: r[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--official-file", help="공식 발표 확인 후 병합할 JSON 파일 (earnings/dividends 등)")
    args = ap.parse_args()

    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)
    before = copy.deepcopy(data)

    # 1) 전부 수집·검증 먼저 (실패 시 기존 파일 보존)
    collected = {}
    for key, code in COMPANIES.items():
        collected[key] = collect(code)

    official = None
    if args.official_file:
        with open(args.official_file, encoding="utf-8") as f:
            official = json.load(f)
        allowed = {"dividends", "dividendNote", "earningsNote", "dram", "sources"}
        for k in official:
            if k not in allowed and k != "earnings":
                raise ValueError(f"official-file 허용되지 않은 키: {k}")

    # 2) 반영
    for key, c in collected.items():
        comp = data["companies"][key]
        comp.update({"price": c["price"], "change": c["change"],
                     "changePct": c["changePct"], "priceDate": c["date"],
                     "foreignRatio": c["foreignRatio"], "foreignDate": c["date"]})
        # 외국인 시리즈: 같은 날짜면 교체, 새 날짜면 추가
        upsert_series(data["foreignSeries"][key], c["date"], [c["foreignRatio"]])
    # 주가 시리즈: 두 종목 같은 기준일일 때만 한 행으로 반영
    dates = {c["date"] for c in collected.values()}
    if len(dates) == 1:
        d = dates.pop()
        upsert_series(data["priceSeries"], d,
                      [collected["samsung"]["price"], collected["hynix"]["price"]])
    if official:
        for k, v in official.items():
            if k == "earnings":
                for comp_key, earn in v.items():
                    if comp_key not in COMPANIES:
                        raise ValueError(f"earnings 알 수 없는 종목: {comp_key}")
                    data["companies"][comp_key]["earnings"] = earn
            else:
                data[k] = v

    data["meta"]["updatedAt"] = datetime.now(KST).isoformat(timespec="seconds")
    data["meta"]["priceAsOf"] = max(c["date"] for c in collected.values())
    data["meta"]["foreignAsOf"] = max(c["date"] for c in collected.values())

    # updatedAt만 바뀐 경우 커밋하지 않음
    def strip(d):
        d = copy.deepcopy(d)
        d["meta"].pop("updatedAt", None)
        return d
    if strip(data) == strip(before):
        print("변경 없음: 주가·외국인 보유율이 기존과 동일합니다.")
        return 0

    # 3) 원자적 쓰기
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(DATA_PATH), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, DATA_PATH)

    for key, c in collected.items():
        print(f"{data['companies'][key]['name']}: {c['date']} 종가 {c['price']:,}원 "
              f"({c['change']:+,}원, {c['changePct']:+.2f}%), 외국인 {c['foreignRatio']:.2f}%")

    if args.no_push:
        print("data.json 갱신 완료 (--no-push)")
        return 0

    def git(*a):
        subprocess.run(["git", "-C", ROOT] + list(a), check=True)
    git("add", "semicon-tracker/data.json")
    git("commit", "-m", "data: 삼성·하이닉스 추적 갱신")
    git("push")
    print("커밋·푸시 완료")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"갱신 실패 (기존 데이터 보존): {e}", file=sys.stderr)
        sys.exit(1)

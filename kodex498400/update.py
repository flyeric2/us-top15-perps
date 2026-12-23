#!/usr/bin/env python3
"""KODEX 200타겟위클리커버드콜(498400) 대시보드 데이터 갱신.
네이버 금융 공개 API에서 월봉·기본지표를 가져와 data.json을 다시 쓴다.
분배금 이력은 자동 수집처가 없어 아래 표를 수동으로 갱신한다.
"""
import json, os, urllib.request
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
KST = timezone(timedelta(hours=9))

# 2026년 월별 분배금(주당, 원) — 배당 대시보드 data.json과 동일 출처
DIST_2026 = [213, 244, 252, 262, 348, 350, 323, 270, 300, 281, 266, 312]
# 구성종목 상위 (2026-12-23 확인, FunETF)
HOLDINGS = [["삼성전자", 27.0], ["SK하이닉스", 21.0], ["KODEX 200", 13.1]]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def monthly(code):
    d = get(f"https://api.stock.naver.com/chart/domestic/item/{code}?periodType=monthCandle")
    return [[p["localDate"], p["closePrice"]] for p in d["priceInfos"]]


def main():
    basic = get("https://m.stock.naver.com/api/stock/498400/basic")
    integ = get("https://m.stock.naver.com/api/stock/498400/integration")
    etf = integ.get("etfKeyIndicator", {})
    infos = {t["key"]: t["value"] for t in integ.get("totalInfos", [])}
    data = {
        "updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "price": int(basic["closePrice"].replace(",", "")),
        "changePct": float(basic["fluctuationsRatio"]),
        "nav": etf.get("nav"),
        "deviationRate": etf.get("deviationRate"),
        "marketValue": etf.get("marketValue"),
        "totalNav": etf.get("totalNav"),
        "dividendYieldTtm": etf.get("dividendYieldTtm"),
        "totalFee": etf.get("totalFee"),
        "return1m": etf.get("returnRate1m"),
        "return3m": etf.get("returnRate3m"),
        "return1y": etf.get("returnRate1y"),
        "high52": infos.get("52주 최고"),
        "low52": infos.get("52주 최저"),
        "volume": infos.get("거래량"),
        "tradingValue": infos.get("대금"),
        "monthly": monthly("498400"),
        "monthlyK200": [p for p in monthly("069500") if p[0] >= "20241201"],
        "dist2026": DIST_2026,
        "holdings": HOLDINGS,
        "holdingsAsOf": "2026-12-23",
    }
    with open(os.path.join(HERE, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print("updated", data["updated"], data["price"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
글로벌 금융 관제센터(/monitor/) indices.json 갱신 스크립트
================================================================

`monitor/indices.json`을 최신 시세로 갱신한다. 기존 파일의 `briefings`
(하단 마켓 브리핑 바 문구)는 그대로 보존한다.

수집 항목과 우선 소스
  - IXIC  : 나스닥 종합지수       Yahoo ^IXIC          → CNBC .IXIC
  - DJI   : 다우존스 산업평균     Yahoo ^DJI           → CNBC .DJI
  - KOSPI : 코스피 지수           Yahoo ^KS11          → CNBC .KS11
  - N225  : 일본 닛케이 225 지수   Yahoo ^N225          → CNBC .N225
  - VIX   : CBOE 변동성지수       Yahoo ^VIX           → CNBC .VIX
  - US10Y : 미 국채 10년물 금리   Yahoo ^TNX           → CNBC US10Y
  - US02Y : 미 국채 2년물 금리    CNBC US2Y (인트라데이 실시간 2년 수익률)
                                  → 미 재무부 일별 국채 수익률 곡선
                                  → Yahoo 2YY=F → 기존 값
            (2YY=F는 CME 2년물 선물 기반이라 실제 2년 수익률과 베이시스가
             벌어질 수 있어, 실제 2년 수익률을 제공하는 CNBC/재무부를 먼저 쓴다.)
  - SAMSUNG : 삼성전자 (005930)   네이버 금융 실시간 + 1분봉 → Yahoo 005930.KS → 기존 값
  - SKHYNIX : SK하이닉스 (000660) 네이버 금융 실시간 + 1분봉 → Yahoo 000660.KS → 기존 값
            (국내 종목은 Yahoo가 종종 429를 내고 CNBC에 개별 종목이 없어
             네이버 금융 폴링 API를 1순위로 쓴다. 카드의 일중 차트도 여기서 만든다.)

  스파크라인은 5분봉(Yahoo) 또는 1분봉(CNBC) 종가를 points로 담는다.
  US10Y-2Y 스프레드는 두 값을 받은 시점의 차이로 계산해 US02Y에 함께 저장한다.

사용법
  python3 update_indices.py            # indices.json 갱신
  python3 update_indices.py --dry-run  # 파일을 쓰지 않고 결과만 미리보기
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(HERE, "indices.json")
KST = dt.timezone(dt.timedelta(hours=9))

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/json,text/csv,*/*",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
}

# 커스텀 카드에 대응하는 심볼 (Yahoo 1순위 / CNBC 2순위)
YAHOO_SYMBOLS = {
    "IXIC": "^IXIC",
    "DJI": "^DJI",
    "KOSPI": "^KS11",
    "N225": "^N225",
    "VIX": "^VIX",
    "US10Y": "^TNX",
    "SAMSUNG": "005930.KS",
    "SKHYNIX": "000660.KS",
}
CNBC_SYMBOLS = {
    "IXIC": ".IXIC",
    "DJI": ".DJI",
    "KOSPI": ".KS11",
    "N225": ".N225",
    "VIX": ".VIX",
    "US10Y": "US10Y",
    "US02Y": "US2Y",
}

# 국내 종목: 네이버 금융 종목코드 (카드 key → 코드)
NAVER_CODES = {
    "SAMSUNG": "005930",
    "SKHYNIX": "000660",
}

KEY_ORDER = ["IXIC", "DJI", "KOSPI", "N225", "VIX", "US10Y", "US02Y", "SAMSUNG", "SKHYNIX"]

# briefings가 아직 없는 indices.json을 처음 만들 때만 쓰이는 기본 문구
DEFAULT_BRIEFINGS = [
    "오픈AI 4분기 매출 목표 미달 보도로 AI주 급락 · VIX +17% 급등(21.67)",
    "NVDA 내부통제 취약점 10-Q 제출 연기(-7.8%) · ORCL(-9.4%)·ARM(-10%)·CRWV(-12%) 약세",
    "미 11월 비농업 고용 -6,000명(예상 +8.6만) 쇼크 · 실업률 4.0% · 다음 주 FOMC 금리 결정",
    "미 국채 10년물 5.01%(-7bp) · 2년물 4.79% · 필수소비재 KR(+4%↑)·DOCU(+14%)·S(+20%) 강세",
    "비트코인 5만 달러 붕괴(-8.5%, ~$47.6K) · WTI $83.15(-1.4%) · 브렌트유 $91.63 · 금 $3,783(+0.3%)",
    "트럼프 232조 태양광 전지·모듈 15% 관세 발효",
]


# --------------------------------------------------------------------------- #
# 공통 helpers
# --------------------------------------------------------------------------- #
def fetch_text(url: str, timeout: int = 20, retries: int = 2, backoff: float = 5.0, encoding: str = "utf-8") -> str:
    """텍스트 GET. 429/5xx는 backoff를 늘려가며 재시도한다."""
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read().decode(encoding, "replace")
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt < retries:
                time.sleep(backoff * attempt)
    raise RuntimeError(f"요청 실패: {url} ({last_err})")


def fetch_json(url: str, **kwargs) -> dict:
    return json.loads(fetch_text(url, **kwargs))


def to_float(value) -> float | None:
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "").replace("%", "").replace("+", "").strip())
    except ValueError:
        return None


def downsample(points, limit: int = 140):
    """스파크라인용 포인트를 limit개 이하로 균등 솎아낸다(마지막 점은 유지)."""
    n = len(points)
    if n <= limit:
        return points
    step = (n - 1) / (limit - 1)
    idx = sorted({int(round(i * step)) for i in range(limit)} | {n - 1})
    return [points[i] for i in idx]


def pack(key: str, symbol: str, price: float, prev_close: float, market_time: int, points, **extra) -> dict:
    points = downsample(points or [])
    change = price - prev_close
    change_pct = (change / prev_close * 100.0) if prev_close else 0.0
    item = {
        "symbol": symbol,
        "price": round(price, 4),
        "prevClose": round(prev_close, 4),
        "change": round(change, 4),
        "changePct": round(change_pct, 2),
        "marketTime": int(market_time or 0),
        "points": points,
    }
    item.update(extra)
    return item


# --------------------------------------------------------------------------- #
# Yahoo Finance (1순위: 실시간 5분봉 + 스파크라인)
# --------------------------------------------------------------------------- #
def _yahoo_chart(symbol: str, range_: str, interval: str) -> dict:
    quoted = urllib.parse.quote(symbol, safe="")
    base = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{quoted}"
        f"?range={range_}&interval={interval}&includePrePost=false"
    )
    try:
        return fetch_json(base, timeout=20, retries=1)
    except Exception:
        return fetch_json(base.replace("query1.", "query2."), timeout=20, retries=1)


def yahoo_series(symbol: str, key: str) -> dict:
    attempts = [("1d", "5m"), ("1d", "15m"), ("5d", "30m")]
    last_err: Exception | None = None
    for range_, interval in attempts:
        try:
            data = _yahoo_chart(symbol, range_, interval)
            result = (data.get("chart") or {}).get("result") or []
            if not result:
                last_err = RuntimeError("chart.result 없음")
                continue
            res = result[0]
            meta = res.get("meta") or {}
            stamps = res.get("timestamp") or []
            closes = ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
            points = [
                [int(t), round(float(c), 4)]
                for t, c in zip(stamps, closes)
                if c is not None and t is not None
            ]
            if len(points) < 2:
                last_err = RuntimeError(f"유효 포인트 부족({len(points)})")
                continue

            price = to_float(meta.get("regularMarketPrice"))
            prev_close = to_float(meta.get("previousClose")) or to_float(meta.get("chartPreviousClose"))
            if price is None:
                price = points[-1][1]
            if not prev_close:
                prev_close = points[0][1]

            return pack(
                key,
                symbol,
                price,
                prev_close,
                int(meta.get("regularMarketTime") or points[-1][0]),
                points,
                source="yahoo",
                sourceLabel="Yahoo 실시간",
            )
        except Exception as err:  # noqa: BLE001
            last_err = err
    raise RuntimeError(f"{key} ({symbol}) Yahoo 조회 실패: {last_err}")


# --------------------------------------------------------------------------- #
# CNBC (2순위: 한 번의 요청으로 전 종목 + 실제 2년 수익률)
# --------------------------------------------------------------------------- #
def cnbc_quotes(symbols: list[str]) -> dict[str, dict]:
    joined = "|".join(symbols)
    url = (
        "https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol"
        f"?symbols={urllib.parse.quote(joined, safe='|.')}"
        "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json&events=1"
    )
    data = fetch_json(url, timeout=20, retries=2)
    rows = ((data.get("FormattedQuoteResult") or {}).get("FormattedQuote")) or []
    if isinstance(rows, dict):
        rows = [rows]
    out: dict[str, dict] = {}
    for row in rows:
        sym = row.get("symbol")
        if sym:
            out[sym] = row
    return out


def cnbc_quote_to_item(key: str, row: dict, bars) -> dict:
    price = to_float(row.get("last"))
    change = to_float(row.get("change")) or 0.0
    if price is None:
        raise RuntimeError("last 값 없음")
    prev_close = price - change if change else price
    market_time = 0
    raw_time = row.get("last_time")
    if raw_time:
        for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
            try:
                parsed = dt.datetime.strptime(raw_time, fmt)
                if fmt == "%Y-%m-%d":
                    parsed = parsed.replace(tzinfo=dt.timezone.utc)
                market_time = int(parsed.timestamp())
                break
            except ValueError:
                continue
    return pack(
        key,
        row.get("symbol") or key,
        price,
        prev_close,
        market_time or (bars[-1][0] if bars else 0),
        bars,
        source="cnbc",
        sourceLabel="CNBC 실시간",
    )


def cnbc_bars(symbol: str) -> list[list]:
    """1분봉 1일치. 마지막 거래일 구간만 남겨 스파크라인을 만든다."""
    quoted = urllib.parse.quote(symbol, safe="")
    url = (
        f"https://ts-api.cnbc.com/harmony/app/charts/1D.json?symbol={quoted}"
        "&period=1&timezone=America/New_York&locale=en-US&lang=en-US"
    )
    data = fetch_json(url, timeout=20, retries=1)
    bars = ((data.get("barData") or {}).get("priceBars")) or []
    rows: list[tuple[str, int, float]] = []
    for b in bars:
        close = to_float(b.get("close"))
        mills = b.get("tradeTimeinMills")
        stamp = str(b.get("tradeTime") or "")
        if close is None or mills is None:
            continue
        rows.append((stamp[:8], int(mills) // 1000, close))
    if not rows:
        return []
    last_day = rows[-1][0]
    points: list[list] = []
    for day, ts, close in rows:
        if day != last_day:
            continue
        if points and points[-1][0] == ts:
            points[-1][1] = round(close, 4)
        else:
            points.append([ts, round(close, 4)])
    return points


def cnbc_series(key: str, quotes: dict[str, dict]) -> dict:
    symbol = CNBC_SYMBOLS[key]
    row = quotes.get(symbol)
    if not row:
        raise RuntimeError(f"{key} ({symbol}) CNBC 시세 없음")
    bars = cnbc_bars(symbol)
    return cnbc_quote_to_item(key, row, bars)


# --------------------------------------------------------------------------- #
# 미 재무부 일별 국채 수익률 곡선 (2년물 3순위)
# --------------------------------------------------------------------------- #
def fetch_treasury_curve(year: int | None = None) -> list[dict]:
    year = year or dt.datetime.now(dt.timezone.utc).year
    url = (
        "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
        f"daily-treasury-rates.csv/{year}/all"
        f"?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
    )
    raw = fetch_text(url, timeout=25, retries=2)
    rows: list[dict] = []
    for row in csv.DictReader(io.StringIO(raw)):
        try:
            day = dt.datetime.strptime(row["Date"].strip(), "%m/%d/%Y").date()
            two = float(row["2 Yr"])
            ten = float(row["10 Yr"])
        except (KeyError, ValueError):
            continue
        rows.append({"date": day, "two": two, "ten": ten})
    if not rows:
        raise RuntimeError("재무부 CSV에 유효한 행이 없음")
    rows.sort(key=lambda r: r["date"])
    return rows


def _treasury_ts(day: dt.date) -> int:
    # 미국 동부장 마감 무렵(21:00 UTC)으로 시각을 붙여 스파크라인 x축을 만든다.
    return int(dt.datetime.combine(day, dt.time(21, 0), tzinfo=dt.timezone.utc).timestamp())


def build_us02y_from_treasury(curve: list[dict], tail: int = 30) -> dict:
    latest = curve[-1]
    prev = curve[-2] if len(curve) > 1 else latest
    points = [[_treasury_ts(r["date"]), round(r["two"], 3)] for r in curve[-tail:]]
    return pack(
        "US02Y",
        "US 2Y (Treasury)",
        latest["two"],
        prev["two"],
        _treasury_ts(latest["date"]),
        points,
        dateStr=latest["date"].isoformat(),
        source="treasury.gov",
        sourceLabel="재무부 일별종가",
        spread=round(latest["ten"] - latest["two"], 3),
        spread10y=round(latest["ten"], 3),
        spreadDate=latest["date"].isoformat(),
    )


# --------------------------------------------------------------------------- #
# 네이버 금융 (국내 종목: 실시간 시세 + 일중 1분붕 차트)
# --------------------------------------------------------------------------- #
def naver_quote(code: str) -> dict:
    url = f"https://polling.finance.naver.com/api/realtime/domestic/stock/{urllib.parse.quote(code)}"
    data = fetch_json(url, timeout=15, retries=2)
    rows = data.get("datas") or []
    if not rows:
        raise RuntimeError(f"네이버 {code} 시세 없음")
    return rows[0]


def naver_minute_points(code: str, count: int = 2000) -> list[list]:
    """1분붕 종가. 마지막 거래일 구간만 남겨 스파크라인을 만든다(KST)."""
    url = (
        f"https://fchart.stock.naver.com/sise.nhn?symbol={urllib.parse.quote(code)}"
        f"&timeframe=minute&count={count}&requestType=0"
    )
    raw = fetch_text(url, timeout=20, retries=2, encoding="euc-kr")
    rows: list[tuple[str, int, float]] = []
    for match in re.finditer(r'data="([^"]+)"', raw):
        parts = match.group(1).split("|")
        if len(parts) < 5:
            continue
        stamp, close = parts[0].strip(), parts[4].strip()
        if len(stamp) < 12 or close in ("", "null"):
            continue
        try:
            stamp_dt = dt.datetime.strptime(stamp[:12], "%Y%m%d%H%M").replace(tzinfo=KST)
            rows.append((stamp[:8], int(stamp_dt.timestamp()), float(close)))
        except ValueError:
            continue
    if not rows:
        return []
    last_day = rows[-1][0]
    points: list[list] = []
    for day, ts, close in rows:
        if day != last_day:
            continue
        if points and points[-1][0] == ts:
            points[-1][1] = round(close, 4)
        else:
            points.append([ts, round(close, 4)])
    return points


def naver_series(key: str, code: str) -> dict:
    row = naver_quote(code)
    price = to_float(row.get("closePrice"))
    if price is None:
        raise RuntimeError(f"네이버 {code} 현재가 없음")
    change = to_float(row.get("compareToPreviousClosePrice")) or 0.0
    prev_close = price - change if change else price
    points = naver_minute_points(code)
    market_time = points[-1][0] if points else int(dt.datetime.now(KST).timestamp())

    extra: dict = {"source": "naver", "sourceLabel": "네이버 금융"}
    for field, raw_key in (("high", "highPrice"), ("low", "lowPrice"), ("open", "openPrice")):
        value = to_float(row.get(raw_key))
        if value is not None:
            extra[field] = value
    volume = to_float(row.get("accumulatedTradingVolume"))
    if volume is not None:
        extra["volume"] = int(volume)

    item = pack(key, f"{code} · KRX", price, prev_close, market_time, points, **extra)
    ratio = to_float(row.get("fluctuationsRatio"))
    if ratio is not None:
        item["changePct"] = round(ratio, 2)
    return item


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def load_existing() -> dict:
    if not os.path.exists(OUT_PATH):
        return {}
    try:
        with open(OUT_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh) or {}
    except Exception as err:  # noqa: BLE001
        print(f"[warn] 기존 indices.json을 읽지 못했습니다: {err}", file=sys.stderr)
        return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="금융 관제센터 indices.json 갱신")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 출력")
    parser.add_argument("--out", default=OUT_PATH, help="출력 경로 (기본: monitor/indices.json)")
    args = parser.parse_args()

    existing = load_existing()
    data: dict = {}

    # 0) CNBC 시세 한 번에 (실패해도 계속)
    quotes: dict[str, dict] = {}
    try:
        quotes = cnbc_quotes(list(CNBC_SYMBOLS.values()))
        print(f"[ok] CNBC 시세 {len(quotes)}건 수신")
    except Exception as err:  # noqa: BLE001
        print(f"[warn] CNBC 시세 조회 실패: {err}", file=sys.stderr)

    # 1) 지수·금리: Yahoo → CNBC → 기존 값
    ok_count = 0
    for key in ["IXIC", "DJI", "KOSPI", "N225", "VIX", "US10Y"]:
        item = None
        try:
            item = yahoo_series(YAHOO_SYMBOLS[key], key)
            print(f"[ok] {key:<6} Yahoo   {item['price']:>12,.4f}  {item['change']:+.4f} ({item['changePct']:+.2f}%)  pts {len(item['points'])}")
        except Exception as err:  # noqa: BLE001
            print(f"[warn] {key} Yahoo 실패 → CNBC 시도: {err}", file=sys.stderr)
        if item is None:
            try:
                item = cnbc_series(key, quotes)
                print(f"[ok] {key:<6} CNBC    {item['price']:>12,.4f}  {item['change']:+.4f} ({item['changePct']:+.2f}%)  pts {len(item['points'])}")
            except Exception as err:  # noqa: BLE001
                print(f"[warn] {key} CNBC도 실패 → 기존 값 유지: {err}", file=sys.stderr)
        if item is not None:
            data[key] = item
            ok_count += 1
        elif key in existing:
            data[key] = existing[key]
        time.sleep(0.6)  # Yahoo 레이트리밋 완화

    # 2) 미 국채 2년물: CNBC 실시간 → 재무부 일별 → 2YY=F → 기존 값
    us02y = None
    if CNBC_SYMBOLS["US02Y"] in quotes:
        try:
            us02y = cnbc_series("US02Y", quotes)
            print(f"[ok] US02Y  CNBC    {us02y['price']:>12,.3f}  {us02y['change']:+.3f} ({us02y['changePct']:+.2f}%)  pts {len(us02y['points'])}")
        except Exception as err:  # noqa: BLE001
            print(f"[warn] CNBC 2년물 실패 → 재무부 시도: {err}", file=sys.stderr)
    if us02y is None:
        try:
            us02y = build_us02y_from_treasury(fetch_treasury_curve())
            print(f"[ok] US02Y  재무부   {us02y['price']:>12,.3f}  {us02y['change']:+.3f} ({us02y['changePct']:+.2f}%)  기준일 {us02y['dateStr']}")
        except Exception as err:  # noqa: BLE001
            print(f"[warn] 재무부 2년물 실패 → 2YY=F 시도: {err}", file=sys.stderr)
    if us02y is None:
        try:
            us02y = yahoo_series("2YY=F", "US02Y")
            us02y.update(source="2YY=F", sourceLabel="2YY=F 선물")
            print(f"[ok] US02Y  2YY=F   {us02y['price']:>12,.3f}  {us02y['change']:+.3f} ({us02y['changePct']:+.2f}%)")
        except Exception as err:  # noqa: BLE001
            print(f"[warn] 2YY=F도 실패 → 기존 값 유지: {err}", file=sys.stderr)
    if us02y is not None:
        data["US02Y"] = us02y
    elif "US02Y" in existing:
        data["US02Y"] = existing["US02Y"]

    # 2-1) 국내 종목(삼성전자·SK하이닉스): 네이버 금융 → Yahoo → 기존 값
    #      카드의 일중 차트도 네이버 1분붕으로 깔아준다. 이게 없으면 그래프가 빈다.
    for key, code in NAVER_CODES.items():
        item = None
        try:
            item = naver_series(key, code)
            print(f"[ok] {key:<7} 네이버  {item['price']:>12,.0f}  {item['change']:+.0f} ({item['changePct']:+.2f}%)  pts {len(item['points'])}")
        except Exception as err:  # noqa: BLE001
            print(f"[warn] {key} 네이버 실패 → Yahoo 시도: {err}", file=sys.stderr)
        if item is None:
            try:
                item = yahoo_series(YAHOO_SYMBOLS[key], key)
                print(f"[ok] {key:<7} Yahoo   {item['price']:>12,.0f}  {item['change']:+.0f} ({item['changePct']:+.2f}%)  pts {len(item['points'])}")
            except Exception as err:  # noqa: BLE001
                print(f"[warn] {key} Yahoo도 실패 → 기존 값 유지: {err}", file=sys.stderr)
        if item is not None:
            data[key] = item
            ok_count += 1
        elif key in existing:
            data[key] = existing[key]
        time.sleep(0.4)

    # 3) 10Y-2Y 스프레드 (같은 시점의 10Y/2Y로 계산)
    if "US02Y" in data and "US10Y" in data:
        try:
            ten = float(data["US10Y"]["price"])
            two = float(data["US02Y"]["price"])
            data["US02Y"]["spread"] = round(ten - two, 3)
            data["US02Y"]["spread10y"] = round(ten, 3)
            data["US02Y"].setdefault("spreadDate", data["US10Y"].get("dateStr"))
            print(f"[ok] 10Y-2Y 스프레드 {data['US02Y']['spread']:+.3f}%p (10Y {ten:.3f} / 2Y {two:.3f})")
        except (KeyError, TypeError, ValueError):
            pass

    if ok_count == 0:
        print("[error] 지수 데이터를 하나도 받지 못했습니다. indices.json을 쓰지 않고 종료합니다.", file=sys.stderr)
        return 1

    # 4) 브리핑 문구 보존 + 출력 순서 정리
    out: dict = {
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "briefings": existing.get("briefings") or DEFAULT_BRIEFINGS,
    }
    for key in KEY_ORDER:
        if key in data:
            out[key] = data[key]

    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    if args.dry_run:
        print("\n--- dry-run ---")
        print(text[:1500] + ("..." if len(text) > 1500 else ""))
        return 0

    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.write("\n")
    print(f"[done] {args.out} 갱신 · {out['updatedAt']} · 브리핑 {len(out['briefings'])}건")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""주간 원자재 가격 갱신: Binance 주봉(금·은·구리) + FRED(원유·가스 일별→주간, 알루미늄·니켈·우라늄 월간) + IMF 리튬 월간(수동 시드).
사용법: python3 update_commodities.py  (commodities/data.json 갱신)
주간 cron/launchd에서 실행 후 git commit/push 하면 페이지가 갱신된다."""
import json, urllib.request, datetime, os, csv, io

UA = {"User-Agent": "Mozilla/5.0"}
def get(url):
    import subprocess
    return subprocess.run(["curl", "-s", "--max-time", "30", url],
                          capture_output=True, text=True, timeout=40).stdout

def binance_weekly(symbol, limit=56):
    d = json.loads(get(f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval=1w&limit={limit}"))
    out = []
    for k in d:
        date = datetime.datetime.utcfromtimestamp(k[0]/1000).date().isoformat()
        out.append([date, float(k[4])])
    return out

def fred(series, cosd="2025-01-01"):
    txt = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}")
    out = []
    for row in csv.reader(io.StringIO(txt)):
        if len(row) == 2 and row[1] not in ("", ".", "value") and row[0][:4].isdigit():
            try:
                if row[0] >= cosd: out.append([row[0], float(row[1])])
            except ValueError: pass
    return out

def weekly_resample(daily, weeks=56):
    """일별 -> 주간(월요일 기준, 그 주 마지막 값)"""
    by = {}
    for date, v in daily:
        d = datetime.date.fromisoformat(date)
        mon = (d - datetime.timedelta(days=d.weekday())).isoformat()
        by[mon] = v
    return [[k, by[k]] for k in sorted(by)][-weeks:]

# 리튬: IMF PCPS 리튬 메탈(배터리급 99%) 월평균 $/t. 무료 자동 수집 경로가 없어 수동 시드.
# 새 IMF 발표 시 아래에 한 줄 추가. 출처: IMF Primary Commodity Prices (2026-11-10 발표분까지)
LITHIUM = [
    ["2025-01-01",91267],["2025-02-01",90862],["2025-03-01",89546],["2025-04-01",85250],
    ["2025-05-01",82234],["2025-06-01",77075],["2025-07-01",77346],["2025-08-01",81554],
    ["2025-09-01",84644],["2025-10-01",82990],["2025-11-01",85630],["2025-12-01",95257],
    ["2026-01-01",131371],["2026-02-01",149175],["2026-03-01",155401],["2026-04-01",159973],
    ["2026-05-01",174127],["2026-06-01",166817],["2026-07-01",156809],["2026-08-01",148620],
    ["2026-09-01",144779],["2026-10-01",132771],
]

ITEMS = [
    # key, 이름, 단위, 소수자리, 주기, 수집함수, 출처
    ("gold", "금", "$/온스", 1, "주간", lambda: binance_weekly("XAUUSDT"), "Binance XAU 무기한선물 주봉 종가"),
    ("silver", "은", "$/온스", 2, "주간", lambda: binance_weekly("XAGUSDT"), "Binance XAG 무기한선물 주봉 종가"),
    ("copper", "구리", "$/파운드", 3, "주간", lambda: binance_weekly("COPPERUSDT"), "Binance COPPER 무기한선물 주봉 종가"),
    ("wti", "원유 WTI", "$/배럴", 2, "주간", lambda: weekly_resample(fred("DCOILWTICO")), "FRED DCOILWTICO (EIA 현물가, 주간)"),
    ("brent", "원유 브렌트", "$/배럴", 2, "주간", lambda: weekly_resample(fred("DCOILBRENTEU")), "FRED DCOILBRENTEU (EIA 현물가, 주간)"),
    ("natgas", "천연가스", "$/MMBtu", 2, "주간", lambda: weekly_resample(fred("DHHNGSP")), "FRED DHHNGSP (헨리허브 현물가, 주간)"),
    ("aluminum", "알루미늄", "$/톤", 0, "월간", lambda: fred("PALUMUSDM", "2025-01-01")[-14:], "FRED PALUMUSDM (IMF 월평균)"),
    ("nickel", "니켈", "$/톤", 0, "월간", lambda: fred("PNICKUSDM", "2025-01-01")[-14:], "FRED PNICKUSDM (IMF 월평균)"),
    ("uranium", "우라늄", "$/파운드", 2, "월간", lambda: fred("PURANUSDM", "2025-01-01")[-14:], "FRED PURANUSDM (IMF 월평균)"),
    ("lithium", "리튬", "$/톤", 0, "월간", lambda: LITHIUM, "IMF PCPS 리튬 메탈 월평균 (수동 갱신)"),
]

def pct(a, b):
    return round((a / b - 1) * 100, 2) if b else None

def main():
    items = []
    for key, name, unit, dec, freq, fn, src in ITEMS:
        try:
            series = fn()
        except Exception as e:
            series = []
            src = src + f" (수집 실패: {e})"
        item = {"key": key, "name": name, "unit": unit, "dec": dec, "freq": freq,
                "source": src, "series": series}
        if series:
            last_date, last = series[-1]
            item["last_date"], item["last"] = last_date, last
            item["chg1"] = pct(last, series[-2][1]) if len(series) > 1 else None
            step4 = 4 if freq == "주간" else 1
            item["chg4"] = pct(last, series[-1-step4][1]) if len(series) > step4 else None
            year = last_date[:4]
            prev_year = [v for d, v in series if d[:4] < year]
            base = prev_year[-1] if prev_year else series[0][1]
            item["ytd"] = pct(last, base)
            vals = [v for _, v in series]
            item["high"], item["low"] = max(vals), min(vals)
        items.append(item)
        print(key, item.get("last_date"), item.get("last"), len(series))
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    data = {"updated_at": now.strftime("%Y-%m-%d %H:%M KST"),
            "cycle": "주간 (월간 항목은 IMF 월평균 발표 시)",
            "items": items}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("wrote", path)

if __name__ == "__main__":
    main()

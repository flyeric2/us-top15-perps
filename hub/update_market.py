#!/usr/bin/env python3
"""Hub market widget data: S&P500, Nasdaq Composite, SOX, USD/KRW, JPY100/KRW.
Runs on the same 4-hour cycle as the weather briefing (08/12/16/20 KST)."""
import json, subprocess, sys, urllib.request, datetime, os
REPO = os.path.expanduser("~/us-top15-perps")
SYMS = [("spx","^GSPC","S&P 500"),("nasdaq","^IXIC","나스닥 종합"),("sox","^SOX","필라델피아 반도체")]
def chart(sym):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1mo&interval=1d" % urllib.request.quote(sym)
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    j = json.load(urllib.request.urlopen(req, timeout=20))
    r = j["chart"]["result"][0]; meta = r["meta"]
    closes = [c for c in r["indicators"]["quote"][0]["close"] if c]
    ts = r["timestamp"]
    pts = [{"t": datetime.datetime.fromtimestamp(t).strftime("%m-%d"), "v": round(c,2)}
           for t,c in zip(ts, r["indicators"]["quote"][0]["close"]) if c]
    price = meta.get("regularMarketPrice") or closes[-1]
    prev = closes[-2] if len(closes) > 1 else price
    # if last close equals price (market closed), prev is the one before it
    if abs(closes[-1]-price) < 0.01 and len(closes) > 2:
        prev = closes[-2]
    pct = (price/prev-1)*100 if prev else 0
    return {"value": round(price,2), "pct": round(pct,2), "series": pts[-30:]}
def main():
    out = {"items": {}}
    for key, sym, _ in SYMS:
        try: out["items"][key] = chart(sym)
        except Exception as e: print(key, "fail", e, file=sys.stderr)
    try:
        fx = json.load(open(os.path.join(REPO,"heatmap/fx.json")))
        out["items"]["usd"] = {"value": fx["usd"], "pct": None, "series": []}
        out["items"]["jpy"] = {"value": fx["jpy"], "pct": None, "series": []}
    except Exception as e: print("fx fail", e, file=sys.stderr)
    if len(out["items"]) < 3:
        print("too few items, abort"); return 1
    now = datetime.datetime.now()
    out["updated"] = now.strftime("%m/%d %H:%M")
    path = os.path.join(REPO,"hub/market.json")
    json.dump(out, open(path,"w"), ensure_ascii=False)
    print("wrote", path, out["updated"], list(out["items"]))
    if "--push" in sys.argv:
        def run(*a): subprocess.run(a, cwd=REPO, check=False)
        run("git","pull","--rebase","--autostash")
        run("git","add","hub/market.json")
        r = subprocess.run(["git","diff","--cached","--quiet"], cwd=REPO)
        if r.returncode != 0:
            run("git","commit","-m","hub: 증시 데이터 갱신 (%s)" % now.strftime("%Y-%m-%d %H:%M"))
            run("git","push")
    return 0
if __name__ == "__main__":
    sys.exit(main())

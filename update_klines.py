import json, urllib.request, time, subprocess, os
os.chdir(os.path.expanduser("~/us-top15-perps"))
subprocess.run(["git","pull","-q"])
syms=["AAPLUSDT","GOOGLUSDT","MSFTUSDT","NVDAUSDT","AMZNUSDT","SPCXUSDT","ANTUSDT","AVGOUSDT","METAUSDT","TSLAUSDT","LLYUSDT","BRKBUSDT","WMTUSDT","MUUSDT","SAMSUNGUSDT","VUSDT","JPMUSDT","AMDUSDT","SKHYNIXUSDT","TSMUSDT","ORCLUSDT"]
out={}
out30={}
for s in syms:
    try:
        req=urllib.request.Request(f"https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=30m&limit=48",headers={"User-Agent":"Mozilla/5.0"})
        rows=json.load(urllib.request.urlopen(req,timeout=15))
        out[s]=[[r[0],float(r[4])] for r in rows]
        req=urllib.request.Request(f"https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=1d&limit=30",headers={"User-Agent":"Mozilla/5.0"})
        rows=json.load(urllib.request.urlopen(req,timeout=15))
        out30[s]=[[r[0],float(r[4])] for r in rows]
    except Exception as e:
        print(s,"fail",e)
    time.sleep(0.3)

# MA는 바이낸스 미상장이라 바이비트 선물로 수집
try:
    req=urllib.request.Request("https://api.bybit.com/v5/market/kline?category=linear&symbol=MAUSDT&interval=30&limit=48",headers={"User-Agent":"Mozilla/5.0"})
    rows=json.load(urllib.request.urlopen(req,timeout=15))["result"]["list"]
    out["MAUSDT"]=[[int(r[0]),float(r[4])] for r in reversed(rows)]
except Exception as e:
    print("MAUSDT fail",e)

if len(out)>=15:
    json.dump({"updated":int(time.time()*1000),"data":out,"data30":out30},open("klines.json","w"))
    subprocess.run(["git","add","klines.json"])
    subprocess.run(["git","commit","-qm","data: klines 갱신"])
    subprocess.run(["git","push","-q"])
    print("pushed",len(out))
else:
    print("too few",len(out))

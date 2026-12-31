import json, urllib.request, time, subprocess, os
os.chdir(os.path.expanduser("~/us-top15-perps"))
subprocess.run(["git","pull","--rebase","-q"])
syms=["AAPLUSDT","GOOGLUSDT","MSFTUSDT","NVDAUSDT","AMZNUSDT","SPCXUSDT","ANTUSDT","AVGOUSDT","METAUSDT","TSLAUSDT","LLYUSDT","BRKBUSDT","WMTUSDT","MUUSDT","SAMSUNGUSDT","VUSDT","JPMUSDT","AMDUSDT","SKHYNIXUSDT","TSMUSDT","CSCOUSDT","ABBVUSDT","PLTRUSDT","COSTUSDT","PANWUSDT","KOUSDT","ORCLUSDT","MRKUSDT","TQQQUSDT","SOXLUSDT","TSLLUSDT","BTCUSDT"]
out={}
out30={}
rsi={}
def calc_rsi(closes,period=14):
    if len(closes)<=period: return None
    ag=sum(max(closes[i]-closes[i-1],0) for i in range(1,period+1))/period
    al=sum(max(closes[i-1]-closes[i],0) for i in range(1,period+1))/period
    for i in range(period+1,len(closes)):
        d=closes[i]-closes[i-1]
        ag=(ag*(period-1)+max(d,0))/period
        al=(al*(period-1)+max(-d,0))/period
    return 100.0 if al==0 else 100-100/(1+ag/al)
for s in syms:
    try:
        req=urllib.request.Request(f"https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=30m&limit=48",headers={"User-Agent":"Mozilla/5.0"})
        rows=json.load(urllib.request.urlopen(req,timeout=15))
        out[s]=[[r[0],float(r[4])] for r in rows]
        req=urllib.request.Request(f"https://fapi.binance.com/fapi/v1/klines?symbol={s}&interval=1d&limit=120",headers={"User-Agent":"Mozilla/5.0"})
        rows=json.load(urllib.request.urlopen(req,timeout=15))
        out30[s]=[[r[0],float(r[4])] for r in rows[-30:]]
        v=calc_rsi([float(r[4]) for r in rows])
        if v is not None: rsi[s]=round(v,2)
    except Exception as e:
        print(s,"fail",e)
    time.sleep(0.3)

# PG·GE는 바이낸스 미상장이라 바이비트 선물로 수집(24h·30일·RSI)
for s in ["PGUSDT","GEUSDT"]:
    try:
        req=urllib.request.Request(f"https://api.bybit.com/v5/market/kline?category=linear&symbol={s}&interval=30&limit=48",headers={"User-Agent":"Mozilla/5.0"})
        rows=json.load(urllib.request.urlopen(req,timeout=15))["result"]["list"]
        out[s]=[[int(r[0]),float(r[4])] for r in reversed(rows)]
        req=urllib.request.Request(f"https://api.bybit.com/v5/market/kline?category=linear&symbol={s}&interval=D&limit=120",headers={"User-Agent":"Mozilla/5.0"})
        rows=json.load(urllib.request.urlopen(req,timeout=15))["result"]["list"]
        rows=list(reversed(rows))
        out30[s]=[[int(r[0]),float(r[4])] for r in rows[-30:]]
        v=calc_rsi([float(r[4]) for r in rows])
        if v is not None: rsi[s]=round(v,2)
    except Exception as e:
        print(s,"fail",e)
    time.sleep(0.3)

if len(out)>=24:
    json.dump({"updated":int(time.time()*1000),"data":out,"data30":out30,"rsi":rsi},open("klines.json","w"))
    subprocess.run(["git","add","klines.json"])
    subprocess.run(["git","commit","-qm","data: klines 갱신"])
    r=subprocess.run(["git","push","-q"])
    if r.returncode!=0:
        subprocess.run(["git","pull","--rebase","-q"],check=True)
        subprocess.run(["git","push","-q"],check=True)
    print("pushed",len(out))
else:
    print("too few",len(out))

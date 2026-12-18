import re,json,urllib.request,pathlib,time
s=pathlib.Path("heatmap/index.html").read_text()
ticks=re.findall(r"tick: \"([A-Z]+)\"",s)
def get(t,rng,iv):
    req=urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={rng}&interval={iv}",headers={"User-Agent":"Mozilla/5.0"})
    d=json.load(urllib.request.urlopen(req,timeout=10));r=d["chart"]["result"][0]
    return [[a*1000,b] for a,b in zip(r["timestamp"],r["indicators"]["quote"][0]["close"]) if b]
out={}
for t in ticks:
    out[t]={}
    for k,rng,iv in [("1d","1d","5m"),("ytd","ytd","1d"),("5y","5y","1wk")]:
        try: out[t][k]=get(t,rng,iv)
        except Exception as e: print(t,k,e)
        time.sleep(0.2)
    print(t,[len(v) for v in out[t].values()])
pathlib.Path("heatmap/history.json").write_text(json.dumps(out))

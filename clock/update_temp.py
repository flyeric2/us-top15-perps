import json, urllib.request, subprocess, os, datetime
url="https://api.open-meteo.com/v1/forecast?latitude=37.313&longitude=127.080&current=temperature_2m,relative_humidity_2m,weather_code,is_day&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=Asia%2FSeoul"
try:
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    d=json.load(urllib.request.urlopen(req,timeout=15))
    temp=float(d["current"]["temperature_2m"])
    out={"temp":round(temp),"code":d["current"].get("weather_code"),"is_day":d["current"].get("is_day"),"temp_raw":temp,"hum":round(float(d["current"]["relative_humidity_2m"])),"hi":round(float(d["daily"]["temperature_2m_max"][0])),"lo":round(float(d["daily"]["temperature_2m_min"][0])),"updated":datetime.datetime.now().strftime("%m/%d %H:%M"),"source":"Open-Meteo Seongbok-dong"}
    # FX day-change % for clock highlight (abs>=1% emphasized on page)
    for key,code in [("usd_chg","FX_USDKRW"),("jpy_chg","FX_JPYKRW")]:
        try:
            r=urllib.request.Request(f"https://api.stock.naver.com/marketindex/exchange/{code}",headers={"User-Agent":"Mozilla/5.0"})
            dd=json.load(urllib.request.urlopen(r,timeout=10))
            out[key]=float(dd["exchangeInfo"]["fluctuationsRatio"])
        except Exception:
            pass
    os.chdir(os.path.expanduser("~/us-top15-perps"))
    subprocess.run(["git","pull","--ff-only","-q"],check=False)
    json.dump(out,open("clock/temp.json","w"))
    subprocess.run(["git","add","clock/temp.json"],check=True)
    r=subprocess.run(["git","commit","-qm","clock temp update"],capture_output=True)
    if r.returncode==0:
        subprocess.run(["git","push","-q"],check=True)
    print("temp",out)
except Exception as e:
    print("temp fail",e)

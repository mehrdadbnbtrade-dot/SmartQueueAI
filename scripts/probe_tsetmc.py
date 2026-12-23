import concurrent.futures, json, time
from datetime import datetime, timezone
from pathlib import Path
import requests

targets = {
 "cdn_time":"https://cdn.tsetmc.com/api/StaticData/GetTime",
 "cdn_marketwatch":"https://cdn.tsetmc.com/api/ClosingPrice/GetMarketWatch",
 "cdn_client_type":"https://cdn.tsetmc.com/api/ClientType/GetClientTypeAll",
 "legacy_marketwatch":"https://old.tsetmc.com/tsev2/excel/MarketWatchPlus.aspx?d=0",
 "tsetmc_home":"https://www.tsetmc.com",
 "tse_gateway":"https://webgw.tse.ir",
 "google_control":"https://www.google.com"
}
headers={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
         "Accept":"application/json,text/plain,*/*","Referer":"https://www.tsetmc.com/"}
out=Path("output"); out.mkdir(exist_ok=True)

def check(item):
    name,url=item
    t=time.monotonic(); d={"url":url}
    try:
        r=requests.get(url,headers=headers,timeout=(4,7))
        d.update(status=r.status_code,elapsed_sec=round(time.monotonic()-t,2),
                 content_type=r.headers.get("content-type",""),bytes=len(r.content))
        try:
            payload=r.json()
            d["json_type"]=type(payload).__name__
            if isinstance(payload,dict): d["keys"]=list(payload)[:25]
            elif isinstance(payload,list): d["items"]=len(payload)
            (out/(name+".json")).write_text(json.dumps(payload,ensure_ascii=False),encoding="utf-8")
        except Exception:
            d["sample"]=r.text[:300]
            if name=="legacy_marketwatch":
                (out/"legacy_marketwatch_sample.txt").write_text(r.text[:10000],encoding="utf-8")
    except Exception as e:
        d.update(error=type(e).__name__+": "+str(e),elapsed_sec=round(time.monotonic()-t,2))
    print(name, d.get("status",d.get("error")),flush=True)
    return name,d

with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    results=dict(pool.map(check,targets.items()))
report={"checked_at_utc":datetime.now(timezone.utc).isoformat(),"endpoints":results}
(out/"probe_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("saved output/probe_report.json",flush=True)

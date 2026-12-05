import json,urllib.parse,urllib.request,http.cookiejar,time,statistics
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
cj=http.cookiejar.CookieJar();op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj));op.addheaders=[("User-Agent",UA)]
try: op.open("https://trends.google.com/trends/explore?geo=BR&q=sono")
except Exception: pass
def fetch(url):
    for i in range(4):
        try: return op.open(url,timeout=20).read().decode()
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(8); continue
            raise
    raise RuntimeError("429")
anchor="como acordar cedo"
batches=[["calculadora do sono","despertador inteligente","rotina matinal","acordar cansado"],
         ["ciclo do sono","fases do sono","sono profundo","soneca faz mal"],
         ["inércia do sono","acordar 5 da manhã","sono pesado","despertador com desafio"]]
out={}
for b in batches:
    kws=[anchor]+b
    req={"comparisonItem":[{"keyword":k,"geo":"BR","time":"today 12-m"} for k in kws],"category":0,"property":""}
    r=fetch("https://trends.google.com/trends/api/explore?hl=pt-BR&tz=180&req="+urllib.parse.quote(json.dumps(req)))
    w=[x for x in json.loads(r[5:])["widgets"] if x["id"]=="TIMESERIES"][0]
    r2=fetch("https://trends.google.com/trends/api/widgetdata/multiline?hl=pt-BR&tz=180&req="+urllib.parse.quote(json.dumps(w["request"]))+"&token="+w["token"])
    tl=json.loads(r2[5:])["default"]["timelineData"]
    for i,k in enumerate(kws):
        vals=[p["value"][i] for p in tl]
        out.setdefault(k,[]).append({"mean":round(statistics.mean(vals),1),"last8":round(statistics.mean(vals[-8:]),1),"first8":round(statistics.mean(vals[:8]),1)})
    time.sleep(5)
json.dump(out,open("trends.json","w"),ensure_ascii=False,indent=1)
for k,v in out.items(): print(k,v)

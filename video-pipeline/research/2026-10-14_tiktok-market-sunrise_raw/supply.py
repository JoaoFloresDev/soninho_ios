import json, time, urllib.parse, urllib.request, http.cookiejar, re, sys
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
cj=http.cookiejar.CookieJar()
class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders=[("User-Agent",UA),("Accept-Language","pt-BR,pt;q=0.9")]
opn=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),NoRedir)
opn.addheaders=op.addheaders
op.open("https://www.tiktok.com/").read()
def get(o,url):
    try: r=o.open(url,timeout=20); return r.status, r.read().decode("utf-8","replace")
    except urllib.error.HTTPError as e: return e.code, ""
    except Exception as e: return None, str(e)
terms=["como acordar cedo","como acordar cedo dormindo tarde","como acordar sem sono","como parar de apertar soneca","como acordar cedo e não voltar a dormir","despertador para quem tem sono pesado","app despertador que te obriga a levantar","despertador inteligente","acordar cansado mesmo dormindo bem","por que acordo cansado","ciclo do sono 90 minutos","calculadora do sono","calculadora do sono realmente funciona","inércia do sono","sono leve e sono profundo","qual sono é melhor rem ou profundo","fases do sono","rotina matinal","acordar 5 da manhã","por que a soneca do iphone é 9 minutos","é normal acordar antes do despertador","dormir 6 horas por dia é suficiente","horário para dormir e acordar","acordar com luz natural","não consigo acordar com despertador"]
tags=["acordarcedo","rotinamatinal","sono","soneca","despertador","ciclodosono","dicasdesono","higienedosono","acordar5damanha","sonoprofundo","dormirbem","qualidadedosono","inerciadosono","acordarcansado","despertadorinteligente","fasesdosono","calculadoradosono","morningroutine","sleeptok","sleepcycle","sleepinertia","snooze","dicasdesaude","produtividade","sonoleve"]
out={"tags":{},"discover":{},"youtube":{}}
for t in tags:
    st,b=get(op,"https://www.tiktok.com/api/challenge/detail/?challengeName="+urllib.parse.quote(t)+"&aid=1988")
    try:
        ci=json.loads(b)["challengeInfo"]; out["tags"][t]={"videos":ci["statsV2"]["videoCount"],"views":ci["statsV2"]["viewCount"]}
    except Exception as e: out["tags"][t]={"err":f"{st} {b[:80]}"}
    time.sleep(0.5)
for t in terms:
    slug=re.sub(r"\s+","-",t.strip())
    st,b=get(opn,"https://www.tiktok.com/discover/"+urllib.parse.quote(slug))
    info={"status":st}
    m=re.search(r'"wordDetail":(\{.*?"nlpLanguage":"[a-z]*")',b)
    if m: info["detail"]=m.group(1)[:300]
    out["discover"][t]=info; time.sleep(0.5)
def yt(q, shorts=True):
    u="https://www.youtube.com/results?search_query="+urllib.parse.quote(q)+("&sp=EgIYAQ%253D%253D" if shorts else "")
    st,b=get(op,u)
    m=re.search(r"var ytInitialData = (\{.*?\});</script>",b,re.S)
    if not m: return {"err":st}
    d=json.loads(m.group(1)); res=[]
    def walk(x):
        if isinstance(x,dict):
            if "videoRenderer" in x:
                v=x["videoRenderer"]
                res.append({"title":"".join(r.get("text","") for r in v.get("title",{}).get("runs",[])),
                 "views":v.get("viewCountText",{}).get("simpleText") or "".join(r.get("text","") for r in v.get("viewCountText",{}).get("runs",[])),
                 "age":v.get("publishedTimeText",{}).get("simpleText"),
                 "channel":"".join(r.get("text","") for r in v.get("ownerText",{}).get("runs",[])),
                 "len":v.get("lengthText",{}).get("simpleText")})
                return
            for k,vv in x.items(): walk(vv)
        elif isinstance(x,list):
            for i in x: walk(i)
    walk(d); return res[:12]
for t in terms:
    out["youtube"][t]={"all":yt(t,False)}; time.sleep(1)
json.dump(out,open("supply.json","w"),ensure_ascii=False,indent=1)
print("ok")

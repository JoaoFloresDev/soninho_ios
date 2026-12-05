import json, time, urllib.parse, urllib.request, http.cookiejar, string, sys
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
cj=http.cookiejar.MozillaCookieJar(); 
op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders=[("User-Agent",UA),("Accept-Language","pt-BR,pt;q=0.9")]
op.open("https://www.tiktok.com/").read()
def get(url):
    for i in range(3):
        try: return op.open(url,timeout=15).read().decode("utf-8","replace")
        except Exception as e: time.sleep(1.5)
    return None
def g(q, ds=None):
    u="https://suggestqueries.google.com/complete/search?client=firefox&hl=pt-BR&gl=br&q="+urllib.parse.quote(q)+("&ds="+ds if ds else "")
    r=get(u)
    try: return json.loads(r)[1]
    except: return None
def tt(q):
    u="https://www.tiktok.com/api/search/general/sug/?keyword="+urllib.parse.quote(q)+"&from_page=search&aid=1988&region=BR&app_language=pt-BR"
    r=get(u)
    try: return [s["content"] for s in json.loads(r)["sug_list"]]
    except: return None
seeds=["como acordar cedo","como parar de apertar soneca","despertador inteligente","acordar cansado","ciclo do sono 90 minutos","calculadora do sono","como acordar sem sono","rotina matinal","não consigo acordar com despertador","sono leve sono profundo","acordar 5 da manhã",
 "soneca","acordar","despertador","ciclo do sono","acordo cansado","acordar com energia","fases do sono","inércia do sono","acordar de madrugada","acordar no horário","horário para dormir","dormir 6 horas","acordar sem despertador","alarme para acordar","app despertador","despertador para quem tem sono pesado","sono pesado","por que acordo cansado","como dormir rápido","higiene do sono","luz do sol de manhã","acordar com luz"]
out={"google":{},"google_tiktok":{},"youtube":{},"tiktok":{},"google_alpha":{},"tiktok_alpha":{}}
for s in seeds:
    out["google"][s]=g(s); out["google_tiktok"][s]=g(s+" tiktok"); out["youtube"][s]=g(s,"yt"); out["tiktok"][s]=tt(s)
    time.sleep(0.3)
alpha_seeds=seeds[:11]+["soneca","acordo cansado","sono pesado"]
for s in alpha_seeds:
    for c in string.ascii_lowercase:
        q=s+" "+c
        out["google_alpha"][q]=g(q); out["tiktok_alpha"][q]=tt(q); time.sleep(0.15)
    print("alpha",s,file=sys.stderr)
qs={}
for pre in ["como","por que","pode","quanto","qual","é normal"]:
    for w in ["soneca","despertador","acordar","sono","acordo"]:
        q=pre+" "+w
        qs[q]={"google":g(q),"tiktok":tt(q),"youtube":g(q,"yt")}; time.sleep(0.2)
out["questions"]=qs
json.dump(out,open("suggest.json","w"),ensure_ascii=False,indent=1)
print("done")

import json,re,time,urllib.parse,urllib.request
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36"
terms=list(json.load(open("supply.json"))["youtube"].keys())
out={}
def parse_views(s):
    s=s.lower().replace("\xa0"," ")
    m=re.search(r"(\d[\d.,]*)\s*(mil|mi|bi)?\s*(de )?visualiza",s)
    if not m: return None
    n=float(m.group(1).replace(".","").replace(",",".")) if not m.group(2) else float(m.group(1).replace(",","."))
    mult={"mil":1e3,"mi":1e6,"bi":1e9}.get(m.group(2),1)
    return int(n*mult)
for t in terms:
    req=urllib.request.Request("https://www.youtube.com/results?search_query="+urllib.parse.quote(t)+"&sp=EgIQCQ%253D%253D",headers={"User-Agent":UA,"Accept-Language":"pt-BR"})
    b=urllib.request.urlopen(req,timeout=20).read().decode()
    m=re.search(r"var ytInitialData = (\{.*?\});</script>",b,re.S); d=json.loads(m.group(1))
    acc=[]
    def walk(x):
        if isinstance(x,dict):
            if "shortsLockupViewModel" in x: acc.append(x["shortsLockupViewModel"].get("accessibilityText","")); return
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for i in x: walk(i)
    walk(d)
    def pv(a):
        try: return parse_views(a)
        except Exception: return None
    out[t]=[{"text":a,"views":pv(a)} for a in acc[:15]]
    time.sleep(1)
json.dump(out,open("shorts.json","w"),ensure_ascii=False,indent=1)

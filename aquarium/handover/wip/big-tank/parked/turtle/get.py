import json,urllib.request,urllib.parse,re,os
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'reference-image-lookup/1.0'}
def j(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25))
seen={}
def commons(q):
    u='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(dict(action='query',format='json',generator='search',gsrsearch=q,gsrnamespace=6,gsrlimit=20,prop='imageinfo',iiprop='url|extmetadata|size',iiurlwidth=1024))
    return [(p['title'],p['imageinfo'][0].get('thumburl'),p['imageinfo'][0]['descriptionurl']) for p in j(u).get('query',{}).get('pages',{}).values() if p['title'].lower().endswith(('jpg','jpeg','png'))]
def inat(name,page):
    u='https://api.inaturalist.org/v1/observations?'+urllib.parse.urlencode(dict(taxon_name=name,quality_grade='research',photos='true',order_by='votes',per_page=24,page=page))
    return [(f"iNat {o['id']}",o['photos'][0]['url'].replace('square','large'),o['uri']) for o in j(u)['results'] if o['photos']]
jobs=[lambda q=q:commons(q) for q in ('Chelonia mydas underwater','green sea turtle plastron','green turtle swimming underside','Chelonia mydas head scales')]+[lambda p=p:inat('Chelonia mydas',p) for p in (1,2)]
rows=[]
with ThreadPoolExecutor(4) as ex:
    for f in [ex.submit(x) for x in jobs]:
        try: rows+=f.result()
        except Exception as e: print('ERR',e)
rows=list({r[1]:r for r in rows if r[1]}.values()); print(len(rows))
def dl(i):
    try:
        b=urllib.request.urlopen(urllib.request.Request(rows[i][1],headers=UA),timeout=25).read(); open(f'{i:03d}.jpg','wb').write(b); return i
    except Exception as e: return None
with ThreadPoolExecutor(4) as ex: ok=[i for i in ex.map(dl,range(len(rows))) if i is not None]
json.dump(rows,open('rows.json','w'),indent=0)
from PIL import Image,ImageDraw
good=[]
for i in ok:
    try: good.append((i,Image.open(f'{i:03d}.jpg').convert('RGB')))
    except Exception: pass
W=240;H=170;N=8
for s in range(0,len(good),48):
    part=good[s:s+48]; sh=Image.new('RGB',(W*N,H*((len(part)+N-1)//N)))
    for k,(i,m) in enumerate(part):
        m.thumbnail((W,H)); ImageDraw.Draw(m).text((3,3),str(i),fill=(255,255,0)); sh.paste(m,((k%N)*W,(k//N)*H))
    sh.save(f'sheet{s//48}.jpg')
print(len(good))

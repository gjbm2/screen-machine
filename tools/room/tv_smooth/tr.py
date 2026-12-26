import asyncio,json,sys,urllib.request as u,websockets,collections
async def one(p,n,secs,cats):
    b=json.load(u.urlopen(f'http://127.0.0.1:{p}/json/version',timeout=9))['webSocketDebuggerUrl']; ev=[]
    async with websockets.connect(b,max_size=None) as w:
        await w.send(json.dumps({'id':1,'method':'Tracing.start','params':{'transferMode':'ReportEvents','traceConfig':{'recordMode':'recordUntilFull','includedCategories':cats}}}))
        while json.loads(await w.recv()).get('id')!=1: pass
        await asyncio.sleep(secs); await w.send(json.dumps({'id':2,'method':'Tracing.end'}))
        while True:
            m=json.loads(await w.recv())
            if m.get('method')=='Tracing.dataCollected': ev+=m['params']['value']
            if m.get('method')=='Tracing.tracingComplete': break
    json.dump(ev,open(f'/tmp/tv_smooth/tr-{n}.json','w'))
    c=collections.Counter((e.get('cat','')[:40],e['name'],e['ph']) for e in ev); print(n,len(ev)); 
    for k,v in c.most_common(int((sys.argv+["","",0])[3] or 0) or 0): print('  ',v,*k)
async def m():
    await asyncio.gather(one(19222,"north",float(sys.argv[1]),sys.argv[2].split(",")),one(19223,"south",float(sys.argv[1]),sys.argv[2].split(",")))
asyncio.run(m())

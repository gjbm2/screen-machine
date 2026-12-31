"""keep both windows open until frames flow steadily (no Lab screens)."""
import asyncio,time,aiohttp,sys
c={'devtest-l':0,'devtest-r':0}; T=time.time()
async def w(s,n):
    async with s.ws_connect(f'ws://127.0.0.1:8707/v1/view?screen={n}&w=3840&h=2160&fps=60&exhibit=reef',max_msg_size=0) as ws:
        async for m in ws:
            if m.type==aiohttp.WSMsgType.TEXT: print('%5.0f'%(time.time()-T),n,m.data[:120],flush=True)
            elif m.type==aiohttp.WSMsgType.BINARY: c[n]+=1
async def main():
    async with aiohttp.ClientSession() as s:
        t=[asyncio.create_task(w(s,n)) for n in c]; good=0
        while time.time()-T<float(sys.argv[1]) and good<4:
            a=dict(c); await asyncio.sleep(3); f={n:round((c[n]-a[n])/3) for n in c}; print('%5.0f'%(time.time()-T),f,flush=True); good=good+1 if min(f.values())>20 else 0
        print('steady' if good>=4 else 'not steady'); [x.cancel() for x in t]
asyncio.run(main())

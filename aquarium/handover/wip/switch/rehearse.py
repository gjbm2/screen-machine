import asyncio,json,time,sys,pathlib,os
import smconfig
smconfig.STATE_DIR=pathlib.Path(__file__).parent/'state'
from aquarium.service import config
from aquarium.service import __main__ as M
import aiohttp, dataclasses
E=config.Exhibit
config.EXHIBITS['reef']=dataclasses.replace(config.EXHIBITS['reef'],world='tinyworld:World',cast='tinyworld:Cast')
config.EXHIBITS['jellies']=E('jellies','/Game/Aquarium/Jellies','the jellyfish',world='tinyworld:World',cast='tinyworld:Cast',eye_back=2.0,eye_drop=.2)
was=config.command
def command(o,run,ex='reef'):
    a,cwd=was(o,run,ex); say('engine starts for',ex); return [a[0],str(pathlib.Path(__file__).parent/'fake.py'),*a[3:]],pathlib.Path(__file__).parent
config.command=command
o=config.parse('--port 18707 --link-port 18708 --engine fake --idle-s 5'.split())
T0=time.time(); say=lambda *a: print(f'{time.time()-T0:6.1f}',*a,flush=True)
class V:
    def __init__(s,http,screen,ex,asked): s.name=f'{screen}/{ex}'; s.url=f'ws://127.0.0.1:18707/v1/view?screen={screen}&w=2560&h=1440&fps=60&exhibit={ex}&asked={asked}'; s.http=http; s.n=0; s.st=None
    async def __aenter__(s): s.ws=await s.http.ws_connect(s.url,max_msg_size=1<<26); s.t=asyncio.create_task(s.read()); return s
    async def read(s):
        async for m in s.ws:
            if m.type==aiohttp.WSMsgType.TEXT:
                d=json.loads(m.data); s.st=d['state']; say(s.name,d.get('state'),d.get('why',''))
            else: s.n+=1
    async def close(s): await s.ws.close(); await s.t
    async def until(s,cond,what,t=25):
        e=time.time()+t
        while not cond():
            assert time.time()<e,f'{s.name}: no {what}'
            await asyncio.sleep(.05)
async def go():
    svc_task=asyncio.create_task(M.main(o)); await asyncio.sleep(2)
    async with aiohttp.ClientSession() as h:
        async def st(): return await (await h.get('http://127.0.0.1:18707/api/v1/status')).json()
        a=await V(h,'devtest-l','reef',10).__aenter__(); await a.until(lambda:a.n>30,'reef picture'); s=await st(); assert s['exhibit']=='reef'; run1=s['engine']['run']; say('reef on',a.n)
        b=await V(h,'devtest-r','jellies',20).__aenter__(); await b.until(lambda:b.n>30,'jellies picture'); s=await st(); assert s['exhibit']=='jellies' and s['engine']['run']!=run1 and s['world']['tiny']>0; n=a.n; await asyncio.sleep(1); assert a.n==n and a.st=='off'; say('jellies on; the reef viewer gets nothing')
        r=await V(h,'devtest-l','reef',10).__aenter__(); await asyncio.sleep(3); assert (await st())['exhibit']=='jellies' and r.n==0; say('a reconnect changes nothing'); await r.close()
        await b.close(); await a.until(lambda:a.n>n+30,'reef again'); assert (await st())['exhibit']=='reef'; say('the reef came back by itself')
        s=await st(); say('failures',s['engine']['failures'],'problems',s['engine']['problems'])
        await a.close()
    import signal; os.kill(os.getpid(),signal.SIGTERM); await svc_task
    say('PASS')
import logging; logging.basicConfig(level='WARNING',stream=sys.stderr)
asyncio.run(go())

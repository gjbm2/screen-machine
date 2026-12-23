"""grab.py out.jpg: one picture of what Unreal sends for devtest, without touching anything."""
import asyncio,sys,json,subprocess; sys.path.insert(0,'/home/gjbm2/dev/screen-machine')
import aiohttp
from aquarium.service import protocol as P
async def go():
    buf=b'';keyed=False;n=0
    async with aiohttp.ClientSession() as s, s.ws_connect('ws://127.0.0.1:8707/v1/view?screen=devtest-l&exhibit=reef',max_msg_size=0) as ws:
        
        if len(sys.argv)>2:
            await ws.send_str(json.dumps({"op":"params","daylight":float(sys.argv[2])})); await asyncio.sleep(0.2)
            if sys.argv[1]=="-": return
        await ws.send_str(json.dumps({"op":"idr"}))
        async for m in ws:
            if m.type!=aiohttp.WSMsgType.BINARY: continue
            h=P.unpack_header(m.data[:P.HEADER.size])
            if h.type!=P.VIDEO: continue
            keyed=keyed or bool(h.flags&P.KEY)
            if keyed: buf+=m.data[P.HEADER.size:]; n+=1
            if n>=12: break
    r=subprocess.run(['ffmpeg','-v','error','-y','-f','hevc','-i','-','-vf','select=gte(n\\,8),scale=1920:-1','-frames:v','1','-q:v','3',sys.argv[1]],input=buf,capture_output=True); print(sys.argv[1],n,len(buf),r.stderr.decode()[-300:])
asyncio.run(asyncio.wait_for(go(),20))

import asyncio, sys
from aquarium.service.views import windows
from aquarium.tools import fake_world as fw
V=[windows()[n] for n in ('devtest-l','devtest-r')]
ask=fw.FakeWorld.ask
from aquarium.service.config import quality
set_=[]
async def real(self, op, timeout=120, **f):
    if op=='species' and not set_:
        set_.append(1)
        for k,v in quality()['laptop'].items(): await ask(self,'cvar',name=k,value=str(v))
    if op=='view_open': f.update(V[f['view']])
    return await ask(self, op, timeout, **f)
fw.FakeWorld.ask=real
fw.main()

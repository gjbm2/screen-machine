"""How often auto turns the sun: the times the sun's direction has moved by one STEP, over a day."""
import yaml, numpy as np
from datetime import datetime, timezone, timedelta
from aquarium.service.daylight import Day, STEP
d=Day(yaml.safe_load(open("aquarium/scene/day.yaml"))); d.follows="auto"
t0=datetime(2026,12,23,0,0,tzinfo=timezone.utc); last=None; at=[]
for s in range(0,86400,2):
    v=np.array(d.light(d.on_the_clock(t0+timedelta(seconds=s)))["sun.dir"])
    if last is None or np.abs(v-last).max()>=STEP["sun.dir"]: at.append(s); last=v
h,_=np.histogram(np.array(at)/3600,range(25)); print(h, "turning share of the day %.1f%%, worst hour %.1f%%"%(len(at)*2/864,h.max()*2/36))

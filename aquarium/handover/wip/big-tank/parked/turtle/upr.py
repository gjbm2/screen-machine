import turn as U
from first import start
print("start",start({}),flush=True)
for rx in ({},{15:2.0},{33:.7}):
    for ask in (12,20,35): print(rx,"asked %d"%ask,U.go(rx,ask)[0],flush=True)
print("done",flush=True)

"""Is the house quiet? exit 0 if no screen shows a live picture and the aquarium has no viewers. quiet.py wait: until it is so for 10 s."""
import json,sys,time,urllib.request
def quiet():
    def get(u):
        with urllib.request.urlopen(u,timeout=5) as r: return json.load(r)
    try: live=[s.get('screen') for s in get('http://127.0.0.1:8702/api/state')['sessions']]
    except OSError: live=[]
    try: v=get('http://127.0.0.1:8707/api/v1/status')['viewers']
    except OSError: v=0
    return not live and not v,(live,v)
if __name__=='__main__':
    if sys.argv[1:]!=['wait']: q=quiet(); print(q); sys.exit(0 if q[0] else 1)
    n=0
    while n<3: n=n+1 if quiet()[0] else 0; time.sleep(5)

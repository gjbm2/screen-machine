# put.sh NORTH SOUTH (scene name or art)
python3 - "$1" "$2" <<'P'
import json,sys,urllib.request as u
v={f'screens.{s}':('art' if x=='art' else {'live':{'scene':x,'auto':False}}) for s,x in zip(('north-screen','south-screen'),sys.argv[1:]) if x!='-'}
r=u.Request('http://127.0.0.1:8700/api/v1/room/targets',data=json.dumps({'values':v,'source':'web'}).encode(),method='PUT',headers={'content-type':'application/json'}); u.urlopen(r,timeout=25).read()
P

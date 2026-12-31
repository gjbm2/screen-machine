"""python3 cdp.py PORT SECONDS 'js' : evaluates js in the page (runs on the mini-PC; plain sockets), then prints console and network failures."""
import socket,json,sys,os,base64,struct,time,urllib.request as u
port=int(sys.argv[1]); T=float(sys.argv[2]); js=sys.argv[3]; rel=len(sys.argv)>4
t=[x for x in json.load(u.urlopen(f'http://127.0.0.1:{port}/json/list')) if x['type']=='page'][0]
path=t['webSocketDebuggerUrl'].split(str(port),1)[1]
s=socket.create_connection(('127.0.0.1',port),5)
s.sendall(f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
b=b''
while b'\r\n\r\n' not in b: b+=s.recv(4096)
b=b.split(b'\r\n\r\n',1)[1]
def send(o):
    d=json.dumps(o).encode(); m=os.urandom(4); n=len(d)
    h=b'\x81'+(bytes([0x80|n]) if n<126 else b'\xfe'+struct.pack('>H',n) if n<65536 else b'\xff'+struct.pack('>Q',n))
    s.sendall(h+m+bytes(c^m[i%4] for i,c in enumerate(d)))
def msgs(end):
    global b
    while time.time()<end:
        while len(b)>=2:
            n=b[1]&127; o=2
            if n==126: 
                if len(b)<4: break
                n=struct.unpack('>H',b[2:4])[0]; o=4
            elif n==127:
                if len(b)<10: break
                n=struct.unpack('>Q',b[2:10])[0]; o=10
            if len(b)<o+n: break
            p,b=b[o:o+n],b[o+n:]
            try: yield json.loads(p)
            except Exception: pass
        s.settimeout(max(.05,end-time.time()))
        try: b+=s.recv(1<<20)
        except socket.timeout: return
i=0
for m in ('Runtime.enable','Log.enable','Network.enable'): i+=1; send({'id':i,'method':m})
send({'id':50,'method':'Runtime.evaluate','params':{'expression':js,'awaitPromise':True,'returnByValue':True}})
for m in msgs(time.time()+T):
    if m.get('id')==50: print('=>',json.dumps(m.get('result',{}).get('result',{}).get('value',m.get('result')))[:1500]); 
    k=m.get('method')
    if k in('Runtime.consoleAPICalled',): print('console',m['params']['type'],' '.join(str(a.get('value',a.get('description','')))[:200] for a in m['params']['args'])[:300])
    if k=='Log.entryAdded': e=m['params']['entry']; print('log',e['level'],e['text'][:300],e.get('url','')[:100])
    if k in('Network.webSocketFrameError','Network.loadingFailed','Network.webSocketCreated'): print(k,json.dumps({a:v for a,v in m['params'].items() if a in('errorMessage','errorText','url','blockedReason','corsErrorStatus')})[:300])

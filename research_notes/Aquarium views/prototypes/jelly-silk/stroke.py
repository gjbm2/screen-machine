# one animal, side on, real drawing, every 0.2 s through a stroke: stroke.py PAGE OUT.png
import sys,base64,subprocess
from playwright.sync_api import sync_playwright
s=open(sys.argv[1]).read(); o=sys.argv[2][:-4]; t=o+'_t.html'
def r(a,b):
    global s
    assert s.count(a)==1,a; s=s.replace(a,b)
r("mid=[0,EYE,.1]","mid=(J[0].c?J[0].c.map((x,i)=>x*J[0].size-J[0].ax[i]*.55):[0,EYE,.1])"); r("knob.many=MAXJ;advance(1/60","knob.many=1;advance(1/60"); r("knob.many=many}","knob.many=1}")
r("START[0]=[[-3.2,12.6,.9],[-.3,-.35,.9],.85]","START[0]=[[0,14,0],[.5,0,.8],.85]"); open(t,'w').write(s)
with sync_playwright() as pw:
    b=pw.chromium.launch(args=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"]); p=b.new_page(viewport={"width":480,"height":360})
    p.on("pageerror",lambda e:print("ERROR:",str(e)[:600])); p.on("console",lambda m:print(m.text[:300])); p.goto("file://"+t+"?hold=1&warm=8&in=11")
    w=lambda:p.wait_for_function("window.JL&&JL.busy()===0",timeout=60000)
    w(); last=9
    for _ in range(80):                    # to the start of a stroke
        v=p.evaluate("()=>{show(DONE[DONE.length-1].t);return JL.J[0].open}"); 
        if last-v>.004 and last<5: break
        last=v; p.evaluate("()=>{JL.advance(1/45,6)}"); w()
    for k in range(9):
        u=p.evaluate("()=>{JL.draw();return document.getElementById('c').toDataURL('image/png')}"); open(f"{o}_{k:02d}.png","wb").write(base64.b64decode(u.split(",")[1])); p.evaluate("()=>{JL.advance(1/45,9)}"); w()
    b.close()
subprocess.run(f"ffmpeg -v error -y -i {o}_%02d.png -vf tile=3x3 -frames:v 1 {o}.png",shell=True)

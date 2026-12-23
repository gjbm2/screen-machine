"""Test only: two mbuna outlines traced from photos, four liveries, through the project's own fish builder. Writes to ./glb."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[4]))
import numpy as np
from aquarium.tools import noise as N
from aquarium.tools.assets_fish_cast import hx,mix,fill,live,line,iris,tail,step
from aquarium.tools.assets_fish_shape import Fin,Paired,Shape,distance,parts
from aquarium.tools.assets_surface import Skin,bake,mesh,pack
from aquarium.tools.assets_gltf import write_glb

def lab():
    s=Shape(
     top=[(0,.008),(.015,.024),(.04,.045),(.08,.080),(.12,.108),(.17,.140),(.23,.168),(.29,.186),(.36,.190),(.45,.184),(.55,.162),(.65,.125),(.73,.085),(.79,.058),(.85,.050)],
     bottom=[(0,-.004),(.015,-.016),(.04,-.032),(.08,-.052),(.14,-.075),(.22,-.096),(.31,-.108),(.40,-.112),(.50,-.112),(.60,-.106),(.70,-.082),(.78,-.062),(.85,-.056)],
     width=[(0,.006),(.02,.024),(.06,.042),(.12,.060),(.2,.072),(.3,.076),(.42,.070),(.56,.054),(.70,.032),(.85,.010)],
     eye=(.128,.060,.036),
     dorsal=[Fin([(.29,.315,.225),(.32,.355,.242),(.36,.40,.252),(.46,.50,.236),(.56,.61,.200),(.66,.725,.160),(.73,.80,.145),(.775,.850,.138),(.80,.835,.085)],spines=18,spiny=.80,soft=9,notch=.22)],
     anal=[Fin([(.62,.625,-.125),(.65,.68,-.138),(.70,.76,-.142),(.75,.845,-.138),(.79,.835,-.080)],spines=3,spiny=.25,soft=7,notch=.1)],
     tail=tail([(0,.995,.122),(0,.985,.085),(0,.962,.035),(0,.955,-.005),(0,.962,-.045),(0,.985,-.090),(0,1.0,-.130)],bow=.02,soft=14),
     pectoral=Paired(((.305,-.020),(.315,-.075)),[(.475,.010),(.49,-.025),(.475,-.065),(.44,-.095),(.39,-.110)],out=30,soft=13),
     pelvic=Paired(((.345,-.106),(.385,-.110)),[(.575,-.195),(.54,-.190),(.49,-.165),(.44,-.140)],out=16,soft=5),
     gill=(.300,-.005,.105,.05),mouth=(.040,.002),scale=.0265,scaled_from=.20,detail=.9)
    def colour(part,f):
        x,y=f.x,f.y; Y=hx("#F2C40C")
        if part=="body":
            c=mix(fill(f,hx("#EDBE10")),hx("#E8A81A"),step(.55,1,f.t)*step(.4,.8,x)*.6)
            c=mix(c,hx("#F6D23A"),(1-step(.0,.35,f.t))*.4)
            c=mix(c,hx("#E8B898"),(1-step(.0,.10,x+.4*abs(y)))*.8)
            c=mix(c,hx("#C8C8B4"),f.spot*step(.35,.45,x)*step(.9,.6,x)*np.exp(-((f.t-.55)/.28)**2)*.55)
            c=mix(c,hx("#D9D6C0"),step(.62,.95,f.t)*step(.30,.12,x)*.45)
            return Skin(live(c,f,.7),rough=.40-.08*f.spot,metal=.16*step(.32,.2,x)+.05)
        if part=="dorsal":
            c=mix(fill(f,Y),hx("#0B0A10"),step(.24,.34,f.t)*(1-step(.80,.87,f.t))); c=mix(c,hx("#EDE8C4"),step(.80,.88,f.t))
        elif part=="anal":
            c=mix(fill(f,Y),hx("#0B0A12"),step(.25,.45,f.t)); c=mix(c,hx("#BFC4EC"),step(.93,.97,f.t))
        elif part=="pelvic": c=mix(fill(f,hx("#0E0D16")),hx("#C4C6EE"),1-step(.05,.14,f.spot))
        elif part=="tail":
            c=mix(fill(f,Y),hx("#C9B24A"),f.t*.5); c=mix(c,hx("#E8E8F0"),f.rim*(.5+.5*np.cos(f.t*40))**3*step(.3,.5,f.t)*.6)
        else: c=fill(f,hx("#E8D48A"))
        return Skin(live(c,f,.4),rough=.45)
    return s,colour,iris("#B9A24A","#2C2418","#0A0808")

def zebra(kind):
    s=Shape(
     top=[(0,.004),(.012,.024),(.03,.046),(.06,.078),(.10,.108),(.15,.130),(.21,.142),(.28,.147),(.38,.146),(.48,.134),(.58,.110),(.68,.078),(.75,.054),(.81,.046)],
     bottom=[(0,-.010),(.012,-.026),(.03,-.040),(.06,-.058),(.10,-.074),(.16,-.090),(.24,-.104),(.34,-.112),(.45,-.106),(.56,-.092),(.66,-.078),(.75,-.060),(.81,-.054)],
     width=[(0,.010),(.02,.034),(.06,.056),(.12,.072),(.2,.080),(.3,.080),(.42,.072),(.56,.054),(.68,.034),(.81,.011)],
     eye=(.099,.036,.022),
     dorsal=[Fin([(.25,.265,.170),(.28,.31,.186),(.38,.42,.188),(.48,.53,.172),(.58,.635,.142),(.66,.74,.122),(.72,.795,.104),(.76,.815,.075),(.775,.795,.050)],spines=17,spiny=.76,soft=9,notch=.12)],
     anal=[Fin([(.56,.565,-.105),(.60,.625,-.120),(.65,.72,-.124),(.71,.80,-.112),(.755,.79,-.068)],spines=3,spiny=.25,soft=8,notch=.08)],
     tail=tail([(0,.965,.076),(0,.985,.060),(0,.982,.025),(0,.972,-.010),(0,.975,-.050),(0,.972,-.090),(0,.945,-.115)],bow=.03,soft=14),
     pectoral=Paired(((.255,-.020),(.265,-.070)),[(.40,.020),(.42,-.015),(.41,-.055),(.38,-.085),(.33,-.100)],out=30,soft=14),
     pelvic=Paired(((.285,-.100),(.32,-.108)),[(.47,-.165),(.44,-.160),(.40,-.145),(.36,-.130)],out=16,soft=5),
     gill=(.245,-.010,.095,.05),mouth=(.036,-.022),scale=.0265,scaled_from=.18,ridge=(1.0,.92),detail=.9)
    centres=[(.275,.030),(.395,.030),(.515,.029),(.625,.026),(.705,.020)]
    def bars(x,y,n):
        w=np.zeros_like(x); xx=x+.012*n+.05*(y-.03)
        for c,h in centres: w=np.maximum(w,1-step(h*.55,h*.85,np.abs(xx-c)))
        return w
    def colour(part,f):
        x,y=f.x,f.y; ragged=f.fine*.6+f.soft*.6
        if kind=="dem": pale,dark,rim=hx("#3E9CF0"),hx("#070A1C"),hx("#8FD0FF")
        elif kind=="cobalt": pale,dark,rim=hx("#7FB6F2"),hx("#5C8FDC"),hx("#CFE6FF")
        else: pale,dark,rim=hx("#F28A2A"),hx("#E0701C"),hx("#FFC98A")
        if part=="body":
            c=fill(f,dark)
            if kind=="dem":
                k=bars(x,y,ragged)*step(-.055,-.035,y)*step(.135,.12,y)
                c=mix(c,hx("#1E2C8C"),step(.24,.05,x)*step(.45,.8,f.t)*.7+step(.72,.80,x)*.45)
                c=mix(c,pale*(1+.25*f.spot[...,None]),k)
                for p in ([(.045,.033),(.055,.036)],[(.085,.085),(.10,.092)],[(.155,.118),(.185,.108),(.205,.088)],[(.140,.030),(.155,.026)],[(.205,.03),(.225,.0),(.215,-.03)]):
                    c=mix(c,hx("#4FB4F4"),line(distance(x,y,p),.0075,.006)*.85)
            else:
                c=mix(c,pale,step(.15,.7,f.t)); k=bars(x,y,ragged)
                c=mix(c,dark*(.62 if kind=="cobalt" else .9),(1-k)*step(.24,.29,x)*step(.8,.7,x)*(.55 if kind=="cobalt" else .15)*step(-.09,-.03,y))
                c=mix(c,hx("#D8E8FA") if kind=="cobalt" else hx("#FFD0A0"),step(.7,1,f.t)*.4)
            return Skin(live(c,f,.8),rough=.40-.08*f.spot,metal=.10)
        if part in("dorsal","anal"):
            c=mix(fill(f,dark*1.1),pale,.15 if kind=="dem" else .4*f.rim); c=mix(c,rim,step(.92,.955,f.t))
            if part=="anal": 
                d=np.hypot(x-.70,(y+.098)); c=mix(c,hx("#F4C22A"),1-step(.008,.011,d)); 
        elif part=="pelvic": c=mix(fill(f,dark),rim,1-step(.05,.14,f.spot))
        elif part=="tail": c=mix(fill(f,dark*1.1),pale,f.rim*.55*step(.2,.5,f.t)); c=mix(c,rim,step(.955,.98,f.t))
        else: c=fill(f,mix(np.array([.4,.4,.45])[None],pale[None],.5)[0] if False else pale*.5+.12)
        return Skin(live(c,f,.4),rough=.45)
    return s,colour,iris("#C06A3A","#3A2018","#08080C")
CAST={"lab":lab,"dem":lambda:zebra("dem"),"cobalt":lambda:zebra("cobalt"),"red":lambda:zebra("red")}
for name in sys.argv[1:] or CAST:
    s,c,i=CAST[name](); ps=parts(s,c,i,seed=3); w=h=1024
    pack(ps,w,h); b,n,o=bake(ps,w,h); m=mesh(ps,w,h)
    write_glb(Path(f"glb/{name}.glb"),name,m["verts"],m["faces"],m["normals"],m["uv"],m["colours"],base=b,normal=n,orm=o)
    print(name,len(m["faces"]),flush=True)

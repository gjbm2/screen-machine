"""Changed shaders without an engine: dxc on each, inside a function of the shape a Custom node gets; and fish_move.hlsl itself, as C++, on real spines."""
import sys, subprocess, ctypes, json, re
from pathlib import Path
from unittest.mock import MagicMock
import numpy as np
P=Path(__file__).resolve().parent; R=P/"tree"; S=P/"shader"
sys.path[:0]=[str(R),str(R/"aquarium/unreal/Python")]
sys.modules["unreal"]=MagicMock()
import aq_materials as M
M.PROJECT=str(R/"aquarium/unreal")
look={**M.LOOK,"SURFACE_M":2.0}
priv=R/"aquarium/unreal/Plugins/SMAquarium/Shaders/Private"
dxc=str(sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1])
win=lambda p: subprocess.run(["wslpath","-w",str(p)],capture_output=True,text=True).stdout.strip()
sample=(priv/"SMSeaSample.ush").read_text().replace("#pragma once","")
ok=True
def dx(name,text,*args):
    global ok
    f=S/(name+".hlsl"); f.write_text(text)
    p=subprocess.run([dxc,*args,"-HV","2021","-Fo",win(S)+"\\"+name+".dxil",win(f)],capture_output=True,text=True,errors="replace")
    ok&=p.returncode==0; print(name,"compiles" if p.returncode==0 else "DOES NOT COMPILE",(p.stdout+p.stderr).strip()[:1500])
def node(name,files,ins,outs=""):
    args,decl,sig,k=[],"",[],0
    for q in ins.split(","):
        ty,n=q.split()
        if ty.startswith(("Texture","Sampler")): decl+=f"{ty} g{n};\n"; args.append("g"+n)
        else: sig.append(f"{ty} i{n} : A{k}"); args.append("i"+n); k+=1
    o=[x.split() for x in outs.split(",") if x.strip()]
    dx(name,"#define PI 3.14159265358979\n"+sample+decl+f"float3 Node({ins}{''.join(', inout '+a+' '+b for a,b in o)})\n{{\n{M.code(files,look)}\n}}\nfloat4 main({', '.join(sig)}) : SV_Target\n{{\n"+"".join(f"{a} {b}=0;\n" for a,b in o)
       +f"float3 r=Node({', '.join(args+[b for _,b in o])}); return float4(r{''.join('+'+b for _,b in o)},1);\n}}\n","-T","ps_6_6","-E","main")
sea="Texture2DArray SeaMove, SamplerState SeaMoveSampler, Texture2DArray SeaSlope, SamplerState SeaSlopeSampler"
node("surface",("surface",),f"float4 Sun, float4 Sky, {sea}, float3 WP, float3 Cam, float3 Fwd, float Near, float3 Calm, float4 S0, float Phase, float4 SunColor")
node("fish_move",("fish_move",),"float4 Sun, float4 Sky, float3 LP, float3 VC, float Phase, float Amp, float Pect, float Pamp, float3 K, float4 Wave, float4 Fin","float Turn")
usf=(priv/"SMSea.usf").read_text().replace('#include "/Engine/Private/Common.ush"',"#define PI 3.14159265358979\nfloat Square(float x){return x*x;}").replace('#include "SMSeaSample.ush"',sample)
for d,e in (("SPECTRUM","SpectrumCS"),("MODULATE","ModulateCS"),("FFT","FftCS"),("UNPACK","UnpackCS"),("MIP","MipCS")):
    dx("SMSea_"+e,"".join(f"#define {x} {int(x==d)}\n" for x in ("SPECTRUM","MODULATE","FFT","UNPACK","MIP"))+"#define SEA_SIZE 128\n"+usf,"-T","cs_6_6","-E",e)
# ---- the fish
SHIM="""
#include <cmath>
struct float2{float x,y;float2(){}float2(float a,float b):x(a),y(b){}};
struct float3{union{struct{float x,y,z;};struct{float r,g,b;};};float3(){}float3(float a):x(a),y(a),z(a){}float3(float a,float b_,float c):x(a),y(b_),z(c){}};
struct float4{float x,y,z,w;float4(float a,float b,float c,float d):x(a),y(b),z(c),w(d){}};
#define O(op) static float3 operator op(float3 a,float3 b){return float3(a.x op b.x,a.y op b.y,a.z op b.z);} static float2 operator op(float2 a,float2 b){return float2(a.x op b.x,a.y op b.y);}
O(+) O(-) O(*) O(/)
static float2 operator*(float k,float2 a){return float2(k*a.x,k*a.y);} static float2 operator*(float2 a,float k){return k*a;} static float2& operator+=(float2&a,float2 b){a=a+b;return a;}
static float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static float clamp(float a,float l,float h){return a<l?l:a>h?h:a;} static float3 clamp(float3 a,float l,float h){return float3(clamp(a.x,l,h),clamp(a.y,l,h),clamp(a.z,l,h));}
static float3 sin(float3 a){return float3(sinf(a.x),sinf(a.y),sinf(a.z));} static float sin(float a){return sinf(a);} static float cos(float a){return cosf(a);}
static float saturate(float a){return clamp(a,0,1);} static float sign(float a){return a>0?1:a<0?-1:0;} static void sincos(float a,float&s,float&c){s=sinf(a);c=cosf(a);}
#define abs fabsf
#define pow powf
#define PI 3.14159265358979f
"""
body=(R/"aquarium/unreal/Shaders/fish_move.hlsl").read_text()
body=re.sub(r"(?<=[ (,])(\d+\.\d+)(?![\df])",r"\1f",body)
(S/"fish.cpp").write_text(SHIM+"static float3 node(float3 LP,float3 VC,float Phase,float Amp,float Pect,float Pamp,float3 K,float4 Wave,float4 Fin,float&Turn){\n"+body+"\n}\n"
 'extern "C" void run(int n,const float*p,const float*red,const float*a,const float*w,const float*fin,float*out){for(int i=0;i<n;i++){float t;float3 o=node(float3(p[3*i],p[3*i+1],p[3*i+2]),float3(red[i],0,0),a[0],a[1],a[2],a[3],float3(a[4],a[5],a[6]),float4(w[0],w[1],w[2],w[3]),float4(fin[0],fin[1],0,0),t);out[4*i]=o.x;out[4*i+1]=o.y;out[4*i+2]=o.z;out[4*i+3]=t;}}\n')
subprocess.run(["g++","-O2","-shared","-fPIC","-w","-o",str(S/"fish.so"),str(S/"fish.cpp")],check=True)
lib=ctypes.CDLL(str(S/"fish.so")); fp=ctypes.POINTER(ctypes.c_float)
def move(p,red,a,w,fin=(0,0)):
    A=[np.ascontiguousarray(x,np.float32) for x in (p,red,a,w,fin)]; out=np.zeros((len(p),4),np.float32)
    lib.run(len(p),*[x.ctypes.data_as(fp) for x in A],out.ctypes.data_as(fp)); return out
s=np.linspace(0,1,101); spine=np.c_[50-100*s,0*s,0*s]; zero=np.zeros(101)
w=(.025,-.065,.14,1/.93)
rest=move(np.r_[spine,spine+[0,5,10]],np.zeros(202),[.3,0,0,0,0,0,0],w); print("at rest the most a point moves %.5f cm, turn %.5f"%(np.abs(rest[:,:3]).max(),np.abs(rest[:,3]).max())); ok&=np.abs(rest).max()<1e-3
ray=move(np.r_[spine,spine],np.ones(202),[.3,1,.2,1,0,0,0],(.15,1.5,.4,-1)); print("a ray: finite",np.isfinite(ray).all(),"most %.1f cm"%np.abs(ray[:,:3]).max())
def shape(K,amp=0,phase=0): return spine+move(spine,zero,[phase,amp,0,0,*K],w)[:,:3]
for name,K in (("right 1",(1,1,0)),("full",(1,1,1)),("S",(0,.3,-.3))):
    q=shape(K); L=np.linalg.norm(np.diff(q,axis=0),axis=1).sum(); print(f"{name}: length {L:.2f} cm of 100, snout to y {q[0,1]:+.1f}, tail to y {q[-1,1]:+.1f}, head turned {np.degrees(np.arctan2(*(q[0]-q[10])[[1,0]])):+.0f} deg"); ok&=abs(L-100)<1.5
np.save(S/"ok.npy",ok)
# ---- what the world really asks: every species over some minutes, against its limit
if "world" in sys.argv:
    from aquarium.service import protocol as Pr
    from aquarium.service.world.sim import World
    wd=World(P/"scene_new",3); a=wd.animals; names=np.array([x["name"] for x in wd.cast.species]); sp=wd.cast.sp; far={}
    ghost=np.r_[spine[::10],spine[::10]+[0,0,25],spine[::10]-[0,0,25]]; top={}
    for t in range(60*150):
        if t in (600,3600): [wd.event(e) for e in ("shark","trevally")]
        if t in (2400,): [wd.event(e) for e in ("fusiliers","eagle_ray")]
        wd.step()
        if t%5: continue
        rec=P2=None
        on=np.flatnonzero(a.active); k=np.clip(a.bends.K[on]/Pr.FULL_K,-1,1)
        for n in range(len(names)):
            j=on[sp[on]==n]
            if not len(j): continue
            kk=k[sp[on]==n]; top[n]=np.maximum(top.get(n,0),np.abs(kk).max(0)*Pr.FULL_K)
            b=np.unique(np.r_[np.abs(kk).sum(1).argmax(),np.abs(kk[:,0]).argmax(),(np.abs(kk).sum(1)+a.amp[j]).argmax()])
            wv=wd.cast.species[n]["wave"]; W=(*wv["half_amp"],1/wv["wavelengths_bl"]) if wv["kind"]=="body" else (wv["tip_half_amp"],wv["tip_power"],wv["waves_per_chord"],-1)
            for i in b:
                o=move(ghost if W[3]>0 else ghost*[1,1,0]+[0,40,0],np.zeros(len(ghost)) if W[3]>0 else np.ones(len(ghost)),[a.phase[j[i]]%1,min(a.amp[j[i]],1),a.pect[j[i]]%1,min(a.pamp[j[i]],1),*kk[i]],W); far[n]=max(far.get(n,0),float(np.linalg.norm(o[:,:3],axis=1).max())*a.L[j[i]])
    for n in sorted(far): lim=wd.cast.species[n]["wpo_cm"]; bad=far[n]>lim; ok&=not bad; print(f"  {names[n]:15s} curvature up to {np.round(top[n],1)}, a vertex moves {far[n]:5.1f} cm, limit {lim}{'  OVER' if bad else ''}")
print("ALL OK" if ok else "NOT OK"); sys.exit(not ok)

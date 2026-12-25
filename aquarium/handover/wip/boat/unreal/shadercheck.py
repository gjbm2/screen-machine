"""Every shader of the boat through Microsoft's compiler, off the card and without an engine, in the shape that the
engine gives it. After: python apply.py --to DIR.     python shadercheck.py DIR [names that hold this]"""
import subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import MagicMock
R=Path(sys.argv[1]).resolve(); sys.path[:0]=[str(R),str(R/'aquarium/unreal/Python')]; sys.modules['unreal']=MagicMock()
import aq_materials as M
M.PROJECT=str(R/'aquarium/unreal'); LOOK={**M.LOOK,'SURFACE_M':2.0,'FINE':0}; priv=R/'aquarium/unreal/Plugins/SMAquarium/Shaders/Private'
dxc=str(sorted(Path('/mnt/c/Program Files (x86)/Windows Kits/10/bin').glob('*/x64/dxc.exe'))[-1]); T=Path(tempfile.mkdtemp(dir=R)); bad=0
win=lambda p: subprocess.run(['wslpath','-w',str(p)],capture_output=True,text=True).stdout.strip()
COMMON='#define PI 3.14159265358979\nfloat Square(float x){return x*x;}\n'; sea=(priv/'SMSeaSample.ush').read_text().replace('#pragma once',''); wake=(priv/'SMWakeSample.ush').read_text().replace('#pragma once','')
ONLY=sys.argv[2:]
def dx(name,text,*args):
    global bad
    if ONLY and not any(o in name for o in ONLY): return
    f=T/(name+'.hlsl'); f.write_text(text); p=subprocess.run([dxc,*args,'-HV','2021','-Fo',win(T)+'\\'+name+'.dxil',win(f)],capture_output=True,text=True,errors='replace')
    bad+=p.returncode!=0; print(name,'compiles' if p.returncode==0 else 'DOES NOT COMPILE',(p.stdout+p.stderr).strip()[:1500])
usf=(priv/'SMWake.usf').read_text(); passes=dict(RIDE='RideCS',PRESS='PressCS',FFT='FftCS',TRAVEL='TravelCS',LAND='LandCS',UNPACK='UnpackCS',MIP='MipCS',PARCELS='ParcelsCS',GATHER='GatherCS',SHADE='ShadeCS',MARCH='MarchCS')
for inc,by in (('"/Engine/Private/Common.ush"',COMMON),('"SMSeaSample.ush"',sea),('"SMWakeSample.ush"',wake)): usf=usf.replace('#include '+inc,by)
for d,e in passes.items(): dx(e,''.join(f'#define {x} {int(x==d)}\n' for x in passes)+usf,'-T','cs_6_6','-E',e)
ENGINE='struct FP{float3x3 TangentToWorld;float TwoSidedSign;}; static FP Parameters; struct FV{uint StateFrameIndex;}; static FV View; float3 UnpackNormalMap(float4 t){return float3(t.xy*2-1,1);}\n'
def node(name,files,ins,outs='',fine=0):
    args,decl,sig=[],'',[]
    for k,q in enumerate(ins.split(',')):
        ty,n=q.split()
        if ty.startswith(('Texture','Sampler')): decl+=f'{ty} g{n};\n'; args.append('g'+n)
        else: sig.append(f'{ty} i{n} : A{k}'); args.append('i'+n)
    o=[x.split() for x in outs.split(',') if x.strip()]; w=lambda t,n:n+('' if t=='float' else '.xyxy' if t=='float2' else '.xyzz')
    dx(name,COMMON+sea+wake+ENGINE+decl+f"float3 Node({ins}{''.join(', inout '+a+' '+b for a,b in o)})\n{{\n{M.code(files,{**LOOK,'FINE':fine})}\n}}\nfloat4 main({', '.join(sig)}) : SV_Target\n{{\n"+''.join(f'{a} {b}=0;\n' for a,b in o)
       +f"float3 r=Node({', '.join(args+[b for _,b in o])}); return float4(r,1){''.join('+'+w(a,b) for a,b in o)};\n}}\n",'-T','ps_6_6','-E','main')
S2='float4 Sun, float4 Sky, '; tex=lambda *n: ', '.join(f'Texture2DArray Sea{x}, SamplerState Sea{x}Sampler' for x in n); t2=lambda *n: ', '.join(f'Texture2D {x}, SamplerState {x}Sampler' for x in n); at='float3 WP, float3 Cam, float3 Fwd, float Near'
node('surface',('surface',),f"{S2}{tex('Move','Slope','Wake','Wash')}, {at}, float3 Calm, float4 S0, float Phase, float4 SunColor")
for fine in (0,1): node(f'surface_move_{fine}',('surface_move',),f"{S2}{tex('Move','Wake')}, float3 Calm, float3 Own, float3 Hub, float4 S0, float Phase",fine=fine)
node('sun_light',('sun_light',),f"{S2}{tex('Caustic','Wake')}, float3 WP, float3 Cam, float Caustics, float Rays")
node('water_volume',('water_volume',),f"{S2}{tex('Wake')}, {at}, float4 SunColor",'float3 Albedo')
node('boat_move',('boat_move',),f"{S2}float3 LP, float3 VC, {tex('Wake')}, Texture2DArray NowWake, SamplerState NowWakeSampler, float Clock")
node('boat',('boat',),f"{S2}{tex('Wake','Move')}, {t2('BaseTex','NormalTex','OrmTex')}, {at}, float2 UV, float3 VC, float3 LP, float4 S0, float Phase, float4 Bright",'float3 Nrm, float Rough, float Spec, float Ao, float3 Glow')
node('wash_move',('wash_move',),f"{S2}{tex('Wake')}, float3 Own",'float2 At'); node('wash',('wash',),f"{S2}{tex('Wash')}, {tex('Wake')}, {at}, float4 SunColor, float2 At, float Depth, float Own",'float Cover')
sys.exit(bad)

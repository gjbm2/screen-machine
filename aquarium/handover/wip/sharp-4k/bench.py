import sys,time,importlib,json,pathlib,os
sys.path.insert(0,'/home/gjbm2/dev/screen-machine'); sys.path.insert(0,str(pathlib.Path(__file__).parent))
import numpy as np
from stream_service.tools import fxtest as F
from stream_service.plugins.base import Source
from stream_service.plugins._lib.cuda import launch_2d
from stream_service.gpu import raw_module, RenderContext
from cand import SRC
from PIL import Image
OUT=pathlib.Path(__file__).parent/'pics'; OUT.mkdir(exist_ok=True)
W,H=3840,2160
def cls_of(n):
    m=importlib.import_module(f'stream_service.plugins.sources.{n}')
    c=[v for v in vars(m).values() if isinstance(v,type) and issubclass(v,Source) and v.__module__==m.__name__]
    return c[0]
def frames(name,w,h,n=12):
    ctx=RenderContext(1,w,h,30,prealloc_buffers=0); r=[]
    with ctx.device,ctx.stream:
        c=cls_of(name); s=c(); F.listen(s,ctx,at=3.0)
        s.setup(ctx,c.validate({'render_scale':1.0} if 'render_scale' in c.param_props() else {}))
        o=ctx.new_frame()
        for i in range(n):
            s.render(i/30,0.0 if i==0 else 1/30,o); ctx.stream.synchronize(); time.sleep(.02)
            if i>=n-2: r.append(ctx.cp.asnumpy(o))
        s.close()
    return r
def lum(a): return a[...,0]*.2126+a[...,1]*.7152+a[...,2]*.0722
def hf(l):                       # energy between 4K neighbours: detail only a sharp 4K picture has
    return float(np.mean(np.abs(np.diff(l,axis=0)[:,:-1]))+np.mean(np.abs(np.diff(l,axis=1)[:-1])))
def ssim(a,b):
    def g(x):
        c=np.cumsum(np.cumsum(np.pad(x.astype(np.float64),((1,0),(1,0))),0),1); return (c[7:,7:]-c[:-7,7:]-c[7:,:-7]+c[:-7,:-7])/49
    ma,mb=g(a),g(b)
    va,vb,c=g(a*a)-ma*ma,g(b*b)-mb*mb,g(a*b)-ma*mb
    return float(np.mean((2*ma*mb+6.5)*(2*c+58.5)/((ma*ma+mb*mb+6.5)*(va+vb+58.5))))
import cupy as cp
CANDS={'bilinear':[('k_bil',0,0)],'cubic0':[('k_cub',0,0)],'cubic.6':[('k_cub',.6,.12)],'cubic1':[('k_cub',1.0,.12)],'cubic1.5':[('k_cub',1.5,.12)],'easu':[('k_easu',0,0)],'easu+rcas.5':[('k_easu',0,0),('k_rcas',.5,0)],'easu+rcas.87':[('k_easu',0,0),('k_rcas',.87,0)]}
def up(a,which):
    with cp.cuda.Device(1):
        x=cp.asarray(a); 
        for k,s,sl in CANDS[which]:
            o=cp.empty((H,W,4),cp.uint8); h,w=x.shape[:2]
            launch_2d(raw_module(SRC).get_function(k),W,H,(x,o,np.int32(w),np.int32(h),np.int32(W),np.int32(H),np.float32(s),np.float32(sl))); x=o
        return cp.asnumpy(x)
if __name__=='__main__':
    if sys.argv[1]=='time':
        with cp.cuda.Device(1):
            x=cp.asarray(np.random.default_rng(0).integers(0,255,(1080,1920,4),dtype=np.uint8))
            o=cp.empty((H,W,4),cp.uint8); o2=cp.empty((H,W,4),cp.uint8)
            for k in ('k_bil','k_cub','k_easu','k_rcas'):
                f=raw_module(SRC).get_function(k); src=o2 if k=='k_rcas' else x
                a=(src,o,np.int32(src.shape[1]),np.int32(src.shape[0]),np.int32(W),np.int32(H),np.float32(1),np.float32(.12)); t=[]
                for i in range(30):
                    e0,e1=cp.cuda.Event(),cp.cuda.Event(); e0.record(); launch_2d(f,W,H,a); e1.record(); e1.synchronize(); t.append(cp.cuda.get_elapsed_time(e0,e1)); time.sleep(.01)
                print(k,round(float(np.median(t)),2),'ms')
        sys.exit()
    for name in sys.argv[1:]:
        try:
            tr=frames(name,W,H); lo=frames(name,1920,1080)
        except Exception as e: print(name,'ERR',type(e).__name__,str(e)[:150]); continue
        T=[lum(t[...,:3].astype(np.float32)) for t in tr]; q=lambda l:l[540:1620:1,960:2880:1]
        T=[q(t) for t in T]; ht=hf(T[1]); ft=float(np.mean(np.abs(T[1]-T[0])))
        row=[]
        for c in CANDS:
            u=[up(l,c) for l in lo]; U=[q(lum(x[...,:3].astype(np.float32))) for x in u]
            row.append(f"{c}: {10*np.log10(65025/max(1e-9,np.mean((U[1]-T[1])**2))):.1f}dB ssim {ssim(U[1],T[1]):.3f} detail {hf(U[1])/ht:.2f} flick {np.mean(np.abs(U[1]-U[0]))/max(ft,1e-3):.2f}")
            if c in ('bilinear','cubic1','easu+rcas.5'): Image.fromarray(u[1][800:1200,1600:2200,:3]).save(OUT/f'{name}-{c}.png')
        Image.fromarray(tr[1][800:1200,1600:2200,:3]).save(OUT/f'{name}-true.png')
        print(name,*row,sep='\n   ',flush=True)

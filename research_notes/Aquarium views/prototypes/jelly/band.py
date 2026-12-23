# smooth vertical ramps, dithered like SMRgbToNv12 (+-half code), through x265 8-bit; measure banding = run of identical code after smoothing vs ideal slope
import numpy as np,subprocess,sys
W,H,F=640,1440,24
def code(l): return np.where(l<=.0031308,12.92*l,1.055*np.maximum(l,1e-9)**(1/2.4)-.055)*255
def enc(v): 
    s=v/255; return np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4)
def r11(l,bits):  # round to nearest with given mantissa bits
    e=np.floor(np.log2(np.maximum(l,1e-6))); st=2.0**(e-bits); return np.round(l/st)*st
rng=np.random.default_rng(0)
def src(c0,c1,q):
    t=np.linspace(0,1,H)[:,None,None]
    lin=enc(np.array(c0)[None,None]*(1-t)+np.array(c1)[None,None]*t)
    if q: lin=np.stack([r11(lin[...,0],6),r11(lin[...,1],6),r11(lin[...,2],5)],-1)
    return np.repeat(code(lin),W,1)
def steps(img):  # img HxWx3 float; column mean per row, largest step in one row and residual from ideal over 32-row window
    return img.mean(1)
for name,c0,c1 in (('litblue',(40,120,235),(8,40,170)),('nearblack',(1,6,14),(0,1,3))):
  for q in (0,1):
    s=src(c0,c1,q); raw=b''.join(np.clip(np.floor(s+rng.random(s.shape)),0,255).astype(np.uint8).tobytes() for _ in range(F))
    ideal=src(c0,c1,0).mean(1)
    for crf in ((0,'b')):
        rate='1500k'  # 120 Mb/s at 2560x1440x60 ~ .54 bit/px ; here 640x1440x60 -> 30 Mb/s
        rate={0:'30000k','b':'5000k'}[crf]
        cmd=['ffmpeg','-v','error','-y','-threads','2','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','60','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx265','-preset','fast','-b:v',rate,'-x265-params','pools=3:log-level=error:vbv-maxrate=%s:vbv-bufsize=%s'%(rate[:-1],int(rate[:-1])//4),'band/x.mp4']
        subprocess.run(cmd,input=raw,check=True)
        o=subprocess.run(['ffmpeg','-v','error','-i','band/x.mp4','-vf','scale=in_color_matrix=bt709:in_range=tv,format=rgb24','-f','rawvideo','-'],capture_output=True).stdout
        d=np.frombuffer(o,np.uint8).reshape(-1,H,W,3)[F//2:].astype(float)
        m=d.mean((0,2)); err=m-ideal; k=np.ones(5)/5
        spat=np.array([np.abs(np.diff(np.convolve(m[:,c],k,'same')))[8:-8].max() for c in range(3)])
        # flat runs: longest run of rows where a 16-px patch has zero variance in a frame
        g=d[0][:,:16,:]; flat=(g.std(1).max(1)==0); run=mx=0
        for f in flat: run=run+1 if f else 0; mx=max(mx,run)
        print(name,'R11G11B10' if q else 'fp16',rate,'rms err',np.round(err.std(0),2),'max|err|',np.round(np.abs(err).max(0),2),'max row step',np.round(spat,2),'flat rows %.0f%%'%(100*flat.mean()),'longest',mx)

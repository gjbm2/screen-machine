"""film.py: Film(world, ids, box).shoot() each frame; .save(name): mp4 and a contact sheet. Top (x, z) and side (x, y), ticks for headings."""
import os, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, subprocess
from pathlib import Path
OUT=Path(os.environ.get('FILMS','films')); OUT.mkdir(exist_ok=True)
COL={'anthias':'#ff7a3c','chromis':'#59d6c0','dascyllus':'#eeeeee','fusilier':'#ffd23c','trevally':'#c9d6e6','reef_shark':'#ff3b5c','surgeonfish':'#5b8cff','snapper':'#e8b0a0','eagle_ray':'#c08cff'}
class Film:
    def __init__(s,w,box,title,every=4,others=True):
        s.w,s.box,s.title,s.every=w,box,title,every; s.F=[]; s.others=others
    def shoot(s,note=''):
        a=s.w.animals; k=np.flatnonzero(a.active); s.F.append((s.w.t,k,a.pos[k].copy(),a.yaw[k].copy(),a.pitch[k].copy(),a.state[k].copy(),note))
    def save(s,name,fps=15,sheet=8,mp4=True):
        x0,x1,y0,y1,z0,z1=s.box; w=s.w; nm=np.array([q['name'] for q in w.cast.species])[w.cast.sp]; col=np.array([COL.get(n,'#7f8c99') for n in nm]); L=w.animals.L
        W,H=x1-x0,(z1-z0)+(y1-y0)
        fig,ax=plt.subplots(2,1,figsize=(9.6,9.6*H/W+.5),dpi=80,gridspec_kw=dict(height_ratios=[z1-z0,y1-y0],hspace=.12)); fig.patch.set_facecolor('#0b1a24')
        gx=np.linspace(x0,x1,200); gz=np.linspace(z0,z1,140); gy=np.linspace(y0,y1,80); X,Z=np.meshgrid(gx,gz)
        ym=np.median(np.concatenate([f[2][:,1] for f in s.F[::20]])) if len(s.F)<1 else None
        lev=[w.terrain.sample(np.stack([X,0*X+y,Z],-1))[0] for y in (-.6,0.,.6,1.2)]
        for a_ in ax: a_.set_facecolor('#0f2a38'); a_.tick_params(colors='#9fb4c0',labelsize=7); a_.set_aspect('equal')
        for i,d in enumerate(lev): ax[0].contourf(X,Z,d,levels=[-9,0],colors=[['#1d4152','#2a5468','#3a6a80','#4f8499'][i]],alpha=.8)
        zc=np.median(np.concatenate([f[2][np.isin(f[1],s.ids)] for f in s.F[::10]])[:,2]) if hasattr(s,'ids') else (z0+z1)/2
        X2,Y2=np.meshgrid(gx,gy); ax[1].contourf(X2,Y2,w.terrain.sample(np.stack([X2,Y2,0*X2+zc],-1))[0],levels=[-9,0],colors=['#3a6a80'])
        ax[0].set_xlim(x0,x1); ax[0].set_ylim(z0,z1); ax[1].set_xlim(x0,x1); ax[1].set_ylim(y0,y1); ax[1].axhline(3,color='#9fd0ff',lw=.5)
        ax[0].set_ylabel('z, glass at 0',color='#9fb4c0',fontsize=8); ax[1].set_ylabel('y',color='#9fb4c0',fontsize=8)
        from matplotlib.collections import LineCollection
        cs=[LineCollection([],linewidths=1) for _ in ax]; [a_.add_collection(c) for a_,c in zip(ax,cs)]; dots=[a_.scatter([],[],s=5) for a_ in ax]; tt=ax[0].set_title('',color='w',fontsize=10)
        px=72/80*0+ 9.6*72*.775/(x1-x0)
        def draw(f):
            t,k,p,yaw,pit,st,note=f; m=np.ones(len(k),bool) if s.others else np.isin(k,s.ids); k,p,yaw,pit,st=k[m],p[m],yaw[m],pit[m],st[m]
            h=np.c_[np.sin(yaw)*np.cos(pit),np.sin(pit),-np.cos(yaw)*np.cos(pit)]; tail,head=p-h*.5*L[k,None],p+h*.5*L[k,None]; c=np.where(st==2,'#ff4040',col[k])
            for q,(u,v) in enumerate(((0,2),(0,1))):
                cs[q].set_segments(np.stack([tail[:,[u,v]],head[:,[u,v]]],1)); cs[q].set_color(c); cs[q].set_linewidths(np.maximum(.8,.16*L[k]*px)); dots[q].set_offsets(head[:,[u,v]]); dots[q].set_color(c); dots[q].set_sizes(np.maximum(2,(.22*L[k]*px)**2))
            tt.set_text(f'{s.title}   {t:.1f} s   {note}')
        idx=np.linspace(0,len(s.F)-1,sheet).astype(int); ims=[]
        for i in idx: draw(s.F[i]); fig.canvas.draw(); ims.append(np.asarray(fig.canvas.buffer_rgba())[...,:3].copy())
        n=4 if sheet>4 else 2; pad=ims+[0*ims[0]]*(-len(ims)%n); g=np.vstack([np.hstack(pad[i:i+n]) for i in range(0,len(pad),n)]); from PIL import Image; im=Image.fromarray(g); im.thumbnail((2400,2400)); im.save(OUT/f'{name}.png')
        if mp4:
            fig.canvas.draw(); hh,ww=np.asarray(fig.canvas.buffer_rgba()).shape[:2]
            p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgba','-s',f'{ww}x{hh}','-r',str(fps),'-i','-','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-threads','1','-preset','veryfast','-pix_fmt','yuv420p',str(OUT/f'{name}.mp4')],stdin=subprocess.PIPE)
            for f in s.F: draw(f); fig.canvas.draw(); p.stdin.write(np.asarray(fig.canvas.buffer_rgba()).tobytes())
            p.stdin.close(); p.wait()
        plt.close(fig); print('film',OUT/name)

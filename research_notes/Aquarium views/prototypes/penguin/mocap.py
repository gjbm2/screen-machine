import openpyxl,numpy as np,json
D='mocap/'
wb=openpyxl.load_workbook(D+'Wingbeat_information.xlsx',read_only=True,data_only=True)
rows=[r for r in wb['Sheet1'].iter_rows(min_row=2,values_only=True) if r[1]]
P=['DF','DR','VF','VR','LWB','LLE','LTE','LWT','RWB','RLE','RTE','RWT','BT','TT']
seq={}
for i in ['1A','2','3','1B']:
    w=openpyxl.load_workbook(D+f'Filtered_ID{i}.xlsx',read_only=True,data_only=True)
    for s in w.sheetnames:
        a=[[np.nan if not isinstance(v,(int,float)) else v for v in r[:43]] for r in w[s].iter_rows(min_row=2,values_only=True) if isinstance(r[0],(int,float))]
        a=np.array(a,float); seq[(i,int(s.split('_')[1]))]=(a[:,0],{p:a[:,1+3*k:4+3*k] for k,p in enumerate(P)})
n=lambda v:v/np.linalg.norm(v,axis=-1,keepdims=True)
def frame(q):
    x=n(n(q['DF']-q['DR'])+n(q['VF']-q['VR'])); d=(q['DF']+q['DR'])/2-(q['VF']+q['VR'])/2
    d=n(d-(d*x).sum(-1,keepdims=True)*x); l=np.cross(d,x) # dorsal x forward = left
    return x,d,l
out=[];cyc=[]
for (wid,i,s,u0,d0,d1) in rows:
    i=str(i); f,q=seq[(i,int(s))]; idx=lambda k:int(np.where(f==k)[0][0])
    a,b,c=idx(u0),idx(d0),idx(d1); sl=slice(a,c+1); T=(c-a)/60
    cob=(q['DF']+q['DR']+q['VF']+q['VR'])/4
    v=np.gradient(cob,1/60,axis=0); x,d,l=frame(q)
    V=v[sl]; sp=np.nanmean(np.linalg.norm(V,axis=1))
    hd=np.unwrap(np.arctan2(V[:,1],V[:,0])); turn=hd[-1]-hd[0]; om=turn/T
    hsp=np.nanmean(np.hypot(V[:,0],V[:,1]))
    # bank: angle of dorsal vector from vertical about forward axis. + = dorsal leans to left
    up=np.array([0,0,1.]); 
    bank=np.degrees(np.arctan2((d*0+l)[:, 2]*-1, d[:,2])) # left wing low => dorsal leans left => l_z<0 => positive
    bm=np.nanmean(bank[sl])
    # head angle relative to body axis
    hb=n(q['BT']-(q['DF']+q['VF'])/2); hyaw=np.degrees(np.arctan2((hb*l).sum(-1),(hb*x).sum(-1))); hp=np.degrees(np.arctan2((hb*d).sum(-1),(hb*x).sum(-1)))
    tb=n((q['DR']+q['VR'])/2-q['TT']); tyaw=np.degrees(np.arctan2((tb*l).sum(-1),(tb*x).sum(-1)))
    fl={}
    for S,sg in (('L',1),('R',-1)):
        w=q[S+'WT']-q[S+'WB']; fl[S]=np.degrees(np.arctan2((w*d).sum(-1),(w*l).sum(-1)*sg))
    climb=np.degrees(np.arctan2(np.nanmean(V[:,2]),hsp))
    out.append(dict(w=wid,id=i,s=s,T=T,f=1/T,up=(b-a)/(c-a),sp=sp,turn=np.degrees(turn),om=np.degrees(om),R=abs(hsp/om) if om else 99,bank=bm,hyaw=np.nanmean(hyaw[sl]),hp=np.nanmean(hp[sl]),tyaw=np.nanmean(tyaw[sl]),
      Lmin=np.nanmin(fl['L'][sl]),Lmax=np.nanmax(fl['L'][sl]),Rmin=np.nanmin(fl['R'][sl]),Rmax=np.nanmax(fl['R'][sl]),climb=climb,bl=np.nanmedian(np.linalg.norm(q['BT']-q['TT'],axis=1)),
      heave=np.nan))
    ph=np.linspace(0,1,21); cur={}
    for S in 'LR': cur[S]=np.interp(ph,np.linspace(0,1,c-a+1),fl[S][sl])
    spd=np.linalg.norm(V,axis=1); cur['sp']=np.interp(ph,np.linspace(0,1,c-a+1),spd/np.nanmean(spd)); cyc.append(cur)
import sys
print('wb id seq f upfrac speed turn deg/s R(m) bank headyaw headpitch Lmin/max Rmin/max climb bl')
for o in out: print(o['w'],o['id'],o['s'],*[f"{o[k]:.2f}" for k in ('f','up','sp')],*[f"{o[k]:.0f}" for k in ('turn','om')],f"{o['R']:.2f}",*[f"{o[k]:.0f}" for k in ('bank','hyaw','hp','tyaw','Lmin','Lmax','Rmin','Rmax','climb')],f"{o['bl']:.2f}")
A=lambda k:np.array([o[k] for o in out],float)
t=A('om');ok=np.isfinite(t)&np.isfinite(A('bank'))
print('corr turn rate vs bank',np.corrcoef(t[ok],A('bank')[ok])[0,1],'slope',np.polyfit(t[ok],A('bank')[ok],1))
g=abs(t)>40; st=abs(t)<20
for nme,m in(('straight',st&ok),('turn',g&ok)):
    print(nme,m.sum(),{k:(round(np.nanmean(A(k)[m]),2),round(np.nanstd(A(k)[m]),2)) for k in('f','sp','up')},'min R',np.nanmin(A('R')[m]),'R median',np.nanmedian(A('R')[m]),'bank toward turn',np.nanmean((np.sign(t)*A('bank'))[m]),'max rate',np.nanmax(abs(t[m])),'headyaw into turn',np.nanmean((np.sign(t)*A('hyaw'))[m]))
ii=[(o['Lmax'],o['Rmax'],o['Lmin'],o['Rmin']) if o['om']>0 else (o['Rmax'],o['Lmax'],o['Rmin'],o['Lmin']) for o in out]
ii=np.array(ii); print('turn: inside max,outside max,inside min,outside min',np.nanmean(ii[g&ok],0)); print('straight',np.nanmean(ii[st&ok],0))
print('mean flap curve straight',np.round(np.nanmean([ (c['L']+c['R'])/2 for c,m in zip(cyc,st&ok) if m],0),1))
print('speed ratio within beat',np.round(np.nanmean([c['sp'] for c,m in zip(cyc,st&ok) if m],0),3))
print('=== extra')
chk=[];us=[];sw=[];fe=[];be=[];mx=[]
for (wid,i,s,u0,d0,d1) in rows:
    i=str(i);f,q=seq[(i,int(s))]; idx=lambda k:int(np.where(f==k)[0][0]); a,b,c=idx(u0),idx(d0),idx(d1)
    x,d,l=frame(q); chk.append(np.nanmean(((q['LWB']-q['RWB'])*l).sum(-1)[a:c]))
    cob=(q['DF']+q['DR']+q['VF']+q['VR'])/4; bh=np.unwrap(np.arctan2(x[a:c+1,1],x[a:c+1,0])); tot=bh[-1]-bh[0]
    if abs(np.degrees(tot))>15: us.append((bh[b-a]-bh[0])/tot)
    g=np.linspace(0,1,21); t=np.linspace(0,1,c-a+1)
    for S,sg in(('L',1),('R',-1)):
        w=q[S+'WT']-q[S+'WB']; r=np.linalg.norm(w,axis=1)
        sweep=np.degrees(np.arcsin(-(w*x).sum(-1)/r)); 
        ch=n(q[S+'LE']-q[S+'TE']); fa=np.arctan2((w*d).sum(-1),(w*l).sum(-1)*sg)
        nn=np.cos(fa)[:,None]*d-np.sin(fa)[:,None]*l*sg  # normal to flapped wing, up side
        feather=np.degrees(np.arctan2((ch*nn).sum(-1),(ch*x).sum(-1)))
        sw.append(np.interp(g,t,sweep[a:c+1])); fe.append(np.interp(g,t,feather[a:c+1]))
print('left check (should be >0)',np.nanmin(chk)); print('share of body-heading change during upstroke, turns',np.nanmedian(us),len(us))
print('sweep curve',np.round(np.nanmean(sw,0),0)); print('feather curve (+ = leading edge up)',np.round(np.nanmean(fe,0),0))
print('=== reg');t=A('om')
sp=A('sp');fr=A('f');m=np.isfinite(sp)&(fr<3)
print('f = %.2f*v + %.2f'%tuple(np.polyfit(sp[m],fr[m],1)),'r',np.corrcoef(sp[m],fr[m])[0,1],m.sum())
amp=((A('Lmax')-A('Lmin'))+(A('Rmax')-A('Rmin')))/2; print('flap pk-pk mean sd',np.nanmean(amp),np.nanstd(amp),'vs v',np.polyfit(sp[m],amp[m],1))
def harm(c):
    c=np.asarray(c)[:-1];N=len(c);F=np.fft.rfft(c)/N; return [round(F[0].real,1)]+[(round(2*abs(F[k]),1),round(float(np.degrees(np.angle(F[k]))),0)) for k in(1,2)]
fl=np.nanmean([ (c['L']+c['R'])/2 for c,mm in zip(cyc,st&ok) if mm],0)
print('harmonics mean,(amp,phase deg of cos): flap',harm(fl),'sweep',harm(np.nanmean(sw,0)),'feather',harm(np.nanmean(fe,0)))
k=A('sp')*np.radians(abs(t)); print('lateral accel max m/s2',np.nanmax(k)); 
for lo,hi in((0,20),(20,40),(40,70),(70,150)):
    q_=(abs(t)>=lo)&(abs(t)<hi); print(lo,hi,q_.sum(),'belly-in bank',round(np.nanmean(-(np.sign(t)*A('bank'))[q_]),1),'R',round(np.nanmedian(A('R')[q_]),2),'v',round(np.nanmean(sp[q_]),2))
import math
v=3.0;a=math.radians(32);print('leap: time',2*v*math.sin(a)/9.81,'range',v*v*math.sin(2*a)/9.81,'height',(v*math.sin(a))**2/19.62)
for z in (0.3,1,2,3,5): print('bird',z,'m behind glass: width seen',round(1.65*(2.75+z)/2.75,2),'crossing s at 1.2 & 2 m/s',round(1.65*(2.75+z)/2.75/1.2,1),round(1.65*(2.75+z)/2.75/2,1),'0.65 m bird as % of TV width',round(65/1.65*2.75/(2.75+z)),'px/frame 4K 30fps at 1.5 m/s',round(1.5/30/1.65*3840*2.75/(2.75+z)))

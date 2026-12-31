import re,sys,numpy as np
r=[]
for l in open(sys.argv[1]):
    m=re.match(r" *(\d+) (\w+) .*?at +(\S+) +(\S+) +(\S+) head +(\S+) u (\S+) pitch +(\S+) bank +(\S+) w (\S+) slip (\S+) \| mind (\S+) ahead (\S+) (\S+) near (\S+) walled (\S+) \| asks turn (\S+)",l)
    if m: r.append([float(x) for x in (m[1],m[3],m[4],m[5],m[6],m[7],m[8],m[9],m[10],m[12],m[13],m[16],m[17])])
a=np.array(r); b=abs(a[:,7]); mind=abs(a[:,9]); ah=a[:,10]; ask=abs(a[:,12])
yr=np.r_[0,np.diff(np.unwrap(np.radians(a[:,4])))]
print(len(a),'lean>25',(b>25).mean(),'mind>.139',(mind>.139).mean(),'ask>.139',(ask>.139).mean(),'real yaw rate median',np.median(abs(yr)),'p90',np.percentile(abs(yr),90))
for lo,hi in((0,.05),(.05,.1),(.1,.14),(.14,.2),(.2,.3)):
    k=(ask>=lo)&(ask<hi)
    if k.any(): print(lo,hi,k.mean().round(2),'bank med',np.median(b[k]),'yaw rate',np.median(abs(yr[k])).round(3))
for lo,hi in((0,10),(10,20),(20,30),(30,45),(45,70)):
    k=(b>=lo)&(b<hi)
    if k.any(): print('bank',lo,hi,k.mean().round(2),'yaw rate',np.median(abs(yr[k])).round(3))
print('ahead acting', (abs(ah)>.03).mean())

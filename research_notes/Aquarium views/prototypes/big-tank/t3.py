import numpy as np
from math import *
N=1.34
def solve(z,h,a=1.1):
    lo,hi=1e-6,pi/2-1e-6
    f=lambda e:a/tan(e)+h/tan(acos(cos(e)/N))-z
    for _ in range(80):
        m=(lo+hi)/2
        if f(m)>0: lo=m
        else: hi=m
    return lo
def fres(i):
    t=asin(sin(i)/N);rs=((cos(i)-N*cos(t))/(cos(i)+N*cos(t)))**2;rp=((cos(t)-N*cos(i))/(cos(t)+N*cos(i)))**2;return (rs+rp)/2
print('eye 1.1 m below crown; animal h above crown; z = distance ahead of EYE')
for h in(.5,1,2):
  for z in(3,4,6,8,12,16):
    e=solve(z,h);s=atan((1.1+h)/z);ew=acos(cos(e)/N)
    # axial apparent size of 2.4 m, vs straight line
    e1,e2=solve(z-1.2,h),solve(z+1.2,h);s1,s2=atan((1.1+h)/(z-1.2)),atan((1.1+h)/(z+1.2))
    print(h,z,'true elev %.0f seen %.0f water ray %.0f ; end-on 2.4m: seen %.1f vs straight %.1f deg; hits crown %.1f m ahead; water path %.1f; reflect %.0f%%'%(*map(degrees,(s,e,ew)),degrees(e1-e2),degrees(s1-s2),1.1/tan(e),h/sin(ew),100*fres(pi/2-e)))
for top in (8.2,16.5,26):
    print('air elev',top,'-> water %.1f'%degrees(acos(cos(radians(top))/N)),'reflect %.0f%%'%(100*fres(pi/2-radians(top))))

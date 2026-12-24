import re,sys,numpy as np, types
src=open('aquarium/tools/bigtank_open.py').read()
for e,kn,wa,sh in ((.3,.2,.4,.22),(.8,.2,.4,.22),(1.6,.2,.4,.22),(.8,.1,.6,.25),(1.6,0.,.6,.25)):
    m=types.ModuleType('o'); exec(compile(src.replace("EASY = .30","EASY = %g"%e).split('if __name__')[0].replace("cache=True",""),'o','exec'),m.__dict__)
    for room in (m.ROOM,(-16.,16.,-19.)):
        q=m.points(dict(sharpest=sh,clear=1.9,sight=17,keen=kn,wander=wa,tau=15,lag=2.8),room,seeds=6); a=q.mean(0)
        print("easy %.1f keen %.1f wander %.1f sharp %.2f, %d m: window %2.0f%% close %4.1f (%.0f..%.0f) nearest %.2f rounds %.1f hard turning %2.0f%% straight %2.0f%% x %.1f z %.1f"%(e,kn,wa,sh,room[1]*2,100*a[0],a[1],q[:,1].min(),q[:,1].max(),q[:,3].min(),a[5],100*a[8],100*a[9],q[:,6].max(),q[:,7].min()),flush=True)

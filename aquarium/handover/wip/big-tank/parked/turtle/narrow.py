from first import start
import turn as U
for f,s,at,st in [(1.1,.55,.8,.85),(1.1,.55,.9,.85),(1.1,.55,.8,.82),(1.3,.6,.9,.85),(1.1,.5,.7,.85)]:
    print("first %.1f soft %.2f by %.1f start %.2f: "%(f,s,at,st),start({32:f,11:s,12:at,16:st}),flush=True)
for h,b,i,r in [(1.,.6,.4,.6),(1.2,.9,.4,.6),(1.2,.6,.4,.6),(1.2,.6,.2,.6),(1.2,.5,.2,.8),(1.5,.6,.4,.6)]:
    rx={15:h,25:b,29:i,30:r,32:1.1,16:.85}
    print("hurry %.1f bank %.1f inner %.1f rudder %.1f"%(h,b,i,r),*U.go(rx,parts_too=True),flush=True)
    print("       asked 12:",U.go(rx,12)[0],flush=True)
print("done",flush=True)

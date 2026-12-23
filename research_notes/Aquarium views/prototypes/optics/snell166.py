import numpy as np
from scipy.optimize import brentq
n=1.333
def glass_hit(r,h,D,n=1.333):
    """where on the glass (distance from the eye's foot) a point at lateral r, depth h is seen, eye D in air"""
    f=lambda x: x/np.hypot(x,D)-n*(r-x)/np.hypot(r-x,h)
    return brentq(f,0,r) if r>0 else 0.
W,H=1.66,0.93
print("A. exact vs moved eye (n*D) on a 65in screen, 4K px = %.3f mm"%(W/3840*1000))
for D in (2.75,1.0):
  for h in (0.1,0.3,0.5,1,3,10,30):
    # points that appear at screen half width / corner
    out=[]
    for xg in (0.415,0.83,0.951):
        ta=xg/D; sa=ta/np.hypot(1,ta); sw=sa/n; r=xg+h*sw/np.sqrt(1-sw*sw)
        xp=n*D*r/(n*D+h)          # moved eye
        xno=D*r/(D+h)             # no refraction at all
        out.append("%7.1f px (none: %7.0f)"%((xp-xg)*3840/W,(xno-xg)*3840/W))
    print("D=%.2f h=%5.1f  at 1/4, edge, corner:"%(D,h)," | ".join(out))
print("B. best single eye distance instead of nD, max error over the screen for depths 0..hmax")
from scipy.optimize import minimize_scalar,minimize
def err(k,D,hs,warp=0):
    e=0
    for h in hs:
        for xg in np.linspace(.05,.951,12):
            sa=xg/np.hypot(xg,D); sw=sa/n; r=xg+h*sw/np.sqrt(1-sw*sw)
            xp=k*D*r/(k*D+h); e=max(e,abs(xp+warp*xp**3-xg)*3840/W)
    return e
for D,hs in [(D,np.linspace(0,h,9)) for D in (1.0,1.5,2.5,2.75,3.0) for h in (.6,20)]:
    a=minimize_scalar(lambda k:err(k,D,hs),bounds=(1.2,2.2),method='bounded')
    b=minimize(lambda v:err(v[0],D,hs,v[1]),[1.33,0.],method='Nelder-Mead')
    print("D=%.2f hmax=%.1f: nD %.1f px; best k=%.4f %.1f px; with cubic warp k=%.4f c=%.4f %.1f px"%(D,hs[-1],err(n,D,hs),a.x,a.fun,b.x[0],b.x[1],b.fun))
print("C. bow of a straight vertical back edge (sagitta over the screen height)")
for D in (2.75,1.0):
  for h in (.5,2,10):
    # vertical line at depth h whose mid point appears at xg=.6
    xg=.6; sa=xg/np.hypot(xg,D); sw=sa/n; X=xg+h*sw/np.sqrt(1-sw*sw)
    ymax=.46
    # find y in water so that it appears at ymax-ish
    y=ymax*(1+h/(n*D)); r=np.hypot(X,y); g=glass_hit(r,h,D); print("D=%.2f h=%.1f: edge appears at x=%.4f mid, %.4f top: %.1f px bow"%(D,h,xg,g*X/r,(g*X/r-xg)*3840/W))
print("D. side pane: critical angle",np.degrees(np.arcsin(1/n)),"side pane is a full mirror up to air angle",np.degrees(np.arcsin(n*np.sin(np.pi/2-np.arcsin(1/n)))))
for D,w,h in ((2.75,.83,.5),(2.75,.83,.6),(2.75,.65,.5),(1.5,.83,.5),(1.0,.83,.5)):
    x=glass_hit(w,h,D); print("pane at x=%.2f depth %.2f eye %.1f: seen %.1f cm wide on the glass = %.1f%% of a 1.66 m screen each side"%(w,h,D,(w-x)*100,(w-x)/1.66*100))
print("E. dispersion")
for h in (.5,2,10):
  for D in (2.75,1.0):
    xg=.83; sa=xg/np.hypot(xg,D); r=xg+h*(sa/1.333)/np.sqrt(1-(sa/1.333)**2)
    print("D=%.2f h=%.1f red-blue at screen edge: %.2f px"%(D,h,(glass_hit(r,h,D,1.3312)-glass_hit(r,h,D,1.3400))*3840/W))
print("F. glass 12 mm, n 1.52: lateral shift at edge of ray", end=" ")
for D in (2.5,): 
    sa=.72/np.hypot(.72,D); t=.012; print("extra offset %.2f mm"%((t*(sa/1.52)/np.sqrt(1-(sa/1.52)**2)-t*(sa/1.333)/np.sqrt(1-(sa/1.333)**2))*1000))
print("G. ripples")
g=9.81;s=7.28e-5
for lam in (.02,.03,.05,.08,.12,.2):
    k=2*np.pi/lam; w=np.sqrt(g*k+s*k**3); 
    print("wavelength %.0f cm: %.1f Hz, %.2f m/s; amplitude that focuses at 0.45 m: %.2f mm, slope %.3f"%(lam*100,w/2/np.pi,w/k,1000*4/(.45*k*k),4/(.45*k)))
print("H. penumbra blur (mm) at depth d for source size s at height H above water: s/H*d/n")
for nm,ss,HH in (("LED puck 30 mm lens @250",.03,.25),("dense-matrix 45 mm @250",.045,.25),("halide arc 15 mm @300",.015,.3),("T5 tube 16 mm across @150 (across)",.016,.15),("T5 length",.9,.15),("LED panel 300 mm",.3,.25)):
    print(nm,["%.0f"%(1000*ss/HH*d/1.333) for d in (.15,.3,.5)])
print("I. on-axis falloff of a source H above the water: (nH/(nH+d))^2")
for HH in (.15,.25,.4): print(HH,["%.2f"%((n*HH/(n*HH+d))**2) for d in (.1,.2,.3,.45,.6)])
print("J. bubbles Mendelson", [(d*1000,round(float(np.sqrt(2.14*.0728/(998*d)+.505*9.81*d)),3)) for d in (.0015,.002,.003,.005,.008)])
print("K. critical radius ratio",1/n)
print("L. eye tuned at 2.75 with k, viewer elsewhere; and k tuned at 2.5..3")
for k in (1.333,1.34,1.35,1.36,1.37):
    print(k,["D=%.2f %.1f"%(D,err(k,D,np.linspace(0,.6,7))) for D in (1.0,1.5,2.5,2.75,3.0)])
print("M. rendered-eye equals k*D; field seen", [ (D,round(float(np.degrees(2*np.arctan(.83/(1.355*D)))),1)) for D in (1,1.5,2.5,2.75,3)])
print("N. shift a point at depth h owes a viewer who steps s to the side (cm on glass)")
for D in (1.5,2.75):
  for h in (.25,.5,3,10): print(D,h,round(100*1.0*h/(1.355*D+h),1))
print("O. surface seen from below: eye at height e over/below the water line; surface drop at glass; share of picture height")
for D in (2.75,1.5):
  for e in (.0,.2,.4):   # waterline above eye level by e
    # surface at height e above eye, back edge at depth .55: where on the glass
    y=glass_hit(e,.55,D) if e>0 else 0
    print("D=%.2f waterline %.1f m above the eye: surface underside spans %.1f cm = %.1f%% of 0.93 m"%(D,e,(e-y)*100,(e-y)/.93*100))

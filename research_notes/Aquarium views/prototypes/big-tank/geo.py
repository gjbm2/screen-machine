import numpy as np
W,H=1.66,.93;Dv=2.75;N=1.34
print("HALL: eye->TV 2.75; glass G beyond TV; visible water window; person/shark sizes")
for G in (8,10,12,15):
    s=(Dv+G)/Dv
    print(G,"window %.1f x %.1f m"%(W*s,H*s), "person1.7 at G-1.5: %.0f%% H"%(100*1.7*Dv/(Dv+G-1.5)/H), "8m shark 5m behind glass: %.0f%% W refracted, %.0f%% unrefracted"%(100*8*Dv/(Dv+G+5/N)/W,100*8*Dv/(Dv+G+5)/W),
     "3m manta 8 m behind: %.0f%%W = %.0f px"%(100*3*Dv/(Dv+G+8/N)/W,3840*3*Dv/(Dv+G+8/N)/W),"0.2m fish at 5 behind %.0f px"%(3840*.2*Dv/(Dv+G+5/N)/W))
print("compare TV-as-glass: 8m shark at 5,8,12 m:",[round(100*8*Dv/(Dv+d)/W) for d in (5,8,12)])
print("floor: eye h above hall floor; floor enters bottom edge at depth beyond TV; for screen centred on eye / centre .3 above eye")
for eh in (1.2,1.7,2.0,2.5,3.0):
    for off in (0,.87):
        b=-H/2+off  # bottom rel eye
        print(eh,off, "never" if b>=0 else "%.1f m"%(eh*Dv/-b-Dv))
print("finsbury elevation:")
for eh in (1.15,1.2):
    for c in (2.03,2.11):
        print(eh,c,[round(np.degrees(np.arctan((c-eh+o)/Dv)),1) for o in (-H/2,0,H/2)])
print("tunnel axis: crown height R=1.4 above axis, axis h above eye 0..; depth beyond TV at which crown enters top edge / leaves bottom edge; eye at 1.2 in tunnel floor 0, axis height a")
for R,a in ((1.4,1.0),(1.4,1.2),(1.6,1.2),(1.25,1.0)):
    crown=a+R-1.2
    t=np.tan(np.radians([8.2,17,26])); print(R,a,"crown above eye %.2f"%crown,[round(crown/x-Dv,1) for x in t])
print("ball: diameter as % of picture H/W, at centre distance d")
for D in (4,5,6,8,10):
    print(D,[(d,round(100*D*Dv/(Dv+d)/H),round(100*D*Dv/(Dv+d)/W)) for d in (8,10,12,14,18)])
print("wide eye (reef 58 deg, scale1): vis W,H at d", [(d,round(W*(1.504+d)/1.504,1),round(H*(1.504+d)/1.504,1)) for d in (6,10,14)])
for D in (4,5,6): 
    V=np.pi/6*D**3; print(D,"V %.0f"%V,[int(V*r) for r in (115,300)])
print("sardine .19m px at d",[(d,round(3840*.19*Dv/(Dv+d)/W)) for d in (4,8,12)])
print("hunt cycle counts: 32 min hunt; attacks at 6.5s:",32*60/6.5,"caught 24%:",32*60/6.5*.24)
print("contrast at d with 0.11/m and .06",[(d,round(np.exp(-.11*d),2),round(np.exp(-.06*d),2)) for d in (5,8,12,18,25)])

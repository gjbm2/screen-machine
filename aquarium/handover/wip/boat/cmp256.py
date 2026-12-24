import numpy as np,sys
from scipy.ndimage import zoom
for n in range(0,12):
    try: a=np.load('q384/%04d.npz'%n);b=np.load('q256/%04d.npz'%n)
    except FileNotFoundError: break
    A=a['eta'].astype(float);B=b['eta'].astype(float); sl=lambda e:np.hypot(np.gradient(e,25.6/e.shape[0],axis=0),np.gradient(e,25.6/e.shape[0],axis=1)); 
    from scipy.ndimage import gaussian_filter as g
    A2=g(A,1.0)[1::3,1::3]; B2=g(B,0.67)[1::2,1::2]
    print('t %.1f heave %.3f/%.3f pitch %.3f/%.3f x-y %.2f/%.2f  eta rms %.4f/%.4f corr %.3f  slope rms %.4f/%.4f p99 %.3f/%.3f parcels %d/%d'%(a['t'],a['b'][4],b['b'][4],a['b'][5],b['b'][5],a['b'][1],b['b'][1],A.std(),B.std(),np.corrcoef(A2.ravel(),B2.ravel())[0,1],sl(A).std(),sl(B).std(),np.percentile(sl(A),99),np.percentile(sl(B),99),len(a['a']),len(b['a'])))

import os; os.environ["NUMBA_DISABLE_JIT"]="1"
import importlib.util, sys, numpy as np
sp=importlib.util.spec_from_file_location("bs",sys.argv[1]); m=importlib.util.module_from_spec(sp); sys.modules["bs"]=m; sp.loader.exec_module(m)
n=8; p=np.zeros((n,3)); p[:6,0]=np.arange(6)*.5; p[6]=[-.5,0,0]; p[7]=[.5,0,.45]          # a row outward (+x), one behind the frightened one, one beside the second
av=np.zeros((n,3)); av[0]=[8,0,0]; al=np.zeros(n); al[0]=1.0
m._bolt(p,np.full(n,.55),av,al,.7,np.zeros(n,np.int64),np.zeros((n,3)))
print("fright",al.round(2)); print("push",av.round(2).tolist())

import os, py_compile
R='aquarium/handover/wip/manta-swim/ready/'
def put(f, prs):
    P=R+f; s=open(P).read()
    for a,b in prs:
        assert s.count(a)==1,(f,a[:80],s.count(a)); s=s.replace(a,b)
    q=R+'.new_'+f; open(q,'w').write(s); py_compile.compile(q,cfile='/tmp/claude-1000/s/509632751876/scratchpad/manta/x.pyc',doraise=True); os.replace(q,P); print('in',f)

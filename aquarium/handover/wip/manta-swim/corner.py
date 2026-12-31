import os, py_compile, subprocess
W='aquarium/handover/wip/manta-swim/ready/'; os.makedirs(W,exist_ok=True)
def write(p,s,like):
    d,n=os.path.split(p); q=os.path.join(d,'.new_'+n); open(q,'w').write(s)
    if p.endswith('.py'): py_compile.compile(q,cfile='/tmp/claude-1000/s/509632751876/scratchpad/manta/x.pyc',doraise=True)
    os.chmod(q,os.stat(like).st_mode); os.replace(q,p); print(p)
m='aquarium/tools/bigtank_manta.py'; h='aquarium/unreal/Shaders/bigtank_manta_move.hlsl'; w='aquarium/tools/bigtank_manta_swim.py'
s=open(m).read(); a='''def _round(x):
    """max(x, 0) with its corner rounded: as a manta's wider wing shrank through the whole stroke into a glide, the corner changed its twist's pace in one step."""
    return .5 * (x + np.sqrt(x * x + .01))
'''
assert s.count(a)==1
write(W+'bigtank_manta.py', s.replace(a,'CORNER = .1                                   # (bigtank_manta_swim.py reads it; the move shader has its square, 0.01)\n\n\n'+a.replace('+ .01','+ CORNER ** 2')), m)
write(W+'bigtank_manta_move.hlsl', open(h).read(), h)
s=open(w).read()
def sub(a,b):
    global s
    assert s.count(a)==1,(a[:60],s.count(a)); s=s.replace(a,b)
sub('LAG_, SKEW_, K0, K1, TWIST_, FEATHER_, HALF_, m0, m1, read_at = C','LAG_, SKEW_, K0, K1, TWIST_, FEATHER_, HALF_, m0, m1, read_at, corner = C')
sub('np.sqrt((1 - amp) ** 2 + .01)','np.sqrt((1 - amp) ** 2 + corner ** 2)')
sub('float(M.HALF), *MASS_AT, READ_AT)','float(M.HALF), *MASS_AT, READ_AT, float(getattr(M, "CORNER", 0.0)))')
write(w,s,w)
for p in (m,h): write(p, subprocess.check_output(['git','show','HEAD:'+p],text=True), p)

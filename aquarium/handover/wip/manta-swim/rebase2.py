import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
import shutil
from put import put
R='aquarium/handover/wip/manta-swim/ready/'
rep=open('aquarium/tools/bigtank_manta_swim.py').read().split("\n"); s=open(R+'bigtank_manta_swim.py').read()
line=lambda t: next(l for l in rep if t in l)
prs=[]
imp=line("bigtank_ahead as A_, bigtank_behave as B")
prs.append((imp+"\n",imp+"\n"+line("bigtank_shark_swim import current")+"\n"+line("bigtank_tail import Towed")+"\n"))
p=line('self.motor.S["pace"] ='); prs.append((p+"\n",p+"\n"+line("self.tails = Towed(")+"\n"))
p=line("m.rise, m.pressed = float(self.rise[j])"); prs.append((p+"\n",p+"\n"+line("self.tails.step(dt)")+"\n"))
put('bigtank_manta_swim.py',prs)
# the drawing and the shader: the committed ones with the rounded corner
old=open(R+'bigtank_manta.py').read(); a=old.index("CORNER = .1"); b=old.index("    return .5 * (x + np.sqrt(x * x + CORNER ** 2))\n",a)+len("    return .5 * (x + np.sqrt(x * x + CORNER ** 2))\n"); block=old[a:b]
before=old[:a].rstrip("\n").split("\n")[-1]; after=next(l for l in old[b:].split("\n") if l.strip())
shutil.copy('aquarium/tools/bigtank_manta.py',R+'bigtank_manta.py')
put('bigtank_manta.py',[("\n\n"+after+"\n","\n\n"+block+"\n\n"+after+"\n"),("FEATHER * max(1 - beat, 0)","FEATHER * _round(1 - beat)")])
h=open('aquarium/unreal/Shaders/bigtank_manta_move.hlsl').read(); x="2.67 * max(1.0 - beat, 0.0)"; assert h.count(x)==1
open(R+'bigtank_manta_move.hlsl','w').write(h.replace(x,"2.67 * 0.5 * (1.0 - beat + sqrt((1.0 - beat) * (1.0 - beat) + 0.01))"))

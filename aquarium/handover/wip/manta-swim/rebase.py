import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
import shutil, re
from put import put
R='aquarium/handover/wip/manta-swim/ready/'
s=open(R+'bigtank_manta_swim.py').read(); a=s.index("    def after(self):"); b=s.index("    def record(self)",a); after=s[a:b]
put('bigtank_manta_swim.py',[(after,""),("            m.after()\n",""),
("self.pitch_trim / TRIM_FULL, -1, 1)))}\n","self.pitch_trim / TRIM_FULL, -1, 1))), \"x\": wire(self.tail_x)}\n"),
("roll_trim=self.roll_trim), P, self.tail_k)","roll_trim=self.roll_trim), P, self.tail_x)")])
rep=open('aquarium/tools/bigtank_manta_swim.py').read(); s=open(R+'bigtank_manta_swim.py').read()
line=lambda t: next(l for l in rep.split("\n") if t in l)
prev=lambda t: rep.split("\n")[rep.split("\n").index(line(t))-1]
for t in ("bigtank_shark_swim import current","bigtank_tail import Towed","self.tails = Towed(","self.tails.step(dt)"):
    p=prev(t); print(repr(p[:110]), s.count(p+"\n")); 

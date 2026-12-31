import aquarium.tools.bubbles_film as F
C=[c for c in vars(F).values() if isinstance(c,type) and hasattr(c,"view")][0]
o=C.view
def v(self,*a,**k): k["quads"]=128; return o(self,*a,**k)
C.view=v
from aquarium.tools import bubbles_engine as E
from PIL import Image
im,s=E.picture(120,1920); Image.fromarray(im).save("/tmp/claude-1000/s/881950641706/scratchpad/bub/q128.jpg",quality=93); print(s.painted/im.shape[0]/im.shape[1])

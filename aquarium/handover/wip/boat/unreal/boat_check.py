"""The boat's passes in the engine itself, on the empty map, beside the same arithmetic off the card (wip/boat/wash.py). From the patched copy, built to
AquariumBoat (mkrun.py):   PYTHONPATH=DIR python boat_check.py DIR [seconds] [card]     Without "card" Windows' software renderer draws: no graphics card, no lock."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from aquarium.tools import sea_check as S
from aquarium.tools.common import renders,win
secs=float(sys.argv[2]) if len(sys.argv)>2 else 5; card='card' in sys.argv; out=renders()/'sea'/'boat'; out.mkdir(parents=True,exist_ok=True)
for f in out.glob('*.bin'): f.unlink()
S.ADAPTER=1
log=S.engine('AquariumBoat',[f'sm.Sea.Dump {win(out)} 60 0.033333 {round(secs*30)} last','quit'],['sm.Wake.Boat=6.1:5:84:9'],[],'boat',card)
for l in log.splitlines():
    if 'SM.Wake' in l or 'SMWake' in l or 'Assertion' in l or 'Unable to' in l: print('  ',l[-300:])
k=np.fromfile(out/'wake.bin',np.float16).astype(np.float32).reshape(3,256,256,4); w=np.fromfile(out/'wash.bin',np.float16).astype(np.float32).reshape(384,4096,4)
print('finite',np.isfinite(k).all(),np.isfinite(w).all()); print('pose rows',k[2,0,:5].round(3).tolist())
print('wave height %.3f to %.3f m, smoothness up to %.2f, bubbles over a cell up to %.2f'%(k[0,...,0].min(),k[0,...,0].max(),k[0,...,3].max(),k[1,...,2].max()))
print('wash cover: mean %.4f, most %.2f; rows with any %d'%(w[...,0].mean(),w[...,0].max(),(w[...,0].max(1)>.02).sum()))
np.save(out/'wash.npy',w); np.save(out/'wake.npy',k)
Image.fromarray(np.uint8(np.clip(w[:,:1800,:3],0,1)*255)).save(out/'wash.png'); Image.fromarray(np.uint8(np.clip(np.stack([k[0,...,0]*4+.5,k[0,...,3],k[1,...,2]/3],-1),0,1)*255)).save(out/'wake.png')

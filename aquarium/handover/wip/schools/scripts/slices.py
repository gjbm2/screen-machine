import numpy as np, nextreef
from aquarium.service import config
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.window import Windows
import sys; sys.path.insert(0,'/tmp/claude-1000/s/275215689325/scratchpad/schools2/tree')
from PIL import Image
TWO=[{"eye": [-1.736, -0.176, 3.196], "ll": [-4.504, -0.7425, 0.0], "lr": [-1.864, -0.7425, 0.0], "ul": [-4.504, 0.7425, 0.0]},
       {"eye": [1.448, -0.176, 3.196], "ll": [1.864, -0.7425, 0.0], "lr": [4.504, -0.7425, 0.0], "ul": [1.864, 0.7425, 0.0]}]
T=Terrain.load(config.built_scene()); print(T.surface_y,T.arrays[2:]); 
x=np.arange(-16,16,.1); z=np.arange(-14,0,.1); ims=[]
for y in (-0.3,0.1,0.5,0.9,1.3):
    g=np.stack(np.meshgrid(x,[y],z,indexing='ij'),-1)[:,0]
    d=T.distance(g); im=np.zeros((len(x),len(z),3)); 
    for lim,c in ((-9,(60,40,30)),(0,(150,60,50)),(.35,(200,140,60)),(.62,(60,120,180)),(1.0,(120,190,240))): im[d>lim]=c
    l=Windows(TWO[:1]).sees(g.reshape(-1,3),0).reshape(d.shape); r=Windows(TWO[1:]).sees(g.reshape(-1,3),0).reshape(d.shape)
    im[l|r]=im[l|r]*.6+np.array([255,255,255])*.4
    ims.append(np.kron(im.transpose(1,0,2)[::-1][::-1],np.ones((3,3,1)))); ims.append(np.zeros((6,960,3)))
Image.fromarray(np.vstack(ims).astype(np.uint8)).save('/tmp/claude-1000/s/275215689325/scratchpad/schools2/slices.png')

import numpy as np,sys
from PIL import Image
w=np.load('/mnt/c/Users/Greg/sm-aquarium/renders/sea/boat/wash.npy').astype(float)
c=w[...,:1]; lit=(w[...,1:2]*np.array((.50,.80,.90))+w[...,2:3]*np.array((.14,.42,.62)))/np.maximum(c,1e-4); col=255*np.clip(lit,0,1)**.8
bg=np.array((38,128,184.)); im=bg*(1-c)+c*col; hz=im*np.array((.35,.5,.55))+np.array((39,147,196.))*np.array((.65,.5,.45))
Image.fromarray(np.uint8(np.clip(np.r_[im,hz][:,150:750],0,255))).resize((1500,960),3).save(sys.argv[1])

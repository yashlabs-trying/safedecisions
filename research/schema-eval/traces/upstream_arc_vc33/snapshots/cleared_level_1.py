import math
import numpy as np
def step(grid,action,x=None,y=None):
 g=np.array(grid)
 n=np.sum(g[0]==4)
 g[0,64-round((round(n*50/64)+1)*64/50):]=4
 if g[20,0]==5:
  if g[y,x]==9:
   a,b,c=(1,20,40) if y<30 else (24,40,64)
   d=4 if y<b else -4
   for l,h,s in [(a,b,d),(b+4,c,-d)]:
    r=g[l:h]
    mask=r==9
    r[mask]=0
    r[:]=np.roll(r,s,axis=1)
    if s>0:r[:,:4]=0
    else:r[:,-4:]=3
    r[mask]=9
  return g,{'level_up':bool(g[54,28]==14)}
 if g[y,x]==9:
  d=4 if y<28 else -4
  for a,b,s in [(1,28,-d),(32,64,d)]:
   r=g[a:b]
   mask=r==9
   r[mask]=0
   r[:]=np.roll(r,s,axis=1)
   if s>0:r[:,:4]=3
   else:r[:,-4:]=0
   r[mask]=9
 return g,{'level_up':bool(g[47,38]==11)}

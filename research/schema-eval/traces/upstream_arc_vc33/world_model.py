import math
import numpy as np
def step(grid,action,x=None,y=None):
 g=np.array(grid)
 n=np.sum(g[0]==4)
 g[0,64-round((round(n*50/64)+1)*64/50):]=4
 if g[1,0]==4:
  g[0,:]=7
  if (x==46 and g[35,42]==15) or (x==34 and g[52,30]==0):return g,{}
  starts=[6,16,28,38,50]
  ends=[14,26,36,48,58]
  if g[y,x]==9:
   i=[i for i in range(5) if starts[i]<=x<ends[i]][0]
   j=i+1 if x==ends[i]-1 or x==ends[i]-2 else i-1
   for k,s in [(i,-2),(j,2)]:
    r=g[6:58,starts[k]:ends[k]]
    mask=r==9
    r[mask]=0
    r[:]=np.roll(r,s,axis=0)
    if s>0:r[:2]=3
    else:r[-2:]=0
    r[mask]=9
  return g,{'level_up':bool(g[41,9]==14 and g[39,42]==15 and g[47,53]==11)}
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
def init_state(grid):return 0
def predict(state,grid,action,x=None,y=None):
 g,info=step(grid,action,x,y)
 t=(state or 0)+1
 if g[1,0]==4:
  g[0]=7
  g[0,64-round(t*64/75):]=4
 return g,info,t
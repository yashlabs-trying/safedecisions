import numpy as np
def init_state(grid):return 0
def predict(state,grid,action,x=None,y=None):
 g=np.array(grid)
 n=state+1
 if action==6:
  if x<22:return g,{},n
  for i,j in [(25,55),(35,55),(30,50),(30,60)]:
   if abs(x-i)<=1 and abs(y-j)<=1:g[j-1:j+2,i-1:i+2]=14-g[j,i]
  if (g[47:,:39]==14).sum()==36:
   g[47:,:39][g[47:,:39]==14]=2
   g[19:23,23:27]=2
   g[19:21,23:25]=[9,10]
 elif g[55,25]==2:
  i=np.where(g[19,17:44]>=9)[0][0]+17
  g[19:21,i:i+2]=2
  g[19:21,i-2:i]=[9,10]
  if i==17:return g,{'level_up':True},n
 elif 14 in g[47:,:39]:
  i=np.where(g[19,17:44]>=9)[0][0]+17
  g[19:23,i:i+4]=2
  if action==3 and i>=27:i-=4
  g[19:23,i:i+4]=np.rot90(np.tile([9,9,10,10],(4,1)),[0,-1,1,0,2][action])
 g[:2*int(n*.64),62:]=0
 return g,{},n
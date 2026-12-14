import numpy as np
def init_state(grid):return 0
def predict(state,grid,action,x=None,y=None):
 g=np.array(grid)
 n=state+1
 if g[37,22]==9:
  if action==6:
   g[y-1:y+2,x-1:x+2]=14
   if y==60:
    g[47:,:39][g[47:,:39]==14]=2
    g[22:26,55:59]=2
    g[34:37,27:31]=2
  else:
   j,i=np.argwhere((g[:43,27:55]==9)|(g[:43,27:55]==10)).min(axis=0)
   i+=27
   if j==38 and action==3:return g,{'level_up':True},n
   g[j:j+4,i:i+4]=2
   i+=[0,0,0,-4,4][action]
   j+=[0,-4,4,0,0][action]
   g[j:j+4,i:i+4]=np.rot90(np.tile([9,9,10,10],(4,1)),[0,-1,1,0,2][action])
  g[:2*int((n+(n>=5))*.64),62:]=0
  return g,{},n
 elif g[10,30]==9:
  n=state+1
  g[:2*int(n*1.28+(n>=5)*.64),62:]=0
  if action==1:
   i=np.where(g[15:40,32]==9)[0][0]+15
   if i==15:return g,{"level_up":True},n
   if i==31:return g,{},n
   g[i:i+4,31:35]=2
   if i==19:g[[19,19,22,22],[31,34,31,34]]=11
   g[i-4:i-2,31:35]=9
   g[i-2:i,31:35]=10
  elif action==6:
   g[y-1:y+2,x-1:x+2]=14
   if g[55,30]==14:
    g[47:,:39][g[47:,:39]==14]=2
    g[19:23,31:35]=g[31:35,31:35]
    g[31:35,31:35]=2
 elif action==6:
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
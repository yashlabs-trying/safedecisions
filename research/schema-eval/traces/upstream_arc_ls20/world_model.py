import numpy as np
def step(grid,action,x=None,y=None):
 g=np.array(grid)
 r,c=np.argwhere(g==12)[0]
 dx,dy=[(0,0),(0,-5),(0,5),(-5,0),(5,0)][action]
 a,b=r+dy,c+dx
 if 4 not in g[a:a+5,b:b+5]:
  g[r:r+5,c:c+5]=3
  g[a:a+2,b:b+5]=12
  g[a+2:a+5,b:b+5]=9
  if (a,b) in [(30,19),(45,49)]:
   g[55:61,3:9]=np.rot90(g[55:61,3:9],-1)
 t=np.where(g[61]==11)[0]
 if (r,c)==(30,19):
  g[31:34,20:23]=[[3,0,3],[1,0,0],[3,1,3]]
 if g[5,20]==3:
  if (r,c)==(45,49):g[46:49,50:53]=[[3,0,3],[1,0,0],[3,1,3]]
  n=max(0,len(t)-2)
  if (a,b) in [(50,39),(15,14)]:n=42
  if (a,b)==(40,14):return g.tolist(),{'level_up':True}
  g[61:63,13:55]=3
  g[61:63,55-n:55]=11
  return g.tolist()
 if (a,b)==(10,34):return g.tolist(),{'level_up':True}
 if len(t) and (a,b)!=(30,19):g[61:63,t[0]]=3
 return g.tolist()

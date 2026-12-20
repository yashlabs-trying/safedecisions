import sys; from harness import run; from cd import CDSolver; from split import DEV
CDSolver.WAIT=float(sys.argv[1]); K=int(sys.argv[2]); mx=int(sys.argv[3]); seeds=range(int(sys.argv[4]))
T=[0]*len(seeds)
for w in DEV:
    l=[]
    for j in seeds:
        r=run(w,'cd',CDSolver(K,j),max_inter=300,max_steps=mx); T[j]+=r['reward']; l.append(round(r['reward'],2))
    print(w,l)
print('totals',[round(t,2) for t in T],'mean',sum(T)/len(T))

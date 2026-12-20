import sys; from multiprocessing import Pool; from bench import job
if __name__=='__main__':
    W=sys.argv[1].split(','); mi=int(sys.argv[2]); es=[int(x) for x in sys.argv[3].split(',')]
    with Pool(2,maxtasksperchild=2) as p:
        for r in p.imap_unordered(job,[(w,'planning',0,e,mi,501) for e in es for w in W]): print(r['world'],r['explore_seed'],r['reward'],r['steps'],r['secs'],{k:v for k,v in r['info'].items() if k!='tb'},flush=True)

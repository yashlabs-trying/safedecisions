import sys,pickle,os; from split import DEV,HOLD; from harness import run; from collect import Col,Curious; from common import *
class RandCol(Col):
    def __init__(s,K,seed,rs): super().__init__(K,seed,rs); s.ex.refit=()
def job(q):
    w,kind,seed=q; fn=f'/tmp/cache_{w}_{kind}_{seed}.pkl'
    c=Col(270,seed) if kind=='cur' else RandCol(80,seed,40)
    run(w,'planning',c,max_inter=300); pickle.dump((c.bg,c.eps),open(fn,'wb')); return fn
if __name__=='__main__':
    from multiprocessing import Pool
    J=[(w,k,s) for w in (sys.argv[1].split(',') if len(sys.argv)>1 else DEV) for k,s in (('cur',0),('rnd',77))]
    with Pool(2) as p:
        for x in p.imap_unordered(job,J): pass
    print('ok')

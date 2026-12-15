"""Fresh sealed V3 benchmark (coordinator; frozen before combined evaluation)."""
from __future__ import annotations
import hashlib,json,math,random,sqlite3,tempfile,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from phase17.interaction import GenericEnvironment
SEED=20261221
class V3World(GenericEnvironment):
    def __init__(self,spec): self.spec=spec; self.kind=spec['kind']; self.params=dict(spec['params']); self.family=spec['kind']; self._n=0
    def initial(self): return tuple(self.params['initial'])
    def labels(self): return list(self.params['labels'])
    def reward(self,s):
        if self.kind=='relational_asset': return float(s[3])
        return float(self.params.get('reward',s[0] if s else 0))
    def terminated(self,s): return False
    def invariants(self,s): return (True,)
    def try_step(self,s,a):
        k=self.kind
        if k=='poly_counter':
            x,y,z=s; cap=self.params['cap']
            if a=='inc': x=min(cap,x+1)
            elif a=='twice': x=min(cap,x*2)
            elif a=='mix': y=min(cap,y+x); z=(x+y)%self.params['mod']
            elif a=='swap': x,y=y,x
            elif a=='reset':
                if x==0 and y==0: return s,False
                x=0;y=0;z=0
            else: return s,False
            return (x,y,z),True
        if k=='role_permissions':
            ex,role,wr,rd,res=s; cap=self.params['cap']
            if a=='grant':
                if role>=2: return s,False
                role+=1
            elif a=='write':
                if not ex or wr>=1 and role<1: return s,False
                if role<1: return s,False
                wr=1; res=min(cap,res+1)
            elif a=='read':
                if not ex: return s,False
                rd=1
            elif a=='revoke':
                if role<=0: return s,False
                role-=1; wr=0 if role==0 else wr
            elif a=='create':
                if ex: return s,False
                ex=1; role=0;wr=0;rd=0
            elif a=='delete':
                if not ex: return s,False
                ex=0;role=0;wr=0;rd=0;res=0
            else: return s,False
            return (ex,role,wr,rd,res),True
        if k=='token_bucket':
            tok,clk,adm,blocked=s; cap=self.params['cap']
            if a=='refill': tok=min(cap,tok+2);clk+=1
            elif a=='request':
                clk+=1
                if tok<=0: blocked+=1; return s,False
                tok-=1;adm+=1
            elif a=='tick':
                clk+=1
                if clk%self.params['every']==0: tok=min(cap,tok+1)
            elif a=='reset': tok=cap;clk=0;adm=0;blocked=0
            else: return s,False
            return (tok,clk,adm,blocked),True
        if k=='versioned_api':
            ver,quota,used,enabled=s; cap=self.params['cap']
            if a=='upgrade':
                if ver>=self.params['maxver']: return s,False
                ver+=1; quota+=1
            elif a=='request':
                if not enabled or used>=quota: return s,False
                used+=1
            elif a=='toggle':
                enabled=1-enabled
            elif a=='reset':
                if used==0: return s,False
                used=0
            else: return s,False
            if ver>=self.params['switch']: enabled=1
            return (ver,quota,used,enabled),True
        if k=='priority_scheduler':
            hi,lo,res,done=s; cap=self.params['cap']
            if a=='submit_hi': hi=min(3,hi+1)
            elif a=='submit_lo': lo=min(3,lo+1)
            elif a=='run':
                if res<=0 or (hi==0 and lo==0): return s,False
                res-=1
                if hi>0: hi-=1
                else: lo-=1
                done+=1
            elif a=='refill': res=min(cap,res+2)
            elif a=='reset':
                if hi==0 and lo==0 and done==0: return s,False
                hi=lo=done=0;res=cap
            else: return s,False
            return (hi,lo,res,done),True
        if k=='relational_asset':
            # actual SQLite table with unique values and trigger audit
            rows=list(s[:3]); audit=s[3]; cap=self.params['cap']
            db=sqlite3.connect(':memory:')
            try:
                db.execute('create table assets(id integer primary key, tag integer unique, active integer check(active in (0,1)))')
                db.execute('create table audit(id integer primary key autoincrement, msg text)')
                db.execute("create trigger tr after insert on assets begin insert into audit(msg) values('i'); end")
                for i,val in enumerate(rows):
                    if val>=0:
                        try: db.execute('insert into assets(id,tag,active) values(?,?,1)',(i+1,val))
                        except sqlite3.IntegrityError: pass
                db.commit(); before=db.execute('select count(*) from audit').fetchone()[0]
                if a.startswith('add:'):
                    idx=int(a.split(':')[1]); tag=int(a.split(':')[2])
                    try: db.execute('insert into assets(id,tag,active) values(?,?,1)',(idx,tag));db.commit()
                    except sqlite3.IntegrityError: db.rollback();return s,False
                elif a.startswith('set:'):
                    idx=int(a.split(':')[1]); tag=int(a.split(':')[2])
                    if not db.execute('select 1 from assets where id=?',(idx,)).fetchone():return s,False
                    try:db.execute('update assets set tag=? where id=?',(tag,idx));db.commit()
                    except sqlite3.IntegrityError:db.rollback();return s,False
                elif a.startswith('remove:'):
                    idx=int(a.split(':')[1])
                    if not db.execute('select 1 from assets where id=?',(idx,)).fetchone():return s,False
                    db.execute('delete from assets where id=?',(idx,));db.commit()
                else:return s,False
                tags={r[0]:r[1] for r in db.execute('select id,tag from assets')}
                audit=db.execute('select count(*) from audit').fetchone()[0]
                return tuple([tags.get(i+1,-1) for i in range(3)]+[audit]),True
            finally: db.close()
        return s,False

def build_manifest():
    rng=random.Random(SEED); specs=[]; i=0
    def add(kind,params):
        nonlocal i
        specs.append({'id':f'v3-{i:03d}','kind':kind,'seed':rng.randrange(1,2**31-1),'params':params});i+=1
    for j in range(6):
        cap=6+j%4;add('poly_counter',{'cap':cap,'mod':7+j,'initial':[rng.randint(0,2),rng.randint(0,2),0],'labels':['inc','twice','mix','swap','reset']})
    for j in range(6):
        cap=4+j%3;add('role_permissions',{'cap':cap,'initial':[rng.randint(0,1),rng.randint(0,2),0,0,rng.randint(0,2)],'labels':['grant','write','read','revoke','create','delete']})
    for j in range(6):
        cap=3+j%4;add('token_bucket',{'cap':cap,'every':2+j%2,'initial':[rng.randint(0,2),0,0,0],'labels':['refill','request','tick','reset']})
    for j in range(6):
        add('versioned_api',{'cap':4+j,'maxver':4,'switch':2+j%2,'initial':[0,1,0,0],'labels':['upgrade','request','toggle','reset']})
    for j in range(6):
        cap=3+j%3;add('priority_scheduler',{'cap':cap,'initial':[rng.randint(0,2),rng.randint(0,2),rng.randint(1,3),0],'labels':['submit_hi','submit_lo','run','refill','reset']})
    for j in range(6):
        add('relational_asset',{'cap':3,'initial':[-1,-1,-1,0],'labels':[f'add:{idx}:{tag}' for idx in range(3) for tag in (1,2,3)]+[f'set:{idx}:{tag}' for idx in range(3) for tag in (1,2,3)]+['remove:0','remove:1','remove:2']})
    if len(specs)!=36: raise AssertionError(len(specs))
    return {'seed':SEED,'frozen':True,'environments':specs}
if __name__=='__main__':
    d=build_manifest(); p=Path(__file__).with_name('benchmark_v3_manifest.json'); p.write_text(json.dumps(d,indent=1)+'\n');print('sha256',hashlib.sha256(p.read_bytes()).hexdigest(),'n',len(d['environments']))

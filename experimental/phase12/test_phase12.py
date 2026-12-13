import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import time
import copy
from language import parse,bank,apply,digest
from discovery import Learner,Budget,Store
from interface import Episode,verified_reward
from runtime import Runtime,acquire,ingest,NATIVE

def schema():
    return dict(name="tester",version=1,fields={"n":4,"off":1},partial=False,
                actions={"add":dict(when=[],effects=["n+1"])},documentation="")

def actual(x,a):return None if x[1] or x[0]>=4 else (x[0]+1,0)

def trained():
    return acquire(Learner(schema()),[((n,v),"add") for n in range(5) for v in (0,1)],
                   Budget(["add"]),actual)

class Check(unittest.TestCase):
    def test_closed_grammar(self):
        s=schema()
        for invalid in ["n+1;foo","exec(x)","n:missing","n+100","n++2","n=x"]:
            s["actions"]["add"]["effects"]=[invalid]
            with self.assertRaises(ValueError):parse(s)
        with self.assertRaises(ValueError):Learner(schema(),prior={"add":99999})
    def test_budget(self):
        for b in [Budget(["add"],forbidden=["add"]),Budget(["add"],0),Budget(["add"],seconds=0)]:
            with self.assertRaises(PermissionError):b.charge("add")
        b=Budget(["add"],1,cents=2,tokens=4)
        with self.assertRaises(PermissionError):b.charge("add",3)
        with self.assertRaises(PermissionError):b.charge("add",2,5)
        b.charge("add",2,4)
        with self.assertRaises(PermissionError):b.charge("add")
    def test_replay_rollback(self):
        m=trained()
        with TemporaryDirectory() as tmp:
            db=Store(Path(tmp)/"store")
            v=db.save(m)
            old=m.predict((1,0),"add")
            self.assertEqual(old[1],"VERIFIED")
            m.observe((1,0),"add",None)
            self.assertNotEqual(m.predict((1,0),"add")[1],"VERIFIED")
            db.save(m)
            self.assertEqual(db.restore(schema(),v).predict((1,0),"add")[:2],old[:2])
            self.assertFalse(db.restore(schema()|{"version":2}).audit)
            db.db.close()
    def test_partial_and_unknown(self):
        m=Learner(schema()|{"partial":True})
        m.observe((1,0),"add",None)
        m.observe((1,0),"add",(2,0))
        self.assertEqual(m.predict((1,0),"add")[1],"CONTRADICTED")
        self.assertEqual(m.distribution((1,0),"add")["p_success"],.5)
        self.assertEqual(m.predict((7,0),"add")[0],"UNKNOWN")
    def test_trajectory(self):
        a=Episode(Learner(schema()),(0,0),{"n":1})
        b=a.fork()
        self.assertIsNone(b.step("add")["modeled_reward"])
        with self.assertRaises(ValueError):b.export()
        self.assertEqual(a.observe(),(0,0))
        e=Episode(trained(),(0,0),{"n":1})
        r=e.step("add")
        self.assertEqual(verified_reward(r,(1,0),lambda x:x[0]==1)["training_reward"],1)
        with self.assertRaises(ValueError):verified_reward(r,(2,0),lambda x:True)
    def test_manifest(self):
        obj,_=ingest({"schema":{"name":"stock","version":1,"partial":False,
            "fields":{"free":4},"actions":{"take":{"effects":["free-1"]}}}})
        root=Episode(obj,(3,),{"free":2},Runtime(obj))
        branch=root.fork()
        self.assertIsNone(branch.step("take")["training_reward"])
        self.assertEqual(root.observe(),(3,))
        obj.observe((3,),"take",(2,))
        with self.assertRaises(ValueError):branch.export(False)
        obj,facts=ingest(dict(schema={"name":"api","version":1},columns=[
            {"name":"count","type":"integer","minimum":0,"maximum":3}],
            tools=[{"name":"use","effects":["count-1"]}],
            trajectories=[[dict(before=[1],action="use",after=[0])]]))
        self.assertEqual(len(obj.audit),1)
        self.assertEqual(obj.predict((1,),"use")[1],"INFERRED")
    @unittest.skipUnless(NATIVE.exists(),"build the release bridge first")
    def test_conditional_effect_and_total(self):
        s=schema()|{"fields":{"n":5,"held":2,"bonus":1},"conditional":True}
        s["actions"]["add"]["when"]=["n+held<4"]
        def real(x,a):
            n,h,b=x
            return (n+1+b,h,b) if n+h<4 else None
        pairs=[((n,h,b),"add") for n in range(6) for h in range(3) for b in (0,1)]
        m=acquire(Learner(s),pairs,Budget(["add"]),real)
        rt=Runtime(m)
        for x,a in pairs:
            self.assertEqual(rt.query(x,a)["predicted"],real(x,a))
        self.assertEqual(len(rt.table),len(pairs))
    @unittest.skipUnless(NATIVE.exists(),"build the release bridge first")
    def test_runtime(self):
        r=Runtime(trained())
        self.assertEqual(r.query((1,0),"add")["level"],"F1")
        self.assertEqual(r.query((1,0),"add")["level"],"F0")
        r.model.observe((1,0),"add",None)
        self.assertNotEqual(r.query((1,0),"add")["status"],"VERIFIED")
        d=Runtime(Learner(schema()))
        self.assertEqual(d.query((0,0),"add",sandbox=actual,budget=Budget(["add"]))["level"],"F4")
        with self.assertRaises(PermissionError):
            d.query((0,0),"add",sandbox=actual,budget=Budget([]))
if __name__=="__main__":unittest.main()

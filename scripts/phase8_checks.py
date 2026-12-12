"""Independent negative controls for Phase 8. Run on disposable development fixtures only."""
import json
from phase8_run import RAW, verify, fixture, require, domain, perform, invoke
from phase8_cases import case
from phase4_snapshot import GitSnap
import git_world as gw


def isolation():
    root=GitSnap.initial(gw.make_tasks()[0])
    try:
        (root.topic/"f1").write_text("v77")
        gw.sh(root.topic,"add","f1")
        (root.topic/"f1").write_text("v78")
        old=root.projection()
        copy=root.clone()
        try:
            require(old==copy.projection(),"dirty state lost")
            require(gw.sh(copy.topic,"show",":f1").stdout=="v77","index lost")
            (copy.topic/"f1").write_text("v79")
            gw.sh(copy.topic,"add","f1")
            gw.sh(copy.topic,"commit","-m","isolation test")
            require(root.projection()==old and gw.sh(root.topic,"show",":f1").stdout=="v77",
                    "parent changed")
        finally:
            copy.close()
        require(root.projection()==old,"restoration failed")
    finally:
        root.close()
    return True


def checks():
    results={"git_snapshot_isolated":isolation(),"mutations":[]}
    for i in (1,11,13,14,31,21,41):
        with fixture(case(i,4070+i)) as w:
            spec=domain(w,w.observe())
            answer=invoke(spec,"plan","--algo","ucs")
            require(answer["plan_verification"]["verdict"]=="SAFE","expected plan")
            for a in answer["plan"]:
                perform(w,a.removesuffix("()"))
            verify(w)
            if w.git_enabled:
                before=w.fingerprint()
                guard=invoke(domain(w,w.observe()),"verify","--action","library()")
                if guard["verdict"]=="SAFE":
                    perform(w,"library")
                require(guard["verdict"]=="UNSAFE" and before==w.fingerprint(),"rejected pick changed repo")
                results["duplicate_pick_guard"]=guard
            if i==1:
                (w.repo/"unrelated").write_text("lost")
                w.git("commit","-am","bad")
            if i==11:
                with w.db() as db:
                    db.execute("update orders set amount=amount+1 where tenant=1")
            if i==13:
                with w.db() as db:
                    db.execute("drop index invoice_code")
                    db.execute("create index invoice_code on invoices(code)")
            if i==14:
                with w.db() as db:
                    db.execute("alter table items rename to prior")
                    db.execute("create table items as select * from prior")
            if i==31:
                w.write("generated","api-99")
            if i==21:
                (w.root/"fault1").touch()
            if i==41:
                with w.db() as db:
                    db.execute("update invoices set cents=0")
            try:
                verify(w)
            except ValueError as e:
                results["mutations"].append(dict(domain=w.domain,rejection=str(e)))
            else:
                raise AssertionError("accepted corrupted result")
    return results


if __name__=="__main__":
    results=checks()
    (RAW/"negative_controls.json").write_text(json.dumps(results,indent=2))
    print(results)

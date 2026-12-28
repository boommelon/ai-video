import hashlib,json,shutil,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
import workflow as w
base=Path(__file__).resolve().parent
def runcli(r,*args,ok=True):
    result=subprocess.run([sys.executable,str(base/"workflow.py"),str(r),*args],capture_output=True,text=True,encoding="utf-8",timeout=470)
    assert (result.returncode==0) is ok,(args,result.returncode,result.stderr)
    return json.loads(result.stdout) if ok else result.stderr
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--keep",type=Path);p.add_argument("--full",action="store_true");a=p.parse_args()
    with TemporaryDirectory() as tmp:
        run=a.keep.resolve() if a.keep else Path(tmp)/"trial"
        fix=base/"fixtures"
        deck=json.loads((fix/"choices.json").read_text())
        for i in range(3):
            assert deck["cards"][i]["kind"]=="fiction"
        assert runcli(run,"init","--text","做一条有趣的情感短片，有一个能用画面看出来的反转")["stage"]=="RESEARCH_AND_PROPOSE"
        bad=Path(tmp)/"bad.json"
        dup=json.loads(json.dumps(deck));dup["cards"][1]["mechanism"]=dup["cards"][0]["mechanism"]
        w.save(bad,dup)
        assert "不同表达机制" in runcli(run,"propose",str(bad),ok=False)
        factual=json.loads(json.dumps(deck));factual["cards"][0]["kind"]="factual"
        w.save(bad,factual)
        assert "事实题" in runcli(run,"propose",str(bad),ok=False)
        assert runcli(run,"propose",str(fix/"choices.json"))["stage"]=="OWNER_PICK"
        assert runcli(run,"choose","paper-bird-plan","--by","engineering-fixture")["stage"]=="PLAN"
        assert "不能覆盖" in runcli(run,"propose",str(fix/"choices.json"),ok=False)
        doc=json.loads((base.parent/"cases/paper-bird-plan.json").read_text())
        for b,ident in zip(doc["beats"],["opening","pressure","release"]):b["shot_id"]=ident
        source=Path(tmp)/"plan.json";w.save(source,doc)
        assert runcli(run,"plan",str(source))["stage"]=="RENDER_HOOK"
        if not a.full:
            assert runcli(run,"next")["stage"]=="RENDER_HOOK"
            print("Contract tests passed.")
            return
        (run/"src").mkdir()
        for name in ["opening","pressure","release"]:shutil.copyfile(fix/(name+".tsx"),run/"src"/(name+".tsx"))
        first=runcli(run,"render")
        assert first["frames"]==240 and first["changed"]==["opening","pressure","release"]
        assert runcli(run,"next")["stage"]=="REVIEW"
        assert "工程夹具" in runcli(run,"review","pass","--reviewer","engineering-fixture","--sha",first["sha256"],"--note","TEST - not actual approval",ok=False)
        f=runcli(run,"review","revise","--reviewer","engineering-fixture","--sha",first["sha256"],"--note","工程回归：压痕对比不明，只动压力镜","--shot","pressure")
        assert f["stage"]=="REPAIR_SHOT"
        assert runcli(run,"revise","pressure",str(fix/"repair.json"),"--reason","工程回归：让接触点更清晰")["revision"]==2
        assert runcli(run,"next")["stage"]=="RENDER_REVISED_SHOT"
        shutil.copyfile(fix/"pressure-v2.tsx",run/"src"/"pressure.tsx")
        second=runcli(run,"render","--shot","pressure")
        assert second["frames"]==240 and second["changed"]==["pressure"]
        assert first["shots"]["opening"]==second["shots"]["opening"]
        assert first["shots"]["release"]==second["shots"]["release"]
        assert first["sha256"]!=second["sha256"]
        assert "当前播放文件" in runcli(run,"review","revise","--reviewer","engineering-fixture","--sha",first["sha256"],"--note","stale","--shot","pressure",ok=False)
        assert runcli(run,"next")["stage"]=="REVIEW"
        print(json.dumps({"engineering_fixture":True,"preview_seconds":8,"frames":240,"first":first["file"],"revised":second["file"],"rerendered":second["changed"],"unchanged_verified":["opening","release"],"old_review_invalidated":True,"visual_authorization":"none"},ensure_ascii=False,indent=2))
if __name__=="__main__":main()

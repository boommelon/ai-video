#!/usr/bin/env python3
"""Project-local B-line state machine. Research and authoring are executed by the hosting agent."""
import argparse, hashlib, json, math, re, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parents[2]
NODES = PROJECT / "_lib/node_modules"
BIN = NODES / "@remotion/compositor-linux-x64-gnu"
STORY = BASE.parent
sys.path.insert(0, str(STORY))
from story_gate import audit as story_audit

def now():
    return datetime.now(timezone.utc)
def require(ok, msg):
    if not ok: raise ValueError(msg)
def string(value):
    return isinstance(value, str) and bool(value.strip())
def slug(s):
    return isinstance(s,str) and bool(re.fullmatch(r"[a-z][a-z0-9-]{0,63}",s))
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
def digest(path):
    with path.open("rb") as f:
        hasher=hashlib.sha256()
        for data in iter(lambda:f.read(1048576),b""): hasher.update(data)
    return hasher.hexdigest()
def save(path, data):
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        p=Path(f.name)
        f.write(encoded(data))
    p.replace(path)
def web_url(u):
    if not string(u):return False
    parts=urlsplit(u)
    return parts.scheme in ("https","http") and bool(parts.hostname) and not (parts.username or parts.password)
def open_run(loc):
    p=Path(loc).resolve()
    require((p/"brief.json").is_file(),"先 init 初始化项目")
    return p
def brief_init(run, text, mode):
    require(string(text),"需要一句真实需求")
    run.mkdir(parents=True,exist_ok=True)
    require(not (run/"brief.json").exists(),"已有项目，继续用 next；不覆盖需求")
    data={"request":text,"mode":mode,"created_at":now().isoformat(),"defaults":{"line":"B","format":"9:16","target_seconds":32,"kind":"code-animation"}}
    save(run/"brief.json",data)
    return next_step(run)
def next_step(run):
    b=read(run/"brief.json")
    roles=[
      ("choices.json","RESEARCH_AND_PROPOSE","从已查的来源或生活观察提炼 2–3 张可区分的选题卡；不编热度。用 propose 提交。"),
      ("selected.json","OWNER_PICK","给所有者展示卡片，只在真实选择后用 choose。"),
      ("storyboard.json","PLAN","给选定主题写三拍和一个可观察反转，提交 plan；第一版不调美术。"),
      ("preview.json","RENDER_HOOK","按 storyboard 给每镜写可运行、有动作的代码；输出三镜无字无声测试片。"),
      ("review.json","REVIEW","让未被告知主题的人复述动作因果与落点，或让所有者审这版；记录真实反馈，不自签。")]
    if b["mode"]=="trend" and not (run/"radar.json").exists():
        roles[0]=(*roles[0][:2],"可用 radar --seasons 获取公开榜和同期线索，另核事实后 propose。")
    for file,stage,hint in roles:
        if file=="review.json" and (run/"preview.json").exists() and (run/"storyboard.json").exists() and read(run/"preview.json")["revision"]!=read(run/"storyboard.json")["revision"]:
            return {"stage":"RENDER_REVISED_SHOT","next":"分镜已更新；只渲受影响镜头，旧批准不会转移。"}
        if not (run/file).exists():return {"stage":stage,"mode":b["mode"],"request":b["request"],"next":hint}
    meta=read(run/"preview.json")
    if meta["revision"]!=read(run/"storyboard.json")["revision"]:
        return {"stage":"RENDER_REVISED_SHOT","next":"分镜已更新；只渲受影响镜头，旧批准不会转移。"}
    rev=read(run/"review.json")
    sha=meta["sha256"]
    if rev["preview_sha256"]!=sha:return {"stage":"REVIEW","next":"新样片须重新复核；旧批准不转移。"}
    if rev["decision"]!="pass":return {"stage":"REPAIR_SHOT","next":rev["note"],"shot":rev["shot"]}
    return {"stage":"READY_FOR_ART_AND_FULL_PLAN","next":"沿用 Remotion 与 audit_v3 做美术和完整制作；不是发布授权。"}
def trend_modules():
    lib = str(PROJECT / "_lib")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import trend_radar
    return trend_radar

def radar(run, seasons=False):
    require(read(run/"brief.json")["mode"]=="trend","仅热点模式抓榜")
    require(not (run/"choices.json").exists(),"已提交的快照留档，刷新请另开 run")
    path=run/"radar.json"
    report=trend_modules().scan(read(path) if path.exists() else None, seasons)
    save(path,report)
    return {"file":str(path),"counts":{name:sum(r["source"]==name for r in report["rows"])
            for name in trend_modules().URL},"failures":report["failures"],
            "seasonal":report.get("seasonal",{}).get("status"),"next":"按记录 id 和 observed_at 核实事实后 propose"}

def propose(run, package):
    require(not (run/"selected.json").exists(),"题已选定，不能覆盖候选；换题另开 run")
    mode=read(run/"brief.json")["mode"]
    cards=package.get("cards")
    require(isinstance(cards,list) and 2<=len(cards)<=3,"须有 2–3 张可验证的卡；不足应停下补证据")
    snapshot=run/"radar.json"
    report=read(snapshot) if mode=="trend" and snapshot.exists() else None
    if report is not None:
        book=trend_modules().pb.catalog()
        package["radar_sha256"]=digest(snapshot)
    keys="id title theme opening cause payoff mechanism risk".split()
    for c in cards:
        require(isinstance(c,dict) and all(string(c.get(k)) for k in keys),"卡片缺字段")
        require(slug(c["id"]),"卡片 ID 用短英文 slug")
        require(c.get("kind") in ("factual","fiction"),"需分清事实与原创虚构")
        claims=c.get("claims")
        require(isinstance(claims,list),"claims 需为数组，原创无事实写 []")
        require(c["kind"]!="factual" or claims,"事实题需要可核对的具体主张")
        for row in claims:
            require(isinstance(row,dict) and web_url(row.get("url")) and string(row.get("claim")) and string(row.get("support")),"事实须附主张、来源和支持依据")
        if mode=="trend":
            signal=c.get("trend")
            if report is not None:
                require(isinstance(signal,dict) and string(signal.get("id")),"须引用快照 id")
                trend_modules().attach(c,report,book)
                signal=c["trend"]
            require(c["kind"]=="factual","热点卡必须基于已核对的事实")
            require(isinstance(signal,dict) and web_url(signal.get("url")) and string(signal.get("why_today")),"热点须注明时效依据及来源")
            stamp=datetime.fromisoformat(signal.get("observed_at",""))
            require(stamp.tzinfo is not None and -5 <= (now()-stamp).total_seconds()/60 <= 36*60,"热点信号过期、来自未来或缺时区")
    require(len({c["id"] for c in cards})==len(cards),"候选 ID 重复")
    require(len({c["mechanism"].strip().casefold() for c in cards})==len(cards),"每张卡必须用不同表达机制，不能只换皮")
    require(package.get("recommend") in {c["id"] for c in cards} and string(package.get("why")),"需要明确推荐及理由")
    save(run/"choices.json",package)
    return next_step(run)
def choose(run, ident, by):
    require(not (run/"selected.json").exists(),"已有选择，请另开 run，不覆盖拍板")
    cards=read(run/"choices.json")["cards"]
    selected=next((c for c in cards if c["id"]==ident),None)
    require(selected is not None,"未知选题")
    require(by in ("owner","engineering-fixture"),"必须标识实际选择或工程测试")
    save(run/"selected.json",{"card":selected,"by":by,"at":now().isoformat()})
    return next_step(run)
def plan(run, doc):
    require(not (run/"storyboard.json").exists(),"已有冻结分镜；重修请用 revise")
    s=read(run/"selected.json")["card"]
    require(doc.get("id")==s["id"] and doc.get("theme")==s["theme"],"镜头表不能替换已选主题")
    require(not doc.get("blind_test"),"计划阶段不能伪造观众记录")
    state,notes,_=story_audit(doc)
    require(state=="AWAIT_BLIND_TEST","主题结构检查失败："+ "；".join(notes))
    beats=doc["beats"]
    require(all(slug(b.get("shot_id")) for b in beats) and len({b["shot_id"] for b in beats})==len(beats),"每镜须有独立 slug")
    for b in beats:
        require(all(math.isclose(x*30,round(x*30),abs_tol=1e-6) for x in (b["start_s"],b["end_s"])),"镜头边界须落在 30fps 整帧")
    save(run/"storyboard.json",dict(doc,revision=1))
    return next_step(run)
def revise(run, shot, patch, reason):
    data=read(run/"storyboard.json")
    require(string(reason),"必须记录具体返工原因")
    require(patch and set(patch)<=set(("who","action","visible_result","continuity")) and all(string(v) for v in patch.values()),"局部修订只能改该镜的四个叙事字段，不能改主题或时间轴")
    beat=next((b for b in data["beats"] if b["shot_id"]==shot),None)
    require(beat is not None,"未知镜头")
    previous=data["revision"]
    save(run/"history"/f"storyboard-r{previous}.json",data)
    beat.update(patch)
    data["revision"]=previous+1
    save(run/"storyboard.json",data)
    save(run/"history"/f"change-r{previous+1}.json",{"shot":shot,"reason":reason,"changed":list(patch)})
    return {"stage":"RENDER_REVISED_SHOT","shot":shot,"revision":previous+1,"next":"只编辑该镜源码并用 render --shot 渲染。"}
def command(args, cwd, timeout=220):
    cp=subprocess.run([str(a) for a in args],cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    if cp.returncode: raise ValueError(cp.stdout[-3500:])
    return cp.stdout
def probe(run,p):
    j=json.loads(command([BIN/"ffprobe","-v","error","-count_frames","-show_streams","-of","json",p],run))
    st=j.get("streams",[])
    require(len(st)==1 and st[0].get("codec_type")=="video" and st[0].get("codec_name")=="h264","粗片必须是单路 H.264 无声视频")
    v=st[0]
    require((v.get("width"),v.get("height"),v.get("r_frame_rate"))==(540,960,"30/1"),"粗片格式必须为 540x960、30fps")
    return int(v["nb_read_frames"])
def render(run, one):
    doc=read(run/"storyboard.json")
    require(probe_tools(),"缺少现有云机 Remotion 或媒体工具")
    beats=doc["beats"]
    require(one is None or one in [b["shot_id"] for b in beats],"未知镜头")
    review_dir=run/"shots"
    review_dir.mkdir(exist_ok=True)
    src=run/"src"
    require(src.is_dir() and not src.is_symlink(),"将审过的本地代码放入项目 src，不能是外链")
    node_link=run/"node_modules"
    if not node_link.exists():node_link.symlink_to(NODES,target_is_directory=True)
    require(node_link.is_dir() and node_link.resolve()==NODES.resolve(),"仅允许使用项目原有依赖")
    prev=(read(run/"preview.json") if (run/"preview.json").exists() else {})
    previous_map=prev.get("shots",{})
    shots={}; outdir=run/"renders";outdir.mkdir(exist_ok=True)
    frame_sum=0
    for b in beats:
        name=b["shot_id"]; n=round((b["end_s"]-b["start_s"])*30);frame_sum+=n
        entry=src/(name+".tsx")
        require(entry.is_file() and not entry.is_symlink(),"需要已审核的独立镜头代码："+name)
        prev_item=previous_map.get(name,{})
        source_sha=digest(entry)
        contract_sha=hashlib.sha256(encoded(b)).hexdigest()
        cached=(run/prev_item["file"]) if prev_item else None
        valid=bool(cached and cached.is_file() and prev_item["contract"]==contract_sha and prev_item["source"]==source_sha and prev_item["sha256"]==digest(cached))
        if one and name!=one:
            require(valid,"其它镜头没有可信缓存或已改动："+name)
            shots[name]=prev_item
        elif valid and one is None:
            shots[name]=prev_item
        else:
            outfile=review_dir/f"{name}-{source_sha[:10]}-{contract_sha[:10]}.mp4"
            with tempfile.TemporaryDirectory(dir=review_dir,prefix=".render-") as tmp:
                fresh=Path(tmp)/"shot.mp4"
                command([NODES/".bin/remotion","render",entry,"Draft",fresh,"--codec=h264","--muted","--gl=swangle","--concurrency=2","--log=error"],run)
                require(probe(run,fresh)==n,f"{name} 帧数不符合冻结镜头表 ({n})")
                fresh.replace(outfile)
            shots[name]={"source":source_sha,"contract":contract_sha,"file":outfile.relative_to(run).as_posix(),"sha256":digest(outfile),"frames":n}
    with tempfile.TemporaryDirectory(dir=outdir,prefix=".assemble-") as tmp:
        temp=Path(tmp); manifest=temp/"concat.txt"; preview=temp/"draft.mp4"
        manifest.write_text("".join("file '"+str((run/v["file"]).resolve()).replace("'","'\\''")+"'\n" for v in shots.values()))
        command([BIN/"ffmpeg","-nostdin","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",manifest,"-map","0:v:0","-c","copy","-movflags","+faststart",preview],run)
        require(probe(run,preview)==frame_sum,"合片帧数不符")
        sha=digest(preview);final=outdir/f"draft-r{doc['revision']}-{sha[:12]}.mp4";preview.replace(final)
    rec={"file":final.relative_to(run).as_posix(),"sha256":sha,"frames":frame_sum,"revision":doc["revision"],"shots":shots,"changed":[n for n in shots if shots[n]!=previous_map.get(n)]}
    save(run/"preview.json",rec)
    return rec
def probe_tools():
    return all(p.is_file() for p in (BIN/"ffmpeg",BIN/"ffprobe",NODES/".bin/remotion"))
def review(run, decision, reviewer, sha, note, shot=None):
    p=read(run/"preview.json"); data=read(run/"storyboard.json")
    require(p["revision"]==data["revision"] and sha==p["sha256"] and digest(run/p["file"])==sha,"反馈必须绑定当前播放文件及分镜版本")
    require(string(reviewer) and string(note),"必须记录真实审片者及反馈")
    require(reviewers_ok(reviewer,decision,run),"工程夹具或自动评审不能放行美术制作")
    if decision=="revise":
        require(shot in [b["shot_id"] for b in data["beats"]],"退回必须定位一镜")
    dest=run/"review.json"
    if dest.is_file(): save(run/"history"/("review-"+now().strftime("%Y%m%dT%H%M%S%f")+".json"),read(dest))
    save(dest,{"decision":decision,"reviewer":reviewer,"preview_sha256":sha,"note":note,"shot":shot,"at":now().isoformat()})
    return next_step(run)
def reviewers_ok(who,decision,run):
    return decision=="revise" or (who == "owner" and read(run/"selected.json")["by"]=="owner")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run")
    sub=p.add_subparsers(dest="cmd",required=True)
    t=sub.add_parser("init");t.add_argument("--text",required=True);t.add_argument("--mode",choices=["curiosity","trend"],default="curiosity")
    sub.add_parser("next")
    scan=sub.add_parser("radar",help="抓取抖音、B 站和百度的公开榜单",description=(
        "init --mode trend 后执行。提案前可再次抓榜，对同平台同标题记录 rank_gain，正值为名次上升。"
        "榜单标题只作线索。提案每卡写 trend.id、trend.observed_at、trend.why_today，"
        "另填 claims、own_stake、goal (reach/share/save/follow)、subject。"
        "题材编号见项目根目录 python3 _lib/trend_playbook.py --list。"
        "无缓存仍可提案，需接入参考时运行该脚本 --repo <本地仓库> 或 --fetch。"))
    scan.add_argument("--seasons",action="store_true",help="查五年同期抖音归档，首次最多请求 140 天")
    for name in ["propose","plan"]:
        t=sub.add_parser(name);t.add_argument("input")
    t=sub.add_parser("choose");t.add_argument("id");t.add_argument("--by",choices=["owner","engineering-fixture"],required=True)
    t=sub.add_parser("render");t.add_argument("--shot")
    t=sub.add_parser("revise");t.add_argument("shot");t.add_argument("input");t.add_argument("--reason",required=True)
    t=sub.add_parser("review");t.add_argument("decision",choices=["pass","revise"]);t.add_argument("--reviewer",choices=["owner","engineering-fixture"],required=True);t.add_argument("--sha",required=True);t.add_argument("--note",required=True);t.add_argument("--shot")
    a=p.parse_args()
    try:
        run=Path(a.run).resolve() if a.cmd=="init" else open_run(a.run)
        handlers={
            "radar":lambda:radar(run,a.seasons),
            "init":lambda:brief_init(run,a.text,a.mode),"next":lambda:next_step(run),
            "propose":lambda:propose(run,read(Path(a.input))),"choose":lambda:choose(run,a.id,a.by),
            "plan":lambda:plan(run,read(Path(a.input))),"render":lambda:render(run,a.shot),
            "revise":lambda:revise(run,a.shot,read(Path(a.input)),a.reason),
            "review":lambda:review(run,a.decision,a.reviewer,a.sha,a.note,a.shot),
        }
        print(encoded(handlers[a.cmd]()).decode(),end="")
    except (ValueError,FileNotFoundError,KeyError,TypeError,AttributeError,subprocess.TimeoutExpired) as e:
        print(f"BLOCKED: {e}",file=sys.stderr)
        raise SystemExit(2)
if __name__=="__main__":main()

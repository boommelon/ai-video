#!/usr/bin/env python3
"""Project-local B-line state machine. Research and authoring are executed by the hosting agent."""
import argparse, json, math, os, platform, shutil, subprocess, sys, tempfile
from fractions import Fraction
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parents[2]
NODES = PROJECT / "_lib/node_modules"
STORY = BASE.parent
sys.path.insert(0, str(STORY))
from story_gate import audit as story_audit
sys.path.insert(0, str(PROJECT / "_lib"))
from vibe_bridge import handoff
from vibe_preview import digest, encoded, fingerprint, inspect_run, read, review_binding, slug

def now():
    return datetime.now(timezone.utc)
def require(ok, msg):
    if not ok: raise ValueError(msg)
def string(value):
    return isinstance(value, str) and bool(value.strip())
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
    ]
    if b["mode"]=="trend" and not (run/"radar.json").exists():
        roles[0]=(*roles[0][:2],"可用 radar --seasons 获取公开榜和同期线索，另核事实后 propose。")
    for file,stage,hint in roles:
        if not (run/file).is_file():
            return {"stage":stage,"mode":b["mode"],"request":b["request"],"next":hint}

    state = inspect_run(run)
    if not state.current:
        stage = "RENDER_REVISED_SHOT" if (run/"preview.json").exists() else "RENDER_HOOK"
        if state.missing:
            hint = "补齐 src 中缺失、空文件或外链的独立镜头代码，再用 render。"
        elif state.pending:
            hint = "用 render 续做缺失或已变化的镜头，已验证的镜头会复用。"
        else:
            hint = "预览缺失、已变更或需更新记录。用 render 从已验证的镜头重新合片。"
        return {"stage":stage, "mode":b["mode"], "request":b["request"], "next":hint,
                "missing_sources":state.missing, "render_shots":state.pending,
                "reuse_shots":list(state.cached), "missing_tools":missing_tools(bool(state.pending))}

    rev = read(run/"review.json") if (run/"review.json").is_file() else {}
    snapshot = dict(file=state.previous["file"], sha256=state.previous["sha256"],
                    manifest_sha256=state.review_key()["manifest_sha256"])
    if state.approved(rev):
        return {**snapshot, "stage":"READY_FOR_ART_AND_FULL_PLAN",
                "next":"用 Studio promote 建工程，按需用 handoff 接入逐镜剪辑。正式制作仍需审片。"}
    if state.reviewed(rev) and rev.get("decision") == "revise":
        return {**snapshot, "stage":"REPAIR_SHOT","next":rev["note"],"shot":rev["shot"]}
    return {**snapshot, "stage":"REVIEW", "mode":b["mode"], "request":b["request"],
            "next":"请所有者审当前版本，保留送审时的 sha256 和 manifest_sha256，随真实反馈一起提交。"}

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
    # Keep the last progress message available on failure. The render budget is
    # an idle interval per shot, not a deadline for an entire multi-shot job.
    with tempfile.TemporaryFile() as log, subprocess.Popen(
        [str(a) for a in args], cwd=cwd, stdout=log, stderr=subprocess.STDOUT
    ) as process:
        size = 0
        try:
            while True:
                try:
                    process.wait(timeout=timeout)
                    break
                except subprocess.TimeoutExpired:
                    current = os.fstat(log.fileno()).st_size
                    if current == size or args[0] != remotion_tool():
                        raise
                    size = current
        except BaseException as exc:
            process.kill()
            process.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                log.seek(max(0, size - 400))
                tail = log.read().decode(errors="replace").strip()
                raise ValueError(f"{args[0]} 超过 {timeout}s 没有进展。用 next 查看断点，再用 render 续做。{tail}") from exc
            raise
        log.seek(0)
        output = log.read().decode(errors="replace")
        if process.returncode:
            raise ValueError(output[-3500:])
        return output


def probe(run, p):
    j = json.loads(command([media_tool("ffprobe"), "-v", "error", "-show_streams",
                            "-show_entries", "frame=best_effort_timestamp", "-of", "json", p], run))
    st = j.get("streams", [])
    require(len(st)==1 and st[0].get("codec_type")=="video" and st[0].get("codec_name")=="h264","粗片必须是单路 H.264 无声视频")
    v = st[0]
    require((v.get("width"),v.get("height"),v.get("r_frame_rate"))==(540,960,"30/1"),"粗片格式必须为 540x960、30fps")
    num, den = map(int, v["time_base"].split("/"))
    require(num > 0 and den > 0, "粗片时间基无效")
    frames = j["frames"]
    for index, frame in enumerate(frames):
        timestamp = frame.get("best_effort_timestamp")
        require(type(timestamp) is int and
                abs(timestamp * Fraction(num, den) - Fraction(index, 30)) <= Fraction(1, 10000),
                f"{p.name} F{index} 显示时间不符合 30fps，请复核漏帧或变帧率")
    return len(frames)


def render_shot(run, shot):
    entry = run/"src"/f"{shot.name}.tsx"
    with tempfile.TemporaryDirectory(dir=run/"shots", prefix=".render-") as tmp:
        fresh = Path(tmp)/"shot.mp4"
        # Independent entry files change the webpack cache key every shot.
        # Reuse encoded shots, without writing a disposable bundle per entry.
        cmd = [remotion_tool(), "render", entry, "Draft", fresh, "--codec=h264",
               "--muted", "--gl=swangle", "--log=info", "--bundle-cache=false"]
        if os.getenv("CHROME_PATH"):
            cmd.append("--browser-executable=" + os.environ["CHROME_PATH"])
        command(cmd, run)
        require(probe(run, fresh) == shot.frames, f"{shot.name} 帧数不符合冻结镜头表 ({shot.frames})")
        require(digest(entry) == shot.source, f"{shot.name} 渲染中源码发生变化，请重新 render")
        sha = digest(fresh)
        outfile = run/"shots"/f"{shot.name}-{sha[:16]}.mp4"
        fresh.replace(outfile)
    item = {"source":shot.source, "contract":shot.contract, "file":outfile.relative_to(run).as_posix(),
            "sha256":sha, "frames":shot.frames}
    save(run/"shots"/f"{shot.name}.json", item)
    return item


def remotion_tool():
    return NODES/".bin"/("remotion.cmd" if os.name == "nt" else "remotion")


def media_tool(name):
    """Prefer an explicit local binary, then the platform package, then PATH."""
    override = os.environ.get(name.upper())
    if override:
        return Path(shutil.which(override) or override).expanduser().resolve()
    machine = platform.machine().lower()
    arch = {"x86_64":"x64", "amd64":"x64", "aarch64":"arm64"}.get(machine, machine)
    binary = name + (".exe" if os.name == "nt" else "")
    package = f"compositor-{sys.platform}-{arch}"
    if sys.platform == "linux":
        package += "-musl" if platform.libc_ver()[0] == "musl" else "-gnu"
    elif sys.platform == "win32":
        package += "-msvc"
    bundled = NODES/"@remotion"/package/binary
    if bundled.is_file():
        return bundled
    found = shutil.which(name)
    return Path(found).resolve() if found else None


def missing_tools(render_shots=True):
    tools = {name:media_tool(name) for name in ("ffmpeg", "ffprobe")}
    if render_shots:
        tools["remotion"] = remotion_tool()
    return [str(path) if path else f"{name} ({name.upper()})" for name, path in tools.items()
            if not path or not path.is_file() or not os.access(path, os.X_OK)]


def probe_tools():
    return not missing_tools()


def render(run, one):
    state = inspect_run(run)
    require(one is None or one in state.shots, "未知镜头")
    require(not state.missing, "需要已审核的独立镜头代码：" + "、".join(state.missing))
    if one:
        others = [name for name in state.pending if name != one]
        require(not others, "其它镜头没有可信缓存或已改动：" + "、".join(others) + "；请用 render")
    todo = [one] if one else state.pending
    missing = missing_tools(bool(todo))
    require(not missing, "缺少渲染工具：" + "、".join(missing))
    if todo:
        node_link = run/"node_modules"
        if not node_link.exists():
            node_link.symlink_to(NODES, target_is_directory=True)
        require(node_link.is_dir() and node_link.resolve()==NODES.resolve(), "仅允许使用项目原有依赖")

    outdir = run/"renders"
    for directory in (run/"shots", outdir):
        require(not directory.is_symlink(), f"{directory.name} 不能是外链")
        directory.mkdir(exist_ok=True)
    shots = {}
    for name, shot in state.shots.items():
        shots[name] = render_shot(run, shot) if name in todo else state.cached[name]

    with tempfile.TemporaryDirectory(dir=outdir, prefix=".assemble-") as tmp:
        manifest = Path(tmp)/"concat.txt"
        preview = Path(tmp)/"draft.mp4"
        paths = [(run/item["file"]).resolve().as_posix() for item in shots.values()]
        manifest.write_text("".join("file '" + p.replace("'", "'\\''") + "'\n" for p in paths), encoding="utf-8")
        command([media_tool("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "concat",
                 "-safe", "0", "-i", manifest, "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", preview], run)
        require(probe(run, preview)==state.frames, "合片帧数不符")
        latest = inspect_run(run)
        require(state.manifest(shots) == latest.manifest(latest.cached), "合片中分镜、源码或镜头发生变化，请重新 render")
        sha = digest(preview)
        final = outdir/f"draft-r{state.storyboard['revision']}-{sha[:12]}.mp4"
        preview.replace(final)
    prior = state.previous.get("shots")
    prior = prior if isinstance(prior, dict) else {}
    manifest = state.manifest(shots)
    rec = {**manifest, "manifest_sha256":fingerprint(manifest),
           "file":final.relative_to(run).as_posix(), "sha256":sha,
           "changed":[n for n in shots if shots[n] != prior.get(n)], "rendered":todo}
    save(run/"preview.json", rec)
    return rec


def review(run, decision, reviewer, sha, note, shot=None, *, manifest):
    state = inspect_run(run)
    feedback = review_binding(sha, manifest)
    require(state.reviewed(feedback),
            "反馈必须绑定当前播放文件及分镜版本，请重新送审，勿给旧反馈补填新版摘要")
    require(string(reviewer) and string(note),"必须记录真实审片者及反馈")
    require(reviewers_ok(reviewer,decision,run),"工程夹具或自动评审不能放行美术制作")
    if decision=="revise":
        require(shot in state.shots,"退回必须定位一镜")
    dest=run/"review.json"
    if dest.is_file(): save(run/"history"/("review-"+now().strftime("%Y%m%dT%H%M%S%f")+".json"),read(dest))
    save(dest,{**feedback,"decision":decision,"reviewer":reviewer,"note":note,"shot":shot,"at":now().isoformat()})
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
    transfer = sub.add_parser("handoff", help="Transfer approved draft shots into an offline production cut")
    transfer.add_argument("project", type=Path, help="Episode directory created by Studio promote")
    transfer.add_argument("--name", default="animatic", help="New offline cut under project/.production/")
    transfer.add_argument("--edit", type=Path, help="JSON keyed by shot ID, using original shot-local frames")
    t=sub.add_parser("render");t.add_argument("--shot")
    t=sub.add_parser("revise");t.add_argument("shot");t.add_argument("input");t.add_argument("--reason",required=True)
    t = sub.add_parser("review")
    t.add_argument("decision", choices=["pass","revise"])
    t.add_argument("--reviewer", choices=["owner","engineering-fixture"], required=True)
    t.add_argument("--sha", required=True, help="sha256 saved when sending the draft for review")
    t.add_argument("--manifest", required=True, help="manifest_sha256 from that same review request")
    t.add_argument("--note", required=True)
    t.add_argument("--shot")
    a=p.parse_args()
    try:
        run=Path(a.run).resolve() if a.cmd=="init" else open_run(a.run)
        handlers={
            "radar":lambda:radar(run,a.seasons),
            "init":lambda:brief_init(run,a.text,a.mode),"next":lambda:next_step(run),
            "propose":lambda:propose(run,read(Path(a.input))),"choose":lambda:choose(run,a.id,a.by),
            "plan":lambda:plan(run,read(Path(a.input))),"render":lambda:render(run,a.shot),
            "handoff":lambda:handoff(run, a.project, name=a.name, edit=a.edit),
            "revise":lambda:revise(run,a.shot,read(Path(a.input)),a.reason),
            "review":lambda:review(run,a.decision,a.reviewer,a.sha,a.note,a.shot,manifest=a.manifest),
        }
        print(encoded(handlers[a.cmd]()).decode(),end="")
    except (ValueError,OSError,KeyError,TypeError,AttributeError,RuntimeError,subprocess.TimeoutExpired) as e:
        print(f"BLOCKED: {e}",file=sys.stderr)
        raise SystemExit(2)
if __name__=="__main__":main()

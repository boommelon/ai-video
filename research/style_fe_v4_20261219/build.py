"""Rebuild the opt-in v4 side table from local, immutable inputs. No media processing."""
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path
from statistics import median
import csv
import hashlib
import json

from probe import sampling_rate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FAV = ROOT / "taste_bank/douyin_favs_20261219"
TAGS = {
    "argument": dict(q="单变量变化", c="因果", z="时空或数量尺度", d="总量拆项", t="门槛",
                     w="字词参与", r="反转揭晓", h="类比或假设", l="列举比较", p="流程",
                     e="事件推进", f="展示"),
    "space": dict(s="单场主位", b="并置对照", i="内部剖视", x="空间路径", g="图文画板",
                  o="物件或操作面", a="角色场景", m="多场混合"),
    "driver": dict(p="物理反馈", a="角色表演", c="镜头移动", d="图形或字形演变",
                   u="界面操作", b="分格或剪接交替", n="分步显现或替换", s="静帧伴音")
}
LEGACY = {
    'composition': ['v_fg', 'v_fg_center', 'v_edge', 'negative_space_ratio'],
    'dynamics': ['v_motion', 'v_motion_3s', 'cuts_per_min', 'a_onset_rate', 'cut_on_beat'],
    'surface': ['v_bright', 'v_sat', 'lab_dominant_hex']
}


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def lines(p):
    return [json.loads(x) for x in p.read_text(encoding="utf8").splitlines()]


def dump(v, pretty=False):
    return json.dumps(v, ensure_ascii=False, allow_nan=False, indent=2 if pretty else None)


def index(records):
    result = {}
    for r in records:
        if r["id"] in result:
            raise ValueError(f"ambiguous id in source: {r['id']}")
        result[r["id"]] = r
    return result


def require(ok, description):
    if not ok:
        raise ValueError(description)


def checked(tags):
    for axis, code in zip(TAGS, tags, strict=True):
        require(code is None or code in TAGS[axis], f"{axis}: {code}")
    return tags


def signature(r):
    # This key selects comparisons, never merges works.
    return r["argument"]["code"], r["composition"]["code"], r["dynamics"]["code"]


def peaks(delta, indices, fps, audio):
    """Keep signed lags for large local changes. Neither detector identifies edits."""
    changes = [p[1] for p in delta]
    events = audio["attacks_ms"]
    candidates = []
    for j, area in enumerate(changes):
        if area < .45 or (j and area <= changes[j-1]) or (j+1 < len(changes) and area < changes[j+1]):
            continue
        t = round(500*(indices[j]+indices[j+1])/fps)
        if t < 100 or t + 100 >= audio["window_ms"]:
            continue
        lag = min((ms - t for ms in events), key=abs, default=None)
        candidates.append(dict(mid_ms=t, lag_ms=lag))
    return candidates


def measured(v, a):
    require(v["source_sha256"] == a["source_sha256"], "audio/video source mismatch")
    fps, idx, delta = v["fps"], v["frame_indices"], v["delta"]
    rate = sampling_rate(fps)
    require(rate and idx == [round(i*fps/rate) for i in range(8*rate)], f"sampling: {v['id']}")
    require(len(delta)==len(idx)-1 and all(0 <= y <= x <= 1 for x, y in delta), "area")
    require(len(v["dhash"]) == 8 and all(len(h)==16 for h in v["dhash"]), "hash sequence")
    require(all(0 <= t < a["window_ms"] for t in a["attacks_ms"]), "attack time")
    return dict(sample_hz=rate, pairs=len(delta), median16=median(x for x,y in delta),
                median32=median(y for x,y in delta), audio_ms=a["window_ms"],
                attacks=len(a["attacks_ms"]), changes=peaks(delta,idx,fps,a))


def frame(name, note, meta):
    arg, space, cue, finding, subject, viewport, box, surface = note
    x, y, w, h = viewport
    l, t, a, b = box
    require(0 < a and 0 < b and x <= l <= x+w-a and y <= t <= y+h-b, "frame box")
    path = FAV / (name+"_4frames.jpg")
    require(path.is_file(), name)
    checked((arg,space,None))
    return dict(sheet=str(path.relative_to(ROOT)), url=meta["url"], subject=subject, viewport=viewport,
                box=box, fraction=round(a*b/(w*h),5), observation=finding, look=surface,
                hypothesis=[arg,space,cue])


def records():
    base = index(lines(ROOT/'feature_table_v3.jsonl'))
    v = index(lines(HERE/'measurements.jsonl'))
    a = index(lines(HERE/'attacks.jsonl'))
    with (HERE/'annotations.csv').open(encoding="utf8") as f:
        ann = index(csv.DictReader(f))
    require(base.keys()==ann.keys()==v.keys()==a.keys(), "missing or extra id")
    clusters = index([{"id":mid, "group":c["cluster_id"]} for c in load(ROOT/'style_atlas_v1.json')['clusters']
                      for mid in c['member_ids']])
    strips = load(HERE/'filmstrip_notes.json')
    require(strips.keys() <= base.keys() and clusters.keys() <= base.keys(), "id outside corpus")
    rows = {}
    for k, r in base.items():
        raw = ann[k]
        arg, space, driver = checked(tuple(None if raw[x]=="?" else raw[x] for x in TAGS))
        m, obj, mm = r["meta"], r["obj"], r["mm"]
        key = m["platform"]+":"+k
        old = {g: {f:obj.get(f) for f in fields} for g, fields in LEGACY.items()}
        if not obj.get("cuts") or not obj.get("a_has"):
            old['dynamics']['cut_on_beat'] = None
        rows[key] = dict(
            key=key, title=m["title"] or raw["cue"], v3=True, source_sha256=v[k]["source_sha256"],
            atlas=clusters.get(k,{}).get("group"), favorite=None, filmstrip=strips.get(k),
            argument=dict(code=arg,cue=raw["cue"],legacy=mm["narrative"]["narrative_topology"]),
            composition=dict(code=space,legacy=old["composition"],view=mm["direction"]["camera_grammar"],
                             overlay=mm["visual_stage"]["hud_layer_mode"]),
            dynamics=dict(code=driver,legacy=old["dynamics"],opening=measured(v[k],a[k]),
                          transition=mm["direction"]["transition_logic"],sfx=mm["audio_design"]["sfx_paradigm"]),
            surface=dict(legacy=old["surface"],material=mm["visual_stage"]["stage_material"],
                         medium=mm["visual_stage"]["render_dimension"]),
            blind=None)
    notes, favs = load(HERE/'frame_notes.json'), load(FAV/'meta.json')
    require(notes.keys()==favs.keys(),"favorite notes")
    for name, m in favs.items():
        key = "dy:"+m["vid"]
        note = frame(name,notes[name],m)
        if key in rows:
            require(rows[key]["favorite"] is None, "duplicate favorite")
            rows[key]["favorite"] = note
            continue
        arg, space, cue = note["hypothesis"]
        rows[key] = dict(key=key, title=m["title"],v3=False,source_sha256=None,atlas=None,
                         favorite=note,filmstrip=None,argument=dict(code=arg,cue=cue,legacy=None),
                         composition=dict(code=space,legacy=None,view=None,overlay=None),
                         dynamics=dict(code=None,legacy=None,opening=None,transition=None,sfx=None),
                         surface=dict(legacy=None,material=note["look"],medium=None),blind=None)
    return list(rows.values()), v


def content_groups(rows):
    by_digest = defaultdict(list)
    for r in rows:
        if r["source_sha256"]:
            by_digest[r["source_sha256"]].append(r["key"])
    return [ids for ids in by_digest.values() if len(ids)>1]


def distances(v):
    hashes = {k: int(''.join(x['dhash']),16) for k,x in v.items()}
    return sorted(((hashes[a]^hashes[b]).bit_count(),a,b) for a,b in combinations(hashes,2))


def coverage(rows):
    counts = Counter(signature(r) for r in rows if r["v3"])
    return [(x,y,z,counts[x,y,z]) for x,y,z in product(*TAGS.values())]


def grid(rows, group):
    axis = list(TAGS).index(group)
    cols = list(TAGS[group])+[None]
    counts = Counter((signature(r)[0], signature(r)[axis]) for r in rows)
    def line(x):
        return '| ' + ' | '.join(str(y) for y in x) + ' |'
    out = [line(['讲法']+[TAGS[group].get(c,'待核') for c in cols]+['合计']),line(['---']*(len(cols)+2))]
    for k, name in [*TAGS['argument'].items(),(None,'待核')]:
        data = [counts[k,c] for c in cols]
        out.append(line([name]+data+[sum(data)]))
    return out


def offset_check(rows, audio):
    # Shift *annotations* within each excerpt only. Never modify playback.
    controls = {}
    for offset in (0, 500, 1000, 1500, 2000, 2500, 3000, 3500, 4000):
        hits = 0
        for r in rows:
            a = audio[r["key"].split(":",1)[1]]
            times = [(t+offset) % a["window_ms"] for t in a["attacks_ms"]]
            for event in r["dynamics"]["opening"]["changes"]:
                hits += any(abs(t-event["mid_ms"]) <= 100 for t in times)
        controls[str(offset)] = hits
    return controls


def summary(rows, v, cube, pairs):
    old = [r for r in rows if r["v3"]]
    groups = defaultdict(list)
    for r in old:
        if None not in signature(r):
            groups[signature(r)].append(r["key"])
    op = [r['dynamics']['opening'] for r in old]
    changes = [c for m in op for c in m['changes']]
    common = [m for m in op if m['sample_hz']==6]
    fields = {f:sum(r[g]["legacy"][f] is not None for r in old) for g,fs in LEGACY.items() for f in fs}
    targets = {f:g for g,section in load(ROOT/'feature_targets_v2.json').items()
               if isinstance(section,dict) for f in section if f in fields}
    return dict(rows=len(rows),platforms=Counter(r['key'].split(':')[0] for r in rows),
                v3=len(old),favorite_links=sum(bool(r["favorite"]) for r in old),
                strip_reviews=sum(bool(r["filmstrip"]) for r in rows),legacy_non_null=fields,
                v2_name_crosswalk=targets,sha_groups=content_groups(rows),
                compared=len(pairs),hash_sensitivity={str(i):sum(p[0]<=i for p in pairs) for i in (24,40,64)},
                complete=sum(n for *_,n in cube),cells=Counter("empty" if n==0 else "one" if n==1 else "many" for *_,n in cube),
                samples_by_hz=Counter(m["sample_hz"] for m in op),
                median_per_work_at_6hz={f:median(m[f] for m in common) for f in ("median16","median32")},
                works_with_attacks=sum(bool(m["attacks"]) for m in op),
                works_with_changes=sum(bool(m["changes"]) for m in op),changes=len(changes),
                near={str(t):sum(c["lag_ms"] is not None and abs(c["lag_ms"])<=t for c in changes) for t in (50,100)},
                shifted_100ms=offset_check(old,index(lines(HERE/'attacks.jsonl'))),
                review_groups={'/'.join(k):keys for k,keys in groups.items() if len(keys)>1})


def report(rows, cube, pairs, stats):
    old = [r for r in rows if r["v3"]]
    out = ["# v4 覆盖与缺口", "", "由 [build.py](build.py) 生成。口径见 [研究说明](README.md)。",
           "", f"旧表 {len(old)} 条，收藏六条共用 {stats['favorite_links']} 个旧 ID，合并后 {len(rows)} 条。以下矩阵只数旧表主标签，待核单列。收藏观察另列在末尾。",
           "", "## 讲法 × 空间", "", *grid(old,"space"), "", "## 讲法 × 动态驱动", "", *grid(old,"driver"),
           "", "## 三维缺口", "",
           f"三轴齐全 {stats['complete']} 条。[全组合表](coverage.csv) 共 {len(cube)} 格，空 {stats['cells']['empty']}，单例 {stats['cells']['one']}，多例 {stats['cells']['many']}。单例不证明可泛化，零例不证明没有这种拍法。材质与色板另存，不参与计数。",
           "", "优先按以下问题补试，参见[八张方法卡](opt_in/methods.md)。","",
           "|组合|样本数|看什么|","|---|---:|---|"]
    counts = {''.join(k):n for *k,n in cube}
    for k, q in [('dbp','总额分到两边后能否按原量拼回'),('qbp','并排只动一个条件，下游出口会不会闲置'),
                 ('tbp','临界前后哪个结果没发生'),('csp','用一处物理痕迹交代因果，待去字复核'),
                 ('wop','让物件接触决定用词'),('zxc','拉远是为了计量，还是为了回来')]:
        out.append(f"|{'/'.join(k)}|{counts[k]}|{q}|")
    out += ["", "## 去重复查", "", f"有源文件的 {len(old)} 条，整文件相同组 {len(stats['sha_groups'])}。开头哈希共比较 {len(pairs)} 对。以下列出距离 ≤64 的复核队列，保留原行。",
            "", "|不同位数 / 512|A|B|", "|---:|---|---|"]
    for n,k,l in pairs:
        if n<=64:
            out.append(f"|{n}|{k}|{l}|")
    out += ["", "## 六组收藏观察", "", "框占比为手框面积 ÷ 所选单帧内容区面积。选框对象各异，不能横向排名。仅有四帧的作品不推断连续动作。",
            "", "|格与选框|框占比|观察|与旧表关系|", "|---|---:|---|---|"]
    for r in rows:
        f = r['favorite']
        if f:
            out.append(f"|[{f['subject']}](../../{f['sheet']})|{f['fraction']:.1%}|{f['observation']}|{'合并' if r['v3'] else '仅四帧'}|")
    return '\n'.join(out)+'\n'


def build(dst=HERE):
    from schema_v4 import schema
    rows, v = records()
    pairs, cube = distances(v), coverage(rows)
    stats = summary(rows,v,cube,pairs)
    require(not stats["sha_groups"], "review identical source files before counting")
    dst.mkdir(parents=True,exist_ok=True)
    (dst/"feature_table_v4.jsonl").write_text(''.join(dump(r)+'\n' for r in rows), encoding='utf8')
    with (dst/"coverage.csv").open("w", encoding="utf8",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow([*TAGS,"count","keys"])
        for x,y,z,n in cube:
            ids = [r["key"] for r in rows if r["v3"] and signature(r)==(x,y,z)]
            w.writerow([x,y,z,n," ".join(ids)])
    inputs = [ROOT/n for n in ('feature_table_v3.jsonl','style_atlas_v1.json','feature_targets_v2.json')]
    inputs += [HERE/n for n in ('annotations.csv','measurements.jsonl','attacks.jsonl','frame_notes.json','filmstrip_notes.json')]
    inputs += [FAV/'meta.json', *sorted(FAV.glob('*_4frames.jpg'))]
    stats["inputs"] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    for name, obj in [("summary.json",stats),("schema.json",schema(TAGS,LEGACY)),("codebook.json",TAGS)]:
        (dst/name).write_text(dump(obj,True)+'\n',encoding="utf8")
    (dst/"coverage.md").write_text(report(rows,cube,pairs,stats),encoding="utf8")
    return stats


if __name__ == "__main__":
    print(dump({k:v for k,v in build().items() if k not in ("inputs","review_groups")},True))

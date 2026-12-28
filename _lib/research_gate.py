"""Read-only preflight for studio episode.json. No publishing or approval writes."""
import json,hashlib,re,sys
from pathlib import Path
LIB=Path(__file__).resolve().parents[2]/'video-ops/library/v5'
NUM=re.compile(r'\d+(?:\.\d+)?(?:[%％]|倍|秒|位|万|字|半音|元|次|个|天)?|[一二三四五六七八九十百千万半两]+(?:秒|位|倍|成|万|亿|分钟|次)')
def fingerprint(episode):
    return hashlib.sha256(json.dumps(episode,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _documented(key, value):
    if key == "estimated_minutes":
        import math
        return type(value) in (int, float) and math.isfinite(value) and value >= 0
    if key == "reusable" and isinstance(value, bool):
        return True
    if key in ("tools", "reusable") and isinstance(value, list):
        return bool(value) and all(_text(item) for item in value)
    return _text(value)


def inspect_episode(ep,ledger,cases):
    line=ep.get('line')
    if line not in ('A','B'):raise ValueError('unknown line')
    issues=[];claims=[];suggestions=[]
    beats=ep.get('visual_beats') or []
    chunks=(ep.get('tts') or {}).get('chunks') or []
    sha=fingerprint(ep)
    if line=='A' and not chunks:issues.append('缺少可核对口播')
    if not beats:issues.append('缺少逐镜视觉计划')
    if ledger.get('episode_sha256')!=sha:issues.append('账本缺失或版本变化，重核证据与分镜')
    if line=='B' and ep.get('width',0)>=ep.get('height',0):issues.append('检查竖屏构图')
    if line=='A' and ep.get('width',0)<=ep.get('height',0):issues.append('检查横屏构图')
    fields=['promise','payoff','comment_slot','tools','estimated_minutes','reusable']+(['input','observed_result','evidence_scope'] if line=='A' else ['metaphor','relation','emotional_turn','silent_test'])
    for k in fields:
        if not _documented(k,ledger.get(k)):issues.append('补充 '+k)
    for j,b in enumerate(beats,1):
        required=['hero_subject','visual_verb','info_gain']
        if line=='A':required+=['cue_anchor']
        for k in required:
            if not _text(b.get(k)):issues.append(f'镜{j} 缺 {k}')
        ref=ledger.get('shots',{}).get(str(j),{})
        case=cases.get(ref.get('case_id'))
        if not case or case['line']!=line:issues.append(f'镜{j} 缺本线参考或串线')
        if not all(_text(ref.get(k)) for k in ('before','after','sound_cue','change_reason')) or ref['before'].strip()==ref['after'].strip():issues.append(f'镜{j} 补前后状态、变化理由及声音触发点')
        if line=='B' and NUM.search(str(b.get('cue_anchor',''))):issues.append(f'镜{j} 复核报数式文案')
        if j>1 and b.get('info_gain') and b.get('info_gain')==beats[j-2].get('info_gain'):issues.append(f'镜{j} 信息增量重复')
    for kind,seq,fields2 in [('voice',chunks,['text']),('visual',beats,['visual_verb','info_gain','cue_anchor'])]:
        for j,b in enumerate(seq,1):
            for field in fields2:
                text=b.get(field) or ''
                for m in NUM.finditer(text):
                    cid=f'{kind}.{j}.{field}.{m.start()}'
                    entry=ledger.get('claims',{}).get(cid,{})
                    ok=entry.get('value')==m[0] and entry.get('kind') in ('measured','illustration','timing','rhetoric') and all(_text(entry.get(k)) for k in ('source','scope','reviewer'))
                    claims.append(dict(id=cid,value=m[0],context=text,documented=bool(ok)))
    if any(not c['documented'] for c in claims):issues.append('逐项标明数字为实测、示意、时码或修辞，并核来源')
    topic=ep.get('title','')+''.join(str(b.get('info_gain','')) for b in beats)
    def score(c):
        txt=c['action']+c['technique']+c['frames']
        return len({topic[i:i+2] for i in range(len(topic)-1) if topic[i:i+2] in txt})
    suggestions=sorted((c for c in cases.values() if c['line']==line),key=score,reverse=True)[:4]
    preflight=None
    if line=='A':
        from plan_gate import template,review
        preflight={}
        plan=ledger.get('experiment')
        if plan is not None:
            if not isinstance(plan,dict):issues.append('实验格式错误')
            else:
                errors,tips=review(ep,plan)
                issues.extend(errors)
                preflight.update(status='needs_review' if errors else 'documented',tips=tips)
        else:preflight.update(status='not_recorded',tips=['未登记发布实验，不能据此判断改版效果'])
    return dict(experiment_review=preflight,ok=not issues,line=line,episode_sha256=sha,issues=issues,claims=claims,references=suggestions,approval=False,
        template=dict(episode_sha256=sha,**({'experiment':template()} if line=='A' else {}),**{k:None for k in fields},shots={str(i+1):dict(case_id=None,before=None,after=None,sound_cue=None,change_reason=None) for i in range(len(beats))},claims={c['id']:dict(value=c['value'],kind=None,source=None,scope=None,reviewer=None) for c in claims}))
def check(proj):
    """Prefer a project's own case library. Missing research must not imply approval."""
    import csv

    proj = Path(proj)
    side = proj / "evidence_ledger.json"
    catalog = proj / "cases.tsv"
    if not catalog.is_file():
        catalog = LIB / "cases.tsv"
    cases = {}
    issues = []
    if catalog.is_file():
        with catalog.open(encoding="utf-8-sig", newline="") as stream:
            for i, row in enumerate(csv.DictReader(stream, delimiter="\t"), 2):
                if not all((row.get(k) or "").strip() for k in ("id", "line", "action", "technique", "frames")):
                    issues.append(f"cases.tsv 第 {i} 行缺必要字段")
                elif row["line"].strip() not in ("A", "B"):
                    issues.append(f"cases.tsv 第 {i} 行的 line 应为 A 或 B")
                elif row["id"].strip() in cases:
                    issues.append(f"cases.tsv 第 {i} 行 ID 重复")
                else:
                    cases[row["id"].strip()] = {k: v.strip() for k,v in row.items() if isinstance(v,str)}
    else:
        issues.append("缺少参考案例。在工程目录提供 cases.tsv，列为 id、line、action、technique、frames")
    result = inspect_episode(json.loads((proj / "episode.json").read_text(encoding="utf-8-sig")),
                             json.loads(side.read_text(encoding="utf-8-sig")) if side.exists() else {}, cases)
    result["issues"][:0] = issues
    result["ok"] = not result["issues"]
    return result


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1]), ensure_ascii=False, indent=2))

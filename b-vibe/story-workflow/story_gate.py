"""B-line story contract. Checks evidence and gate state, never grades a video."""
import argparse, json
from pathlib import Path

REQUIRED_FLAGS = ('opening_legible','cause_in_frame','action_before_payoff','same_subject_across_cut','ending_choice_visible')
FIELDS = ('who','action','visible_result','continuity')
REVIEW = ('identified_subject','explained_cause','noticed_ending_choice','inferred_theme')

def audit(doc):
    blockers=[]
    if doc.get('line')!='B': blockers.append('范围：这是 B 线检查，不套用于 A 线')
    for field in ('id','theme','audience','opening_question'):
        if not isinstance(doc.get(field),str) or not doc[field].strip():
            blockers.append('缺少：'+field)
    beats=doc.get('beats') or []
    if not isinstance(beats,list) or len(beats)<3:
        blockers.append('至少需要开场、因果动作、落点三拍')
        beats=[]
    last=0; roles=[]
    for i,b in enumerate(beats,1):
        if not isinstance(b,dict):
            blockers.append(f'第 {i} 拍不是对象')
            continue
        roles.append(b.get('role'))
        for k in FIELDS:
            if not isinstance(b.get(k),str) or not b[k].strip():
                blockers.append(f'第 {i} 拍缺少 {k}')
        start,end=b.get('start_s'),b.get('end_s')
        if not isinstance(start,(int,float)) or not isinstance(end,(int,float)) or isinstance(start,bool) or isinstance(end,bool) or start != last or not (start<end<=10):
            blockers.append(f'第 {i} 拍时间不连续或超出 10 秒')
        else:
            last=end
        if i==1 and (not isinstance(end,(int,float)) or end>2):
            blockers.append('前 2 秒要立住主体和异常变化')
    if beats and (last<6 or roles[0]!='hook' or roles[-1]!='payoff' or 'cause' not in roles[1:-1]):
        blockers.append('短测需 6–10 秒，顺序为开场 → 因果 → 落点')
    findings=doc.get('desk_review') or {}
    for k in REQUIRED_FLAGS:
        v=findings.get(k,{})
        if v.get('yes') is not True or not str(v.get('evidence','')).strip():
            blockers.append(k+'：'+(v.get('evidence') or '缺证据'))
    if blockers:return 'BLOCK_STORY',blockers,None
    rows=doc.get('blind_test') or []
    rows=[x for x in rows if x.get('unbriefed') is True and x.get('mute_no_text') is True and x.get('response','').strip() and x.get('reviewer','').strip() and all(isinstance(x.get(k),bool) for k in REVIEW)]
    by_reviewer={x['reviewer'].strip().casefold():x for x in rows}
    if len(by_reviewer)<3:return 'AWAIT_BLIND_TEST',['结构与桌面证据齐；还没有 3 位不知题目的裸片观众反馈。'],None
    passes=sum(all(x.get(k) is True for k in REVIEW) for x in by_reviewer.values())
    if passes*3<len(by_reviewer)*2:
        return 'REVISE_MOTION',[f'{passes}/{len(by_reviewer)} 看懂主体、因果、结尾和主题；只改最早断开的动作。'],False
    return 'READY_FOR_ART_REVIEW',[f'{passes}/{len(by_reviewer)} 看懂四项；可进入美术审查，不等于成片批准。'],True

def run(path): 
    doc=json.loads(path.read_text(encoding='utf-8-sig'))
    state,notes,viewer=audit(doc)
    return {'case':doc.get('id',path.stem),'state':state,'notes':notes,'blind_pass':viewer}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('files',nargs='+',type=Path)
    p.add_argument('--require-ready',action='store_true',help='Fail CI unless ready for art review')
    a=p.parse_args()
    results=[run(path) for path in a.files]
    print(json.dumps(results,ensure_ascii=False,indent=2))
    if a.require_ready and any(x['state']!='READY_FOR_ART_REVIEW' for x in results):
        raise SystemExit(2)

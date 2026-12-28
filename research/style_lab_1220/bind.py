"""One small experiment on two existing projects. All positions are integer output frames."""
from pathlib import Path
from math import ceil
import json
from fractions import Fraction
HERE=Path(__file__).resolve().parent

def bind(anchors, rules, end):
    """Do not fabricate a missing prerequisite or silently clamp a late event."""
    out={}
    for action,deps in rules.items():
        times=[anchors.get(name) for name in deps]
        if not times or None in times:
            out[action]=dict(frame=None,reason='missing')
            continue
        frame=max(times)
        assert all(isinstance(x,int) and x>=0 for x in times)
        out[action]=dict(frame=frame if frame<end else None,reason='ok' if frame<end else 'outside')
    return out

def product():
    p=HERE.parents[1]/'017-v2'
    source=json.loads((HERE/'product/result.json').read_text())
    assert source['fps']==30
    cue=source['target_frame_ceil']
    shots=[]
    import av
    end=1431  # V4.6 stage 7B exclusive end
    for name in ['relay','single']:
        t,line=json.loads((p/(name+'.json')).read_text())[-1]
        # record.py draws the row on the first frame at or after the timestamp.
        src=ceil(Fraction(str(t))*24)
        # Verify first visible text in last status region in the original encoded clip.
        with av.open(str(p/'public'/(name+'.mp4'))) as c:
            v=c.streams.video[0]
            v.codec_context.thread_count=1
            assert v.average_rate==24 and v.start_time==0
            bright=[int((f.to_ndarray(format='gray')[314:350,520:690]>105).sum()) for f in c.decode(v)]
            assert len(bright)==96 and max(bright[:src])==0 and min(bright[src:])>100
        for start in [1320,1335]:
            visible=start+ceil(Fraction(src*30,24))
            for delay in [0,15,30,45]:
                anchors={'word':cue+delay,'row':visible,'say_result':ceil(Fraction(str(source['subtitle_cues'][2]['t0']))*30)+delay}
                if line.endswith('OK'): anchors['ok']=visible
                if line.endswith('HOLD'): anchors['hold']=visible
                actions=bind(anchors,{'highlight':['word'],'show_ok':['say_result','ok'],
                    'show_hold':['say_result','hold'],'verified_recovery':['recovery_evidence']},end)
                assert actions['highlight']['frame']==cue+delay
                expected=max(visible,anchors['say_result'])
                assert actions['show_'+line.split()[-1].lower()]['frame']==(expected if expected<end else None)
                assert actions['show_'+('ok' if name=='single' else 'hold')]['frame'] is None
                assert actions['verified_recovery']['frame'] is None
                shots.append(dict(source=name,initial_bright_pixels=bright[src],frames_left=max(0,end-expected),source_frame=src,clip_start=start,delay=delay,anchors=anchors,actions=actions))
    return shots

def schedule(hits, finish, peaks):
    """Compare music entry policies in relative 60 Hz coordinates. One per distinct visual onset."""
    from replay.experiment import matched, OFFSETS, START, BASE
    assert hits==sorted(set(hits))
    def error(i):
        return min(abs(p-(finish-START+BASE+i)) for p in peaks) if finish is not None else None
    counts={i:len(matched(hits,peaks,i,3)) for i in OFFSETS}
    best=min(OFFSETS,key=lambda i:(-counts[i],abs(i),i))
    gaps={i:error(i) for i in OFFSETS}
    # Prefer a finish within the budget, then maximize matched onsets.
    def pick(budget):
        if finish is None: return None
        return min(OFFSETS,key=lambda i:(max(0,gaps[i]-budget),-counts[i],gaps[i],abs(i),i))
    priority=pick(0)
    return [dict(offset=i,gap=error(i),matches=counts[i]) if i is not None else None for i in [0,best,priority,pick(3),pick(1),pick(2),pick(4),pick(5)]]

def completion(t,end):
    return bind({'finish':t},{'caption':['finish'],'bass':['finish']},end)

def other_scene(data):
    import sys
    sys.path.insert(0,str(HERE.parent/'style_fe_v4_20261219/opt_in/events'))
    from throughput import run
    tests=[]
    for gates,scales in [(1,1),(3,1),(3,2),(3,3)]:
        scene=run(12,gates,scales,15,30)
        frames=[e['frame'] for e in scene['events']]
        assert len(frames)==12
        # 30 to 60 Hz. Simultaneous completions share a musical accent.
        hits=[2*f+data['start'] for f in sorted(set(frames))]
        a=completion(hits[-1],data['end'])
        tests.append(dict(gates=gates,scales=scales,waiting_step4=scene['timeline'][3]['waiting'],
            onsets=len(hits),finish_30=frames[-1],actions=a,
            songs={k:schedule(hits,hits[-1],p) for k,p in data['peaks'].items()}))
    assert tests[0]['songs']==tests[1]['songs']
    return tests

def music(data):
    results=[]
    for r in data['runs']:
        a=completion(r['c'],data['end'])
        assert a['caption']['frame']==a['bass']['frame']==r['c']
        r['cue']=a['caption']['frame']
        for k,peaks in data['peaks'].items():
            m=r['m'][k]
            m['choices']=schedule(sorted(set(r['hits'])),r['c'],peaks)
            assert m['choices'][1]['offset']==m['offset'] and m['choices'][1]['matches']==m['best']
            m['priority']=m['choices'][2]['offset'] if m['choices'][2] else None
            if m['priority'] is not None: results.append(m['choices'])
    return [dict(policy=name,n=len(results),exact=sum(x[i]['gap']==0 for x in results),within3=sum(x[i]['gap']<=3 for x in results),
        matched=sum(x[i]['matches'] for x in results),total=sum(len(set(r['hits'])) for r in data['runs'] if r['c'] is not None)*len(data['peaks'])) for i,name in enumerate(['base','max_count','finish_0f','finish_3f','finish_1f','finish_2f','finish_4f','finish_5f'])]

if __name__=='__main__':
    data=json.loads((HERE/'replay/data.json').read_text())
    result=dict(product=product(),throughput=other_scene(data),music=music(data),ref=[r['m'] for r in data['runs'] if (r['shift'],r['pull'],r['step'])==(0,.22,42)][0])
    (HERE/'bindings.json').write_text(json.dumps(result,indent=2)+'\n')
    page=(HERE/'replay/player.html.in').read_text() if (HERE/'replay/player.html.in').exists() else ''
    if page:
        assert page.count('__DATA__')==1
        for r in data['runs']:
            for m in r['m'].values(): m['choices']=m['choices'][:4]
        (HERE/'replay/compare.html').write_text(page.replace('__DATA__',json.dumps(data,separators=(',',':'))))
    print(result['music'],result['ref'])

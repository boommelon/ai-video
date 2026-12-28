from pathlib import Path
import json,sys,math,ast,shutil
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(here.parent/'common'))
from response import pulse_track
b4=next(root.glob('b-vibe/b004*/comic-remotion/src/v4/simData.json'))
b3=next(root.glob('b-vibe/b003*/scripts/render_b003_cuda.py'))
shock=next(ast.literal_eval(node.value) for node in ast.parse(b3.read_text()).body if isinstance(node,ast.Assign) and getattr(node.targets[0],'id',None)=='SHOCK_TIMES')
hits=[e['t'] for e in json.loads(b4.read_text())['events'] if e['type']=='brick_pop']
out={}
for name,events,first,cut in [('wall',hits,450,.75),('gold',shock,690,1.15)]:
    out[name]=dict(first=first,n=360,events=events,tracks={})
    for id,half in [('fast',30),('slow',225.22),('base',math.log(2)*1000/12)]:
        t=list(pulse_track(events,half,60,18,cut))
        out[name]['tracks'][id]=[round(x,8) for x in t[first:first+360]]
        if name=='wall' and id=='base':
            assert all(abs(v-max([math.exp(-12*(i/60-e)) for e in events if 0<=i/60-e<=cut]+[0]))<1e-12 for i,v in enumerate(t))
out['gold']['tracks'].pop('base')
(here/'plan.json').write_text(json.dumps(out,separators=(',',':')))

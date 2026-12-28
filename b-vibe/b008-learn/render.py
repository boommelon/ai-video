"""From b008-learn on Windows: python render.py proof / movie / verify."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = next(d/'_lib' for d in HERE.parents if (d/'_lib/canvas_stage.js').is_file())
sys.path.insert(0, str(LIB))
from canvas_render import Batch
from canvas_delivery import require
from sound import mix

def source():
    return '\n'.join(p.read_text(encoding='utf8') for p in
                     [LIB/'canvas_stage.js', HERE/'score.js', HERE/'paint.js', HERE/'film.js'])

def marks(i):
    return [.1,.6,1.33,2.58,3.23,3.86,4.1,4.5,5,5.83,6.62,7.55,8.4,9.76,
            10.43,11.1,11.66,12.46,13,13.73,14.4]

def events(page, i):
    e = page.evaluate('stage.events.beats') if page else json.loads(Path('proof/beats.json').read_text())
    return [e[k]/30 for k in ('expose','shutter','print','chin','chest','waist','hip',
                                'proud','proud2','land','brush','nose','title','close')]

def extra(page,i):
    Path('proof/beats.json').write_text(json.dumps(page.evaluate('stage.events.beats'),indent=2))
    if not i:
        report=page.evaluate('checkStory()')
        require(report['equal'] and report['mirror'] and report['straight'] and report['match']
                and report['peak']>50 and report['residual']>25, str(report))
        Path('proof/track.json').write_text(json.dumps(report,indent=2))

batch=Batch(['K','R'],['learn','xray'],[450]*2,marks,[14.4,14.4],mix,events,source,
            proof_extra=extra,audio=lambda i:'out/learn_master.mp4' if i else None)
if __name__=='__main__':
    if sys.argv[1]=='verify':
        batch.recheck([],equal=[batch.names])
    else:
        batch.main()

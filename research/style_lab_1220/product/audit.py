"""Reproduce the 017 relay-shot audit from the checked-in sources, no rendering."""
import hashlib
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
V2 = BASE / '017-v2'
V4 = BASE / '017-vox-v4'


def read_json(file):
    return json.loads(file.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(pattern, code):
    match = re.search(pattern, code)
    if not match:
        raise ValueError(f'017 source changed, revisit calculation for {pattern}')
    return match.groups()


def audit():
    files = {}
    for stem in ('single', 'relay'):
        a = V2 / 'public' / (stem + '.mp4')
        b = V4 / 'public' / 'assets' / a.name
        times = [t for t, msg in read_json(V2 / (stem + '.json'))]
        files[stem] = {
            'v2_sha256': digest(a),
            'v4_sha256': digest(b),
            'same_bytes': a.read_bytes() == b.read_bytes(),
            'task_count': len(times),
            'row_intervals_s': [round(t-s, 3) for s,t in zip(times, times[1:])],
        }
    v43 = (V4 / 'src/VoxCxy017V43.tsx').read_text()
    v46 = (V4 / 'src/VoxCxy017V46.tsx').read_text()
    t43 = read_json(V4 / 'src/timeline_v43.json')
    t46 = read_json(V4 / 'src/timeline.json')
    fps = t43['fps']
    assert fps == t46['fps'] == 30
    cues = [c for c in t43['subtitles'] if c['cueId'] in
            ('seg3_closing_0','seg3_closing_1','seg3_closing_2')]
    assert len(cues) == 3 and all(c in t46['subtitles'] for c in cues)
    assert cues[1]['text'] == '自动切备用号'
    target = math.ceil(cues[1]['t0'] * fps)

    # V4.3 computes an arc from a percentage of the shot, independently of switchT.
    shot = next(s for s in t43['shots'] if s['id'] == 's12_overnight_relay')
    block = v43.split('const Shot12OvernightRelay:')[1].split('const Shot13')[0]
    assert 'shot.switchT' not in block and 'assets/relay.mp4' in block
    offset, pad = map(float,capture(r'shot.t0 \+ ([\d.]+), shot.t1 - ([\d.]+)', block))
    threshold, = map(float,capture(r'prog > ([\d.]+)', block))
    first_frame = round(shot['t0'] * fps)
    length = round(shot['t1'] * fps) - first_frame
    progress_dur = shot['t1'] - shot['t0'] - pad - offset
    arc = first_frame + next(f for f in range(length)
                             if (f/fps-offset)/progress_dur > threshold)
    # V4.6 draws the switch and status in a hard-coded sequence.
    start,duration = map(int,capture(
        r'<Sequence from=\{(\d+)\} durationInFrames=\{(\d+)\}>\s*<Stage7BAutoRelayClick',v46))
    block = v46.split('const Stage7BAutoRelayClick:')[1].split('const Stage8')[0]
    switch_local, = map(int,capture(r'const isOn = frame >= (\d+)',block))
    click_local, = map(int,capture(r'\{frame: (\d+),[^\n]*click: true',block))
    assert click_local == switch_local < duration
    switch = start + switch_local
    # Counterfactual only: delay one cue by 15 frames. Stage boundaries unchanged.
    def compare(action):
        return {'action_frame':action, 'time_s':round(action/fps,4),
                'minus_cue_frames':action-target,
                'minus_delayed_cue_frames':action-(target+15)}
    ledger = read_json(BASE/'017-multi-agent-quota-relay/evidence_ledger.json')['claims']
    measured = [c for c in ledger.values() if c.get('kind') == 'measured']
    markers = {s: sum(s in json.dumps(c,ensure_ascii=False) for c in measured)
               for s in ('12ms','12 毫秒','整晚','06:00','16:57','16:09:57')}
    return {'files':files, 'fps':fps, 'subtitle_cues':cues,
            'target_frame_ceil':target, 'hypothetical_delay_frames':15,
            'v43_switchT_s':shot['switchT'], 'v43_arc': compare(arc),
            'v46_toggle':compare(switch),
            'v46_literal_12ms': '12ms' in block,
            'earlier_017_ledger_measured_entries_including_duplicates':len(measured),
            'earlier_017_ledger_measured_literal_match_counts':markers}


if __name__ == '__main__':
    report = json.dumps(audit(),ensure_ascii=False,indent=2)
    (HERE/'result.json').write_text(report+'\n')
    print(report)

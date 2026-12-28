import copy,json
from pathlib import Path
from story_gate import audit

base=Path(__file__).parent/'cases'
read=lambda n:json.loads((base/(n+'.json')).read_text())
old=read('b001-old-glass')
bird=read('paper-bird-plan')
assert audit(old)[0]=='BLOCK_STORY'
assert audit(read('pendulum-reference'))[0]=='AWAIT_BLIND_TEST'
assert audit(bird)[0]=='AWAIT_BLIND_TEST'
assert audit(dict(bird,beats=[]))[0]=='BLOCK_STORY'
assert audit(dict(bird,line='A'))[0]=='BLOCK_STORY'
# Synthetic branch coverage only: these rows are not actual audience responses.
good=dict(unbriefed=True,mute_no_text=True,response='synthetic test',identified_subject=True,explained_cause=True,noticed_ending_choice=True,inferred_theme=True)
bad=dict(good,explained_cause=False)
def fixture(rows): return dict(copy.deepcopy(bird),blind_test=rows)
assert audit(fixture([dict(good,reviewer='1')]*3))[0]=='AWAIT_BLIND_TEST'
assert audit(fixture([dict(good,reviewer='1'),dict(bad,reviewer='2'),dict(bad,reviewer='3')]))[0]=='REVISE_MOTION'
assert audit(fixture([dict(good,reviewer='1'),dict(good,reviewer='2'),dict(bad,reviewer='3')]))[0]=='READY_FOR_ART_REVIEW'
assert audit(fixture([dict(good,reviewer=str(i),inferred_theme=False) for i in range(3)]))[0]=='REVISE_MOTION'
print('9 checks passed; synthetic viewer responses were used only to exercise the code.')

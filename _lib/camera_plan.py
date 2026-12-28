"""Frame-aligned A-line edit decisions and localized repair plans."""
import json,re
from pathlib import Path
import numpy as np

def clock(t):
 n=round(t*100)
 return f'{n//6000:02}:{n//100%60:02}.{n%100:02}'

def accents(path=None,timeline=None,segments=()):
 data=json.loads(Path(path).read_text()) if path and Path(path).is_file() else []
 cues=json.loads(Path(timeline).read_text()).get('cues',[]) if timeline else []
 if isinstance(data,dict):data=data.get('segments',data.get('segs',[]))
 spans=[]
 for a in data or segments:
  if isinstance(a,dict) and 'c' in a:spans.append((a['t0'],a['t1'],a['c']))
  elif isinstance(a,dict):spans.extend(a.get('words') or [[a['start'],a['end'],a['text']]])
  else:spans.append(a)
 if not spans:spans=[(c['t0'],c['t1'],c['text']) for c in cues]
 events=[];text='';times=[];end=0
 for a,b,s in spans:
  if a-end>=.15 and end:events.append((a,'breath','气口后'))
  if b-a>=.31 and len(s)==1:events.append((a,'stress',s))
  for j,ch in enumerate(s):
   if ch.isalnum():text+=ch;times.append(a+(b-a)*j/len(s))
  end=b
 for kind,pat in [('turn','但|结果|反过来|可电脑|只有|根本不是|别当场|然而|却'),('stress','四点|照常发出|红墙|额度|百分之百|熄火|三封|备用|零秒|最高档|五小时|一半|顶配|三条|两小时|轻量|七百|显卡|百分之五|限流|接力|[0-9]+')]:
  for m in re.finditer(pat,text):events.append((times[m.start()],kind,m.group()))
 for c in cues:
  for word in c.get('keywords',[]):
   w=''.join(x for x in word if x.isalnum())
   if w:
    for m in re.finditer(re.escape(w),text):
     if c['t0']-.4<=times[m.start()]<=c['t1']+.4:events.append((times[m.start()],'stress',word))
 return sorted(events)

def schedule(d,events,fps=30,start=0,first=True):
 t=start;rows=[]
 while d-t>4.5 or (first and d-t>3):
  lo=t+2.5;hi=min(t+(3 if first else 4.5),d)
  goal=t+(2.7 if first else 3.45)
  if d-hi<2.5 and d-lo>=2.5:hi=d-2.5
  choices=[e for e in events if lo-1e-6<=e[0]<=hi+1e-6]
  a,k,w=min(choices,key=lambda e:(abs(e[0]-goal),e[1]!='turn'),default=(min(goal,hi),'clock','无匹配'))
  t=round(a*fps)/fps
  rows.append(dict(t=round(t,5),time=clock(t),source=k,word=w,anchor=a))
  first=False
 return rows

def intervals(frames,fps):
 if not len(frames):return []
 g=frames.astype('float32')/255 @ np.array([.299,.587,.114],np.float32)
 motion=np.r_[0.,np.abs(np.diff(g,axis=0)).mean((1,2))]
 n=len(g)//fps
 mask=(motion[:n*fps].reshape(n,fps).mean(1) if n else np.array([motion.mean()]))<.004
 ends=np.flatnonzero(np.diff(np.r_[False,mask,False])).tolist()
 return [[a,b] for a,b in zip(ends[::2],ends[1::2])]

def surgery(failed,d,runs,events,first_cut,fps=30):
 names=[c['metric'] for c in failed]
 global_edit=bool(set(names)&{'v_scene_diversity','stage_frozen_micro_flicker','not_dead_screen'})
 spans=[[0,d]] if global_edit else [r[:] for r in runs if 'v_static_ratio' in names or ('v_max_static_run' in names and r[1]-r[0]>10)]
 if not global_edit and 'first_cut_t' in names:spans.append([0,min(d,first_cut or d)])
 merged=[]
 for a,b in sorted(spans):
  if merged and a<=merged[-1][1]:merged[-1][1]=max(b,merged[-1][1])
  else:merged.append([a,b])
 edits=[]
 for a,b in merged:
  points=[dict(t=a,time=clock(a),source='boundary',word='区间起点',anchor=a)]+schedule(b,events,fps,a,a==0)
  for i,p in enumerate(points):
   mode=['wide','zoom','impact','terminal','code','architecture','vs'][i%7]
   edits.append(dict(**p,end=points[i+1]['t'] if i+1<len(points) else b,action=mode,foley={'turn':'hit','stress':'key','breath':'swish'}.get(p['source'],'click')))
 return dict(version=1,duration=d,failed=names,static=runs,first_uncut=[0,first_cut],edits=edits,checks=failed)

def emit(plan,base):
 base=Path(base).with_suffix('.surgery')
 Path(str(base)+'.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
 lines=['# 时间码修改单','未通过 '+', '.join(plan['failed']),'静态区间（按原门禁 1 秒窗，检测上限 300 秒）']
 lines+=['- '+clock(a)+'–'+clock(b) for a,b in plan['static']]
 if plan['first_uncut'][1]!=None:lines+=['开场未切镜至 '+clock(plan['first_uncut'][1])]
 lines+=['','|开始|结束|动作|触发|拟音|','|---|---|---|---|---|']
 for p in plan['edits']:lines.append(f"|{p['time']}|{clock(p['end'])}|{p['action']}|{p['source']} {p['word']}|{p['foley']}|")
 lines+=['','其余硬门禁按下列实测值单独复核，视觉动作不修复音频或封装错误。']+[f"- {x['metric']} = {x['value']}，要求 {x['rule']}" for x in plan['checks']]
 Path(str(base)+'.md').write_text('\n'.join(lines))

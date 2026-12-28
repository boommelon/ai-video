import imageio_ffmpeg as ff,subprocess,json,sys
from pathlib import Path
F=ff.get_ffmpeg_exe()
def go(*a):
 p=subprocess.run([F,'-hide_banner','-nostdin','-y',*a],encoding='utf8',errors='replace',capture_output=True)
 if p.returncode:raise RuntimeError(p.stderr[-1000:])
 return p.stderr
def meter(file):
 s=go('-i',file,'-vn','-af','loudnorm=I=-14:TP=-2:LRA=11:print_format=json','-f','null','-')
 return json.loads(s[s.rindex('{'):s.rindex('}')+1])
v=sys.argv[1]; a='score.wav'
gain=-14-float(meter(a)['input_i'])
for name,w in ([('master',1080),('preview',540)] if v=='hd' else [('draft',360)]):
 fn=name+'.mp4'
 go('-i',v+'.mp4','-i',a,'-af',f'volume={gain}dB','-vf',f'scale={w}:-2:flags=lanczos','-c:v','libx264','-preset','fast','-crf','16' if w>600 else '19','-maxrate','16M' if w>600 else '2100k','-bufsize','3M','-c:a','aac','-b:a','160k','-movflags','+faststart',fn)
 m=meter(fn);print(fn,m['input_i'],m['input_tp'],Path(fn).stat().st_size,flush=True)
 Path(name+'-level.json').write_text(json.dumps(m,indent=1))
go('-i',fn,'-vn','-ac','1','-ar','24000','-b:a','96k',name+'.mp3')
if v=='hd':
 go('-i','hd.mp4','-ss','2','-t','4','-an','-vf','scale=540:960','-c:v','libx264','-crf','17','-movflags','+faststart','control.mp4')

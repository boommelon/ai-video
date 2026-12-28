"""Windows only. Branch the optical pass on a shared GPU particle state."""
from pathlib import Path
import hashlib, textwrap, subprocess, sys, json
import imageio_ffmpeg
src=Path('gold_src.py').read_bytes()
assert hashlib.sha256(src).hexdigest()=='2db2c36c12b211a8278ae43bb70a40a5e4fa41d6140eaf5792881a668198105f'
s=src.decode()
plan=json.loads(Path('plan.json').read_text())['gold']
def rewrite(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
rewrite('class TypographyOverlay:', 'class TypographyOverlay:\n    _cache_key = None\n    _cache_gpu = None')
rewrite('total_frames = int(round(DURATION * args.fps))','total_frames = labplan["first"]+labplan["n"]')
rewrite('proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)','''streams = {m:subprocess.Popen(cmd[:-1]+['gold_'+m+'_raw.mp4'],stdin=subprocess.PIPE) for m in modes}''')
rewrite('"medium", "-crf", "16"','"veryfast", "-threads", "3", "-crf", "15"')
rewrite('need_render = (not args.keyframes_only)','''if fidx < labplan["first"]-16:
            torch.randn((1,H,W),device=device)
            continue
        need_render = True''')
a=s.index('        for st in SHOCK_TIMES:')
b=s.index('        # ---- LAYER 2',a)
shock=s[a:b]
s=s[:a]+s[b:]
a=s.index('        hdr = canvas +')
b=s.index('        # Save keyframe',a)
opt=s[a:b].replace('grain = (torch.randn((1, H, W), device=device) * 0.011)','grain = film')
opt=opt.replace('0.55 * (1.0 - (t - st) / 0.65) ** 2','0.55 * ((1.0 - (t - st) / 0.65) ** 2 if mode=="base" else strength)')
shock=shock.replace('if 0.0 <= dt_s <= 1.15:', 'if 0.0 <= dt_s <= 1.15 and (mode=="base" or st==max(z for z in SHOCK_TIMES if z<=t)):').replace('fade = (1.0 - dt_s / 1.15) ** 1.8','fade = (1.0 - dt_s / 1.15) ** 1.8 if mode=="base" else strength')
s=s[:a]+'''        film=torch.randn((1,H,W),device=device)*0.011
        idx=fidx-labplan["first"]
        if idx<0:continue
        background=canvas
        for mode,stream in streams.items():
            strength=0 if mode=="base" else labplan["tracks"][mode][idx]
            canvas=background.clone()
'''+textwrap.indent(shock+opt,'    ')+'''
            stream.stdin.write(comp_rgb.tobytes())
        if idx%30==0: print(idx,flush=True)
    for stream in streams.values():
        stream.stdin.close()
        if stream.wait():raise RuntimeError("encode error")
'''
Path('scratch_gold.py').write_text(s)
modes=sys.argv[1:]
assert all(m in ('fast','slow','base') for m in modes) and modes
sys.argv=['gold_src.py','--fps','60','--particles','95000','--embers','14000','--out-dir','gold_work','--ffmpeg',imageio_ffmpeg.get_ffmpeg_exe()]
import torch
assert torch.cuda.is_available()
ns={'labplan':plan,'modes':modes,'__name__':'scratch'}
exec(compile(s,'scratch_gold.py','exec'),ns)
ns['main']()

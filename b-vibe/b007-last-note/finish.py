"""Mux and verify short excerpts on Windows. Keep music invariant within a trio."""
import json,subprocess,sys,hashlib,re
import numpy as np,cv2
from imageio_ffmpeg import get_ffmpeg_exe
from pathlib import Path
from PIL import Image
ff=get_ffmpeg_exe()
def run(*args):
    p=subprocess.run([ff,'-nostdin','-hide_banner','-y','-threads','3',*map(str,args)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if p.returncode:raise RuntimeError(p.stderr[-900:])
    return p
def loud(*args):
    s=run(*args,'-vn','-af','loudnorm=I=-14:TP=-2.2:LRA=9:print_format=json','-f','null','-').stderr.decode(errors='replace')
    return json.loads(re.search(r'{\s*"input_i".*?}',s,re.S)[0])

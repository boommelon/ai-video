"""Companion motion reference. Lock onto the retreating fighter instead of the palm."""
from pathlib import Path
import sys
source=Path('render.py').read_text().replace("if mode=='test' or f in test:",'if False:').replace("page.add_script_tag(path=f)","page.add_script_tag(content=(Path(f).read_text(encoding='utf8').replace('cam.position.copy(c);',adjust) if f=='shot.js' else Path(f).read_text(encoding='utf8')))")
adjust="""if(t>=3.5&&t<5.5){
 let exit=ease(5.0,5.29,t)
 l.x-=1.94*exit; l.y+=.27*exit
 c.z+=.54*sin(ease(3.5,4.5,t)*PI)
 c.y+=.84*exit
 fov+=8.2*exit
}
cam.position.copy(c);"""
sys.argv=['render.py','540','alternate']+list(map(str,range(48,144)))
source=source.replace("'-crf','15'","'-crf','20','-maxrate','3500k','-bufsize','2800k'")
exec(source)

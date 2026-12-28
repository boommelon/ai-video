from finish import run,loud,Path,cv2
for layout in ('goals','allwall'):
    k='wall'
    modes=['base','meter','rule'] if layout=='goals' else ['base','fast','slow','meter','rule']
    inputs=[]; filters=[]
    for i,m in enumerate(modes):
        inputs+=['-i',k+'_'+m+'_master.mp4']
        filters.append(f'[{i}:v]scale=360:640:flags=lanczos[v{i}]')
    filters.append(''.join(f'[v{i}]' for i in range(len(modes)))+f'hstack=inputs={len(modes)}[o]')
    f=layout+'.mp4'
    run(*inputs,'-filter_complex_threads',3,'-filter_complex',';'.join(filters),'-map','[o]','-map','0:a','-c:a','copy','-threads',3,'-c:v','libx264','-preset','veryfast','-crf',18,'-maxrate','2950k','-bufsize','1900k','-pix_fmt','yuv420p','-movflags','+faststart',f)
    c=cv2.VideoCapture(f)
    assert c.get(7)==360 and c.get(3)==360*len(modes)
    c.release()
    a=loud('-i',f)
    print(k,Path(f).stat().st_size,a['input_i'],a['input_tp'])
    assert Path(f).stat().st_size<3000000 and float(a['input_tp'])<=-1 and -15.5<=float(a['input_i'])<=-12.5

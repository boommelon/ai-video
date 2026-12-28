from pathlib import Path
import subprocess,json,sys
root=Path.cwd(); run=root/'runs/live-vibe-20261207-0807'
deck="{\"recommend\":\"under-one-umbrella\",\"why\":\"一把伞和两个人，湿肩、移伞、两个人都被遮住，有清楚的动作因果，适合首轮验证。\",\"cards\":[{\"id\":\"under-one-umbrella\",\"title\":\"明明撑着一把伞，为什么有个人还是淋湿了？\",\"theme\":\"照顾不是一个人一直往外站；被照顾的人也可以把伞挪回两人中间。\",\"opening\":\"雨幕俯视，两个人挤在同一把伞下，却只有一侧肩膀一直被雨打。\",\"cause\":\"镜头拉近伞面和双脚：撑伞的人主动把伞偏给另一人，自己的肩膀出界。\",\"payoff\":\"被遮住的人看见湿肩，伸手和对方一起把伞柄挪回两人中间，再并肩走。\",\"mechanism\":\"可见遮雨边界的连续平移\",\"kind\":\"fiction\",\"claims\":[],\"risk\":\"两人的衣服须能分清，伞回中间后不能只换一个人淋。\"},{\"id\":\"seat-by-window\",\"title\":\"你给那把空椅子留了多久？\",\"theme\":\"允许自己不再为一个缺席的人保留生活的位置。\",\"opening\":\"咖啡桌两只杯子，一杯冒气，另一杯原封没动。空椅上贴着手写留座卡。\",\"cause\":\"固定机位的窗光从暖到冷，点来的新饮品一次次只移到同一只手面前。\",\"payoff\":\"手把那杯冷掉的水端走，拉过那把空椅，自己坐到靠窗的位置。\",\"mechanism\":\"同机位时间跳切与位置用途反转\",\"kind\":\"fiction\",\"claims\":[],\"risk\":\"不能靠时间数字说明等待；用同一只杯和光影让人辨认。\"},{\"id\":\"cup-does-not-rewind\",\"title\":\"视频倒回去了，杯子为什么还是裂的？\",\"theme\":\"走不回去，仍然可以从现在开始修补。\",\"opening\":\"手机画面里的杯子沿着倒带重新拼好；同一只杯子在手机外依旧有一道裂口。\",\"cause\":\"一只手反复滑回过去，另一只手每次碰到桌上的杯子都能摸到同一处断口。\",\"payoff\":\"手翻下手机，不再拖动进度条；两片杯身在桌上靠拢，修补线留着，不把断裂抹掉。\",\"mechanism\":\"屏内倒放对照屏外不变\",\"kind\":\"fiction\",\"claims\":[],\"risk\":\"用相同杯柄缺口标明是同一只杯；不把修补过程当教程。\"}]}"; req="做一支有趣、能让人共鸣的竖屏 Vibe Coding 短片。不追热点，开头必须有可见的反常变化，不靠旁白把情绪讲出来。"
if not (run/'brief.json').exists():
 subprocess.run([sys.executable,'workflow.py',str(run),'init','--text',req,'--mode','curiosity'],check=True)
incoming=run/'original-candidate-draft.json'
if not incoming.exists(): incoming.write_text(json.dumps(json.loads(deck),ensure_ascii=False,indent=2)+'\n')
if not (run/'choices.json').exists():
 subprocess.run([sys.executable,'workflow.py',str(run),'propose',str(incoming)],check=True)
state=json.loads(subprocess.check_output([sys.executable,'workflow.py',str(run),'next']))
assert state['stage']=='OWNER_PICK'
actual=json.loads((run/'choices.json').read_text())
assert [c['id'] for c in actual['cards']]==['under-one-umbrella','seat-by-window','cup-does-not-rewind']
print(json.dumps({'path':str(run.relative_to(root)),'state':state['stage'],'title':[c['title'] for c in actual['cards']]},ensure_ascii=False))

from pathlib import Path
import workflow as w
if not (run/'selected.json').exists():
 w.choose(run,'under-one-umbrella','owner')
assert w.read(run/'selected.json')['card']['id']=='under-one-umbrella'
if not (run/'storyboard.json').exists():
 w.plan(run,json.loads("{\"line\":\"B\",\"id\":\"under-one-umbrella\",\"theme\":\"照顾不是一个人一直往外站；被照顾的人也可以把伞挪回两人中间。\",\"audience\":\"第一次刷到的短片观众\",\"opening_question\":\"明明撑着一把伞，为什么有个人还是淋湿了？\",\"beats\":[{\"shot_id\":\"peek\",\"role\":\"hook\",\"start_s\":0,\"end_s\":2,\"who\":\"红外套和浅色外套的两个人\",\"action\":\"红外套的人把伞举向浅色外套的人\",\"visible_result\":\"红外套左肩被雨打；伞边就在头肩中间\",\"continuity\":\"固定俯拍；红、浅两件衣服与同一把伞\"},{\"shot_id\":\"notice\",\"role\":\"cause\",\"start_s\":2,\"end_s\":5,\"who\":\"红外套和浅色外套的两个人\",\"action\":\"浅色外套的人回头，手搭到同一根伞柄上\",\"visible_result\":\"先看湿肩再伸手；两只手一起把伞向左移\",\"continuity\":\"保留服色、伞轴和湿肩位置；雨的方向不变\"},{\"shot_id\":\"share\",\"role\":\"payoff\",\"start_s\":5,\"end_s\":8,\"who\":\"红外套和浅色外套的两个人\",\"action\":\"两人一起扶着居中的伞往前走\",\"visible_result\":\"湿肩处不再溅水，两人都在同一圈下\",\"continuity\":\"同一伞圈向前移动，红外套的湿痕仍然留着\"}],\"desk_review\":{\"opening_legible\":{\"yes\":true,\"evidence\":\"伞圈偏右，左肩被雨打可见\"},\"cause_in_frame\":{\"yes\":true,\"evidence\":\"手与伞柄同框\"},\"action_before_payoff\":{\"yes\":true,\"evidence\":\"先回头和伸手，再移伞\"},\"same_subject_across_cut\":{\"yes\":true,\"evidence\":\"固定视角和两件服色\"},\"ending_choice_visible\":{\"yes\":true,\"evidence\":\"共同扶伞、并肩走\"}},\"blind_test\":[]}"))
print(json.dumps(w.next_step(run),ensure_ascii=False))

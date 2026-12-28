"""Build a self-contained, offline event viewer for stage_cli.inspect_return."""
import base64
import hashlib
import json
import math
import re

_JOINTS = "鼻 颈 右肩 右肘 右腕 左肩 左肘 左腕 右髋 右膝 右踝 左髋 左膝 左踝 右眼 左眼 右耳 左耳".split()
_KINDS = {"block": "格挡", "hit": "击打", "slide": "滑动", "miss": "闪避", "handoff": "交接"}


def _label(value, fallback):
    return value if isinstance(value, str) and re.fullmatch(r"[\w .-]{1,48}", value) else fallback


def _number(value):
    return value if type(value) in (int, float) and math.isfinite(value) else None


def _points(doc, frame, index, joints=None):
    """Use a common 1000-unit canvas height, retaining only supported markers."""
    people = doc["poses"][frame]["people"]
    if type(index) is not int or not 0 <= index < len(people):
        return []
    data = people[index]["pose_keypoints_2d"]
    scale = 1000 / doc["height"]
    return [[round(x * scale, 2), round(y * scale, 2), round(c, 4)]
            if c > 0 and (joints is None or i in joints) else None
            for i, (x, y, c) in enumerate(zip(data[::3], data[1::3], data[2::3]))]


def _view(bundle, observed, start, pair, frame, detected, row, sample):
    # Detector order is local to a single observed frame. Never fill missing
    # assignments from a neighbour, person_id, or the other person's index.
    mapping = row.get("mapping") or []
    people = row.get("people") or []
    ref, obs, indices = [], [], []
    for actor, _ in pair:
        ref.append(_points(bundle, start + frame, actor))
        index = mapping[actor] if actor < len(mapping) else None
        if row.get("reason") not in (None, "partial") or mapping.count(index) != 1:
            index = None
        valid = people[actor].get("joints", []) if actor < len(people) else []
        points = _points(observed, start + detected, index, valid)
        obs.append(points)
        indices.append(index if points else None)

    def endpoints(poses):
        return [p[j] if p else None for p, (_, j) in zip(poses, pair)]

    def gap(poses):
        a, b = endpoints(poses)
        return math.dist(a[:2], b[:2]) / 1000 if a and b else None

    reference, measured = gap(ref), gap(obs)
    if reference is None or sample.get("unknown"):
        measured = None
    # A shifted window has no same-time metrics except at the original
    # event. For its neighbours show only distances between visible markers.
    if sample and measured is not None:
        measured = _number(sample.get("observed_gap"))
        reference = _number(sample.get("reference_gap", reference))
    if reference is None:
        measured = None
    return dict(frame=frame, detected=detected, ref=ref, obs=obs, indices=indices,
                reference=reference, measured=measured, mapped_from=_number(row.get("frame")),
                confidence=None if measured is None else _number(sample.get("confidence")))


def _events(bundle, observed, diff):
    source = {e["id"]: e for e in bundle["events"]}
    actors = diff["actors"]
    for number, shot in enumerate(diff["shots"], 1):
        start, end, result = shot["start"], shot["end"], shot["result"]
        timing = result["timing"]
        lag = _number(timing["lag"])
        if timing.get("reason") or lag != result["applied_lag"]:
            lag = None
        rows = {r["observed_frame"]: r for r in result["frames"]}
        for event in result["events"]:
            original = event["original"]
            pair = event["a"], event["b"]
            labels, colors = [], []
            for actor, joint in pair:
                name = actors[actor]
                labels.append(_label(name, f"角色 {actor + 1}") + " · " + _JOINTS[joint])
                color = bundle["actors"][name]["color"]
                colors.append(color if re.fullmatch("#[0-9a-fA-F]{6}", color) else "#dddddd")
            window = {s["frame"]: s for s in event["window"]}
            raw, aligned = [], []
            shared = _number(event.get("shared_lag"))
            for f in sorted(window.keys() | {original["frame"]}):
                if not 0 <= f < end - start:
                    continue
                sample = window.get(f, {})
                same = sample if sample.get("observed_frame") == f else {}
                if f == original["frame"]:
                    same = original
                raw.append(_view(bundle, observed, start, pair, f, f, rows.get(f, {}), same))
                g = sample.get("observed_frame")
                if (lag and shared == lag and g == f + lag and 0 <= g < end - start
                        and rows.get(g, {}).get("frame") == f):
                    aligned.append(_view(bundle, observed, start, pair, f, g, rows[g], sample))
            info = source[event["id"]]
            yield dict(name=_label(event["id"], "事件"), kind=_KINDS.get(info["kind"], "动作"),
                       shot=number, start=start, center=original["frame"], labels=labels, colors=colors,
                       joints=[j for _, j in pair], lag=lag, shared=shared,
                       raw=raw, aligned=aligned)


def review_html(bundle, observed, diff) -> str:
    """Return UTF-8-ready HTML. Only selected event evidence leaves the inputs."""
    data = dict(fps=_number(bundle["fps"]), width=round(1000 * bundle["width"] / bundle["height"], 3),
                events=list(_events(bundle, observed, diff)))
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    script = _PAGE.split("<script>")[1].split("</script>")[0]
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return _PAGE.replace("__HASH__", digest).replace("__DATA__", payload)


_PAGE = r"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-__HASH__'; base-uri 'none'; form-action 'none'">
<title>双人动作核对</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f5f3;color:#152828;font:15px/1.55 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1040px,94%);margin:3vh auto}
header,.bar,.frames,section,nav,.caption,.roles{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.bar,.caption{justify-content:space-between}
h1{font-size:clamp(22px,3vw,30px);margin:0;letter-spacing:.04em}
small,footer,#timing{font-size:13px;color:#536868}
nav{margin:16px 0;align-items:stretch}
button{color:inherit;border:1px solid #ccd6d3;background:white;border-radius:9px;padding:9px 14px;font:inherit;cursor:pointer;min-height:44px}
button:hover{border-color:#147467}
button[aria-pressed=true]{background:#145d53;color:white;border-color:#145d53}
button:focus-visible{outline:3px solid #ee933e}
nav button{text-align:left;flex:1 1 160px;overflow-wrap:anywhere}
button span{display:block;font-size:13px;opacity:.87}
article{background:white;padding:18px;border-radius:16px;border:1px solid #dce3df}
.bar{margin-bottom:12px;overflow-wrap:anywhere}
#mode{color:#145d53}
section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
figure{margin:0;background:#122029;color:white;border-radius:12px;overflow:hidden}
.caption{padding:10px 14px;background:#1e303b;font-size:14px}
svg{display:block;width:100%;max-height:44vh;background:radial-gradient(#32424b 1px,transparent 1px) center/18px 18px}
.roles{padding:10px 0;justify-content:space-around;font-size:14px;overflow-wrap:anywhere}
#source{color:#536868;font-size:13px}
i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:7px}
#note{background:#ebf5f1;color:#12564b;border-radius:8px;padding:10px 14px}
#note.warn{color:#7b4719;background:#fff2dc}
#steps{margin:12px 0 0;justify-content:center;align-items:stretch}
#steps button{padding:6px;min-width:64px}
footer{margin:12px 0}
@media(max-width:660px){
main{margin:10px auto}article{padding:9px}nav{gap:5px;margin:10px 0}nav button{flex:1 1 90px;padding:6px;font-size:14px}
section{grid-template-columns:1fr;gap:6px}.caption{padding:5px 10px;font-size:13px}
svg{max-height:22vh}.roles{display:grid;gap:3px;justify-content:start;font-size:13px}
#steps{gap:4px}#steps button{flex:1;min-width:42px;font-size:14px}
#note{font-size:14px;padding:8px}.bar{gap:4px;margin-bottom:8px}#mode button{padding:7px}
}
</style>
<main>
<header><h1>双人动作核对</h1><small id="meta"></small></header>
<nav aria-label="选择事件"></nav>
<article>
<div class="bar"><div><b id="shot"></b><div id="timing"></div></div><div class="frames" id="mode"></div></div>
<section>
<figure><div class="caption"><b>预演</b><span id="refTime"></span></div><svg id="ref" role="img" aria-label="预演关节"></svg></figure>
<figure><div class="caption"><b>检测</b><span id="obsTime"></span></div><svg id="obs" role="img" aria-label="检测关节"></svg></figure>
</section>
<div class="roles"></div><div id="source"></div>
<div id="note" aria-live="polite"></div>
<div class="frames" id="steps" aria-label="选择全片预演帧"></div>
</article>
<footer>圆环标出事件关节，虚线表示两点间距。置信度来自检测器。二维投影无法确认实际接触，请结合原片复看。</footer>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
const $ = s => document.querySelector(s);
const {events, width, fps} = JSON.parse($('#data').textContent);
const pct = v => (v*100).toFixed(1)+'%';
const offset = n => n == null ? '不确定' : (n>0?'+':'')+n+' 帧';
const edges = [[0,1],[1,2],[2,3],[3,4],[1,5],[5,6],[6,7],[1,8],[8,9],[9,10],[1,11],[11,12],[12,13]];
function button(parent, label, detail, active, click) {
  const b = document.createElement('button');
  b.textContent = label;
  if (detail) b.appendChild(document.createElement('span')).textContent = detail;
  b.setAttribute('aria-pressed',active);
  b.onclick = click;
  $(parent).append(b);
}
function draw(svg, poses, e) {
  svg.replaceChildren();
  svg.setAttribute('viewBox','0 0 '+width+' 1000');
  function add(tag, attrs) {
    const el = document.createElementNS(svg.namespaceURI,tag);
    for (const [key,v] of Object.entries(attrs)) el.setAttribute(key,v);
    svg.append(el);
  }
  function line(a,b,stroke,w,dash='none') {
    if (a && b) add('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],stroke,
      'stroke-width':w,'stroke-linecap':'round','stroke-dasharray':dash});
  }
  poses.forEach((p,k) => {
    for (const [i,j] of edges) line(p[i],p[j],e.colors[k],13);
    p.forEach((v,i) => {
      if (v) add('circle',{cx:v[0],cy:v[1],fill:e.colors[k],r:i?14:27,stroke:'#122029','stroke-width':4});
    });
  });
  const ends = poses.map((p,k)=>p[e.joints[k]]);
  line(ends[0],ends[1],'white',6,'10 13');
  for (const v of ends) if (v) add('circle',{cx:v[0],cy:v[1],r:26,fill:'none',stroke:'white','stroke-width':5});
  if (!poses.some(p=>p.some(Boolean))) {
    add('text',{x:'50%',y:'50%',fill:'white','text-anchor':'middle','font-size':54});
    svg.lastChild.textContent='无可确认的关节';
  }
}
function show(e, aligned=false, frame=e.center) {
  const rows = aligned ? e.aligned : e.raw;
  const v = rows.find(r=>r.frame===frame);
  const stamp = f => '全片 F'+(e.start+f)+' · 镜内 F'+f;
  $('#shot').textContent = '镜头 '+e.shot+'　'+e.kind+' / '+e.name;
  $('#timing').textContent = '整镜时差 '+offset(e.lag)+'　双方共同时差 '+offset(e.shared);
  $('#refTime').textContent = stamp(v.frame);
  $('#obsTime').textContent = stamp(v.detected);
  draw($('#ref'),v.ref,e);
  draw($('#obs'),v.obs,e);
  $('.roles').replaceChildren();
  e.labels.forEach((label,k)=>{
    const role = document.createElement('div');
    role.appendChild(document.createElement('i')).style.backgroundColor = e.colors[k];
    const target = v.obs[k][e.joints[k]];
    role.append(label+'　'+(v.indices[k]==null ? '身份未确认' :
      '检测 #'+v.indices[k]+' · '+(target ? '置信度 '+pct(target[2]) : '关节缺失或置信不足')));
    $('.roles').append(role);
  });
  const gap = d => d==null ? '未知' : pct(d);
  $('#source').textContent = v.mapped_from!=null && v.mapped_from!==frame ?
    '此检测帧的身份映射来自预演 F'+(e.start+v.mapped_from)+'，请复核原片。' : '';
  const delta = v.measured==null ? null : v.measured-v.reference;
  $('#note').className = v.measured==null ? 'warn' : '';
  $('#note').textContent = '间距占画高　预演 '+gap(v.reference)+'　检测 '+gap(v.measured)+'　'+
    (v.measured==null ? (v.indices.includes(null)?'身份无法完整确认':'缺少可比证据')+'，请回原片核对。' :
     '相差 '+(delta>0?'+':'')+(delta*100).toFixed(1)+' 个百分点'+
     (v.confidence==null?'':'　两端最低置信度 '+pct(v.confidence)));
  $('#mode').replaceChildren();
  button('#mode','原帧',null,!aligned,()=>show(e,false,frame));
  if (e.aligned.some(r=>r.frame===frame))
    button('#mode','按整镜时差对齐 '+offset(e.lag),null,aligned,()=>show(e,true,frame));
  $('#steps').replaceChildren();
  for (const r of rows) button('#steps','F'+(e.start+r.frame),r.frame===e.center?'起点':null,
    r===v,()=>show(e,aligned,r.frame));
  $('nav').replaceChildren();
  for (const item of events) {
    const center = item.raw.find(r=>r.frame===item.center);
    button('nav',item.kind+' · '+item.name,'F'+(item.start+item.center)+' · '+
      (center.measured==null?'待核对':'可比较'),item===e,()=>show(item));
  }
}
$('#meta').textContent = fps+' fps　·　帧号与检测序号从 0 起';
if (events.length) show(events[0]);
else $('article').textContent = '没有可复看的事件。';
</script></html>"""

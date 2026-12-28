<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>下一滴 · 四个口袋实验</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:#101118;color:#fff8e6;font:16px/1.58 system-ui,"Microsoft YaHei",sans-serif;--t:#f6bf67}
main{width:min(94vw,880px);margin:auto;display:grid;grid-template-columns:1fr 1fr;gap:5%;align-items:center;min-height:100vh;min-height:100svh;padding:16px 0}
button,a{background:#2b2c38;border:1px solid #40414c;color:#f8f4ea;border-radius:12px;font:600 15px system-ui;cursor:pointer;padding:11px 14px;text-decoration:none;touch-action:manipulation}
button:active{transform:scale(.975)}button.on,button.hot{background:var(--t);color:#171823;border-color:transparent}
button[disabled]{opacity:.4;cursor:default}
nav{display:flex;gap:6px;flex-wrap:wrap}nav button{flex:auto;padding:10px 3px}
canvas{display:block;width:min(100%,50svh);height:auto;border-radius:22px;touch-action:none;user-select:none;margin:auto;box-shadow:0 12px 42px #0007;cursor:crosshair}
small{color:var(--t);font:600 12px/1.5 system-ui;letter-spacing:.18em;display:block;margin-top:26px}
h1{font-size:clamp(25px,4vw,37px);margin:4px 0 10px;line-height:1.24;letter-spacing:.03em}
p{margin:0 0 16px;color:#dedce4}
.actions{display:flex;gap:8px;flex-wrap:wrap}
output{display:block;color:var(--t);margin-top:15px;font-size:14px;min-height:48px}
[hidden]{display:none!important}#fallback{margin:12vh auto;width:min(90vw,540px)}
@media(max-width:710px){
 main{display:flex;flex-direction:column;justify-content:center;gap:11px;padding:12px 0;max-width:480px}
 aside{display:contents}nav{order:-2;width:100%}small{display:none}
 h1{display:none}canvas{width:min(97%,35svh);max-width:340px}
 p,output{font-size:14px;margin:0;text-align:center;line-height:1.42}
 button,a{font-size:14px;padding:10px 11px}output{min-height:39px}.actions{justify-content:center;gap:5px}
}
</style>
<div id="fallback"><h2>四个口袋实验</h2>下载这份 HTML，在浏览器打开就能给猫拍照、移动杯子、双指交接泡泡，或与朋友传一段旋律。声音在点按后开启，无需联网。</div>
<main hidden><canvas width="540" height="960" aria-label="互动区，可用手指和键盘操作"></canvas>
<aside><nav><button>拍猫</button><button>接雨</button><button>交接</button><button>传歌</button></nav>
<small id="num"></small><h1 id="title"></h1><p id="guide"></p>
<div class="actions" id="actions"></div><output id="status" role="status"></output></aside></main>
<script>
SKETCH
CLIENT
</script></html>

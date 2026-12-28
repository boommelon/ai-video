/** Independent shots, no inherited chrome. Time is local normalised progress.
 * All SVG ids are scoped so several live examples can coexist. */
import React, {useId} from 'react';

export type StudyTime = {progress: number};
const range = (n: number) => Array.from({length: n}, (_, i) => i);
const clamp = (p: number) => Math.min(1, Math.max(0, p));
const ease = (p: number) => clamp(p) ** 2 * (3 - 2 * clamp(p));
const font = '"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif';
const mono = 'Consolas,"Courier New",monospace';
const root = {viewBox:'0 0 1600 900', width:'100%', height:'100%', style:{display:'block',fontFamily:font}};

export function EvidenceScene({src, alt, Image='img'}: {
  src:string; alt:string; Image?:React.ElementType;
}) {
  return <Image alt={alt} src={src} style={{display:'block',width:'100%',height:'100%',objectFit:'contain'}}/>;
}

// The output word occupies the SAME path as the advancing input word.
export function GlyphPressure({progress, input='催', output='等'}:StudyTime & {input?:string; output?:string}) {
  const p=clamp(progress), phase=(p*2.35+.05)%1;
  const x=1000+719*phase;
  const blue='#171c9d', paper='#fff1d3', hot='#ef391e';
  return <svg {...root} role="img" aria-label={input+'挤进窄缝，出来的是'+output}>
    <rect width="1600" height="900" fill={paper}/>
    <path fill={blue} d="M0 0H1060V346H994L0 30ZM0 900H1060V554H994L0 870Z"/>
    <g fill={hot} fontWeight="900" stroke={hot} strokeWidth="3.5" textAnchor="middle">
      {range(6).map(i=>{
        const u=i+1-phase, cx=1000-108*u-19*u*u-3*u**3;
        const size=159+101*u, sx=(85+28*u+8*u*u)/size;
        return <text key={i} y={size*.355} fontSize={size}
          transform={`translate(${cx} 450) skewX(-4) scale(${sx} 1)`}>{input}</text>
      })}
    </g>
    <g transform={`translate(${x} 450) scale(${.54+.46*ease((x-1060)/255)} 1)`}>
      <text y={55+47*ease((x-1060)/210)} fill={x<1050?hot:blue} textAnchor="middle"
        fontSize={159+125*ease((x-1060)/210)} stroke={x<1050?hot:blue} strokeWidth="4" fontWeight="900">{x<1050?input:output}</text>
    </g>
  </svg>;
}

export function RewriteLine({progress, src, stem='再招一个', before='接单员', after='厨师',Image}:StudyTime & {
  src:string; stem?:string; before?:string; after?:string; Image?:React.ElementType;
}) {
  const p=clamp(progress);
  const old=Array.from(before), revised=Array.from(after);
  const word=p<.57 ? old.slice(0,Math.round(old.length*(1-ease((p-.33)/.22)))) :
    revised.slice(0,Math.round(revised.length*ease((p-.57)/.24)));
  const em=Math.min(156,775/Math.max(1,old.length,revised.length));
  return <div style={{width:'100%',height:'100%',position:'relative'}}>
    <EvidenceScene src={src} Image={Image} alt="厨师抬头看挂满的订单"/>
    <svg {...root} style={{...root.style,position:'absolute',inset:0}}>
      <g transform="translate(138 468)" fill="#fff5db" style={{fontFamily:'STSong,SimSun,serif'}}>
        <text fontSize={Math.min(76,730/Math.max(1,Array.from(stem).length))} letterSpacing={6}>{stem}</text>
        <text y={190} fontSize={em} fontWeight={900} fill={p<.57?'#fff5db':'#ffc546'}>{word.join('')}</text>
        <path d={`M${word.length*em+18} ${192-em}v${em+12}`} stroke="#ffe5ab" strokeWidth="7" opacity={p<.86?1:0}/>
      </g>
    </svg>
  </div>;
}

// Durations and the highlighted wait share one source of truth.
export function WaitReceipt({progress,orderSec=7,waitSec=1080,cookSec=103}:StudyTime & {
  orderSec?:number; waitSec?:number; cookSec?:number;
}) {
  const id=useId().replace(/:/g,'');
  const p=clamp(progress);
  const fmt=(n:number)=>[Math.floor(n/60),n%60].map(v=>String(v).padStart(2,'0')).join(':');
  const vals=[orderSec,waitSec,cookSec];
  if(vals.some(v=>!Number.isInteger(v)||v<0||v>5999)) throw new RangeError('time outside 00:00–99:59');
  const ink='#292420';
  const rows=['下单确认','等人备菜','烹饪出餐'];
  const longest=vals.indexOf(Math.max(...vals));
  return <svg {...root}>
    <defs>
      <pattern id={id+'cloth'} width="152" height="152" patternUnits="userSpaceOnUse" patternTransform="rotate(24)">
        <rect width="152" height="152" fill="#f4e0bd"/>
        <path d="M0 38H152M38 0V152" stroke="#a5331f" strokeWidth={76} opacity=".53"/>
        <path d="M0 75H152M75 0V152" stroke="#923d27" strokeWidth={3} opacity=".54"/>
      </pattern>
      <linearGradient id={id+'paper'} x2="1" y2=".12">
        {['#ddcdb5','#f6ecd7','#fffae9','#fffbe9','#efe2cb','#fffbe7'].map((c,i)=><stop key={i} offset={i/5} stopColor={c}/>)}
      </linearGradient>
      <filter id={id+'grain'}><feTurbulence baseFrequency=".52" numOctaves="3" seed="37" stitchTiles="stitch"/></filter>
    </defs>
    <rect width="1600" height="900" fill={`url(#${id}cloth)`}/>
    <g transform="translate(30 160)">
      <ellipse cx="8" cy="28" rx="346" ry="342" fill="#501d0e" opacity=".42"/>
      {['#ddceb6','#fff9e8','#285360','#fff8ea','#e9ddc4','#cbbba9','#fffae7','#482516','#28110a'].map((c,i)=>
        <circle key={i} r={[340,334,302,296,233,202,196,175,164][i]} fill={c}/>)}
      <path d="M96 -101Q171 -34 116 70" fill="none" stroke="#c08e61" strokeWidth="9"/>
    </g>
    <g transform={`translate(805 ${423+(1-ease(p*2.6))*345}) rotate(-9)`} fill={ink}>
      <path d="M-336 -920H370V475H-336Z" fill="#5c2317" opacity=".45"/>
      <path d={`M-350 -950H350V440${'l-10 10 -10 -10'.repeat(35)}Z`} fill={`url(#${id}paper)`}/>
      <text x="-271" y="-295" fontSize="40" letterSpacing="3">堂食　／　取餐号</text>
      <text x="272" textAnchor="end" y="-293" fontSize="70" fontFamily={mono} fontWeight="900">086</text>
      <path d="M-280 -235H280M-280 199H280" stroke={ink} strokeWidth="4" strokeDasharray="13 8"/>
      <text x="275" y="-171" textAnchor="end" fontSize="31">分 : 秒</text>
      {rows.map((name,i)=><g key={name} transform={`translate(0 ${-85+110*i})`} fontWeight="700">
        <text x="-275" fontSize={50}>{name}</text>
        <text x="270" textAnchor="end" fontFamily={mono} fontSize="65">{fmt(vals[i])}</text>
      </g>)}
      <g transform={`translate(167 ${-104+110*longest})`}>
        <path d="M45 -50C-119 -72 -196 16 -86 40S162 43 132 -8Q112 -50 -32 -45" stroke="#cf2919"
          strokeWidth="10" strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1-ease((p-.46)/.37)} fill="none"/>
      </g>
      <text x="-266" y="292" fontSize="34" letterSpacing={4}>模拟订单</text>
      {range(52).map(i=><rect key={i} x={i*5} width={1+i**2%4} y={243} height="67"/>)}
    </g>
    <g transform="translate(1240 531) rotate(-52)">
      <path d="M0 0L117 -39H860V39H117Z" fill="#6d291d" opacity=".38" transform="translate(-25 30)"/>
      <path d="M0 0L120 -34H840V34H120Z" fill="#e5af75"/>
      <path d="M0 0L41 -13V13Z M119 -34H840V34H119Z" fill="#c21f14"/>
      <path d="M119 -17H840" stroke="#ff6044" strokeWidth="12"/>
    </g>
    <rect width="1600" height="900" filter={`url(#${id}grain)`} opacity=".17" style={{mixBlendMode:'multiply'}}/>
  </svg>;
}

// Both basins start with identical positions. A tick is the travel time
// between two releases at a single opening, not an arbitrary animation loop.
export type Gates = 1|3;
export function duckPositions(progress:number, openings:Gates) {
  const t=5*clamp(progress);
  return range(12).map(i=>{
    const row=[0,-1,1][i%3], col=Math.floor(i/3);
    const age=t-Math.floor(i/openings);
    // Wait for the last duck in the previous column to vacate its slot.
    const stride=3/openings;
    const lead=Math.min(col,Math.floor(t/stride)+clamp(t%stride-(stride-1)));
    const x=age>=0 ? 666+159*age : 666-152*(col-lead);
    const y=row*119*(openings===1 ? 1-ease(age/.52) : 1);
    return {x,y,passed:x>=825};
  });
}
export function DuckTrial({progress, openings=3, duckColor='#ffcf12', subject}:StudyTime & {
  openings?:Gates; duckColor?:string; subject?:React.ReactNode;
}) {
  const id=useId().replace(/:/g,'');
  const t=clamp(progress);
  const fill=(s:string)=>`url(#${id+s})`;
  return <svg {...root}>
    <defs>
      <pattern id={id+'tiles'} patternUnits="userSpaceOnUse" width="54" height="54">
        <path d="M54 0H0V54" stroke="#cefdf6" strokeWidth="3" fill="none" opacity=".27"/>
      </pattern>
      <linearGradient id={id+'pool'} x2=".2" y2="1"><stop stopColor="#058ba8"/><stop offset="1" stopColor="#45dcd6"/></linearGradient>
      <radialGradient id={id+'duck'} cx=".33" cy=".26" r=".78"><stop stopColor="#fff591"/><stop offset=".62" stopColor={duckColor}/><stop offset="1" stopColor="#ff8a0b"/></radialGradient>
      <g id={id+'toy'}>
        {subject??<>
          <path d="M-58 -8L-51 -1C-38 -55 39 -57 38 -2C40 51 -32 55 -53 10Z" fill={fill('duck')}/>
          <path d="M-37 -25Q-15 -44 4 -28Q-16 -19 -37 -25M-37 24Q-15 42 4 28Q-18 20 -37 24" fill="#f39e00"/>
          <ellipse cx="20" cy="6" rx="32" ry="32" fill="#e1790d"/>
          <path d="M37 -15Q71 -19 58 -3Q68 15 36 16Z" fill="#e3470e"/>
          <ellipse cx="48" cy="-2" rx="15" ry="12" fill="#ff7023"/>
          <circle cx="17" cy="-2" r="32" fill={fill('duck')}/>
          {[-1,1].map(a=><circle key={a} cx="32" cy={-2+19*a} r="4.6" fill="#332213"/>)}
          <ellipse cx="8" cy="-19" rx="10" ry="5" fill="#fff8c2" transform="rotate(-27 8 -19)"/>
        </>}
      </g>
    </defs>
    <rect width="1600" height="900" fill={fill('pool')}/>
    <rect width="1600" height="900" fill={fill('tiles')}/>
    {([1,openings] as Gates[]).map((n,k)=><g key={k} transform={`translate(0 ${225+450*k})`}>
      {range(52).map(i=><path key={i} d={`M${(i*659+51)%1600} ${(i*103)%381-190}q15 ${Math.sin(t*10+i)*9} 30 0`} stroke="#b6fff5" opacity=".35" fill="none" strokeWidth={i%3+2} strokeLinecap="round"/>)}
      {(n===1?[[-215,-54],[54,215]]:[[-215,-172],[-66,-53],[53,66],[172,215]]).map(([a,b])=><g key={a}>
        <rect x="818" y={a+4} width="62" height={b-a} rx="6" fill="#09708a" opacity=".62"/>
        <rect x="793" y={a} width="62" height={b-a} rx="5" fill="#ff7758"/>
        <rect x="793" y={a} width="52" height={b-a} rx="5" fill="#fff3d6"/>
        {b-a>30&&<circle cx={819} cy={(a+b)/2} r="9" fill="#f1573d"/>}
      </g>)}
      {duckPositions(t,n).map(({x,y,passed},i)=><g key={i} transform={`translate(${x} ${y+Math.sin(9*t+i)*3}) rotate(${4*Math.sin(t*12+i*6.7)})`}>
        <ellipse cx="10" cy="13" rx="53" ry="41" fill="#047897" opacity=".65"/>
        {passed&&<path d="M-91 -41Q-15 -51 9 -46M-91 44Q-14 53 8 48" stroke="#bafff9" strokeWidth="6" strokeLinecap="round" fill="none"/>}
        <use href={`#${id}toy`}/>
      </g>)}
    </g>)}
    {[0,450,900].map(y=><g key={y}>
      <path d={`M0 ${y+7}H1600`} stroke="#005a83" opacity=".43" strokeWidth="31"/>
      <path d={`M0 ${y}H1600`} stroke="#fffbda" strokeWidth="29"/>
      <path d={`M0 ${y}H1600`} stroke="#ff503c" strokeWidth="29" strokeDasharray="41 41"/>
    </g>)}
  </svg>;
}

export type ReleaseCount=1|2|3|4;
export function lineState(progress:number,capacity:ReleaseCount) {
  const t=clamp(progress)*3;
  const beat=Math.min(2,Math.floor(t));
  const arrived=4*(beat+1);
  const phase=t-beat;
  const positions=range(arrived-beat*capacity).map(slot=>{
    const departure=ease((phase-.22)/.69);
    const follow=ease((phase-.36)/.55);
    return 1098-slot*105+(slot<capacity?departure*855:follow*capacity*105);
  });
  const through=capacity*beat+positions.filter(x=>x>=1270).length;
  return {beat,arrived,through,waiting:arrived-through,phase,positions};
}
function Walker({person,step}: {person:number;step:number}) {
  const jacket=['#f24827','#35848f','#ffd647','#352d59','#faf4df','#cc789b'][person%6];
  const skin=['#985836','#f19366','#763b2c','#e89053'][person%4];
  const dark='#202040', leg=['#2c3160','#2a674e','#862b25'][person%3];
  return <g>
    <path d="M-4 3L-134 61L-210 61L-45 2" fill="#4e356a" opacity=".23"/>
    <g transform={`scale(${person%2?.88:1} ${.9+.07*(person%3)})`}>
      {[-1,1].map(s=><g key={s} transform={`rotate(${s*(5+step*13)} 0 -108)`}>
        <path d="M0 -125L-12 -8" stroke={leg} strokeWidth="26"/>
        <path d="M-27 -12H1L18 -2V2H-27Z" fill={dark}/>
      </g>)}
      <rect x="-11" y="-235" width="27" height="47" fill={skin}/>
      <path d="M-43 -108L-35 -187Q-33 -216 -5 -211C31 -211 26 -175 38 -107Z" fill={jacket}/>
      <path d="M-15 -187Q-8 -136 34 -154" fill="none" stroke={skin} strokeWidth="18" strokeLinecap="round"/>
      <path d="M-14 -185L-10 -162" stroke={jacket} strokeWidth="28" strokeLinecap="round"/>
      <path d="M-28 -231Q-41 -284 3 -278Q30 -280 29 -251L39 -239H29Q29 -215 3 -225Z" fill={skin}/>
      <path d={person%3===0?'M-27 -229C-72 -201 -60 -278 -35 -262Q-23 -305 18 -282L31 -264L-7 -257L-11 -228Z':
      'M-31 -222L-37 -263Q-33 -296 14 -280L36 -262L-6 -258L-18 -223Z'} fill={dark}/>
      <circle cx="18" cy="-249" r="3.6" fill={dark}/>
      {person%3===1&&<path d="M-34 -253Q-44 -293 3 -290L26 -266H55V-257Z" fill="#ff512a"/>}
      {person%3===2&&<rect x="-51" y="-191" width="41" height="74" rx="15" fill={leg}/>}
    </g>
  </g>;
}
export function GrowingLine({progress, capacity=1}:StudyTime & {capacity?:ReleaseCount}) {
  const {arrived,beat,waiting,phase,positions}=lineState(progress,capacity);
  const shift=ease((phase-.32)/.53);
  return <svg {...root}>
    <rect width="1600" height="900" fill="#facc75"/>
    <circle cx="307" cy="295" r="221" fill="#fff5bb"/>
    <path fill="#e99057" d="M0 630V430H184V502H270V330H381V480H478V357H540V548H729V305H931V430H1096V218H1408V399H1600V650Z"/>
    <path fill="#c95d45" d="M0 670V570H585V530H862V461H1047V546H1600V670Z"/>
    <path fill="#553961" d="M0 0H1600V46L0 166Z"/>
    <path fill="#fda34b" d="M0 666H1600V900H0Z"/>
    <path fill="#ffe0a2" d="M0 850L1234 679L1600 674L1600 727L668 900H0Z"/>
    <path d="M862 0V200M1368 0V200" stroke="#27203d" strokeWidth="12"/>
    <g transform="translate(793 147)">
      <path d="M0 0H650V169H0Z" fill="#1a2942"/>
      <path d="M0 159H650" stroke="#f8f1cb" strokeWidth="9"/>
      <text x="43" y="108" fontWeight="700" fontSize="62" fill="#fff1cd">等候</text>
      <text x="225" y="120" fontFamily={mono} fontWeight="900" fontSize="109" fill="#ffbe66">{String(waiting).padStart(2,'0')}</text>
      <text x="377" y="109" fontWeight="700" fontSize="54" fill="#fff1cd">人</text>
      <path d="M491 78H603M561 37L605 78L561 119" stroke="#fff1cd" fill="none" strokeWidth="14"/>
    </g>
    {range(arrived).map(i=>{
      const slot=i-capacity*beat;
      if(slot<0) return null;
      const x=positions[slot];
      return <g key={i} transform={`translate(${x} 711)`}>
        <Walker person={i} step={Math.sin(phase*12)*Math.sin(shift*Math.PI)}/>
      </g>;
    })}
    <path d="M1240 529L1280 510H1376L1330 529Z" fill="#fff0b9"/>
    <path d="M1240 529H1330V748H1240Z" fill="#316973"/>
    <path d="M1330 529L1376 510V713L1330 748Z" fill="#192e44"/>
    <path d="M1258 574H1310M1292 555L1311 574L1292 593" fill="none" strokeWidth="9" stroke="#abffd0"/>
  </svg>;
}

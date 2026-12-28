(() => {
 if(collapsed)return null;
 const h=jsx_runtime.jsx;
 const path=(d,width,stroke=C.YELLOW)=>h('path',{d,stroke,strokeWidth:width,fill:'none',strokeLinejoin:'miter'});
 return h('svg',{width:820,height:980,style:{position:'absolute',inset:0,pointerEvents:'none'},children:
 sim.bricks_init.filter(b=>b.iron).map(b=>{
 const gone=sim.bricks_init.filter(a=>!a.iron&&a.col===b.col&&aliveMask[a.id]==='0');
 const n=chipped?gone.length:0;
 const flash=!chipped?[]:activePops.filter(({ev,dt})=>ev.bid%5===b.col&&dt<.17);
 const d=['','M27 0 L51 30 34 33 55 56',' M51 30 L72 21 86 0 M71 21 L92 32 112 28',' M0 39 L34 33 M71 21 L80 43 69 56'].slice(0,n+1).join('');
 const color=n===3?'#ff472c':'#ffca30';
 return h('g',{transform:'translate('+b.x+' '+b.y+')',children:[
 h('rect',{x:1,y:1,width:110,height:54,rx:4,fill:'#171a27',stroke:'#060612',strokeWidth:4}),
 ...[9,103].map(cx=>h('circle',{cx,cy:11,r:3.5,fill:'#6c7282'},cx)),
 ...(n?[path(d,9,color),path(d,3,'#fff4a4')]:[]),
 ...(chipped?sim.bricks_init.filter(a=>!a.iron&&a.col===b.col&&aliveMask[a.id]==="1").map(a=>h("rect",{x:9+32*a.row,y:13,width:30,height:30,rx:4,fill:["#ffe937","#4484ff","#ff432b"][a.row],stroke:"#fffbe2",strokeWidth:3},a.id+44)):[]),
 ...flash.map(({ev,dt})=>h('path',{d:'M0 0 h112 v56 h-112z',fill:'white',opacity:.54*(1-dt/.17)},ev.bid))
 ]},b.id)
 })})
})(),

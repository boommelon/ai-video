// A counter driven by the board state. Only used for the extrapolation test.
(() => {
  if(phase!==3||collapsed) return null;
  const h=jsx_runtime.jsx;
  const bricks=sim.bricks_init.filter(b=>!b.iron);
  const left=bricks.filter(b=>aliveMask[b.id]==="1").length;
  const hot=left<=3;
  const yellow=hot?'#ff6042':C.YELLOW;
  const make=(type,style,children)=>h(type,{style,children});
  return make("div",{
    position:"absolute",left:164,top:540,width:470,height:202,
    pointerEvents:"none",textAlign:"center",fontFamily:FONT_CJK,
    transform:"rotate(-4deg) scale("+(1+popAmt*.105)+")",
    transformOrigin:"center"
  },[
    make("div",{display:"flex",justifyContent:"center",alignItems:"center",gap:14,color:C.PAPER,
      fontSize:48,fontWeight:900,lineHeight:1,textShadow:"5px 6px 0 "+C.INK,height:140},[
        "彩砖剩余",
        make("span",{fontFamily:FONT_NUM,fontSize:142,letterSpacing:-4,color:yellow,
          WebkitTextStroke:"3px "+C.INK,transform:"translateY("+(-popAmt*13)+"px) skew(-7deg)"},
          String(left).padStart(2,"0"))
      ]),
    make("div",{display:"flex",gap:4,justifyContent:"center",marginTop:12,transform:"skew(-15deg)"},
      bricks.map((b,i)=>h("div",{style:{width:23,height:32,border:"3px solid "+C.INK,
        background:i<left?yellow:"#223786",boxShadow:"3px 5px 0 "+C.INK}},i)))
  ]);
})(),

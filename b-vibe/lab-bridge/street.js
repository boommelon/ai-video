// Load the original street in a private scope, including its contact clock.
const shoes=(()=>{
  ctx.save();
  /*STREET_SOURCE*/
  ctx.restore();
  return {contact,paint:(_,s)=>street(s.t,false)};
})();

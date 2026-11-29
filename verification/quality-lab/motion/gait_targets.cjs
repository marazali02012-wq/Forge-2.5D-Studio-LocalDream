'use strict';
// Experimental in-place foot targets, Y up, +Z forward. No production integration.
function gait(time, height, duration=0.9, strideRatio=0.40, duty=0.60, liftRatio=0.065) {
  if (![time,height,duration,strideRatio,duty,liftRatio].every(Number.isFinite) || height<=0 || duration<=0 || strideRatio<=0 || duty<=0.5 || duty>=1 || liftRatio<=0) throw new RangeError("Invalid gait parameters");
  const cycle=time/duration, stride=height*strideRatio, speed=stride/duration;
  function foot(offset){
    const u=cycle+offset, p=u-Math.floor(u), contact=p<duty;
    const s=contact?0:(p-duty)/(1-duty);
    const advance=s*s*s*(10+s*(-15+6*s));
    return {z:stride*(duty/2-p+advance), y:height*liftRatio*Math.sin(Math.PI*s)**2, contact};
  }
  return {left:foot(0),right:foot(0.5),speed,rootZ:time*speed};
}
function testGait(){
  let checks=0;const assert=(x,m)=>{if(!x)throw Error(m);checks++};
  let worstDrift=0,worstLoop=0;
  for(const h of [0.6,1.8,3.2])for(const duration of [0.7,0.9,1.2]){
    const N=600, prev={};let maxLift=0;
    for(let i=0;i<=N*2;i++){
      const t=i*duration/N,g=gait(t,h,duration),g2=gait(t+duration,h,duration);
      assert(g.left.contact||g.right.contact,"no supporting foot");
      for(const side of ["left","right"]){
        const f=g[side],world=g.rootZ+f.z;
        assert(f.y>=0,"negative target height");
        if(f.contact)assert(f.y===0,"stance lifted");
        if(prev[side]?.contact&&f.contact){const drift=Math.abs(world-prev[side].world);worstDrift=Math.max(worstDrift,drift);assert(drift<1e-10,"world stance slip");}
        const err=Math.hypot(f.z-g2[side].z,f.y-g2[side].y);worstLoop=Math.max(worstLoop,err);assert(err<1e-10,"loop discontinuity");
        prev[side]={contact:f.contact,world};maxLift=Math.max(maxLift,f.y);
      }
    }
    assert(Math.abs(maxLift/h-.065)<1e-10,"lift amplitude lost");
    assert(Math.abs(gait(duration,h,duration).rootZ-h*.4)<1e-10,"stride mismatch");
  }
  let rejected=false;try{gait(0,0)}catch(e){rejected=e instanceof RangeError}assert(rejected,"invalid height accepted");
  return {checks,parameter_sets:9,worst_target_stance_drift_m:worstDrift,worst_target_loop_error_m:worstLoop,scope:"Analytic foot targets only; not IK, skinning, GLB or physical QA"};
}
module.exports={gait,testGait};
if(require.main===module) console.log(JSON.stringify(testGait(),null,2));

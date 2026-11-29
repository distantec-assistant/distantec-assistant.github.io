'use strict';
// One self-contained pump station. Speeds are in field units per second, independent of refresh rate.
const PumpRules=(()=>{
  const full=8,speed=164,lanes=[35,96,160,221];
  const pipes=[1,2,1,3,0,2,3,0,1,2,3,1,0,3,2,0,1];
  const inks =[0,0,1,0,2,0,1,0,0,2,0,1,0,2,0,0,1];
  function drop(i,target){return {x:lanes[pipes[i%pipes.length]],color:(inks[i%inks.length]+target)%3,duration:i<2?2.25:i<7?1.92:1.66};}
  function land(fill,cup,x,color,target){if(Math.abs(cup-x)>12)return fill;return Math.max(0,Math.min(full,fill+(color===target?1:-1)));}
  return {full,speed,lanes,drop,land};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=PumpRules;

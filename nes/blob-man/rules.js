'use strict';
const PumpRules=(()=>{
 const full=8, speed=164, lanes=[28,76,124,172,220];
 // Each score is an ordered melody of taps (0..4); pattern 0 = the requested colour.
 const stages=[
  {name:'Насосная',hint:'Подставь Блоба под капли своего цвета.',pipes:'12340203124103204',pattern:'00102010020102001',ink:0},
  {name:'Лесенка',hint:'Краны открываются лесенкой — следи, куда она повернёт.',pipes:'012344321001234321',pattern:'001200100201',ink:1},
  {name:'Два берега',hint:'Капли чередуют берега. Готовься перебегать через канал.',pipes:'0413024130421304',pattern:'0010020100',ink:2},
  {name:'Смеситель',hint:'На четвёртом делении смеситель переключит цвет. Следи за знаком у шкалы.',pipes:'213403120431',pattern:'00120010001',ink:0,swap:true},
  {name:'Боковой поток',hint:'Течение уносит часть капель к соседнему крану. Метка показывает место падения.',pipes:'123402143042',pattern:'00120010100',ink:1,drift:'0+0-+0-0'},
  {name:'Главный шлюз',hint:'Здесь есть и течение, и смена цвета на четвёртом делении.',pipes:'042310342104',pattern:'001020010201',ink:2,swap:true,drift:'+0--0++0'}
 ];
 const targetAt=(k,peak)=>(stages[k].ink+(stages[k].swap&&peak>=4?1:0))%3;
 function drop(i,target,k=0){const s=stages[k],lane=Number(s.pipes[i%s.pipes.length]);const gust=s.drift?.[i%s.drift.length];let dest=lane;
  if(gust==='+'||gust==='-'){const d=gust==='+'?1:-1;dest=lane+d;if(dest<0||dest>4)dest=lane-d;}
  const duration=k===0?(i<2?2.25:i<7?1.92:1.66):[0,1.96,1.88,1.85,2.05,1.83][k]+(i<2?.22:0);
  return {origin:lanes[lane],x:lanes[dest],color:(Number(s.pattern[i%s.pattern.length])+target)%3,duration};}
 function land(fill,cup,x,color,target){if(Math.abs(cup-x)>12)return fill;return Math.max(0,Math.min(full,fill+(color===target?1:-1)));}
 const key='nes-blob-man-stations-v1';
 const clean=a=>[...new Set(a.filter(i=>Number.isInteger(i)&&i>=0&&i<stages.length))].sort((x,y)=>x-y);
 function readMarks(raw){try{if(typeof raw!=='string'||raw.length>2048)return [];let v=JSON.parse(raw);return v?.v===1&&Array.isArray(v.done)?clean(v.done):[];}catch{return [];}}
 const merge=(a,b,i)=>clean([...a,...b,i]);return {full,speed,lanes,stages,targetAt,drop,land,key,readMarks,merge};
})();if(typeof module==='object'&&module.exports)module.exports=PumpRules;

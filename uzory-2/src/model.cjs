const PatternKit = (() => {
  'use strict';
  const COLORS = Object.freeze(['sun','blue','red','green']);
  const FREE_MAX = 4;
  const KEY = 'uzory-2-v1';
  const repeat = (unit, count) => Array.from({length: count}, () => unit).flat();
  const level = (id,kind,title,tag,unit,choices,extra={}) => Object.freeze({
    id,kind,title,tag,row:Object.freeze(repeat(unit,6/unit.length)),choices:Object.freeze(choices),...extra,
  });
  const LEVELS = Object.freeze([
    level('alternate','next','Что дальше?','Продолжи узор',['sun','blue'],['sun','blue'],{gap:5,help:'Посмотри на пары: один огонёк, потом другой.'}),
    level('copy-pair','build','Собери гирлянду','Собери по образцу',['red','green'],['red','green']),
    level('two-and-one','next','Два и один','Продолжи узор',['red','red','blue'],['red','blue','sun'],{gap:5,help:'Повторяются три фонарика: красный, красный, синий.'}),
    level('copy-three','build','Три цвета','Собери по образцу',['sun','green','blue'],['sun','green','blue']),
    level('missing-middle','next','Пропавший огонёк','Заполни пропуск',['green','sun','sun'],['green','sun','red'],{gap:2,help:'Сравни первую тройку со второй: они одинаковые.'}),
    level('repeat-three','build','Зажги праздник','Повтори кусочек',['blue','red','green'],['sun','blue','red','green'],{fixed:3}),
  ]);
  const GUIDE_ROW = LEVELS[0].row;
  const BUILD_ROW = LEVELS[1].row;
  const valid = (value) => COLORS.includes(value);
  const inside = (i,n) => Number.isInteger(i) && i >= 0 && i < n;
  const guideAnswer = (lamp,stage=LEVELS[0]) => lamp === stage.row[stage.gap];
  const newBuild = (stage=LEVELS[1]) => ({
    cells:stage.row.map((lamp,i)=>i<(stage.fixed??0)?lamp:null), cursor:stage.fixed??0,
  });

  function selectBuild(draft, index) {
    return inside(index, draft.cells.length) ? {...draft, cursor:index} : draft;
  }
  function putBuild(draft, lamp) {
    if (!inside(draft.cursor, draft.cells.length) || !valid(lamp)) return draft;
    const cells = [...draft.cells];
    cells[draft.cursor] = lamp;
    const gap = cells.indexOf(null);
    return {cells,cursor:gap < 0 ? null : gap};
  }
  function checkBuild(draft,stage=LEVELS[1]) {
    const gap = draft.cells.indexOf(null);
    if (gap >= 0) return {kind:'empty',index:gap};
    const mistake = stage.row.findIndex((lamp,i) => lamp !== draft.cells[i]);
    return mistake < 0 ? {kind:'done',index:null} : {kind:'wrong',index:mistake};
  }
  function addFree(block, lamp, index=null) {
    if (!valid(lamp)) return block;
    if (index === null) return block.length < FREE_MAX ? [...block, lamp] : block;
    if (!inside(index,block.length)) return block;
    const next = [...block];
    next[index] = lamp;
    return next;
  }
  function removeFree(block, index=block.length-1) {
    return inside(index,block.length) ? block.filter((_,i) => i !== index) : block;
  }
  function readSave(raw) {
    const clean = {v:2,completed:0,sound:true,block:[]};
    if (typeof raw !== 'string' || raw.length > 4096) return clean;
    let saved;
    try { saved = JSON.parse(raw); } catch { return clean; }
    if (saved?.v !== 1 && saved?.v !== 2) return clean;
    const completed = saved.v===1 ? (saved.built===true ? 2 : saved.guided===true ? 1 : 0) :
      Number.isInteger(saved.completed) ? Math.min(LEVELS.length, Math.max(0,saved.completed)) : 0;
    return {
      v:2, completed, sound:saved.sound !== false,
      block:Array.isArray(saved.block) ? saved.block.filter(valid).slice(0,FREE_MAX) : [],
    };
  }
  return Object.freeze({COLORS,FREE_MAX,KEY,LEVELS,GUIDE_ROW,BUILD_ROW,repeat,guideAnswer,
    newBuild,selectBuild,putBuild,checkBuild,addFree,removeFree,readSave});
})();
if (typeof module === 'object' && module.exports) module.exports = PatternKit;

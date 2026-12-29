/* Shape the POP909 archive into searchable, annotated practice editions. */
(() => {
  'use strict';
  const W=window.Wind, tracks=W.popRows||[], core=W.library;
  const film=new Set([160,181,213,336,388,466,600,630,5,21,26,29,30,33,37,39,51,63,87,94,96,110,127,132,152,155,170,194,200,215,221,230,235,240,241,246,248,267,278,279,294,297,299,330,344,346,376,383,393,421,430,496,505,506,546,572,583,584,607,608,626,655,690,698,701,709,716,729,741,744,750,757,760,764,765,770,780,809,815,823,829,832,856,860,890,894,907,908,909]);
  const folk=new Set([11,48,62,73,77,89,165,171,174,195,216,219,226,227,228,229,257,266,286,317,334,335,338,341,350,356,357,360,369,385,412,451,481,484,488,489,507,511,525,551,569,580,585,623,624,627,637,653,663,686,687,723,728,749,755,756,768,791,798,806,837,845,849,853,863,867,878,880,881,885]);
  const nursery=new Set([326,332,333,442,447,672]);
  const ranking=[516,279,761,526,35,412,330,751,764,274,757,791,220,74,714,851,236,346,561,526,580,170,702,342,67,615,127,441,609,684,428,194,717,290,713,889,603,686,707,161,484,783,542,804,579,917,534,887];
  const sources={
    sky:'电影片头主题改编',always:'原图全谱',free:'原图全谱',
    farewell:'练习版',old:'练习版',grace:'练习版',birthday:'练习版',star:'练习版',tiger:'练习版',sakura:'练习版',silent:'练习版'
  };
  for(const song of core)song.edition=sources[song.id]||'基础练习';
  const art=['road','sun','flower','lake','sky','moon'];
  // Keep the performer of the archived version. Earlier versions are source
  // notes only and must not create a second artist shelf for this arrangement.
  const earlier={
    26:'萧丽珠',71:'咻比嘟哗',124:'周璇',171:'张艾嘉',359:'王心凌',
    526:'陈芬兰',528:'李克勤（粤语版）',620:'徐若瑄',623:'许飞',
    687:'张艾嘉',773:'张惠妹',893:'邓丽君'
  };
  const extras=tracks.map(([id,name,author,root,bpm,meter,src,aliases,shift,pickup,grid,presses,count,fast])=>{
    let n=+id;
    const category=film.has(n)?'影视':folk.has(n)?'民谣':nursery.has(n)?'童谣':'流行';
    const info='POP909 · '+id+'，Music X Lab（2020）。取整轨主旋律，省略首尾空拍。'+
      (grid===6?'按三连音网格整理。':'')+(shift?'已为口琴音域调整 '+(shift>0?'+':'')+shift+' 个半音。':'');
    return {id:'pop-'+id,name,author,root,bpm,meter,src,aliases,pickup:!!pickup,presses,count,fast,edition:earlier[n]?'翻唱版全谱':'主旋律全谱',category,
      source:info+(earlier[n]?'本版演唱：'+author+'，早期演唱版本：'+earlier[n]+'。':''),art:({516:'sun',279:'lake',761:'flower',526:'moon',35:'road',412:'lake',330:'sun',751:'flower'})[n]||art[(n*13+Math.floor(n/5))%art.length],pop:true,rank:ranking.includes(n)?ranking.indexOf(n):n+1000};
  }).sort((a,b)=>a.rank-b.rank);
  core.splice(3,0,...extras.splice(0,8));core.push(...extras);
  delete W.popRows;
  const cache=new WeakMap();
  W.profile=s=>{
    const saved=cache.get(s);
    if(saved&&saved.bpm===s.bpm)return saved.profile;
    const played=s.count?null:W.arrange(W.parse(s.src,s.root,s.meter),0).filter(n=>!n.hold&&n.m!==null);
    const count=s.count??played.length, presses=s.presses??played.filter(n=>n.f?.p).length;
    const fast=s.fast??played.filter(n=>n.len<.49).length;
    const rank=(presses*1.9+fast*1.12)/Math.max(1,count)+Math.max(0,s.bpm-75)/260+Math.min(1,count/260)*.08;
    const profile={count,presses,rank,level:rank<.21?'入门':rank<.59?'进阶':'挑战'};
    cache.set(s,{bpm:s.bpm,profile});return profile;
  };
})();

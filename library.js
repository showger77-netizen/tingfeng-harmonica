/* Practice editions. Built-in scores never overwrite the user's own copies. */
(() => {
  'use strict';
  const W=window.Wind, list=[];
  const add=(id,name,author,category,root,bpm,meter,src,aliases='',extra={})=>{
    list.push({id,name,author,category,root,bpm,meter,src:src.replace(/\s+/g,' ').trim(),aliases,...extra});
  };
  const sheet='据蓝调口琴网原图录入，按 C 调 12 孔口琴标注。';
  add('sky','天空之城','久石让','影视',72,116,'4/4',`
    6,/ 7,/ |
    1. 7,/ 1/ 3/~ 3/ 7,/~ | 7,:3 3, | 6,. 5,/ 6,/ 1/~ 1/ 5,/~ |
    5,:3 3, | 4,. 3,/ 4,/ 1/~ 1/ 3,/~ | 3,:3 1/ 1/ | 7,. #4,/ #4, 7, |
    7,:3 6,/ 7,/ | 1. 7,/ 1 3 | 7,:3 3, | 6,. 5,/ 6, 1 |
    5,:3 3, | 4, 1/ 7,/~ 7,. 1 | 2:2/3 2:2/3 3:2/3 1:2 | 1/ 7,/ 6, 7, #5, |
    6,:3 1/ 2/ | 3. 2/ 3/ 5/~ 5/ 2/~ | 2:3 5, | 1. 7,/ 1 2 |
    3:4 | 6,/ 7,/ 1 7,/ 1/ 2 | 1 5,/ 5,/~ 5,:2 | 4 3 2 1 |
    3:4 | 0 0 0 3 | 6. 6/ 5. 3/~ | 3/ 2/ 1 1:2 |
    2. 1/ 2 5/ 3/~ | 3:3 3 | 6. 6/ 5. 3/~ | 3/ 2/ 1 1:2 |
    2. 1/ 2 7, | 6,:3 6,/ 7,/ | 1. 7,/ 1 3 | 7,:3 3, |
    6,. 5,/ 6, 1 | 5,:3 3, | 4, 1/ 7,/~ 7,. 1 | 2:2/3 2:2/3 3:2/3 1:2 |
    1/ 7,/ 6, 7, #5, | 6,:4 | 1/ 7,/ 6, 7, #5, | 6,:4`,
    'tiankongzhicheng tkzc 天空の城ラピュタ Castle in the Sky Laputa 空から降ってきた少女 从天而降的少女 The Girl Who Fell From the Sky 吉卜力 宫崎骏 宮崎駿 Hayao Miyazaki 电影原声 片头曲',{
    art:'sky',pickup:true,source:sheet,versionLabel:'电影片头主题',
    chords:'_ Am6 Em/G Fmaj7 C/E Dm9 Am6 Bsus·B7 E7♭9 Am6 Em/G Fmaj7 C/E Dm9 Am6 Dm7·E7♭9 Am C G Am Em F·G C Dm E7♭9 _ F·G C Dm7·G Cmaj7 F·G C Dm7·E7♭9 Am Am6 Em/G Fmaj7 C/E Dm9 Am6 Dm7·E7♭9 Am Dm7·E7 Am'.split(' ')});
  add('always','永远常在','木村弓','影视',72,126,'3/4',`
    1/ 2/ |
    3/ 1/ 5. 3/ | 2 5 2 | 1/ 6,/ 3. 1/ | 7,:2 1/ 7,/ | 6, 7, 1/ 2/ |
    5, 1 2/ 3/ | 4 4/ 3/ 2/ 1/ | 2:2 1/ 2/ | 3/ 1/ 5. 3/ | 2 5 2 | 1/ 6,/ 6, 7,/ 1/ |
    5,:2 5, | 6, 7, 1/ 2/ | 5, 1 2/ 3/ | 4 4/ 3/ 2/ 1/ | 1:3 | 0 0 3/ 4/ |
    5 5 5 | 5 5/ 6/ 5/ 4/ | 3 3 3 | 3 3/ 4/ 3/ 2/ | 1 1 1/ 7,/ | 6, 7, 7,/ 1/ |
    2 2/ 3/ 2/ 3/ | 2:2 3/ 4/ | 5 5 5 | 5 5/ 6/ 5/ 4/ | 3 3 3 | 3/ 4/ 3/ 2/ 1/ 7,/ |
    6, 6,/ 7,/ 1/ 2/ | 5, 1 2/ 3/ | 4. 3/ 2/ 1/ | 1:3 | 0 0 0 | 0 0 0`,
    'Always with Me yongyuanchangzai yycz 千与千寻 千與千尋 千と千尋の神隠し Spirited Away いつも何度でも いつもなんどでも Itsumo Nando Demo 宫崎骏 吉卜力',{
    art:'moon',pickup:true,source:sheet,
    chords:'_ C G Am Em F C Dm G C G Am Em F C G7/D C _ C G Am Em Am F Dm G C G Am Em F C G7/D C C C'.split(' ')});
  add('free','Free Loop','Daniel Powter','流行',67,151,'4/4',`
    0/ 1/ 2 |
    3/ 2/ 3/ 2/ 3 2/ 3/~ | 3/ 2/ 3/ 2/ 3 2/ 3/~ | 3:4 |
    0 0 0/ 1/ 2 | 3 2/ 2/~ 2/ 2/ 2/ 1/ | 3 3 3 5/ 3/~ | 3:4 |
    0 0 0 1 | 6/ 5/ 0/ 1/~ 1 2 | 3:2~ 3/ 1/ 2 | 3 3/ 2/ 3 2/ 1/ |
    6,:2 2. b3// 2// | 1:4 | 0 0 0 0 | 0 0 0 0 |
    0 0 0/ 1/ 2 | 0 0 0/ 1/ 1/ 1/ | 3/ 5/ 5/ 3/ 5 3/ 5/~ | 5/ 5/~ 5/ 3/ 5 6/ 5/ |
    6 5 2 1/ 3/~ | 3/ 5/ 2 1 2/ 1/ | 3 6, 1/ 2/ 0/ 3/~ | 3/ 5,/ 5,/ 5,/ 6,/ 1/ 1/ 6,/ |
    1 6,/ 5,/~ 5,:2 | 0 0 0/ 1/ 1/ 1/ | 3/ 5/ 5/ 3/ 5 3/ 5/~ | 5/ 5/~ 5/ 3/ 5 6/ 5/ |
    6 5 2 1/ 3/~ | 3/ 5/ 2:2 2/ 1/ | 3 6, 1/ 2/ 0/ 2/~ | 2/ 2/ 2/ 1/ 3 3/ 2/ |
    1:4 | 0 0 0 0`,'freeloop 丹尼尔',{
    art:'road',pickup:true, repeat:[1,16],source:sheet+' 第一次演奏第 1–16 小节，第二次演奏第 1–15 小节后接第 17 小节。'});
  add('farewell','送别','李叔同 · 奥德威曲','民歌',72,76,'4/4',`
    5 3/ 5/ 1':2 | 6 1'/ 6/ 5:2 | 5 1/ 2/ 3 2/ 1/ | 2:4 |
    5 3/ 5/ 1'. 7/ | 6 1'/ 6/ 5:2 | 5 2/ 3/ 4. 7,/ | 1:4 |
    6 1' 1':2 | 7 6/ 7/ 1':2 | 6/ 7/ 1'/ 6/ 6/ 5/ 3/ 1/ | 2:4 |
    5 3/ 5/ 1'. 7/ | 6 1'/ 6/ 5:2 | 5 2/ 3/ 4. 7,/ | 1:4`,'songbie 长亭外',{art:'road'});
  add('old','友谊地久天长','苏格兰民歌','民歌',65,90,'4/4',`
    5, | 1. 1/ 1 3 | 2. 1/ 2 3 | 1. 1/ 3 5 | 6:3 6 |
    5. 3/ 3 1 | 2. 1/ 2 3 | 1. 6,/ 6, 5, | 1:3 6 |
    5. 3/ 3 1 | 2. 1/ 2 6 | 5. 3/ 3 5 | 6:3 6 |
    5. 3/ 3 1 | 2. 1/ 2 3 | 1. 6,/ 6, 5, | 1:3`,'youyidijiutianchang auld lang syne',{art:'moon',pickup:true});
  add('grace','奇异恩典','传统赞美诗','民歌',65,78,'3/4',`
    5, | 1:2 3/ 1/ | 3:2 2 | 1:2 6, | 5,:2 5, | 1:2 3/ 1/ | 3:2 2/ 3/ | 5:3 | 5:2 3/ 5/ |
    5:2 3/ 1/ | 3:2 2 | 1:2 6, | 5,:2 5, | 1:2 3/ 1/ | 3:2 2 | 1:3 | 1:2`,'qiyiendian Amazing Grace',{pickup:true,art:'lake'});
  add('birthday','生日快乐','经典旋律','童谣',72,96,'3/4',`
    5,/ 5,/ | 6, 5, 1 | 7,:2 5,/ 5,/ | 6, 5, 2 | 1:2 5,/ 5,/ | 5 3 1 | 7, 6, 4/ 4/ | 3 1 2 | 1:2`,
    'shengrikuaile happy birthday',{pickup:true,art:'sun'});
  add('star','小星星','法国童谣','童谣',60,80,'4/4',`
    1 1 5 5 | 6 6 5 - | 4 4 3 3 | 2 2 1 - | 5 5 4 4 | 3 3 2 - |
    5 5 4 4 | 3 3 2 - | 1 1 5 5 | 6 6 5 - | 4 4 3 3 | 2 2 1 -`,'xiaoxingxing twinkle',{art:'moon'});
  add('tiger','两只老虎','法国童谣','童谣',72,86,'4/4',`
    1 2 3 1 | 1 2 3 1 | 3 4 5:2 | 3 4 5:2 | 5/ 6/ 5/ 4/ 3 1 | 5/ 6/ 5/ 4/ 3 1 | 1 5, 1:2 | 1 5, 1:2`,'liangzhilaohu frere jacques',{art:'flower'});
  add('sakura','樱花','日本民歌','民歌',60,68,'4/4',`
    6 6 7:2 | 6 6 7:2 | 6 7 1' 7 | 6 7/ 6/ 4:2 | 3' 1' 3' 4' | 3' 3'/ 1'/ 7:2 |
    6 7 1' 7 | 6 7/ 6/ 4:2 | 3' 1' 3' 4' | 3' 3'/ 1'/ 7:2 | 6 6 7:2 | 6 6 7:2 | 3 4 7/ 6/ 4 | 3:4`,'yinghua sakura',{art:'flower'});
  add('silent','平安夜','格鲁伯','民歌',60,80,'6/8',`
    5:0.75 6// 5/ 3. | 5:0.75 6// 5/ 3. | 2' 2'/ 7. | 1' 1'/ 5. |
    6 6/ 1':0.75 7// 6/ | 5:0.75 6// 5/ 3. | 6 6/ 1':0.75 7// 6/ | 5:0.75 6// 5/ 3. |
    2' 2'/ 4':0.75 2'// 7/ | 1'. 3'. | 1'/ 5/ 3/ 5:0.75 4// 2/ | 1:3`,
    'pinganye silent night 圣诞',{art:'moon'});
  add('scale','C 大调音阶','基础 · 低中高三个八度','练习',60,72,'4/4',
    "1 2 3 4 | 5 6 7 1' | 1' 2' 3' 4' | 5' 6' 7' 1'' | 1'' 2'' 3'' 4'' | 5'' 6'' 7'' 1''' | 1''' 7'' 6'' 5'' | 4'' 3'' 2'' 1'' | 1'' 7' 6' 5' | 4' 3' 2' 1' | 1' 7 6 5 | 4 3 2 1",
    'yinjie',{art:'scale'});
  add('chromatic','半音阶','进阶 · 按键与松键','练习',60,68,'4/4',
    "1 #1 2 #2 | 3 4 #4 5 | #5 6 #6 7 | 1' - - - | 1' 7 b7 6 | b6 5 b5 4 | 3 b3 2 b2 | 1 - - -",'banyinjie',{art:'scale'});
  add('breath','长音与换气','基础 · 吹吸交替','练习',60,60,'4/4',
    "1:2 2:2 | 3:2 4:2 | 5:2 6:2 | 1':2 7:2 | 1':3 0 | 7:3 0 | 6:2 5:2 | 4:2 3:2 | 2:2 1:2",'changyin huanqi',{art:'scale'});
  add('slide','按键练习','基础 · 单孔半音','练习',60,72,'4/4',
    "1 #1 1 0 | 2 #2 2 0 | 4 #4 4 0 | 5 #5 5 0 | 6 #6 6 0 | 1' #1' 1' 0 | 5 6 b7 7 | 1':3 0",
    'anjian',{art:'scale'});
  const sky=list[0];
  sky.original=sky.src;
  sky.even=sky.original.replaceAll('7,/~ 7,. 1','7,/~ 7, 1');
  // A playable alternative to the image, keeping its pitches and the full 43 bars.
  // Resolve anticipations on the following downbeat. Keep the B held for two beats
  // in bars 13 and 38 and give the final C, the pickup into the triplet, half a beat.
  const relaxed=sky.original.split('|').map(s=>s.trim());
  relaxed[1]=relaxed[9];
  relaxed[3]=relaxed[11];
  relaxed[5]='4,. 3,/ 4, 1';
  relaxed[13]=relaxed[38]='4, 1/ 7,/~ 7,. 1/';
  relaxed[17]='3. 2/ 3 5';
  relaxed[26]=relaxed[30]='6. 6/ 5:2';
  relaxed[28]='2. 1/ 2 5';
  sky.src=relaxed.join(' | ');
  sky.source+=' 第 13 和 38 小节按四拍演奏，连音共两拍，末音半拍。部分提前进入的音安排在下一小节正拍。';
  W.library=list;
})();

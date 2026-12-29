/* Shelves are views over the library. Choosing a collection does not duplicate a song. */
(() => {
  'use strict';
  const W=window.Wind,songs=W.library;
  // These old IDs have the same notes, bar boundaries and timing as the
  // retained editions. Keep entries from old bookmarks, backups and scores.
  const redirects=new Map([
    ['hook-RzojwBbjmDe','hook-nZgWnLVYmry'],
    ['hook-ROmNzXQQmNw','hook-JNgqO-QXorz'],
    ['hook-_QLgnJ_Pg-V','hook-eWxLkwd-gaK']
  ]);
  const archived=new Map(Object.entries(W.olderEditions||{}));
  for(const [id,edition] of archived)redirects.set(id,edition.target);
  const hasSong=id=>songs.some(s=>s.id===id);
  const replacement=id=>{
    const map=W.replacements;
    if(!map||typeof map!=='object'||!Object.hasOwn(map,id))return;
    const to=map[id];
    return typeof to==='string'&&hasSong(to)?to:undefined;
  };
  const catalogId=id=>replacement(id)??redirects.get(id)??id;
  W.catalogId=catalogId;
  // Imported notes must keep their own edition. A 6/8 practice copy, for
  // example, cannot directly use the accompaniment written for a 4/4 score.
  W.scoreReference=id=>archived.get(id)||songs.find(s=>s.id===(redirects.get(id)||id));
  W.upgradeCatalog=data=>{
    if(!data||typeof data!=='object')return data;
    const merge=ids=>[...new Set(ids.map(catalogId))];
    if(data.last!=null)data.last=catalogId(data.last);
    if(Array.isArray(data.fav))data.fav=merge(data.fav);
    for(const day of Object.values(data.history||{})){
      if(Array.isArray(day?.songs))day.songs=merge(day.songs);
    }
    for(const [from,to] of redirects){
      const old=data.sessions?.[from], kept=data.sessions?.[to];
      if(!old)continue;
      const target=W.scoreReference(to);
      if(!target||!hasSong(to))continue;
      // Treat the position, A–B loop and speed as one coherent session.
      // In a tie prefer the entry already under the current ID.
      if(!kept||Number(old.when||0)>Number(kept.when||0)){
        const edition=archived.get(from);
        data.sessions[to]=edition?W.convertEditionSession(old,edition,target,edition.scale,edition.start):old;
      }
      delete data.sessions[from];
    }
    // A short bar used to occupy four written units. Preserve elapsed time,
    // loop boundaries and the player's chosen fraction of the original pace.
    // The number and order of the score cells have not changed.
    for(const s of songs){
      const rev=s.meterRevision,st=data.sessions?.[s.id];
      if(!rev||!st||typeof st!=='object'||st.meterVersion===1)continue;
      const shift=(x,starts)=>x-starts.reduce((sum,a)=>sum+W.clamp(x-a,0,4)/2,0);
      const toNew=x=>shift(x,rev.oldStarts);
      const range=r=>r&&Number.isFinite(r.start)&&Number.isFinite(r.end)?
        {...r,start:toNew(r.start),end:toNew(r.end)}:r;
      let start=st.region?.start;
      if(!Number.isFinite(start)){
        const beat=Number.isInteger(st.a)?W.parse(s.src,s.root,s.meter)[st.a]?.beat:0;
        start=rev.oldStarts.reduce((x,a)=>x+W.clamp(x-a,0,2),beat||0);
      }
      if(Number.isFinite(st.pos))st.pos=toNew(start+st.pos)-toNew(start);
      if(st.region)st.region=range(st.region);
      if(Array.isArray(st.clips))st.clips=st.clips.map(range);
      if(st.tempoSet&&Number.isFinite(st.bpm))st.bpm=W.timing.speed(st.bpm*s.bpm/rev.bpm);
      if(st.calibration&&Number.isFinite(st.calibration.bpm))
        st.calibration={...st.calibration,bpm:st.calibration.bpm*s.bpm/rev.bpm};
      st.meterVersion=1;
    }
    const former=W.formerLengths;
    if(former&&data.sessions&&typeof data.sessions==='object'){
      for(const [id,st] of Object.entries(data.sessions)){
        if(!st||typeof st!=='object'||st.voiceVersion===1||!Object.hasOwn(former,id))continue;
        const song=songs.find(s=>s.id===id);
        const entry=former[id];
        if(!song||!Array.isArray(entry)||!(entry[0]>0)||typeof entry[1]!=='string')continue;
        const grid=entry[0],bin=atob(entry[1]),oldCount=bin.length;
        if(!oldCount)continue;
        const oldBeats=new Float64Array(oldCount+1);
        for(let i=0;i<oldCount;i++)oldBeats[i+1]=oldBeats[i]+bin.charCodeAt(i)/grid;
        const ns=W.parse(song.src,song.root,song.meter);
        if(!ns.length)continue;
        const newTotal=ns.at(-1).beat+ns.at(-1).len;
        const hasAB=Number.isInteger(st.a)&&Number.isInteger(st.b)&&st.a>=0&&st.a<=st.b&&st.b<oldCount;
        if(hasAB){
          const startBeat=oldBeats[st.a],endBeat=oldBeats[st.b+1];
          const absPos=startBeat+(Number.isFinite(st.pos)?Math.max(0,st.pos):0);
          let newA=ns.findIndex(n=>n.beat+n.len>startBeat+1e-4);
          if(newA<0)newA=ns.length-1;
          let newB=st.b===oldCount-1?ns.length-1:newA;
          for(let j=newA;st.b!==oldCount-1&&j<ns.length;j++){
            if(ns[j].beat<endBeat-1e-4)newB=j;else break;
          }
          const newStart=ns[newA].beat,newEnd=ns[newB].beat+ns[newB].len;
          const clamped=Math.min(Math.max(absPos,newStart),Math.max(newStart,newEnd-1e-4));
          st.a=newA;st.b=newB;
          st.pos=+(clamped-newStart).toFixed(6);
        }else{
          delete st.a;delete st.b;
          const rawPos=Number.isFinite(st.pos)?Math.max(0,st.pos):0;
          st.pos=+Math.min(rawPos,Math.max(0,newTotal-1e-4)).toFixed(6);
        }
        const beat=(ns[st.a]?.beat||0)+st.pos;
        const current=ns.findIndex(n=>n.beat+n.len>beat+1e-6);
        st.index=current<0?ns.length-1:current;
        st.voiceVersion=1;
      }
    }
    return data;
  };
  // The first shelf mixes familiar pieces across languages. Keep a single
  // repertoire; views reuse its objects so favorites and progress stay shared.
  songs.push(...(W.jaySongs||[]),...(W.worldSongs||[]));
  delete W.jaySongs;delete W.worldSongs;
  const featuredIds=[
    'sky','always','free','pop-516','song-haojiubujian','song-qilixiang',
    'pop-330','song-lemon','song-let-it-be','song-qinghuaci','pop-220','pop-279',
    'song-houlai','song-love-story','song-gunjo','jay-daoxiang','song-guyongzhe','pop-714',
    'song-my-heart','song-zenzenzense','song-qifengle','pop-149','song-see-you-again','song-fushishanxia',
    'pop-346','song-lemon-tree','song-one-more-time','pop-412','song-yiluxiangbei','song-hotel-california',
    'song-bluebird','song-yesterday','pop-428','song-yuki-no-hana','song-shape-of-you','song-country-roads'
  ];
  const byId=new Map(songs.map(s=>[s.id,s]));
  W.featured=featuredIds.map(id=>byId.get(id)).filter(Boolean);
  const recommend=[
    ...featuredIds,'pop-761','song-gaobaiqiqiu','pop-609','pop-274','pop-170','song-fukua','pop-751',
    'song-wenbie','pop-791','song-yanyuan','pop-210','song-hey-jude','pop-713','pop-889','pop-851',
    'pop-702','song-senbonzakura','song-peiniduguo','pop-236','pop-518','song-rolling-in-the-deep','pop-687',
    'pop-526','song-tianheihei','pop-215','pop-684','song-xiangwo','pop-561','pop-640','song-imagine',
    'pop-292','pop-067','pop-757','pop-536','song-wenwendexingfu','pop-528','song-counting-stars','pop-473',
    'pop-823','pop-779','pop-316','pop-762','pop-739','song-yinweiaiqing','pop-658','song-that-way',
    'song-yihunyisu','pop-411','pop-127','pop-063','pop-019','pop-891','pop-342','pop-520',
    'pop-194','pop-074','song-zuijiasunyou','pop-135','pop-495','pop-886','pop-150','song-something-just-like-this',
    'pop-883','song-hua','pop-131','pop-605','song-xiaoban','pop-224','pop-350','song-all-of-me',
    'song-mengyichang','song-wuwen','pop-353','pop-375','pop-499','pop-112'
  ];
  const priority=new Map([...new Set(recommend)].map((id,i)=>[id,i]));
  const group=s=>priority.get(s.id)??(s.pop||s.id.startsWith('jay-')||s.id.startsWith('song-')?1000:2000);
  songs.sort((a,b)=>group(a)-group(b));
  const extraArtists={
    'George Michael':'乔治迈克尔 喬治麥可 qiaozhimaikeer','Bryan Adams':'布莱恩亚当斯 布萊恩亞當斯',
    'Lionel Richie':'莱昂纳尔里奇 莱昂内尔里奇 莱昂纳尔里切','Elton John':'艾尔顿约翰 艾爾頓強',
    'Carpenters':'The Carpenters 卡朋特 卡彭特 木匠兄妹 kapengte','Bee Gees':'比吉斯 比吉斯乐队 比吉兄弟',
    'Elvis Presley':'猫王 貓王 埃尔维斯普雷斯利 maowang','Bob Dylan':'鲍勃迪伦 鮑勃狄倫',
    'Sting':'斯汀 史汀 siting','ABBA':'阿巴 阿巴乐队 ABBA合唱团','Lady Gaga':'嘎嘎小姐 女神卡卡 雷迪嘎嘎',
    'Alicia Keys':'艾丽西亚凯斯 艾莉西亚凯斯 艾莉西亞凱斯','Britney Spears':'布兰妮 小甜甜 布蘭妮 bulanni',
    'Rihanna feat. Jay-Z':'蕾哈娜 Rihanna Jay-Z 杰斯','Mark Ronson feat. Bruno Mars':'马克朗森 布鲁诺马尔斯 火星哥',
    'Diana Ross & Lionel Richie':'黛安娜罗斯 莱昂纳尔里奇','Ray Charles':'雷查尔斯 雷查爾斯',
    'Louis Armstrong':'路易斯阿姆斯特朗 路易阿姆斯壯','Roberta Flack':'罗伯塔弗莱克',
    'The Righteous Brothers':'正义兄弟 正義兄弟','Simon & Garfunkel':'西蒙和加芬克尔 赛门与葛芬柯',
    'Phil Collins':'菲尔柯林斯 菲爾柯林斯','Foreigner':'外国人乐队 外鄉人','Roxette':'罗克塞特 洛克塞特',
    '林宥嘉':'Yoga Lin linyoujia lyj','杨宗纬':'楊宗緯 Aska Yang yangzongwei yzw','张雨生':'張雨生 Tom Chang zhangyusheng zys',
    '周传雄':'周傳雄 小刚 小剛 Steve Chou zhouchuanxiong zcx','黄品源':'黃品源 Huang Pin Yuan huangpinyuan hpy',
    '孟庭苇':'孟庭葦 Mai Meng mengtingwei mtw','许茹芸':'許茹芸 Valen Hsu xuruyun xry','王杰':'王傑 Dave Wang wangjie wj',
    '童安格':'Angus Tung tongange tag','姜育恒':'姜育恆 Johnny Jiang jiangyuheng jyh','赵传':'趙傳 Chao Chuan zhaochuan zc',
    '陈楚生':'陳楚生 Chen Chusheng chenchusheng ccs','梁咏琪':'梁詠琪 Gigi Leung liangyongqi lyq','曹格':'Gary Chaw caoge cg',
    '宋冬野':'Song Dongye songdongye sdy','李玉刚':'李玉剛 Li Yugang liyugang lyg','范逸臣':'Van Fan fanyichen fyc',
    '邰正宵':'Samuel Tai taizhengxiao tzx','游鸿明':'游鴻明 Chris Yu youhongming yhm','金莎':'Kym Jin jinsha js','丁当':'丁噹 Della Ding dingdang dd',
    '薛凯琪':'薛凱琪 Fiona Sit xuekaiqi xkq','徐佳莹':'徐佳瑩 Lala Hsu xujiaying xjy','谢霆锋':'謝霆鋒 Nicholas Tse xietingfeng xtf',
    '张杰':'張傑 Jason Zhang zhangjie zj','周笔畅':'周筆暢 Bibi Zhou zhoubichang zbc','郑中基':'鄭中基 Ronald Cheng zhengzhongji zzj',
    '刘惜君':'劉惜君 Sara Liu liuxijun lxj','庄心妍':'莊心妍 Ada Zhuang zhuangxinyan zxy','刀郎':'Dao Lang daolang dl',
    '严艺丹':'嚴藝丹 Ivy Yan yanyidan yyd','唐磊':'Tang Lei tanglei tl','庞龙':'龐龍 Pang Long panglong pl',
    '毛阿敏':'Mao Amin maoamin mam','刘欢':'劉歡 Liu Huan liuhuan lh','韩磊':'韓磊 Han Lei hanlei hl','郑源':'鄭源 Zheng Yuan zhengyuan zy',
    '张镐哲':'張鎬哲 Chang Ho Chul zhanggaozhe zgz','金志文':'Jin Zhiwen jinZhiwen jzw','郑钧':'鄭鈞 Zheng Jun zhengjun zj',
    '叶炫清':'葉炫清 Ye Xuanqing yexuanqing yxq','孙浩':'孫浩 Sun Hao sunhao sh','好妹妹乐队':'好妹妹樂隊 Good Meimei haomeimei hmm',
    '弦子':'Xian Zi xianzi xz','筷子兄弟':'Chopstick Brothers kuaizixiongdi kzxd','曲婉婷':'Wanting Qu quwanting qwt',
    '宇多田光':'宇多田ヒカル Utada Hikaru Hikaru Utada yuduotianguang ydtg',
    '花泽香菜':'花澤香菜 Kana Hanazawa Hanazawa Kana huazexiangcai hzxc',
    'Lia':'リア 莉亚 莉亞 liya','ZONE':'ゾーン ZONE乐队 ZONE樂隊',
    'Ryan Gosling & Emma Stone':'瑞恩高斯林 萊恩葛斯林 艾玛斯通 艾瑪史東 Ryan Gosling Emma Stone',
    '草蜢':'Grasshopper caomeng cm','杨丞琳':'楊丞琳 Rainie Yang yangchenglin ycl',
    '张靓颖':'張靚穎 Jane Zhang zhangliangying zly','张信哲':'張信哲 Jeff Chang zhangxinzhe zxz',
    '萧亚轩':'蕭亞軒 Elva Hsiao xiaoyaxuan xyx','王心凌':'Cyndi Wang wangxinling wxl',
    '张韶涵':'張韶涵 Angela Chang zhangshaohan zsh','任贤齐':'任賢齊 Richie Jen Richie Ren renxianqi rxq',
    '萧敬腾':'蕭敬騰 Jam Hsiao xiaojingteng xjt','品冠':'Victor Wong pinguan pg',
    '蔡琴':'Tsai Chin caiqin cq','那英':'Na Ying naying ny','韩红':'韓紅 Han Hong hanhong hh',
    '孙楠':'孫楠 Sun Nan sunnan sn','汪峰':'Wang Feng wangfeng wf','许巍':'許巍 Xu Wei xuwei xw',
    '齐秦':'齊秦 Chyi Chin qiqin qq','张宇':'張宇 Phil Chang zhangyu zy',
    '信乐团':'信樂團 Shin Band xinyuetuan xyt','古巨基':'Leo Ku gujuji gjj',
    '容祖儿':'容祖兒 Joey Yung rongzuer rze','S.H.E':'SHE 女子天团 女子天團 Selina Hebe Ella',
    '杨千嬅':'楊千嬅 Miriam Yeung yangqianhua yqh','戴佩妮':'Penny Tai daipeini dpn',
    '郁可唯':'鬱可唯 Yisa Yu yukewei ykw','周华健':'周華健 Wakin Chau Emil Chau zhouhuajian zhj',
    '李健':'Li Jian lijian lj','贝多芬':'貝多芬 Ludwig van Beethoven beiduofen bdf',
    '莫扎特':'莫札特 Wolfgang Amadeus Mozart mozhate mzt','柴可夫斯基':'Tchaikovsky chaikefusiji',
    '帕赫贝尔':'帕赫貝爾 Johann Pachelbel pahebeier','舒曼':'Robert Schumann shuman',
    '小约翰·施特劳斯':'小約翰施特勞斯 Johann Strauss II shitelaosi','门德尔松':'門德爾松 Felix Mendelssohn mendeersong',
    '巴赫 · 佩措尔德':'巴赫 佩措爾德 Bach Christian Petzold','勃拉姆斯':'Johannes Brahms bolamusi',
    '德沃夏克':'Antonín Dvořák Dvorak dewoxiake',
    '苏打绿':'蘇打綠 Sodagreen','F.I.R. 飞儿乐团':'飞儿乐团 飛兒樂團 FIR feier yuetuan feieryuetuan feyt','刘若英':'劉若英 Rene Liu 奶茶','田馥甄':'Hebe Tien 田馥甄','周杰伦':'Jay Chou 周杰倫 周董 杰伦','王菲':'Faye Wong 王靖雯','陈奕迅':'Eason Chan 陳奕迅 E神 医生','林俊杰':'JJ Lin 林俊傑',
    '邓丽君':'Teresa Teng 鄧麗君','周深':'Zhou Shen 深深','张学友':'Jacky Cheung 張學友','孙燕姿':'Stefanie Sun 孫燕姿',
    '刘德华':'Andy Lau 劉德華','张国荣':'Leslie Cheung 張國榮','梁静茹':'Fish Leong 梁靜茹','邓紫棋':'GEM G.E.M. 鄧紫棋',
    '五月天':'Mayday','蔡依林':'Jolin Tsai','薛之谦':'薛之謙 Joker Xue','毛不易':'Mao Buyi','许嵩':'许嵩 Vae 許嵩 xusong xs',
    '张惠妹':'A-Mei 張惠妹','陶喆':'David Tao 陶吉吉','赵雷':'趙雷 Zhao Lei','王力宏':'Leehom Wang',
    '莫文蔚':'Karen Mok','久石让':'久石譲 Joe Hisaishi Hisaishi Jo jiushirang jsr','木村弓':'Yumi Kimura Kimura Yumi きむらゆみ mucungong mcg',
    '生物股长':'生物股長 Ikimonogakari いきものがかり','米津玄师':'米津玄師 ハチ Hachi 八爷 Kenshi Yonezu',
    '中岛美嘉':'中島美嘉 Mika Nakashima','山崎将义':'山崎まさよし 山崎將義 Masayoshi Yamazaki',
    '初音未来':'初音ミク Hatsune Miku','茶太':'Chata ちゃた','YOASOBI':'夜游 ヨアソビ','RADWIMPS':'ラッドウィンプス','GARNiDELiA':'ガルニデリア',
    'Daniel Powter':'丹尼尔·波特 丹尼尔','Taylor Swift':'泰勒斯威夫特 霉霉','Ed Sheeran':'艾德希兰 黄老板',
    'Céline Dion':'Celine Dion 席琳迪翁 席琳狄翁','Michael Jackson':'迈克尔杰克逊','Adele':'阿黛尔',
    'Justin Bieber':'贾斯汀比伯','Katy Perry':'凯蒂佩里 水果姐','Maroon 5':'魔力红','The Beatles':'披头士 甲壳虫乐队',
    'Backstreet Boys':'后街男孩','Westlife':'西城男孩','Eagles':'老鹰乐队','Richard Marx':'理查德马克斯',
    'John Lennon':'约翰列侬','John Denver':'约翰丹佛','Whitney Houston':'惠特尼休斯顿','Mariah Carey':'玛丽亚凯莉',
    'Charlie Puth':'断眉 查理普斯','OneRepublic':'共和时代','Coldplay':'酷玩乐队'
  };
  const japanese=new Set(['sky','always','sakura','book-japan']);
  const english=new Set(['free','old','grace','birthday','star','book-mary','book-row','book-bridge','book-farm','book-clementine','book-wish','book-halls','book-river','book-susanna',
    'book-greensleeves','book-scarborough','book-danny','book-homesweet','book-dreaming','book-redriver']);
  const main=new Set(['farewell','book-paint','book-bee','tiger','book-jasmine','book-kangding']);
  const artistAliases=new Map(),byArtist=new Map();
  for(const song of songs){
    if(song.author==='民谣 赵雷')song.author='赵雷';
    song.lang||=japanese.has(song.id)?'日语':english.has(song.id)?'英语':song.pop||song.id.startsWith('jay-')||main.has(song.id)?'华语':'其他';
    song.aliases=(song.aliases||'')+' '+(extraArtists[song.author]||'');
    if(!artistAliases.has(song.author)){
      artistAliases.set(song.author,new Set([song.author,extraArtists[song.author]||'']));
      byArtist.set(song.author,[]);
    }
    byArtist.get(song.author).push(song);
    if(song.pop||song.id.startsWith('jay-'))artistAliases.get(song.author).add(song.aliases.trim().split(/\s+/).slice(2,4).join(' '));
    if(song.artistTags)artistAliases.get(song.author).add(song.artistTags);
  }
  const shelves=[];
  function pick(id,title,art,names,match=null){
    const selection=new Set();
    for(const name of names.split('、')){
      const song=songs.find(s=>s.name===name);
      if(song)selection.add(song);
    }
    if(match)for(const song of songs)if(match(song))selection.add(song);
    const list=[...selection];
    if(!list.length)return;
    shelves.push({id,title,art,list,ranks:new Map(list.map((s,i)=>[s.id,i]))});
  }
  pick('starter','第一次吹口琴','scale','长音与换气、C 大调音阶、小星星、两只老虎、玛丽有只小羊羔、小蜜蜂、欢乐颂、划船歌、红河谷、茉莉花、永远常在、送别、生日快乐、友谊地久天长、奇异恩典');
  pick('classical','古典与器乐名曲','lake','卡农、致爱丽丝、欢乐颂、天鹅湖、G大调小步舞曲、蓝色多瑙河',s=>s.category==='古典');
  pick('anime','动漫与日系配乐','sky','天空之城、永远常在、海の見える街、菊次郎的夏天、ブルーバード、One Last Kiss、鳥の詩、secret base 〜君がくれたもの〜、前前前世、だんご大家族、One more time, One more chance');
  pick('eason','陈奕迅精选','moon','十年、好久不见、孤勇者、富士山下、爱情转移、浮夸、陪你度过漫长岁月、最佳损友、稳稳的幸福、因为爱情、不要说话、阴天快乐',s=>s.author.includes('陈奕迅'));
  pick('jay','周杰伦精选','road','晴天、七里香、稻香、青花瓷、告白气球、一路向北、蒲公英的约定、花海、枫、等你下课',s=>s.author.includes('周杰伦'));
  pick('english','英语流行','sun','Free Loop、Let It Be、Love Story、My Heart Will Go On、Hotel California、Lemon Tree、Take Me Home, Country Roads、Hey Jude、Yesterday、See You Again、Shape of You、Billie Jean、Careless Whisper、Dancing Queen、Fields of Gold',
    s=>s.lang==='英语'&&s.id.startsWith('song-'));
  pick('japan','日语歌与配乐','moon','Lemon、ブルーバード、群青、前前前世、千本桜、雪の華、One more time, One more chance、永远常在、天空之城',s=>s.lang==='日语');
  pick('screen','电影与动画','sky','天空之城、永远常在、ブルーバード、大鱼、小幸运、那些年、匆匆那年、爱就一个字、光年之外、不能说的秘密、一路向北、菊花台、女儿情、千年等一回、偏爱、孤勇者、因为爱情、稳稳的幸福、好久不见、无问、陪你度过漫长岁月、前前前世、海の見える街、菊次郎的夏天、One Last Kiss、City of Stars、重生、你要的爱、My Heart Will Go On、See You Again、三寸天堂、九张机、历史的天空、向天再借五百年、夏洛特烦恼、手掌心、星月神话、答应不爱你、Shape of My Heart、Endless Love、I Will Always Love You、It Must Have Been Love');
  pick('travels','民谣与远方','lake','成都、贝加尔湖畔、南山南、安和桥、少年锦时、光阴的故事、童年、故乡、一荤一素、像我这样的人、风吹麦浪、平凡之路、白桦林、蓝莲花、旅行的意义、起风了、盛夏、莉莉安、消愁、一个人的北京、中华民谣、丁香花、Blowing in the Wind、Fields of Gold、Annie\'s Song');
  pick('oldies','怀旧金曲','flower','月亮代表我的心、甜蜜蜜、我只在乎你、一剪梅、吻别、恰似你的温柔、朋友、至少还有你、梦醒时分、一帘幽梦、外面的世界、恋曲1990、红豆、忘情水、千言万语、何日君再来、小城故事、但愿人长久、女人花、黄昏、一天到晚游泳的鱼、九百九十九朵玫瑰、你怎么舍得我难过、忘不了、驿动的心、我终于失去了你、独角戏、短发、胆小鬼、Careless Whisper、Bridge Over Troubled Water');
  pick('pop','耳熟能详的旋律','moon','Free Loop、夜空中最亮的星、水星记、十年、成全、岁月神偷、隐形的翅膀、勇气、修炼爱情、突然好想你、红色高跟鞋、宁夏、平凡之路、爱情转移、光年之外、青花瓷、后来、演员、我的歌声里、暖暖、刚好遇见你、小苹果、父亲、青花、背叛、笔记、残酷月光、有没有人告诉你、Beat It、Poker Face、Uptown Funk');
  pick('simple','华语流行 · 不按键','sun','',s=>s.lang==='华语'&&s.category==='流行'&&W.profile(s).presses===0);
  pick('beginner','零基础也能吹','scale','',s=>s.category!=='练习'&&W.profile(s).level==='入门'&&W.profile(s).presses===0);
  pick('zeroslide','全库零按键 · 轻松吹','sun','',s=>s.category!=='练习'&&W.profile(s).presses===0);
  for(const id of ['beginner','zeroslide']){
    const sh=shelves.find(c=>c.id===id);
    if(sh){sh.list.sort((a,b)=>W.profile(a).rank-W.profile(b).rank);sh.ranks=new Map(sh.list.map((s,i)=>[s.id,i]));}
  }
  pick('classics','民歌与传统旋律','lake','茉莉花、康定情歌、送别、绿袖子、斯卡布罗集市、红河谷、友谊地久天长、奇异恩典、樱花、平安夜',s=>s.category==='民歌');
  pick('nursery','童年里的歌','sun','小星星、两只老虎、生日快乐',s=>s.category==='童谣');
  pick('slide','练习变音键','scale','按键练习、半音阶、绿袖子、致爱丽丝、土耳其进行曲、天空之城、Free Loop、等你下课',
    s=>s.category!=='练习'&&W.profile(s).presses>0&&W.profile(s).presses<=4);
  const normal=t=>String(t??'').normalize('NFKC').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').normalize('NFC').replace(/[‘’'“”".,，。:：\s_\-·《》、!！?？（）()【】&/★]/g,'');
  const index=new WeakMap();
  function key(s){
    if(!index.has(s))index.set(s,[s.name,s.author,s.aliases,s.category,s.lang].map(normal).join(' '));
    return index.get(s);
  }
  function search(query){
    const q=normal(query),terms=String(query).trim().split(/\s+/).map(normal).filter(Boolean);
    if(!q)return ()=>true;
    return s=>{
      const meta=key(s);
      return meta.includes(q)||terms.length>1&&terms.every(t=>meta.includes(t))||normal(s.author+s.name).includes(q)||normal(s.name+s.author).includes(q);
    };
  }
  const artists=[];
  for(const [author,aliases]of artistAliases){
    const list=byArtist.get(author);
    if(!list.length||!list.some(s=>s.pop||s.category==='古典'||s.id.startsWith('song-')||s.id.startsWith('jay-')||['sky','always','free'].includes(s.id))||list[0].category==='练习'||['儿童歌曲','儿歌','传统旋律','传统童谣'].includes(author)||list[0].id.startsWith('book-')&&list[0].category==='童谣')continue;
    const first=list[0];
    artists.push({id:'artist-'+first.id,title:author,art:first.art,lang:first.lang,list,ranks:new Map(list.map((s,i)=>[s.id,i])),
      terms:[...aliases].map(normal).join(' ')});
  }
  artists.sort((a,b)=>b.list.length-a.list.length||a.title.localeCompare(b.title,'zh-CN'));
  W.collections=shelves;
  W.artists=artists;
  W.search={normal,search};
})();

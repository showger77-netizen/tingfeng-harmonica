/* Offline contract for the installed pack, scorebook and curated credits. */
'use strict';
global.window=global;
const assert=require('node:assert/strict');
for(const f of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world',
  'assets/editions','collections','artist-credits','song-search','assets/pop-timing','assets/world-timing',
  'timing','assets/recordings','assets/jianpu-index','assets/cached-drafts','drafts','finder'])require('../'+f+'.js');
const W=Wind,D=W.drafts;
async function run(){
  const books=W.library.filter(s=>s.id.startsWith('book-'));
  for(const song of books){
    const ns=W.parse(song.src,song.root,song.meter);
    assert.deepEqual(W.report(ns,song.meter),[],song.id);
    assert.equal((ns.at(-1).beat+ns.at(-1).len)%W.meterLength(song.meter),0,song.id);
    assert(ns.every(n=>n.m===null||n.m>=60&&n.m<=97),song.id);
  }
  for(const name of ['Heal the World','Stay','Hero','My Love','亲亲我的宝贝','亲密爱人','三寸日光','今天','一吻之间','不分手的恋爱'])
    assert(!W.library.some(s=>W.finder.titleKey(s.name)===W.finder.titleKey(name)),name);
  for(const [query,artist] of [['宇多田ヒカル','宇多田光'],['Rainie Yang','杨丞琳'],['Grasshopper','草蜢'],
    ['Jane Zhang','张靓颖'],['許巍','许巍'],['Emma Stone','Emma Stone'],['Beethoven','贝多芬']]){
    const score=W.songSearch.artistQuery(query);
    const match=W.artists.filter(score).sort((a,b)=>score(b)-score(a))[0];
    assert.equal(match?.title,artist,query);
    assert(match.list.some(W.songSearch.compile(query).match),query);
  }
  assert.equal(W.cachedDrafts.revision,W.jpIndex.revision);
  assert.equal(W.cachedDrafts.count,3000);
  const entries=await D.index();
  const byFile=new Map(entries.map(r=>[r.filename,r]));
  const requests=[];
  global.fetch=async url=>{requests.push(url);throw Error('unexpected network access')};
  const record=byFile.get('童话_2');
  const abort=new AbortController();
  const loading=D.fetchScore(record,abort.signal);
  abort.abort();
  await assert.rejects(loading,{name:'AbortError'});
  await assert.rejects(D.fetchScore(record,abort.signal),{name:'AbortError'});
  const map=await D.offlineScores();
  assert.equal(map.size,W.cachedDrafts.count);
  for(const filename of map.keys()){
    const d=byFile.get(filename);
    assert(d&&d.grade<=1&&d.notes>=70&&d.notes<=750,filename);
    assert(D.hasOffline(filename),filename);
    assert((await D.fetchScore(d)).tracks.length,filename);
  }
  for(const title of ['海阔天空','童话','千千阙歌','如愿']){
    const row=(await W.finder.search(title)).find(r=>r.kind==='draft'&&r.title===title);
    assert(row&&D.hasOffline(row.draft.filename),title);
    assert.equal((await W.finder.load(row)).title,title);
  }
  for(const title of ['海阔天空','童话','三百六十五里路']){
    const versions=await D.editions('《 '+title+' 》');
    assert.deepEqual(versions,entries.filter(d=>d.title===title)
      .sort((a,b)=>a.grade-b.grade||b.notes-a.notes).slice(0,8));
    assert.equal(versions.length,new Set(versions.map(d=>d.filename)).size);
  }
  assert.equal((await D.editions('三百六十五里路')).length,8);
  assert.deepEqual(requests,[]);
  let injected=0;
  await D.fetchScore(record,undefined,{fetch:async()=>{injected++;return new Response(map.get(record.filename))}});
  assert.equal(injected,1);
  console.log({books:books.length,verified:map.size,requests:requests.length,
    titles:new Set([...map.keys()].map(k=>byFile.get(k).key)).size});
}
run().catch(e=>{console.error(e);process.exitCode=1});

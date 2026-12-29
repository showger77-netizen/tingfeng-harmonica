"""Open every installed reference through the app's loading path, fully offline."""
import json
import sys
from browser_lab import lab, OUT, ROOT
from catalog_manifest import verify_catalog

def read(name):
    return json.loads((OUT/name).read_text('utf8'))

with lab() as page:
    verify_catalog(page)
    requests=[]
    page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http:','https:')) else None)
    result=page.evaluate("""async()=>{
      const W=Wind, {titleKey}=W.finder;
      const summary=key=>W.library.reduce((a,s)=>{a[s[key]]=(a[s[key]]||0)+1;return a},{});
      const entries=await W.drafts.index(), cache=await W.drafts.offlineScores();
      const titles=new Set(W.library.map(s=>titleKey(s.name)));
      const check=async r=>{
        const score=await W.finder.load(r);
        if(!score.tracks.length)throw Error('No tracks for '+r.title);
        for(const t of score.tracks){
          const ns=W.parse(t.text,t.root,t.meter);
          if(!ns.some(n=>n.m!=null)||!W.timing.validate(t.timing,ns))throw Error('Invalid '+r.title);
        }
        titles.add(titleKey(r.title));
      };
      let midi=0,drafts=0;
      for(const [title,artist,mid,bpm,meter] of W.recordingIndex.tracks){
        if(!W.cachedTracks[mid])continue;
        await check({kind:'midi',title,artist,mid,bpm,meter});midi++;
      }
      for(const draft of entries){
        if(!cache.has(draft.filename))continue;
        await check({kind:'draft',draft,title:draft.title,artist:draft.artist});drafts++;
      }
      return {library:W.library.length,languages:summary('lang'),categories:summary('category'),
        artists:W.artists.length,featured:W.featured.map(s=>s.id),
        playlists:Object.fromEntries(W.collections.map(c=>[c.title,c.list.length])),
        midi,drafts,revision:W.cachedDrafts.revision,total:W.library.length+midi+drafts,
        distinctTitleKeys:titles.size,
        credits:W.library.map(({id,name,author,lang,category,edition,source})=>
          ({id,name,author,lang,category,edition,source}))};
    }""")
    assert result['featured']==read('wave-a-summary.json')['featured']
    assert (result['midi'],result['drafts'])==(1351,3000)
    assert result['revision']=='927def61f3dcae7cbeb54e7ca7777205e4b76fc4'
    result['cachedDraftBytes']=(ROOT/'assets/cached-drafts.js').stat().st_size
    old=read('wave-a-before.json')+read('wave-a-summary.json')['songs']
    prior={s['id'] for s in old}
    credits=result.pop('credits')
    assert prior<={s['id'] for s in credits}
    result['added']=[s['id'] for s in credits if s['id'] not in prior]
    assert len(result['added'])==result['library']-394
    page.click('#plazaTab')
    page.wait_for_function("document.querySelector('#countRough').textContent==='4351'")
    result['plaza']={}
    for button in page.locator('#roughCats [data-cat]').all():
        button.click()
        result['plaza'][button.inner_text()]=int(page.inner_text('#countRough'))
    assert len(result['plaza'])==6 and not requests, requests
    result['externalRequests']=len(requests)
    print({k:v for k,v in result.items() if k not in ('added','featured')})
    if 'trial' in sys.argv or 'pack' in sys.argv:
        assert result==read('wave-c-summary.json')
    else:
        for name,data in [('summary',result),('credits',credits)]:
            (OUT/('wave-c-'+name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')

"""Offline tempo attribution and import tests. Use 'all' to audit the pinned index."""
from browser_lab import lab, OUT, ROOT
from catalog_manifest import catalog
from collections import Counter
import base64
import gzip
import json
import sys
import zipfile

index = json.loads((ROOT/'assets/jianpu-index.js').read_text('utf8').split('window.Wind.jpIndex=')[1].strip('; \n'))
rows = json.loads(gzip.decompress(base64.b64decode(index['data'])))[1]
archive = zipfile.ZipFile(OUT/'jp-source.zip')
assert archive.comment.decode() == index['revision']

def raw(filename):
    return archive.read('jianpu-db-master/scores/'+filename+'.txt').decode('utf8')

def entry(row):
    filename = row[2] or row[0]
    return raw(filename), dict(filename=filename, title=row[0], artist=row[1], grade=row[4], ordinal=1)

cases = {'天空之城': ('related',118), '青花瓷': ('related',54), '晴天': ('related',69),
         '起风了': ('estimate',None), '小幸运_3': ('estimate',None), '七里香': ('estimate',None),
         'Catch_the_Moment': ('related',95), '前前前世': ('related',190),
         '今天_4': ('estimate',None), '光年之外': ('estimate',None),
         '在心里从此永远有个你_2': ('estimate',None),
         '爱情转移': ('related',104), '十年_2': ('related',62)}

check = """batch=>{
  const w=Wind, stats={entries:0,tracks:0,marks:{},examples:[],ratios:{},conflicts:0};
  for(const [src,entry] of batch){
    const score=w.drafts.read(src,entry);
    stats.entries++;
    for(const t of score.tracks){
      const notes=w.parse(t.text,t.root,t.meter),kind=t.timing?.[1];
      if(!w.timing.validate(t.timing,notes)||t.timing[0]!==t.bpm)throw Error('invalid map '+entry.filename);
      if(kind==='estimate'&&(!t.source.includes('速度待核')||!t.source.includes('短音密度')||
         !t.source.includes('修改 BPM')||t.bpm>72))throw Error('unverified '+entry.filename);
      if(kind==='related'&&!t.source.includes('同曲参考'))throw Error('attribution '+entry.filename);
      if(kind!=='estimate'&&kind!=='related')throw Error('unexpected type '+entry.filename);
      stats.marks[kind]=(stats.marks[kind]||0)+1;stats.tracks++;
    }
    const t=score.tracks[0];
    if(t.timing[1]==='related'){
      const matched=w.library.filter(s=>t.source.includes('与'+s.author+'的《'+s.name+'》'));
      if(matched.length!==1||score.author&&score.author!==matched[0].author)
        throw Error('ambiguous source '+entry.filename);
      const rate=w.timing.record(matched[0]);
      const [beats,seconds]=rate[2].at(-1);
      const [end,duration]=t.timing[2].at(-1);
      const ratio=t.source.includes('两倍')?2:t.source.includes('一半')?.5:1;
      if(Math.abs(duration-end*seconds/(beats*ratio))>1e-6)throw Error('incorrect clock '+entry.filename);
      stats.ratios[ratio]=(stats.ratios[ratio]||0)+1;
    }else if(t.source.includes('速度依据有冲突'))stats.conflicts++;
    stats.examples.push([entry.filename,t.bpm,t.timing[1],t.timing[2].at(-1)]);
  }
  return stats;
}"""

def validate_examples(p, cases, min_conflicts):
    examples = [entry(row) for row in rows if (row[2] or row[0]) in cases]
    result = p.evaluate(check,examples)
    assert result['entries'] == len(cases)
    for title, bpm, kind, end in result['examples']:
        expected, rate = cases[title]
        assert expected==kind and (rate is None or rate==bpm),(title,bpm,kind)
        if title=='今天_4':assert bpm<=61
        assert abs(end[0]*60/end[1]-bpm)<.501, (title,bpm,end)
    print('Original, half-notation, double-notation and unverified candidates',result,flush=True)
    assert result['conflicts']>=min_conflicts and set(result['ratios'])=={'1','0.5','2'}
    return result

with lab() as p:
    # The original expectations refer to retired excerpts. Exercise those
    # exact reference clocks with today's reader, separately from the live UI.
    old = p.context.browser.new_page()
    old.context.set_offline(True)
    old.goto((OUT/'before-full'/'听风口琴-单文件版.html').as_uri())
    old.wait_for_function('window.Wind?.ready')
    old.add_script_tag(content=(ROOT/'drafts.js').read_text('utf8'))
    assert old.evaluate('Object.keys(Wind.worldTiming).length')==1488
    validate_examples(old, cases, 3)
    assert set(p.evaluate('Object.keys(Wind.worldTiming)')) == {k for k in catalog() if k.startswith('song-')}
    # The film intro is 116 BPM. The full 起风了 now supplies a matching
    # reference, while the former 95 and 190 BPM excerpts are retired.
    cases = {**cases, '天空之城': ('related',116), '起风了': ('related',75),
             'Catch_the_Moment': ('estimate',None), '前前前世': ('estimate',None)}
    result = validate_examples(p, cases, 1)

    # Negative controls keep the title, pitch order or rhythm alone. None of
    # those should certify a tempo that doesn't have corroborating evidence.
    controlled = p.evaluate("""source=>{
      const run=(s)=>Wind.drafts.read(s).tracks[0];
      const [header,text]=source.split('%--');
      const mixed=run(header+'%--'+text.replace(/([qs])(?=[,#b'1-7])/g,v=>v==='q'?'s':'q'));
      const copiedName=run(source.replace('title=青花瓷','title=晴天'));
      const missing=run('title=青花瓷\\n%--\\n4/4 1 2 3 4 5 6 7 1');
      const wrongArtist=run('artist=另一位歌手\\n'+source);
      const constant=run(header+'%--'+text.replace(/[1-7]/g,'1').replace('1/1','4/4'));
      const dense=run('title=练习\\n%--\\n4/4 '+'d1 d2 d3 d4 '.repeat(16));
      const precise=run('tempo=71.75\\n'+source);
      const octave=run(header+'%--'+text.replace(/(?<!\\/)([1-7])(?=[. ]|$)/gm,"$1'"));
      return {unsafe:[mixed,copiedName,wrongArtist,missing,constant].map(t=>t.timing[1]),dense:dense.bpm,
        marked:precise.timing,octave:[octave.timing[1],octave.bpm]};
    }""", raw('青花瓷'))
    assert controlled['unsafe']==['estimate']*5,controlled
    assert controlled['octave']==['related',54] and controlled['dense']<65,controlled
    assert controlled['marked'][:2]==[72,'score']
    beats,sec=controlled['marked'][2][-1]
    assert abs(beats*60/sec-71.75)<1e-6
    print('False matches rejected, octave changes and header marks accepted.',flush=True)

    # Feed the same cached files to the ordinary import dialog. Check the
    # warning, the ability to edit BPM, and the clock after saving and reloading.
    for name in ['青花瓷','晴天','起风了','七里香']:
        kind,expected_bpm=cases[name]
        expected_end=next(row[-1] for row in result['examples'] if row[0]==name)
        p.click('#add');p.click('[data-tab="file"]')
        p.set_input_files('#file',dict(name=name+'.txt',mimeType='text/plain',buffer=raw(name).encode('utf8')))
        p.wait_for_function("src.value.length>0||importStatus.classList.contains('bad')")
        assert p.input_value('#src'),p.inner_text('#importStatus')
        label='同曲参考' if kind=='related' else '速度待核'
        assert label in p.inner_text('#importStatus') and label in p.inner_text('#reviewInfo')
        if kind=='estimate':p.fill('#speed','48')
        p.click('#save');p.wait_for_function("!importer.open&&Wind.app.song.user")
        p.reload();p.wait_for_function('Wind.ready')
        clock=p.evaluate("""()=>{
          const a=Wind.app;
          return [a.song.timing[1],a.song.bpm,a.player.plan.clock.total,a.player.plan.end];
        }""")
        assert clock[:2]==[kind,48 if kind=='estimate' else expected_bpm],clock
        assert abs(clock[3]-expected_end[0])<1e-6,clock
        expected_total=expected_end[0]*60/48 if kind=='estimate' else expected_end[1]
        assert abs(clock[2]-expected_total)<1e-6,clock
        assert label in p.inner_text('#meta')
        print('Saved and reopened',name,clock,flush=True)

    if 'all' in sys.argv:
        # Keep the original full-index coverage floor tied to its reference set.
        legacy_matches=0
        summary=Counter()
        marks=Counter()
        rates=Counter()
        ratios=Counter()
        conflicts=0
        titles=set()
        for start in range(0,len(rows),160):
            batch=[entry(r) for r in rows[start:start+160]]
            legacy_matches+=sum(old.evaluate(check,batch)['ratios'].values())
            block=p.evaluate(check,batch)
            summary.update({k:block[k] for k in ('entries','tracks')})
            marks.update(block['marks'])
            ratios.update(block['ratios'])
            conflicts+=block['conflicts']
            for row,(_,bpm,kind,_) in zip(rows[start:start+160],block['examples']):
                rates[kind]+=1
                if kind=='related':titles.add(row[0])
            if start%6400==0:print(start,'entries checked',flush=True)
        stats=dict(legacyMatches=legacy_matches,summary=summary,kinds=marks,firstTrack=rates,distinctMatchedTitles=len(titles),
                   firstTrackRatios=ratios,conflictingFirstTracks=conflicts)
        (OUT/'drafts-timing.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf8')
        print(stats)
        assert legacy_matches>=800
        # Current full editions supply 250 corroborated first-track clocks.
        assert summary['entries']==51987 and rates['related']==sum(ratios.values())>=250

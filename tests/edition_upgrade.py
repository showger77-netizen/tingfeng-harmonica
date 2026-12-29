"""Playlists, saved listening positions and exported copies of retired editions."""
import json
from browser_lab import lab,OUT
from catalog_migration import seed_and_reload, INIT_SEED_SCRIPT, load_storage
from world_additions import EDITIONS, DUPLICATES
from joined_sections import PAIRS
from verified_tempo import REVIEWED

def prior(filename, name):
    v=(OUT/filename).read_text(encoding='utf8').split('window.Wind.'+name+'=')[1].strip().rstrip(';')
    return json.loads(v)

old={s['id']:s for s in prior('prior-expansion-world.js','worldSongs')}
old_clock=prior('prior-expansion-world-timing.js','worldTiming')
with lab() as p:
    js=p.evaluate
    p.add_init_script(INIT_SEED_SCRIPT)
    active=js("Wind.library.filter(s=>s.id.startsWith('hook-')).map(s=>s.id)")
    assert len(active)==1488 and len(set(active))==1488
    gone=set(old)-set(active)
    assert gone=={'hook-'+x for x in (EDITIONS.keys()|DUPLICATES)}
    assert len(set(active)-set(old))==106+len(PAIRS)
    new=js("""()=>Object.fromEntries(Wind.library.filter(s=>s.id.startsWith('hook-'))
      .map(s=>[s.id,[s.src,s.root,s.meter,s.pickup,s.changes,Wind.timing.record(s)]]))""")
    previous_ids=set(old)&set(active)
    changed=set()
    for key in previous_ids:
        song=old[key]
        assert new[key][:-1]==[song[f]for f in ['src','root','meter','pickup','changes']],key
        if new[key][-1]!=old_clock[key]:changed.add(key[5:])
    assert changed<=REVIEWED.keys(),changed-REVIEWED.keys()
    print('Retained melodies, bars and harmony',len(previous_ids),'reviewed clock changes',len(changed))
    for suffix,(target,scale,start) in EDITIONS.items():
        key,to='hook-'+suffix,'hook-'+target
        saved=js('id=>Wind.olderEditions[id]', key)
        for field in ['src','root','meter','pickup','changes']:
            assert saved[field]==old[key][field],(key,field)
        assert saved['timing']==old_clock[key] and saved['target']==to
        assert abs(saved['scale']-scale)<1e-8 and saved['start']==start
        assert js('k=>Wind.catalogId(k)',key)==to
        # Real prior text/PNG data must retain its own notes, time and chords even
        # when the catalog's preferred score has a different meter or more bars.
        detail=js("""async id=>{
          const W=Wind,s=W.olderEditions[id],ns=W.arrange(W.parse(s.src,s.root,s.meter),0);
          const opts={...s,mode:'number',pref:'low',song:s};
          const text=W.textScore.write(s,ns,opts,true);
          const txt=W.textScore.read(text).tracks[0];
          const pic=await W.picture.read(await (await W.picture.prepare(s,ns,opts)).page(0));
          const imported={...pic,id:'u-archived',user:true};
          const f=(song)=>{
            const o={...opts,song},plan=W.sound.timeline(ns,o);
            const band=W.ensemble.arrange(ns,o,plan);
            return [W.timing.record(song),band.map(e=>[e.m,e.voice,e.beat,e.len])];
          };
          return [txt.reference,pic.reference,JSON.stringify(f(s))===JSON.stringify(f(imported)),
            ns.map(n=>[n.beat,n.len]),W.timing.base(s)];
        }""",key)
        assert detail[0:3]==[key,key,True],(key,detail[:3])
        notes,base=detail[3:]
        new_notes=js("id=>{const s=Wind.scoreReference(id); return Wind.parse(s.src,s.root,s.meter).map(n=>[n.beat,n.len])}",to)
        max_beat=sum(new_notes[-1])
        def check(pos,a=None,b=None):
            rec=dict(when=45,bpm=base*.75,tempoSet=True,shift=-1,repeat=False,pos=pos,a=a,b=b)
            data=dict(fav=[key,to],history={'2026-03-01':{'songs':[to,key],'seconds':374}},last=key,sessions={key:rec},mine=[])
            seed_and_reload(p,data)
            d=load_storage(js)
            assert d['last']==to and d['fav']==[to] and d['history']['2026-03-01']==dict(songs=[to],seconds=374)
            assert key not in d['sessions']
            st=d['sessions'][to]
            assert st['shift']==-1 and not st['repeat'] and st['tempoSet']
            assert abs(st['bpm']-new[to][-1][0]*.75)<1e-5
            wanted=start+scale*(pos+(0 if a is None else notes[a][0]))
            if a is not None:
                da=start+scale*notes[a][0]
                db=start+scale*sum(notes[b])
                assert abs(new_notes[st['a']][0]-da)<=min(abs(n[0]-da) for n in new_notes)+1e-6
                assert abs(sum(new_notes[st['b']])-db)<=min(abs(sum(n)-db) for n in new_notes)+1e-6
                wanted-=new_notes[st['a']][0]
            else:assert st['a']==st['b']==None
            assert abs(st['pos']-min(max_beat,wanted))<.001,(key,st,wanted)
            assert abs(js('Wind.app.player.beat')-st['pos'])<.001
            p.reload()
            p.wait_for_function('Wind.ready')
            assert abs(js('Wind.app.player.beat')-st['pos'])<.001
        check(2.125)
        check(.75,1,8)
        check(sum(notes[-1])-.01)
        results=js("""key=>{
          const W=Wind,from=W.olderEditions[key],to=W.scoreReference(from.target);
          const saved=Object.freeze({when:123,calibration:{matches:32,bpm:98,span:26},bpm:49,tempoSet:true});
          const run=v=>W.convertEditionSession(v,from,to,from.scale,from.start);
          return [run(saved),run({...saved,calibration:{bpm:20,matches:3,span:2},tempoSet:false}),
            run({a:-2,b:99999,bpm:240,tempoSet:true,pos:-1}),run({calibration:{bpm:200,matches:28,span:17},tempoSet:false})];
        }""",key)
        assert results[0]['when']==123 and abs(results[0]['calibration']['bpm']-98*scale)<.006
        assert abs(results[0]['bpm']-49*scale)<.006
        assert 'calibration' not in results[1] and results[1]['bpm']==new[to][-1][0]
        assert results[2]['a']==results[2]['b']==None and results[2]['bpm']==new[to][-1][0]
        if scale*200>240:assert 'calibration' not in results[3]
        print('Restored',old[key]['name'],'to',to,'beat =',start,'+',scale,'* oldBeat',flush=True)

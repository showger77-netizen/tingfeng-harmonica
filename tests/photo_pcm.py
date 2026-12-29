"""Measure the same three local photo-score practice takes with both decoders."""
import json, sys
from browser_lab import lab, OUT, ROOT
from ag_holdout import match_onsets, levenshtein

def evaluate(p,key,src):
    p.evaluate("""() => {
      const file=document.createElement('input');
      file.type='file';file.id='testPCM';file.hidden=true;
      document.body.appendChild(file);
    }""")
    p.set_input_files('#testPCM',{'name':'take.wav','mimeType':'audio/wav','buffer':src.read_bytes()})
    data=p.evaluate("""async key=>{
      const W=Wind,input=document.getElementById('testPCM');
      const pcm=await W.audio.decode(input.files[0]);input.remove();
      const heard=await W.audio.extract(pcm,{mode:'mix'});
      W.app.selectSong(key);
      const plan=W.app.player.plan,pre=-plan.clock.at(-plan.intro.beats);
      const truth=plan.sequence.filter(s=>s.n.m!=null&&!s.continued)
        .map(s=>({m:s.n.m,start:pre+(s.playTime??s.time)}));
      const match=await W.melodySearch.find(heard.map(s=>({time:s.start,m:s.m})));
      return {truth,heard,duration:pcm.length/22050,expected:pre+plan.clock.total+.8,
        bpm:match?.bpm,reference:match?.id};
    }""",key)
    assert abs(data['duration']-data['expected'])<.002,(key,data['duration'],data['expected'])
    a,b=data['truth'],data['heard']
    return dict(id=key,true=len(a),detected=len(b),onsets50=match_onsets(a,b),onsets100=match_onsets(a,b,.1),
                edits=levenshtein([s['m'] for s in a],[s['m'] for s in b]),
                flagged=sum(bool(n.get('checkBacking')) for n in b),
                matched=data.get('reference'),tempo=data.get('bpm'))

with lab() as p:
    folder=OUT/'before-ag59'
    if not (folder/'天空之城-合奏.wav').exists() or 'latest' in sys.argv:
        folder=ROOT/'output'/'audio'
    rows=[]
    for key,title in [('sky','天空之城'),('always','永远常在'),('free','Free Loop')]:
        rows.append(evaluate(p,key,folder/(title+'-合奏.wav')))
        print(rows[-1],flush=True)
    totals={k:sum(r[k] for r in rows) for k in ('true','detected','onsets50','onsets100','edits')}
    print(totals)
    suffix='-old' if 'old' in sys.argv else '-latest' if 'latest' in sys.argv else ''
    (OUT/('photo-pcm'+suffix+'.json')).write_text(
        json.dumps(dict(totals=totals,rows=rows),indent=2),'utf8')
    if 'old' not in sys.argv:
        assert all(r['matched']==r['id'] for r in rows)
        assert totals['onsets50']>=.98*totals['true'] and totals['edits']<=.06*totals['true']

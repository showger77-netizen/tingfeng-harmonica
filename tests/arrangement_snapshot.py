"""Record or compare full 1x arrangements in the browser, independently of the audio renderer."""
from browser_lab import lab, OUT
import json,sys
measure = """async offset=>{
  const W=Wind,rows={};
  const encoder=new TextEncoder();
  const hash=async x=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(JSON.stringify(x)))),v=>v.toString(16).padStart(2,'0')).join('');
  for(const s of W.library.slice(offset,offset+60)){
    const ns=W.arrange(W.parse(s.src,s.root,s.meter),0), p=new W.sound.Player();
    p.set(ns,{song:s,bpm:s.bpm,root:s.root,shift:0,meter:s.meter,pickup:s.pickup,repeat:s.repeat,gentle:s.id==='sky'});
    const {plan,part}=p;
    const notes=plan.sequence.map(e=>[e.n.m,e.time,e.seconds,e.beat,e.len,e.continued]);
    const band=part.map(e=>[e.voice,e.m,e.beat,e.len,e.v]);
    const others=band.filter(e=>!['drums','guitar'].includes(e[0]));
    rows[s.id]=[await hash([notes,plan.clock.points,plan.intro]),await hash(others),await hash(band),band.length];
  }
  return rows
}"""
data={}
with lab() as p:
    N=p.evaluate('Wind.library.length')
    for i in range(0,N,60):
        data.update(p.evaluate(measure,i))
    assert N==len(data)==2450
base=OUT/'arrangement-prior.json'
print('1x pieces',len(data),'events',sum(r[-1] for r in data.values()))
if 'before' in sys.argv:
    base.write_text(json.dumps(data),'utf8')
else:
    (OUT/'arrangement-current.json').write_text(json.dumps(data),'utf8')
    prior=json.loads(base.read_text('utf8'))
    assert data.keys()==prior.keys()
    affected={k for k in data if data[k]!=prior[k]}
    for k in affected:
        assert prior[k][:2]==data[k][:2],(k,data[k],prior[k])
    wanted={r['id'] for r in json.loads((OUT/'fast-triple.json').read_text('utf8'))}
    assert affected==wanted, (affected-wanted,wanted-affected)
    print('Timing, introductions, melody and all other voices unchanged. Guitar/percussion changes:',sorted(affected))

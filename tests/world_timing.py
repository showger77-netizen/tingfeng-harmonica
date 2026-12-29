"""Verify all song-* foreign-song clocks in Node against tests/results/world-audit.json."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'tests' / 'results'


def rendered():
    code = r"""
    global.window=global;
    const assert=require('node:assert/strict');
    for(const k of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook',
      'assets/world','assets/editions','collections','assets/pop-timing','assets/world-timing','timing','playback'])
      require('./'+k+'.js');
    const W=Wind,T=W.timing,out={};
    for(const s of W.library.filter(s=>s.id.startsWith('song-'))){
      const notes=W.arrange(W.parse(s.src,s.root,s.meter),0);
      const data=T.record(s),check=(a,b)=>assert.ok(Math.abs(a-b)<1e-6,s.id+': '+a+' vs '+b);
      assert.ok(T.validate(data,notes),s.id);
      assert.equal(data[0],s.bpm,s.id);assert.equal(data[1],T.info(s).type,s.id);
      const o={song:s,bpm:s.bpm,meter:s.meter,pickup:s.pickup};
      const p=W.sound.timeline(notes,o),c=p.clock;
      check(c.total,data[2].at(-1)[1]);check(c.end,p.end);check(c.at(-2),-2*c.lead);
      const half=W.sound.timeline(notes,{...o,bpm:s.bpm*.5}).clock;
      const a=Math.floor(notes.length*.17),b=Math.floor(notes.length*.71);
      const segment=W.sound.timeline(notes,{...o,a,b});
      const origin=c.at(notes[a].beat);
      const row={bpm:s.bpm,source:data[1],total:c.total,end:p.end,attacks:[],points:c.points};
      let prev=-1,prevPlay=-1;
      const solo=p.sequence.filter(x=>x.n.m!=null&&!x.continued);
      for(const [j,x] of solo.entries()){
        const pt=x.playTime??x.time,ps=x.playSeconds??x.seconds;
        const limit=solo[j+1]?(solo[j+1].playTime??solo[j+1].time):c.total;
        assert.ok(pt>prevPlay&&pt+ps<=limit+1e-6,s.id);
        prevPlay=pt;
      }
      for(const n of p.sequence){
        const pt=n.playTime??n.time,ps=n.playSeconds??n.seconds;
        assert.ok(n.time>prev&&n.seconds>0&&Number.isFinite(pt+ps)&&ps>0,s.id);
        check(c.beat(n.time),n.beat);check(c.at(n.beat+n.dur)-n.time,n.seconds);
        check(n.time*2,half.at(n.beat));
        if(n.n.m!=null&&!n.continued)row.attacks.push([n.beat,n.n.m,n.time]);
        if(n.i>=a&&n.i<=b)check(segment.sequence[n.i-a].time,n.time-origin);
        prev=n.time;
      }
      check(segment.clock.total,c.at(notes[b].beat+notes[b].len)-origin);
      check(half.total,c.total*2);
      out[s.id]=row;
    }
    process.stdout.write(JSON.stringify(out));
    """
    return json.loads(subprocess.check_output(['node', '-e', code], cwd=ROOT))


def audit():
    expected_list = json.loads((RESULTS / 'world-list.json').read_text('utf8'))
    audit_map = json.loads((RESULTS / 'world-audit.json').read_text('utf8'))
    out = rendered()

    expected_ids = {item['id'] for item in expected_list}
    assert set(out.keys()) == expected_ids == set(audit_map.keys()), (
        f'song-* mismatch: list={expected_ids ^ out.keys()}, audit={set(audit_map.keys()) ^ out.keys()}'
    )
    assert len(out) >= 59

    variable_count = 0
    for sid, meta in audit_map.items():
        r = out[sid]
        assert r['bpm'] == meta['bpm'], (sid, r['bpm'], meta['bpm'])
        assert r['source'] == meta['kind'], (sid, r['source'], meta['kind'])
        assert len(r['attacks']) == meta['attacks'], (sid, len(r['attacks']), meta['attacks'])
        assert abs(r['total'] - meta['seconds']) < 0.01, (sid, r['total'], meta['seconds'])
        if len(r['points']) > 2:
            variable_count += 1

    assert variable_count >= 7, f'Expected >=7 variable-tempo section songs, got {variable_count}'
    print(f'world_timing OK ({len(out)} song-* tracks, {variable_count} variable-tempo)')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    audit()

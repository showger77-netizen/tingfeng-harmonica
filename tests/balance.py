"""Render individual channels plus the default mix at the first beat and in rests."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,sys,math
sys.stdout.reconfigure(encoding='utf8')
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright()as api:
    exe=next((x for x in [r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',api.chromium.executable_path]if Path(x).is_file()),None)
    b=api.chromium.launch(headless=True,executable_path=exe)
    p=b.new_page();errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    p.context.set_offline(True)
    p.goto((ROOT/('听风口琴-单文件版.html' if 'pack' in sys.argv else 'index.html')).as_uri());p.wait_for_function('Wind.ready')
    data=p.evaluate("""async ([all,featured])=>{
      const w=Wind,player=w.app.player,examples=[];
      const ids=['sky','always','free','jay-daoxiang','jay-qinghuaci','song-qinghuaci','pop-516','pop-279','pop-761','book-mary','pop-330',
        'song-love-story','song-let-it-be','song-lemon','song-zenzenzense','grace','book-row','farewell','silent'];
      const catalog=featured?w.featured:w.library.filter((s,i)=>ids.includes(s.id)||['Love Story','Let It Be','夜曲'].includes(s.name)||all&&i%23===0);
      for(const song of catalog){
        w.app.selectSong(song.id,false);
        const p=player;
        const record={id:song.id,name:song.name,lead:p.opts.lead,back:p.opts.backing,seconds:p.plan.clock.total};
        const dB=x=>+(10*Math.log10(Math.max(x,1e-12))).toFixed(2);
        for(const mode of ['lead','back','mix']){
          const opts={...p.opts,includeIntro:false,lead:mode==='back'?0:p.opts.lead,backing:mode==='lead'?0:p.opts.backing,volume:w.app.prefs.volume};
          const buf=await w.bounce.render(p.plan,p.part,opts,12);
          let sum=0,peak=0,early=0,mono=0,lowest=1;
          const a=buf.getChannelData(0),b=buf.getChannelData(1);
          for(let k=0;k<a.length;k+=12000){
            let frame=0;
            for(let j=k;j<Math.min(k+12000,a.length);j++){
              const power=(a[j]*a[j]+b[j]*b[j])*.5;
              frame+=power;sum+=power;mono+=((a[j]+b[j])*.5)**2;
              peak=Math.max(peak,Math.abs(a[j]),Math.abs(b[j]));
              if(j<12000)early+=power;
            }
            if(k+12000<a.length)lowest=Math.min(lowest,frame/12000);
          }
          record[mode+'Db']=dB(sum/a.length);record[mode+'Peak']=+peak.toFixed(3);
          record[mode+'First']=dB(early/12000);record[mode+'Mono']=dB(mono/a.length);
          record[mode+'Low']=dB(lowest);
        }
        record.diff=+(record.backDb-record.leadDb).toFixed(2);
        examples.push(record);
      }
      return {examples,banks:w.instruments.status()};
    }""",['wide' in sys.argv,'featured' in sys.argv])
    b.close()
    (ROOT/'tests/results'/('featured-balance.json' if 'featured' in sys.argv else 'balance.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    assert not errors,errors
    print('banks',data['banks'],len(data['examples']))
    assert data['banks']['ok']
    print('id, name, melody, band, difference, band first .5s, band low, mono, mix peak')
    for r in data['examples']:
        print(*[r[k] for k in ['id','name','leadDb','backDb','diff','backFirst','backLow','backMono','mixPeak']])
    if 'check' in sys.argv:
        if 'featured' in sys.argv:assert len(data['examples'])==36
        for r in data['examples']:
            assert r['backFirst']>-47 and r['backLow']>-53 and r['mixPeak']<.89 and r['backMono']>-48,r
            if r['id'] in ['sky','always','free','jay-qinghuaci','song-qinghuaci','pop-516','pop-279','pop-761','book-mary']:
                assert -12<=r['diff']<=-5,r

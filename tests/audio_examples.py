"""Create the public samples using exactly the audio downloads in the web app."""
import io,json,sys,wave
import numpy as np
from browser_lab import lab,ROOT,OUT
out=ROOT/'output'/'audio'
out.mkdir(exist_ok=True,parents=True)
report={}
sections='sections' in sys.argv
bpms=({'song-haojiubujian':72,'pop-330':79,'song-bluebird':152,'song-love-story':119,'song-fukua':62}
      if sections else {'sky':116,'always':126,'free':151})
if 'sky' in sys.argv:bpms={'sky':116}
with lab(1366,850) as p:
    for song in bpms:
        p.evaluate('id=>Wind.app.selectSong(id)',song)
        data=p.evaluate("""()=>{
          const a=Wind.app,plan=a.player.plan;
          return {name:a.song.name,bpm:a.session.bpm,length:plan.clock.total,intro:-plan.clock.at(-plan.intro.beats),
            prefs:[a.prefs.lead,a.prefs.backing,a.prefs.volume,a.prefs.expressive,a.prefs.sound]};
        }""")
        assert data['prefs']==[88,55,62,True,'reed']
        assert data['bpm']==bpms[song]
        assert data['intro']>0
        p.click('#output')
        for mode in (['saveAudio','saveBacking'] if song=='sky' else ['saveAudio']):
            path=out/(data['name']+('-合奏.wav' if mode=='saveAudio' else '-伴奏.wav'))
            with p.expect_download(timeout=120000) as dl:p.click('#'+mode)
            audio=dl.value.path().read_bytes()
            with wave.open(io.BytesIO(audio)) as f:
                rate=f.getframerate()
                assert (f.getnchannels(),f.getsampwidth(),rate)==(2,2,24000)
                dur=f.getnframes()/rate
                assert abs(data['intro']+data['length']+.8-dur)<.00005
                samples=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').reshape(-1,2).astype('float64')/32768
            db=lambda x:round(10*np.log10(np.mean(x*x)+1e-15),3)
            entry={**data,'duration':dur,'level':db(samples),'introLevel':db(samples[:round(rate*data['intro'])]),'peak':float(abs(samples).max())}
            assert -43<entry['level']<-9 and -48<entry['introLevel']<-10
            assert .06<entry['peak']<.95 and db(samples[:,0]-samples[:,1])>-55
            if song=='sky':
                mid=samples[round((data['intro']+97*60/data['bpm'])*rate):round((data['intro']+99.8*60/data['bpm'])*rate)]
                entry['interlude']=db(mid)
                assert -46<entry['interlude']<-12
            report[path.name]=entry
            path.write_bytes(audio)
            print(path.name,entry,flush=True)
        p.keyboard.press('Escape')
(OUT/('sky-audio-examples.json' if 'sky' in sys.argv else 'section-audio-examples.json' if sections else 'audio-examples.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')

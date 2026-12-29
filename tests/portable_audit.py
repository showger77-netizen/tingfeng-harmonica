"""Compare the actual offline bundle against the sources after decoding data."""
from catalog_manifest import verify_catalog
from pathlib import Path
from statistics import median
from playwright.sync_api import sync_playwright
import sys, json, hashlib

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tests/results'
PACK=ROOT/'听风口琴-单文件版.html'
if 'trial' in sys.argv:PACK=OUT/'package-trial.html'
sys.stdout.reconfigure(encoding='utf8')
measure="""async()=>{
  const W=Wind, enc=new TextEncoder(), d={};
  const hash=async buf=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buf)),v=>v.toString(16).padStart(2,'0')).join('');
  const digest=async(key,x)=>{if(!x)throw Error(key);d[key]=await hash(enc.encode(JSON.stringify(x)))};
  await digest('catalog',W.library);
  await digest('timing',W.library.map(W.timing.record));
  for(const k of ['pianoParts','chordTypes','jpIndex','recordingIndex','cachedTracks','cachedDrafts'])await digest(k,W[k]);
  for(const k of ['voiceTiming','worldVoiceTiming','replacements','formerLengths'])if(W[k])await digest(k,W[k]);
  for(const k of Object.keys(W))if(/chord|velocity|bridge|interlude|phrase|parts/i.test(k)&&typeof W[k]==='object')await digest(k,W[k]);
  if(W.getPitchKit)await W.getPitchKit();
  await digest('recognizer',window.pitchKit);
  const pcms={};
  for(const [group,store]of Object.entries(W.instruments.banks)){
    for(const [k,x] of store){
      const samples=[];
      for(let i=0;i<x.buf.numberOfChannels;i++)samples.push(await hash(x.buf.getChannelData(i)));
      pcms[group+'-'+k]=[x.level,x.loopStart,x.loopEnd,x.cents,x.buf.sampleRate,samples];
    }
  }
  await digest('pcm',pcms);
  return {songs:W.library.length,samples:Object.keys(pcms).length,d}
}"""
times="""()=>{
  const n=performance.getEntriesByType('navigation')[0], v=performance.getEntriesByType('paint');
  const q=document.getElementById('query'), dt=[];
  for(const word of ['周杰伦','Taylor Swift','Lemon','']){
    const s=performance.now();q.value=word;q.dispatchEvent(new Event('input'));
    dt.push(Math.round(performance.now()-s));
  }
  return {ready:Math.round(window.windLoaded||n.loadEventEnd),init:Math.round(performance.getEntriesByName('wind-ready')[0]?.startTime||0),paint:Math.round(v.find(e=>e.name==='first-contentful-paint')?.startTime||0),firstSearch:dt[0],otherSearch:dt.slice(1)};
}"""
def check(browser):
    errors=[]
    page=browser.new_page()
    page.context.set_offline(True)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script("""window.addEventListener('DOMContentLoaded',()=>{
      const ready=()=>{if(window.Wind?.ready)window.windLoaded=performance.now();else requestAnimationFrame(ready)};
      ready()
    })""")
    page.goto((ROOT/'index.html').as_uri())
    page.wait_for_function('window.Wind?.ready')
    page.add_script_tag(path=ROOT/'assets/pitch-kit.js')
    original=page.evaluate(measure)
    readings=[]
    for i in range(4):
        page.goto(PACK.as_uri())
        page.wait_for_function('window.windLoaded')
        page.wait_for_timeout(120)
        readings.append(page.evaluate(times))
        if i==0:
            result=page.evaluate(measure)
            assert result==original,[k for k,v in original['d'].items() if v!=result['d'].get(k)]
            assert result['songs']==verify_catalog(page) and result['samples']==73
    assert not errors,errors
    return dict(bytes=PACK.stat().st_size,sha256=hashlib.sha256(PACK.read_bytes()).hexdigest(),
            **original,medianMs={k:median(x[k] for x in readings) for k in ('init','ready','paint','firstSearch')},trials=readings)
with sync_playwright() as api:
    exe=next((x for x in [r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',api.chromium.executable_path] if Path(x).is_file()),None)
    browser=api.chromium.launch(headless=True,executable_path=exe)
    result=check(browser)
    browser.close()
    file='portable-audit'+('-trial' if 'trial' in sys.argv else '-before' if 'before' in sys.argv else '')+'.json'
    (OUT/file).write_text(json.dumps(result,indent=2),encoding='utf8')
    print(file,result['bytes'],result['medianMs'],result['d'].keys(),result['trials'])

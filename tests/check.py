"""Local browser integration suite. Run with python tests/check.py [mode]."""
from __future__ import annotations
from pathlib import Path
import sys, os, json, re, math, struct, wave
from playwright.sync_api import sync_playwright
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "results"
OUT.mkdir(exist_ok=True)
SAMPLES = Path(os.environ.get("WIND_SAMPLES", r"D:\xwechat_files\wxid_ghts2s7h4czm22_b187\temp\RWTemp\2026-12\9e20f478899dc29eb19741386f9343c8"))
JPG = [SAMPLES / (name + ".jpg") for name in ['642218d36d64efc44f0799405e3f21b1','9bef7fe7f22985a0e5f5573dfabdf89d','691bcb3273a34f573cdbbbeb066861b6']]
mode = sys.argv[1] if len(sys.argv)>1 else "all"
def run(page):
    if mode == "env":
        print(page.title(), [p.exists() for p in JPG],list(d.name for d in (ROOT/'assets').glob('*')))
        return
    if mode in ('dsp',):
        for lib in ['core.js','audio.js','assets/pitch-kit.js']:
            page.add_script_tag(path=ROOT/lib)
        print(page.evaluate("""async ()=>{
            const out=[]
            for(const mode of ['solo','mix','high']){
                const t=performance.now()
                const notes=[60,62,64,65,67,69,70,72]
                const a=Float32Array.from({length:22050*4},(_,i)=>{
                    let j=Math.floor(i/11025),s=i%11025/22050,v=Math.min(1,80*s,Math.max(0,(.47-s)*22))
                    const tone=(m,t)=>Math.sin(t*2*Math.PI*440*2**((m-69)/12))
                    return v*(tone(notes[j],s)*.5+tone(notes[j]+12,s)*.09+(mode==='high'?.13*tone(j<4?48:53,s)+.1*tone(55,s):0))
                })
                let r=await Wind.audio.transcribe(a,{mode})
                out.push([mode,Math.round(performance.now()-t),r.bpm,r.text,r.notes.map(n=>n.m)])
            }
            return out
        }"""))
        return
    if mode in ('raw','notes','rawstaff','synth'):
        page.set_content('<input type="file" id="imageFile"><canvas></canvas>')
        for lib in ['core.js','library.js','vision.js']:
            page.add_script_tag(path=ROOT/lib)
        for n,pic in enumerate(JPG):
            page.set_input_files('#imageFile',pic)
            res=page.evaluate("""async mode=>{
                const b=await createImageBitmap(document.querySelector('input').files[0])
                const c=document.querySelector('canvas'),g=c.getContext('2d',{willReadFrequently:true})
                c.width=b.width;c.height=b.height;g.drawImage(b,0,0)
                return Wind.vision.analyze(g.getImageData(0,0,b.width,b.height),{mode:mode==='rawstaff'?'staff':'auto',debug:true})
            }""",mode)
            (OUT/f"{mode}{n}.json").write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding="utf-8")
            print(n,len(res.get('staves',[])),res.get('key'),res.get('meter'),res.get('base'),res.get('cut'),res.get('error'))
            if mode=='rawstaff':
                page.set_input_files('#imageFile',pic)
                diff=page.evaluate("""async r=>{
                    const c=document.querySelector('canvas'),g=c.getContext('2d',{willReadFrequently:true})
                    let num=Wind.vision.analyze(g.getImageData(0,0,c.width,c.height),{})
                    const errors={missing:[],false:[],wrong:[],count:0,timing:0,bars:0}
                    num.rows.forEach((row,i)=>{
                      const heads=r.rows[i], target=row.filter(b=>b.c!=='-')
                      for(const b of target){
                        errors.count++
                        let x=heads.find(n=>Math.abs(b.x-n.x)<7)
                        if(!x){errors.missing.push([i,b.x,b.token]);continue}
                        let expect=Wind.parse(b.token,60+num.key+num.base*12)[0].m
                        let actual=Wind.parse(x.token,60+r.key)[0].m
                        if(expect!==actual)errors.wrong.push([i,b.x,b.token,x.token])
                        let len=Wind.parse(b.token)[0].len
                        if(x.len!==len&&x.len<2)errors.timing++
                      }
                      for(const n of heads)if(!target.some(b=>Math.abs(b.x-n.x)<7)) errors.false.push([i,n.x,n.token,Math.round(n.q*100)])
                    })
                    return errors
                }""",res)
                print(diff)
                print(res['text'].splitlines()[0])
                continue
            if mode!='notes':print(res.get('text',''))
            print(page.evaluate("""([i,r])=>{
                const s=Wind.library[[2,1,0][i]]
                try {
                const tokens=x=>Wind.parse(x,s.root,s.meter).map(n=>Wind.asToken(n)+(n.bar?'|':''))
                const expected=tokens(s.original||s.src)
                const actual=tokens(r.text)
                let dif=expected.flatMap((t,j)=>t===actual[j]?[]:[[j,t,actual[j]]])
                return [expected.length,actual.length,dif.length,dif.slice(0,14)]}catch(e){return e.message}
            }""",[n,res]))
            if mode=='notes':
                print(res.get('diagnostics',''))
        return
    page.wait_for_function("window.Wind && Wind.ready", timeout=8000)
    page.evaluate("document.fonts.ready")
    if mode in ('clock','sky','previewaudio','follow','music','global','picks','draft','draftall','online','play','import','mobile','life','verify','mic','pack','perf','render'):
        from flows import flows
        flows(page,mode,shot)
        return
    if mode in ('all','catalog'):
        print(page.evaluate("""()=>{
            const W=Wind, stat={total:W.library.length,hooks:0,songs:0,notes:0,rests:0,easy:0,noKey:0,profileMismatch:[],syntax:[],beats:[],out:[],other:[]}
            for (const s of W.library){
              try{
               if(s.id.startsWith('hook-'))stat.hooks++
               let a=W.parse(s.src,s.root,s.meter), f=W.arrange(a,0);
               if(s.category!=='练习')stat.songs++
               stat.notes+=a.length
               stat.rests+=a.filter(n=>n.m===null).length
               let profile=W.profile(s)
               stat.easy+=+(profile.level==='入门')
               stat.noKey+=+(profile.presses===0)
               if(profile.presses!==f.filter(n=>n.f?.p&&!n.hold).length)stat.profileMismatch.push(s.name)
               if(W.report(a,s.meter).length)stat.beats.push(s.name)
               if(f.some(n=>n.m!==null&&!n.f))stat.out.push(s.name)
               const round=W.parse(W.serialize(a),s.root,s.meter)
               if(round.length!==a.length||a.some((n,j)=>n.m!==round[j].m||Math.abs(n.len-round[j].len)>.0001))stat.other.push(s.name)
              }catch(e){stat.syntax.push([s.name,e.message])}
            }
            return stat
        }"""))
        if mode=='catalog':
            shot(page,'desktop')
            for query in ['晴天','七里香','pugongyingdeyueding','周杰伦']:
                page.fill('#query',query)
                page.locator('.song').first.click()
                page.wait_for_timeout(150)
                print(query,page.title(),page.locator('#total').inner_text(),page.locator('#meta').inner_text(),page.locator('.cell').count())
            page.fill('#query','晴天')
            page.locator('.song').first.click()
            shot(page,'qing')
            page.fill('#query','')
            page.click('[data-filter="all"]')
            page.select_option('#level','无按键')
            print('no key',page.locator('#total').inner_text())
            page.locator('.song').first.click()
            page.set_viewport_size({'width':390,'height':844})
            shot(page,'phone')
            return
    if mode in ("all","vision","staff","image"):
        for n, pic in enumerate(JPG):
            if not pic.exists():
                print("Missing fixture",n)
                continue
            page.set_input_files('#imageFile',pic)
            page.wait_for_function("window.Wind.lastImage != null && !Wind.scanning",timeout=25000)
            res=page.evaluate("Wind.lastImage")
            (OUT/f"image{n}.json").write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding="utf-8")
            print(n,res.get('mode'), res.get('key'), res.get('meter'), res.get('base'), res.get('error'))
            print(res.get('text',''))
            if mode=="image":
                print(page.locator('#name').input_value(),page.locator('#err').inner_text())
            if mode == "image":
                shot(page,'import_img'+str(n))
            page.evaluate("Wind.lastImage=null")
    if mode in ("all","ui","preview"):
        shot(page,'desktop')
        page.set_viewport_size({"width":390,"height":844})
        page.wait_for_timeout(400)
        shot(page,'phone')

def shot(page,name):
    page.wait_for_timeout(240)
    print(name,page.evaluate('({width:innerWidth,layout:document.body.scrollWidth,height:document.body.scrollHeight})'))
    page.screenshot(path=str(OUT/f"{name}.png"), animations="disabled")
    
with sync_playwright() as p:
    exe = next((x for x in [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",p.chromium.executable_path] if Path(x).is_file()),None)
    flags=[]
    if mode=='mic':
        wav=OUT/'fake-mic.wav'
        with wave.open(str(wav),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000)
            for freq in [440,493.8833,523.2511,493.8833,523.2511]:
                vals=[int(13000*math.sin(math.tau*freq*i/48000)) if i<37000 else 0 for i in range(42000)]
                f.writeframes(struct.pack('<42000h',*vals))
        flags=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+str(wav)]
    browser=p.chromium.launch(headless=True,executable_path=exe,args=flags)
    page=browser.new_page(viewport={"width":1440,"height":960},locale="zh-CN")
    errors=[]
    def log(err):
        print("PAGE ERROR",err)
        errors.append(err)
    page.on("pageerror",log)
    page.on("console",lambda msg:print("CONSOLE",msg.text[:300]) if msg.type in ('error','warning') else None)
    page.on("requestfailed",lambda req:print("Failed",req.url[:100],req.failure))
    if 'pack' in sys.argv[1:]:
        page.context.set_offline(True)
        page.goto((ROOT/'听风口琴-单文件版.html').as_uri())
    else:
        page.goto((ROOT/"index.html").as_uri())
    run(page)
    browser.close()
    assert not errors, errors

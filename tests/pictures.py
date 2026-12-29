"""Download actual charts, check PNG CRCs, import into the UI and verify every event."""
from browser_lab import ROOT,OUT,lab
import json,sys,zlib,struct
SAMPLES=ROOT/'output/images'
SAMPLES.mkdir(exist_ok=True,parents=True)
def png(path):
    b=path.read_bytes()
    assert b[:8]==b'\x89PNG\r\n\x1a\n'
    i=8;data=None
    while i<len(b):
        size=int.from_bytes(b[i:i+4],'big')
        k=b[i+4:i+8];raw=b[i+8:i+8+size]
        assert zlib.crc32(k+raw)==int.from_bytes(b[i+size+8:i+size+12],'big')
        if k==b'iTXt' and raw.startswith(b'Wind12\0'):
            data=json.loads(raw[11:])
        i+=12+size
    assert k==b'IEND' and data
    return data,struct.unpack('>II',b[16:24])

snapshot="""()=>{
  const w=Wind,a=w.app,p=a.player;
  return {name:a.song.name,author:a.song.author,bpm:a.session.bpm,meter:a.song.meter,
   beats:p.plan.end,clock:p.plan.clock.points,attacks:p.plan.sequence.filter(s=>s.n.m!==null&&!s.continued).map(s=>s.emphasis.raw||null),
   events:a.notes.map(n=>[n.m,+n.len.toFixed(5),n.measure,n.hold||false,n.tie,n.f?.h,n.f?.d,n.f?.p]),
   part:p.part.map(e=>[e.voice||'piano',e.m,+e.len.toFixed(4),+e.beat.toFixed(4)])}
}"""
phone='phone' in sys.argv
with lab(width=320 if phone else 1366,height=714 if phone else 850) as p:
    js=p.evaluate
    cases=[('sky','all',0),('free','number',0),('always','all',0),('chromatic','staff',0),('sakura','tab',2)]
    cases.append((js("Wind.library.find(s=>Wind.interludes[s.id]?.[2]&&s.src.length>1400).id"),'all',-1))
    cases.extend([('pop-412','number',0),('jay-fanfangxiangdezhong','all',0),
                  ('hook-Rzoj-EEwxDe','all',20)])
    if phone:cases=[cases[0],cases[1],('always','staff',0),('hook-Rzoj-EEwxDe','tab',20),cases[5]]
    if 'pack' in sys.argv:cases=cases[:1]
    for j,(id,mode,shift) in enumerate(cases):
        js("x=>Wind.app.selectSong(x)",id)
        p.select_option('#mode',mode)
        if shift:
            p.click('#transpose');js("x=>{semi.value=x;semi.dispatchEvent(new Event('input'))}",shift);p.click('#pitchDone')
        old=js(snapshot)
        p.click('#output')
        if j==0:p.screenshot(path=OUT/('export-png-phone.png' if phone else 'export-png.png'))
        if phone:assert js("panel.scrollWidth<=panel.clientWidth+1")
        with p.expect_download(timeout=20000) as wait:
            p.click('#saveImage')
            p.wait_for_function("!saveImage.disabled||!imagePages.hidden")
            print(id,p.inner_text('#imageStatus'),flush=True)
        dl=wait.value
        path=OUT/('phone-'+dl.suggested_filename) if phone else (SAMPLES if j in (0,2) and 'pack' not in sys.argv else OUT)/dl.suggested_filename
        dl.save_as(path)
        data,(w,h)=png(path)
        print(id,w,h,path.stat().st_size,len(old['events']),'events',data['pageCount'],'pages',flush=True)
        assert w*h<16000000 and w>=(640 if phone else 1100) and h<=15000
        if id=='hook-Rzoj-EEwxDe':assert data['root']==97
        if id=='jay-fanfangxiangdezhong':assert ':1/12' in data['src']
        if id=='pop-412':assert ':1/6' in data['src']
        assert set(data.keys())<=set('version name author root src meter bpm velocities pageCount page repeat reference instrument timing'.split())
        if id in ('sky','always','free','pop-412','jay-fanfangxiangdezhong','hook-Rzoj-EEwxDe'):
            assert data.get('timing')==js("Wind.timing.record(Wind.app.song)")
        p.keyboard.press('Escape')
        if id=='sky':
            p.click('#settings');p.select_option('#preference','high');p.keyboard.press('Escape')
        p.click('#add');p.set_input_files('#imageFile',path)
        p.wait_for_function("Wind.lastImage?.mode==='embedded'&&!Wind.scanning")
        assert not p.inner_text('#err'),p.inner_text('#err')
        if j==0:p.screenshot(path=OUT/('import-png-phone.png' if phone else 'import-png.png'))
        if phone:assert js("importer.scrollWidth<=importer.clientWidth+1")
        p.click('#save')
        p.wait_for_function("!importer.open&&Wind.app.song.user")
        new=js(snapshot)
        for key in old:
            if key=='beats':assert abs(new[key]-old[key])<.001
            else:assert old[key]==new[key],(id,key,str(old[key])[:200],str(new[key])[:200])
        p.reload();p.wait_for_function('Wind.ready')
        assert new==js(snapshot)
        if 'quick' in sys.argv:break
    if not phone and 'pack' not in sys.argv and 'quick' not in sys.argv:
        js("Wind.app.commit({name:'加长谱',root:60,meter:'4/4',bpm:90,src:'1/ 2/ 3/ #4/ 5/ 6/ 7/ 1\\'/ | '.repeat(220)})")
        p.click('#output')
        with p.expect_download() as wait:p.click('#saveImage')
        path=OUT/'long-chart.png';wait.value.save_as(path)
        data,_=png(path);assert data['pageCount']>1
        with p.expect_download() as wait:p.locator('#imagePages button').last.click()
        path=OUT/'last-page.png';wait.value.save_as(path)
        last,_=png(path);assert last['page']==last['pageCount'] and data['src']==last['src']
        p.keyboard.press('Escape');p.click('#add');p.set_input_files('#imageFile',path)
        p.wait_for_function("Wind.lastImage?.count===1760&&!Wind.scanning")
        assert js('src.value')==data['src']
        print('multi-page reimport',data['pageCount'],flush=True)
        altered=bytearray(path.read_bytes());altered[altered.index(b'Wind12\0')+29]^=1
        p.set_input_files('#imageFile',{'name':'damaged.png','mimeType':'image/png','buffer':bytes(altered)})
        p.wait_for_function("!Wind.scanning&&importStatus.textContent.includes('损坏')")
        assert not js("src.value")
        print('damaged metadata rejected')
        p.set_input_files('#imageFile',{'name':'truncated.png','mimeType':'image/png','buffer':path.read_bytes()[:-12]})
        p.wait_for_function("!Wind.scanning&&importStatus.textContent.includes('损坏')")
        assert not js("src.value")
        print('missing IEND rejected')
        raw=path.read_bytes()
        marker=raw.index(b'Wind12\0')-8
        length=int.from_bytes(raw[marker:marker+4],'big')+12
        def request(meta):
            payload=b'Wind12\0\0\0\0\0'+json.dumps(meta,ensure_ascii=False).encode()
            chunk=len(payload).to_bytes(4,'big')+b'iTXt'+payload+zlib.crc32(b'iTXt'+payload).to_bytes(4,'big')
            src=raw[:marker]+chunk+raw[marker+length:]
            p.set_input_files('#imageFile',{'name':'metadata.png','mimeType':'image/png','buffer':src})
        request({**last,'src':'1 2 3 4 |','id':'sky','reference':'sky','history':{'invalid':True},
                 'velocities':[0,1,2,3],'repeat':[3,6],'instrument':{'pref':'other','highD':True}})
        p.wait_for_function("!Wind.scanning&&Wind.lastImage?.count===4")
        p.click('#save');p.wait_for_function("!importer.open&&Wind.app.song.user")
        assert js("Wind.app.song.id.startsWith('u-')&&['history','reference','velocities','repeat','instrument'].every(k=>!(k in Wind.app.song))")
        print('invalid optional fields and mismatched reference discarded')

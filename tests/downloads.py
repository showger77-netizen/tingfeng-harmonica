"""Validate actual archive contents, range PNGs and reimport through the UI."""
from browser_lab import lab,OUT,ROOT
import json,sys,struct,zlib,wave
from zipfile import ZipFile
from io import BytesIO

def metadata(buf):
    assert buf.startswith(b'\x89PNG')
    off=8
    while off<len(buf):
        n=struct.unpack('>I',buf[off:off+4])[0]
        data=buf[off+4:off+8+n]
        assert zlib.crc32(data)==struct.unpack('>I',buf[off+8+n:off+12+n])[0]
        if data.startswith(b'iTXtWind12\0'):return json.loads(data[15:])
        off+=12+n
    raise AssertionError('Missing score')

with lab(1440,945) as p:
    js=p.evaluate
    def fetch(sel):
        with p.expect_download(timeout=30000) as d:p.click(sel)
        return d.value.path().read_bytes(), d.value.suggested_filename
    def load(buf):
        p.keyboard.press('Escape')
        p.click('#add');p.set_input_files('#imageFile',dict(name='image.png',mimeType='image/png',buffer=buf))
        p.wait_for_function("!Wind.scanning&&Wind.lastImage?.mode==='embedded'")
        assert not p.inner_text('#err'),p.inner_text('#err')
        p.click('#save');p.wait_for_function("!importer.open&&Wind.app.song.user")
    p.click('#ab')
    p.select_option('#aSel','13');p.select_option('#bSel','17');p.click('#setAB')
    p.click('#output')
    assert '12–16' in p.inner_text('#panel')
    assert 'A–B' in p.inner_text('#panel')
    assert not p.is_checked('#clipImage')
    full,_=fetch('#saveImage')
    assert metadata(full)['reference']=='sky'
    p.check('#clipImage')
    p.screenshot(path=OUT/'downloads-clip.png')
    clip,name=fetch('#saveImage')
    assert '12–16' in name and name.endswith('.png')
    selection=metadata(clip)
    print('section',selection,flush=True)
    assert 'reference' not in selection and not selection.get('repeat')
    assert selection['src'].count('|')==5
    assert abs(js("src=>Wind.parse(src,72).reduce((sum,n)=>sum+n.len,0)",selection['src'])-20)<.001
    assert js("Wind.app.notes.length===147 && Wind.app.player.plan.end===20")
    if 'example' in sys.argv:
        music,music_name=fetch('#saveAudio')
        assert music_name=='天空之城-示范-AB.wav',music_name
        # The practice clip starts on measure 12 with no intro. The full
        # 20 written beats and the 0.8 s release must fit into the WAV.
        assert selection['bpm']==116
        with wave.open(BytesIO(music)) as wav:
            assert (wav.getnchannels(),wav.getframerate(),wav.getsampwidth())==(2,24000,2)
            seconds=wav.getnframes()/wav.getframerate()
            assert abs(seconds-(20*60/116+.8))<1/24000,seconds
            assert max(abs(s[0]) for s in struct.iter_unpack('<h',wav.readframes(6000)))>500
        (ROOT/'output/images/天空之城-第12至16小节.png').write_bytes(clip)
        (ROOT/'output/audio/天空之城-第12至16小节.wav').write_bytes(music)
        print('Matching A–B practice audio',music_name,seconds,flush=True)
    load(clip)
    assert js('Math.abs(Wind.app.player.plan.end-20)<.001 && !Wind.app.song.reference && Wind.app.player.part.length>0')
    js("""Wind.app.commit({name:'连音练习',root:60,bpm:90,meter:'4/4',src:'1:2~ 1 2~ | 2 #4~ #4 0 |',
           velocities:[30,70,117]})""")
    p.click('#ab');p.click('#chooseAB')
    p.click('#score [data-i="1"]');p.click('#score [data-i="4"]')
    p.click('#output');p.check('#clipImage')
    clip,_=fetch('#saveImage')
    data=metadata(clip)
    print('tied cut',data,flush=True)
    assert data['src']=='1 2~ | 2 #4 |' and data['velocities']==[30,70,117]
    load(clip)
    assert js("Wind.app.notes.every((n,i)=>!!n.hold===(i===2))")
    # Long test-only scale keeps the multi-page check independent of song rotation.
    js("""() => {
      Wind.library.push({id:'test-pages',name:'多页音阶',author:'基础练习',category:'练习',
        root:60,bpm:92,meter:'4/4',src:"1 2 3 4 | 5 6 7 1' | ".repeat(220)});
      Wind.app.selectSong('test-pages');
    }""")
    p.click('#output')
    first,_=fetch('#saveImage')
    count=metadata(first)['pageCount']
    print('image pages',count,'buttons',p.locator('#imagePages button').count(),flush=True)
    assert count>1 and p.locator('#imagePages button').count()==count
    data,name=fetch('#imageZip')
    assert name.endswith('.zip')
    with ZipFile(BytesIO(data))as z:
        assert len(z.namelist())==count and z.testzip() is None
        print('zip',z.namelist(),len(data),flush=True)
        for j,item in enumerate(z.namelist()):
            assert '/' not in item and item.endswith('.png') and f'第{j+1}页' in item
            chart=z.read(item);meta=metadata(chart)
            assert meta['page']==j+1 and meta['pageCount']==count
            assert meta['src']==metadata(first)['src'] and meta['reference']=='test-pages'
    load(chart)
    assert js("Wind.app.song.reference==='test-pages'&&Wind.app.notes.length===1760")
    print('All files reopen offline, including the last page of the zip.',flush=True)

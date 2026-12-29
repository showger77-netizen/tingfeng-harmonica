"""Save full-size, default-instrument charts using the actual download UI."""
from browser_lab import lab,ROOT
from pathlib import Path
import struct,sys
target=ROOT/'output'/'images'
target.mkdir(exist_ok=True,parents=True)
with lab(1440,950) as page:
    assert page.evaluate("Wind.app.prefs.pref==='low'&&!Wind.app.prefs.highD")
    songs=('song-haojiubujian','pop-330','song-bluebird','song-love-story','song-fukua') if 'sections' in sys.argv else ('sky','always','free')
    if 'sky' in sys.argv:songs=('sky',)
    for song in songs:
        page.evaluate("v=>Wind.app.selectSong(v)",song)
        original=page.evaluate("""()=>{
            const a=Wind.app;
            return {name:a.song.name,bpm:a.session.bpm,notes:a.notes.map(n=>[n.m,n.len,n.bar,n.tie,n.f?.h,n.f?.p,n.f?.d]),
             solo:a.player.plan.sequence.filter(x=>!x.continued&&x.n.m!=null).map(x=>[x.playTime??x.time,x.playSeconds??x.seconds]),
             events:a.player.part.map(e=>[e.voice,e.m,e.beat,e.len,e.v]),leadIn:a.player.plan.intro};
        }""")
        page.click('#output')
        # Downloading a multi-page score also starts page one automatically.
        with page.expect_download() as first:page.click('#saveImage')
        downloads=[first.value]
        page.wait_for_function("!saveImage.disabled")
        if page.is_visible('#imagePages'):
            for btn in page.locator('#imagePages button').all()[1:]:
                with page.expect_download() as more:btn.click()
                downloads.append(more.value)
        assert len({item.suggested_filename for item in downloads})==len(downloads)
        for dl in downloads:
            path=target/dl.suggested_filename
            dl.save_as(path)
            print(path.name,struct.unpack('>II',path.read_bytes()[16:24]),path.stat().st_size)
        page.keyboard.press('Escape')
        page.click('#add');page.set_input_files('#imageFile',path)
        page.wait_for_function("Wind.lastImage?.mode==='embedded'&&!Wind.scanning")
        assert not page.inner_text('#err')
        page.click('#save')
        page.wait_for_function("Wind.app.song.user&&!importer.open")
        check=page.evaluate("""()=>{
            const a=Wind.app;
            return {name:a.song.name,bpm:a.session.bpm,notes:a.notes.map(n=>[n.m,n.len,n.bar,n.tie,n.f?.h,n.f?.p,n.f?.d]),
             solo:a.player.plan.sequence.filter(x=>!x.continued&&x.n.m!=null).map(x=>[x.playTime??x.time,x.playSeconds??x.seconds]),
             events:a.player.part.map(e=>[e.voice,e.m,e.beat,e.len,e.v]),leadIn:a.player.plan.intro};
        }""")
        assert original==check,[key for key in original if original[key]!=check[key]]

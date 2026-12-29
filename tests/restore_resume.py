"""First open in a clean browser must not override the backup with an empty session."""
import json
from browser_lab import lab

with lab() as p:
    p.set_default_timeout(6500)
    js=p.evaluate
    def restore(last, pos):
        p.click('#libraryTools')
        payload={'format':'wind12','version':2,'mine':[],'last':last,'sessions':{
            'sky':{'take':'gentle','pos':pos,'bpm':87,'tempoSet':True},
            'breath':{'pos':6,'bpm':60}}}
        p.set_input_files('#restore',{'name':'resume.json','mimeType':'application/json',
            'buffer':json.dumps(payload).encode()})
        p.wait_for_function("document.getElementById('restoreState').textContent.includes('已恢复')")
        p.keyboard.press('Escape')

    restore('sky',14)
    assert js("Wind.app.player.beat === 14 && Wind.app.session.bpm === 87")
    p.reload()
    p.wait_for_function("window.Wind?.ready")
    assert js("Wind.app.player.beat === 14 && !Wind.app.player.playing")
    # Do not take over a different practice already underway.
    restore('breath',27)
    assert js("Wind.app.song.id==='sky' && Wind.app.player.beat === 14")
    p.add_init_script("if(!sessionStorage.cleared){localStorage.clear();sessionStorage.cleared='1'}")
    p.reload()
    p.wait_for_function("window.Wind?.ready")
    restore('breath',17)
    assert js("Wind.app.song.id==='breath' && Wind.app.player.beat === 6")
    js("Wind.app.selectSong('sky')")
    assert js("Wind.app.player.beat === 17 && Wind.app.session.bpm === 87")
    print('PASS blank profile restore, default song and preserved active session')

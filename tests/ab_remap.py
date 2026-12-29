"""Exercise backup conflicts and remap exact A–B selections after re-engraving."""
import json
from browser_lab import lab

with lab() as p:
    p.set_default_timeout(6000)
    ev=p.evaluate
    ev("""() => {
      const a=Wind.app;
      a.commit({name:'手指练习',author:'测试',meter:'4/4',root:60,bpm:84,src:'1 2 3 4 | 5 6 7 1 |'});
    }""")
    uid=ev("Wind.app.song.id")
    p.click('#ab')
    p.select_option('#aSel','2')
    p.select_option('#bSel','2')
    p.click('#setAB')
    assert ev('Wind.app.session.a===4&&Wind.app.session.b===7')
    p.click('#libraryTools')
    with p.expect_download() as dl:p.click('#backup')
    payload=json.loads(dl.value.path().read_text('utf-8-sig'))
    s=payload['sessions'].pop(uid)
    payload['sessions']['u-another-machine']=s
    payload['mine'][0]['id']='u-another-machine'
    p.set_input_files('#restore',dict(name='recover.json',mimeType='application/json',
                      buffer=json.dumps(payload).encode()))
    p.wait_for_function("restoreState.textContent.includes('已恢复')")
    p.keyboard.press('Escape')
    assert ev('Wind.app.mine.length')==1
    p.add_init_script("""(()=>{
      if(sessionStorage.remapped)return;
      const key='wind12.studio.v2',d=JSON.parse(localStorage[key]);
      d.mine[0].src='1/ 1/ 2 3 4 | 5 6 7 1 |';
      localStorage[key]=JSON.stringify(d);
      sessionStorage.remapped=1;
    })()""")
    p.reload()
    p.wait_for_function('Wind.ready')
    assert ev('Wind.app.session.a===5&&Wind.app.session.b===8'),ev('[Wind.app.song.id,Wind.app.notes.length,Wind.app.session]')
    p.click('#ab')
    p.click('#setAB')
    assert ev('Wind.app.session.a===5&&Wind.app.session.b===8')
    print('AB remap OK')

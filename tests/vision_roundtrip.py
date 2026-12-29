"""Exercise the real image importer without reading song or file-name hints.
Use 'python tests/vision_roundtrip.py wide' for reduced resolution/phone samples.
All transformations are performed in the offline test tab. No market data or
personal images are uploaded. The stored report contains counts, not images."""
from browser_lab import lab,OUT
import sys,json

compare="""async ([id,mode,width,quality,clip])=>{
  const W=Wind;
  const song=id==='custom-68'?{name:'节奏练习',author:'本地',root:72,bpm:85,meter:'6/8',
    src:"1/ 2/ #4/ 5/ 6/ 7/ | 1' 6/ 5 4/ | 3/ 2/ 1/ 7,/ 6,/ 5,/ | 1:3 |"}:
    id==='custom'?{name:'练习',author:'本地',root:72,bpm:80,meter:'4/4',
    src:"1 2 3 4 | #4/ 5/ 6/ 7/ 1' 0 | 1':1/3 2':1/3 3':1/3 1'~ 1' 0 | 3, 4, 5, 1 |"}:
    W.library.find(s=>s.id===id);
  const notes=W.arrange(W.parse(song.src,song.root,song.meter),0);
  const page=await W.picture.prepare(song,notes,{...song,mode,zoom:100}),file=await page.page(0);
  if(page.count>1)return {id,mode,width,skipped:'multi-page'};
  const bitmap=await createImageBitmap(file);
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
  canvas.width=width||bitmap.width;
  canvas.height=Math.round(bitmap.height*canvas.width/bitmap.width);
  const cut=clip?Math.round(canvas.width*171/960):0;
  canvas.height-=cut;
  ctx.drawImage(bitmap,0,-cut,canvas.width,canvas.height+cut);bitmap.close();
  const type=width?'image/jpeg':'image/png';
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,type,quality));
  const upload=new File([blob],(id==='sky'?'Free Loop':'天空之城')+(width?'.jpg':'.png'),{type});
  if(await W.picture.read(upload))throw Error('File unexpectedly includes embedded notes.');
  await W.studio.receive(upload,'image');
  const actual=W.lastImage,firstError=actual?.error||document.querySelector('#err').textContent;
  const estimate=60+document.querySelector('#key').selectedIndex+12*Number(document.querySelector('#octave').value);
  const meter=document.querySelector('#meter').value;
  const src=document.querySelector('#src').value;
  let output=[],reason=firstError;
  try{output=W.parse(src,song.root,song.meter);}
  catch(e){reason=reason||e.message;}
  const reference=notes.map(n=>W.asToken(n)+(n.bar?'|':''));
  const received=output.map(n=>W.asToken(n)+(n.bar?'|':''));
  // Minimum edits captures dropped/extra notes without counting every later note as wrong.
  const distance=(a,b)=>{
    let prev=Array.from({length:b.length+1},(_,i)=>i);
    for(let i=0;i<a.length;i++){
      const next=[i+1];
      for(let j=0;j<b.length;j++)
        next.push(Math.min(prev[j]+(a[i]===b[j]?0:1),prev[j+1]+1,next[j]+1));
      prev=next;
    }
    return prev.at(-1);
  };
  const results={id,mode,width,clip,type,quality,actual:actual?.mode,error:reason||null,
    expected:notes.length,got:output.length,root:song.root,detected:estimate,
    expectedMeter:song.meter,meter,printedMeter:actual?.meter,
    pitchChanges:distance(notes.map(n=>n.m),output.map(n=>n.m)),
    edits:distance(reference,received),staff:actual?.staves?.length};
  document.getElementById('importer').close();
  return results;
}"""

with lab() as p:
    js=p.evaluate
    # Historical traces are reference checks only. They are not replacements
    # for the unavailable original camera images.
    for i,id in enumerate(['free','always','sky']):
        path=OUT/f'image{i}.json'
        if path.exists():
            trace=json.loads(path.read_text(encoding='utf8'))
            count=js("""([id,src])=>{
              const W=Wind,s=W.library.find(s=>s.id===id);
              const tokens=t=>W.parse(t,s.root,s.meter).map(n=>W.asToken(n)+(n.bar?'|':''));
              const a=tokens(src),b=tokens(s.original||s.src);
              return JSON.stringify(a)===JSON.stringify(b)?a.length:0;
            }""",[id,trace['text']])
            print('stored trace (not newly scanned)',id,count,flush=True)
    rows=[]
    def measure(*args):
        result=js(compare,list(args))
        rows.append(result)
        if (result.get('edits')or result.get('error')or result.get('skipped')or
            result.get('root')!=result.get('detected') or result.get('meter')!=result.get('expectedMeter')):
            print('check',result,flush=True)
        return result

    for id in ['sky','free','always','silent','elise','canon','sakura','custom']:
        for mode in ['all','number']:
            for width in [0,1080]:measure(id,mode,width,.77,False)
    strict=len(rows)
    if 'wide' in sys.argv:
        for id in ['sky','free','always','silent','elise','canon','sakura','custom']:
            for mode in ['all','number']:
                measure(id,mode,820,.77,False)
        for id in ['ode','pop-412','pop-516','chromatic']:
            for mode in ['all','number']:
                measure(id,mode,1080,.77,False)
        for mode in ['all','number']:measure('sky',mode,1080,.77,True)
        for mode in ['all','number']:measure('custom-68',mode,820,.77,False)
        p.set_viewport_size({'width':360,'height':820})
        for mode in ['all','number']:measure('custom-68',mode,900,.8,False)
        for id in ['sky','free','always','custom']:
            for mode in ['all','number']:
                for width in [0,900]:measure(id,mode,width,.8,False)
    for name,group in [('standard',rows[:strict]),('stress',rows[strict:])]:
        valid=[r for r in group if not r.get('skipped')]
        if valid:
            print(name,'files',len(valid),'cells',sum(r['expected']for r in valid),
                  'pitch edits',sum(r['pitchChanges']for r in valid),
                  'notation edits',sum(r['edits']for r in valid),
                  'complete incl. key/meter',sum(r['edits']==0 and r['root']==r['detected']and r['meter']==r['expectedMeter'] for r in valid),flush=True)
    (OUT/'vision-roundtrip.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')
    for r in rows:
        assert not r.get('error') and not r.get('skipped') and r['actual']=='number',r
        assert r['edits']==0 and r['root']==r['detected']and r['meter']==r['expectedMeter'],r
        if r['id']=='custom-68':
            assert r.get('printedMeter')==r['expectedMeter'],r

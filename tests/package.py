"""Build a single offline HTML from the local, tested assets. No external requests."""
from pathlib import Path
from base64 import b64encode, b64decode
import html, re, sys, json, zlib
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
ROOT=Path(__file__).resolve().parents[1]
def text(rel):return (ROOT/rel).read_text(encoding="utf-8")
def data(rel,mime):
    return "data:"+mime+";base64,"+b64encode((ROOT/rel).read_bytes()).decode()
def safe(content):
    return re.sub(r'</script',r'<\\/script',content,flags=re.I)
def script(src):
    return '<script>\n'+safe(src)+'\n</script>'
def embed(name,raw):
    compressor=zlib.compressobj(6,zlib.DEFLATED,31)
    binary=compressor.compress(raw)+compressor.flush()
    return '<script type="application/octet-stream" id="wind-'+name+'">'+b64encode(binary).decode()+'</script>'
def assets(files):
    # Only trusted local assets generated as literal JSON assignments.
    table={}
    for file in files:
        src=text('assets/'+file+'.js')
        found=re.findall(r'^window\.(?:Wind\.)?(\w+)=(.*?);(?=\n|$)',src,re.S|re.M)
        assert found, file
        for key,value in found:
            assert key not in table
            table[key]=re.sub(r',\s*\]$',']',value)
            json.loads(table[key])
    return table
def banks():
    result=json.loads(assets(['acoustic'])['pcmBanks'])
    parts=[]
    for name,bank in result.items():
        encoded=bytearray()
        for key in sorted(bank,key=int):
            row=bank[key]
            samples=np.frombuffer(b64decode(row[5]),dtype='<i2')
            # Keep the full precision of all 16-bit source samples.
            diffs=np.diff(samples,n=3,prepend=np.zeros(3,dtype='<i2')).astype('<i2')
            values=((diffs<<1)^(diffs>>15)).astype('<u2')
            encoded+=values.astype('uint8').tobytes()
            encoded+=(values>>8).astype('uint8').tobytes()
            row[5]=len(samples)
        parts.append(embed(name,encoded)+script('Wind.unpackBlock('+json.dumps(name)+','+json.dumps(bank,separators=(',',':'))+');'))
    return parts
def bundle(files):
    sections={'scores':['pop','world','recordings'],'timing':['pop-timing','world-timing'],'parts':['backing','interludes']}
    packed=[]
    for name,group in sections.items():
        data=assets(group)
        raw='{'+','.join(json.dumps(k)+':'+v for k,v in data.items())+'}'
        packed.append(embed(name,raw.encode())+script('Wind.unpackBlock('+json.dumps(name)+');'))
    packed.extend(banks())
    plain=['core.js','assets/abcjs.min.js']
    skip=set(plain+['assets/acoustic.js']+['assets/'+f+'.js' for group in sections.values() for f in group])
    assert skip.issubset(set(files))
    scripts=[script(text('core.js')),script(text('tests/offline-loader.js'))]
    scripts+=packed+[script(text('assets/abcjs.min.js'))]
    init=';\n'.join(text(f) for f in files if f not in skip)
    scripts.append(script('Wind.unpack(()=>{\n'+init+'\n});'))
    # The speech-to-notes model can stay compressed until the first mixed recording.
    scripts.append(embed('kit',assets(['pitch-kit'])['pitchKit'].encode()))
    return '\n'.join(scripts)
page=text("index.html")
page=re.sub(r'<link rel="(?:manifest|apple-touch-icon)"[^>]*>\s*','',page)
style=text('style.css').replace('assets/bravura.woff2',data('assets/bravura.woff2','font/woff2'))
page=page.replace('<link rel="stylesheet" href="style.css">','<style>\n'+style+'\n</style>')
page=page.replace('assets/mark.svg',data('assets/mark.svg','image/svg+xml'))
files=re.findall(r'<script src="([^"]+)"></script>',page)
page=re.sub(r'<script src="([^"]+)"></script>\s*','',page)
notices=['LICENSE','SOURCES.md','assets/LICENSE.txt','assets/basic-pitch.LICENSE.txt','assets/abcjs.LICENSE.txt','assets/POP909-LICENSE.txt',
         'assets/Harmonica-Deck-LICENSE.txt','assets/Lakh-LICENSE.txt','assets/OpenCC-LICENSE.txt','assets/AMLL-LICENSE.txt']
page=page.replace('</body>',bundle(files)+'\n<template id="acknowledgements"><pre>'+html.escape('\n\n'.join(text(f)for f in notices))+'</pre></template>\n</body>')
target=ROOT/'听风口琴-单文件版.html'
if 'trial' in sys.argv:target=ROOT/'tests/results/package-trial.html'
assert '<script src=' not in page and '<link rel="stylesheet"' not in page
assert '<link rel="manifest"' not in page and '<link rel="apple-touch-icon"' not in page
assert all(safe(text(path)) in page for path in [
  'audio-review.js','source-follow.js','row-follow.js','octave-fit.js','artist-credits.js','song-search.js','melody-search.js','studio.js',
  'audio.js','audio-dynamics.js','match-tempo.js','export-panel.js','bounce.js','playback.js','ensemble.js'
])
if 'check' in sys.argv:
    assert target.read_bytes()==page.encode('utf8'), 'The single file is stale. Run tests/package.py.'
else:
    pending=target.with_suffix('.html.part')
    pending.write_text(page,encoding="utf-8",newline='\n')
    pending.replace(target)
print(target.name,target.stat().st_size)
print('External JS and stylesheet dependencies: none')

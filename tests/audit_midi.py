"""Exercise the same MIDI decoder as the page, using exact pinned repository bytes."""
from song_build import *
import subprocess
def files():
    d=json.loads((assets/'recordings.js').read_text('utf8').split('=',1)[1].strip().rstrip(';'))
    z={k:zipfile.ZipFile(tmp/name)for k,name in [('lm','lakh-source.zip'),('bb','billboard-data.zip'),('pop','pop-source.zip')]}
    for title,artist,mid,bpm,meter,duration,size in d['tracks']:
        family,*parts=mid.split('-');archive=z[family]
        if family=='lm':path=d['lakh'][mid][0]
        elif family=='pop':path=f'POP909/{parts[0]}/{parts[0]}.mid'
        else:
            year,rank=parts
            path=f'bimmuda_dataset/{year}/{rank}/{year}_0{rank}_full.mid'
        full=archive.namelist()[0].split('/')[0]+'/'+path
        data=archive.read(full)
        assert len(data)==size,mid
        yield mid,data
if __name__=='__main__':
    with subprocess.Popen(['node','tests/audit_midi.js'],cwd=root,stdin=subprocess.PIPE)as p:
        for mid,data in files():
            p.stdin.write((dump([mid,base64.b64encode(data).decode()])+'\n').encode())
        p.stdin.close()
        sys.exit(p.wait())

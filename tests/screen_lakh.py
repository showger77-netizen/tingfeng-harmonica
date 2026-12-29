"""Keep only tracks that explicitly identify a vocal or main melody. No data leaves the machine."""
from song_build import *
import subprocess
with zipfile.ZipFile(tmp/'lakh-source.zip') as z, (tmp/'lakh-screen.jsonl').open('wb') as f:
    assert z.comment.decode()=='d8f63a9e15551e038e09117c0a263214ea6cf8d1'
    with subprocess.Popen(['node','tests/screen_lakh.js'],cwd=root,stdin=subprocess.PIPE,stdout=f) as p:
        for entry in z.infolist():
            rel=entry.filename.partition('/')[2]
            if not rel.startswith('clean_midi/') or not rel.lower().endswith('.mid') or entry.file_size>2000000:continue
            p.stdin.write((dump([rel,base64.b64encode(z.read(entry)).decode()])+'\n').encode())
        p.stdin.close();assert p.wait()==0
print('Vocal candidates',len((tmp/'lakh-screen.jsonl').read_text('utf8').splitlines()))

"""Build the short list from the unchanged pre-curation reductions and the archived MIDI.
Run after build_pop, build_pop_timing, build_backing and build_interludes, keeping their
unchanged inputs in tests/results/before-full for deterministic incremental builds.
"""
from song_build import *
from vocal_lines import adapt
from build_pop_timing import Tempo
from bisect import bisect_left, bisect_right
def build():
    selected=set((root/'tests/pop-selection.txt').read_text('utf8').split())
    source=load_old('pop.js','popRows')
    rawtime=load_old('pop-timing.js','popTiming')
    piano=load_old('backing.js','pianoParts')
    pieces=load_old('interludes.js','interludes')
    chords=load_old('interludes.js','chordTypes')
    assert len(source)==908
    tracks=[];timing={};phrasing={};report={};migration={}
    z=zipfile.ZipFile(tmp/'pop-source.zip')
    for row in source:
        num=row[0]
        if num not in selected:continue
        id='pop-'+num;grid=row[10];bar=int(row[5][0]);r=row[3]
        folder=f'POP909-Dataset-master/POP909/{num}/'
        midi=mido.MidiFile(file=io.BytesIO(z.read(folder+num+'.mid')))
        beat=np.loadtxt(io.BytesIO(z.read(folder+'beat_midi.txt')))
        tempo=Tempo(midi)
        origin=beat[0,0]/tempo.period[0]+next((i for i,v in enumerate(beat) if v[2]>.5),0)
        melody=next(t for t in midi.tracks if t.name.strip().upper()=='MELODY')
        raw=events(melody,midi.ticks_per_beat)
        placed={}
        for a,b,m,v in raw:
            x=round((a-origin)*grid)
            end=max(x+1,round((b-origin)*grid))
            if x not in placed or m+row[8]>placed[x][1]:
                placed[x]=[end,m+row[8],a]
        zero=min(placed)
        original=[];actual=[]
        bpm,quality,line=rawtime[id]
        for i,x in enumerate(sorted(placed)):
            b,m,a=placed[x]
            if i:
                last=original[-1]
                if x-zero-last[1]<=grid/4:last[1]=x-zero
            original.append([x-zero,b-zero,m])
            actual.append(bounds(line,a-origin-zero/grid))
        # decode after applying bar phase, including weak pickups
        src,oldlens=score(original,r,bar,grid,phase=zero)
        assert src==row[6],(id,src[:100],row[6][:100])
        changed,perf,stats=adapt(original,line,grid,num,r,bar,zero,actual)
        if perf:phrasing[id]=perf
        row[6],lens=score(changed,r,bar,grid,phase=zero)
        if lens!=oldlens:
            oldbytes=base64.b64encode(bytes(oldlens)).decode('ascii')
            migration[id]=[grid,oldbytes]
        newEnd=changed[-1][1]/grid
        if newEnd>line[-1][0]+.0001:
            line.append([newEnd,round(bounds(line,newEnd),9)])
        row[2]={'412':'赵雷','423':'F.I.R. 飞儿乐团','531':'F.I.R. 飞儿乐团','735':'筷子兄弟','810':'GALA'}.get(num,row[2])
        if num=='203':
            row[1]='初爱'
            row[7]='chuai ca yangzongwei yzw'
        if num=='693':row[2]='刘德华、吴宗宪、柯受良'
        row[13]=sum(b-a<grid/2 for a,b,m in changed)
        row[4]=bpm
        tracks.append(row)
        stats.update(name=row[1],total=round(line[-1][1],3),unisonReductions=len(raw)-len(changed),
                     endExtension=(changed[-1][1]-original[-1][1])/grid,quality=quality)
        report[id]=stats
        timing[id]=[bpm,quality,line]
        if 'lines' in stats:print(num,row[1],stats.get('notes',0),len(changed),stats['score'],stats['delta'],stats['changed'])
    assert len(tracks)==len(selected)
    (tmp/'curated-pop.json').write_text(dump(report),'utf8')
    # Keep coherent solo arrangements only. A named cover cannot be promoted
    # to the original singer, nor can an instrumental fragment replace a verse.
    jay_ids={'jay-daoxiang','jay-feng','jay-anhao','jay-geiwoyishougedeshijian','jay-dengnixiake'}
    jay=[s for s in load_old('jay.js','jaySongs') if s['id'] in jay_ids]
    assert len(jay)==len(jay_ids)
    keep=set(timing)|jay_ids
    write('jay.js',table('jaySongs',jay))
    header='/* POP909 Music X Lab. Local harmonica edition. See SOURCES.md and POP909-LICENSE.txt. */\n'
    write('pop.js',header+'window.Wind.popRows=[\n'+''.join(dump(r)+',\n' for r in tracks)+'];\n')
    write('pop-timing.js',header+table('popTiming',timing)+table('voiceTiming',phrasing)+table('formerLengths',migration))
    write('backing.js',header+table('pianoParts',{id:v for id,v in piano.items() if id in keep}))
    write('interludes.js',header+table('chordTypes',chords)+table('interludes',{id:v for id,v in pieces.items() if id in keep}))
    print('pop',len(tracks),'with offsets',len(phrasing),'legacy position maps',len(migration))
    print('rewritten',sum(x['changed']for x in report.values()),'timed syllable matches',sum(x.get('notes',0)for x in report.values()))
    print('shared grid slots',[(k,x['unisonReductions']) for k,x in report.items() if x['unisonReductions']>3])
if __name__=='__main__':build()

"""Blind audio-only stress checks. Fixed synthetic scales, no title, no library lookup."""
import json, sys
from browser_lab import lab, OUT
from transcription import setup

def suite():
    # Alternate attacks, sustained tones, half steps and actual rests between scales.
    for i, exercise in enumerate([
        '1/ 1/ 1/ 2/ 2/ 2/ 3  | 3/ 3/ 4/ 4/ 5/ 5/ 5 |',
        '1:2 0 2 | 3:2 0 4 | 5 0 4 3 | 2 0 1:2 |',
        '1/ #1/ 2/ #2/ 3/ 4/ #4/ 5/ | 5/ #4/ 4/ 3/ #2/ 2/ #1/ 1/ |',
        '1// 2// 3// 4// 5/ 4/ 3 2 | 5// 4// 3// 2// 1/ 2/ 3 4 |',
        '1 2 3 4 | 5 4 3 2 | 1:2 0:2 | 3 2 1:2 |',
    ]):
        for k, (mode,root,tempo,vol,mix) in enumerate([
            ('mix',67,106,.30,.26),('mix',64,119,.26,.34),
            ('high',72,95,.27,.33),('low',55,94,.32,.20),
        ]):
            yield dict(id=f'case-{i}-{k}',src=exercise,root=root,mode=mode,bpm=tempo,
                       vol=vol,mix=mix,wobble=25,breakSec=.009)

if __name__=='__main__':
    with lab() as page:
        page.evaluate(setup)
        cases=list(suite())
        rows=[]
        for case in cases:
            row=page.evaluate("opt=>caseAudio(opt)",case)
            assert not row.get('error') and row['ranges'] and row['monotonic'],row
            rows.append(row)
            print(row['id'],row['expected'],row['detected'],row['pitchEdits'],row['notationEdits'],flush=True)
        summary={k:sum(r[k] for r in rows) for k in ('expected','detected','pitchEdits','notationEdits')}
        path=OUT/('mix-clarity'+('-old' if 'old' in sys.argv else '')+'.json')
        path.write_text(json.dumps(dict(summary=summary,rows=rows),ensure_ascii=False,indent=1),'utf8')
        print(summary,flush=True)
        if 'old' not in sys.argv:
            assert summary['pitchEdits']<=8 and summary['notationEdits']<=15

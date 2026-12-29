"""Rebuild from the local archives. Reject failed additions and re-test the entire library."""
import json
import subprocess
import sys
from pathlib import Path

TESTS=Path(__file__).resolve().parent
ROOT=TESTS.parent
OUT=TESTS/'results'
SELECTION=TESTS/'pop-selection.txt'
REJECTED=TESTS/'wave-c-rejected.txt'
GATES={
    'tempo_review.js': ('tempo-review.json',lambda d:[v['id'] for v in d['locations']]),
    'ag_attack_audit.js': ('attack-audit.json',lambda d:d['failed']),
    'cadence.py': ('cadence.json',lambda d:d['jumpIds']),
    'expression.py': ('expression.json',lambda d:[v[0] for v in d['coverage']['errors']]),
    'phrasing.py': ('phrase-audio.json',lambda d:d['failed']),
}

def read(path):
    return json.loads(path.read_text('utf8'))

def run(name, log):
    print('\n###',name,file=log,flush=True)
    code=subprocess.call(['node' if name.endswith('.js') else sys.executable,str(TESTS/name)],
                         cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    print(name,'EXIT='+str(code),file=log,flush=True)
    print(name,'EXIT='+str(code),flush=True)
    return code

def build():
    # Wave A recorded the original entries and its own additions separately.
    base={s['id'] for s in read(OUT/'wave-a-before.json')+read(OUT/'wave-a-summary.json')['songs']}
    if len(base)!=394:
        raise ValueError('Missing Wave A baseline')
    files=[SELECTION,REJECTED,*(OUT/name for name in
           ('world-list.json','world-audit.json','curated-pop.json'))]
    files.extend(ROOT/'assets'/(name+'.js') for name in
        'pop pop-timing jay interludes backing world world-timing tempo-notes editions cached-drafts'.split())
    previous={p:p.read_bytes() if p.exists() else None for p in files}
    rejected=set(REJECTED.read_text('utf8').split())
    try:
        with (OUT/'wave-c-build.log').open('w',encoding='utf8') as log:
            while True:
                for script in ('build_curated_pop.py','build_full_world.py'):
                    if run(script,log):raise RuntimeError(script)
                from catalog_manifest import catalog
                current=catalog()
                if not base<=current or current & rejected:
                    raise ValueError('Unexpected change to retained catalog or failed exclusion')
                failed=set()
                for name,(report,bad_ids) in GATES.items():
                    path=OUT/report
                    # Never interpret an older report as evidence of a candidate failure.
                    stamp=path.stat().st_mtime_ns if path.exists() else None
                    code=run(name,log)
                    if not path.exists() or path.stat().st_mtime_ns==stamp:
                        raise RuntimeError('Missing fresh report for '+name)
                    ids=set(bad_ids(read(path)))
                    if code and not ids:
                        raise RuntimeError('Unattributed failure in '+name)
                    if ids-(current-base):
                        raise RuntimeError('Existing or unknown track failed '+name+': '+str(ids))
                    failed.update(ids)
                if not failed:break
                rejected.update(failed)
                REJECTED.write_text(''.join(i+'\n' for i in sorted(rejected)),'utf8')
                rows=SELECTION.read_text('utf8').splitlines()
                SELECTION.write_text(''.join(' '.join(i for i in row.split() if 'pop-'+i not in failed)+'\n'
                                             for row in rows),'utf8')
            for name in ('curated_catalog.py','build_cached_drafts.py','wave_a.js','coverage.js'):
                if run(name,log):raise RuntimeError(name)
            print('passed',len(current),'rejected',sorted(rejected),file=log)
    except BaseException:
        for path,data in previous.items():
            if data is None:path.unlink(missing_ok=True)
            else:path.write_bytes(data)
        raise

if __name__=='__main__':
    build()

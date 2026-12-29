"""Run Wave C regressions from the workspace, recording individual exit codes."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'tests/results'
NODE = 'tempo_review ag_attack_audit song_search recording_search ag_search_dedup ag_draft_mirrors midi_catalog'.split()
BROWSER = ('curated_catalog performers_ui featured_ui deck_subdivision cadence expression phrasing '
           'library_search online_scores ag_search_ui ag_rough_ux ag_mic_and_quality ag_plaza_and_online').split()

def run():
    exits = {}
    with (OUT/'wave-c-regression.log').open('w',encoding='utf8') as log:
        for name in [*(n+'.js' for n in NODE), *(n+'.py' for n in BROWSER)]:
            cmd=['node' if name.endswith('.js') else sys.executable, 'tests/'+name]
            print('\n###',name,file=log,flush=True)
            result=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            exits[name]=result.returncode
            for dest in (log,sys.stdout):
                print(name,'EXIT='+str(result.returncode),file=dest,flush=True)
            (OUT/'wave-c-exits.json').write_text(json.dumps(exits,indent=2),'utf8')
    return int(any(exits.values()))

if __name__=='__main__':
    sys.exit(run())

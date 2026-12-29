"""Adjacent sections in the same published Sheet Sage recording.
Keep the original recorded pulse. No repeat, new melody or inferred gap.
"""
from copy import deepcopy

# new catalog ID -> (earlier source, later source, beat of the shared downbeat)
PAIRS={
    'nLgaOpKboYp':('dPoDqdaOmnM','nLgaOpKboYp',32),  # Love Story
    'yvmrlvdVxOW':('yvmrlvdVxOW','kygzMQKnmKB',32),  # Blue Bird
    'ZbgOal_MonY':('ZbgOal_MonY','nLgaOwAloYp',18),  # Someone Like You
}
# The old clip can have a trimmed initial rest. Offsets refer to the first
# sounding note, not the start time of the untrimmed source clip.
UPGRADES={
    'dPoDqdaOmnM':('nLgaOpKboYp',1,0),
    'kygzMQKnmKB':('yvmrlvdVxOW',1,32),
    'nLgaOwAloYp':('ZbgOal_MonY',1,18.25),
}

def joined(key,records):
    first,second,boundary=PAIRS[key]
    a,b=records[first],records[second]
    assert a['youtube']['id']==b['youtube']['id']
    for field in ('artist','song','annotators'):
        assert a['hooktheory'][field]==b['hooktheory'][field]
    x,y=a['annotations'],b['annotations']
    assert x['meters']==y['meters']==[dict(beat=0,beats_per_bar=4,beat_unit=4)]
    assert x['keys'][0]==y['keys'][0]
    assert a['alignment']['swing']==b['alignment']['swing']=='STRAIGHT'
    early,late=(t['alignment']['refined'] for t in (a,b))
    shared=early['beats'].index(boundary)
    assert late['beats'][0]==0 and abs(early['times'][shared]-late['times'][0])<.006
    assert x['melody'][-1]['offset']<=boundary+y['melody'][0]['onset']
    result=deepcopy(a)
    result['hooktheory']=records[key]['hooktheory']
    # At shared beats, use the original timestamp from the later section.
    # Don't normalize the two clocks separately or interpolate missing music.
    result['alignment']['refined']={
        'beats':early['beats'][:shared]+[v+boundary for v in late['beats']],
        'times':early['times'][:shared]+late['times']
    }
    result['alignment']['user']=None
    for k in ('melody','harmony'):
        notes=result['annotations'][k]
        if k=='harmony':
            # Blue Bird's last sustained C#7 is annotated on both sides.
            notes[:]=[v for v in notes if v['onset']<boundary]
            if notes[-1]['offset']>boundary:
                assert notes[-1]['root_pitch_class']==y[k][0]['root_pitch_class']
                notes[-1]['offset']=boundary
        notes.extend({**v,'onset':v['onset']+boundary,'offset':v['offset']+boundary} for v in y[k])
    return result

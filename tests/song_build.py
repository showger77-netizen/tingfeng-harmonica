"""Shared notation for monophonic reductions. Integer beat grids preserve pickups and ties."""
from pathlib import Path
import sys, json, math, re, statistics, base64, zipfile, io
import numpy as np
from collections import Counter
root=Path(__file__).resolve().parents[1]
tmp=root/'tests'/'results'
old=tmp/'before-full'
assets=root/'assets'
sys.path.insert(0,str(tmp/'musicdeps'))
import mido
def dump(x):
    return json.dumps(x,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def table(key,data):
    return 'window.Wind.'+key+'='+dump(data)+';\n'
def write(f,text):
    (assets/f).write_text(text,encoding='utf8',newline='\n')
def load_old(f,key):
    s=(old/f).read_text('utf8').split('window.Wind.'+key+'=',1)[1].split(';\n',1)[0]
    return json.loads(re.sub(r',\s*\]$',']',s))
def events(track,ppq):
    out=[]; tick=0; playing={}
    for e in track:
        tick+=e.time
        if e.type=='note_on' and e.velocity:playing[e.note]=(tick,e.velocity)
        elif e.type in ('note_on','note_off') and e.note in playing:
            x,v=playing.pop(e.note)
            if tick>x:out.append((x/ppq,tick/ppq,e.note,v))
    return sorted(out)
def degree(m,r):
    if m is None:return '0'
    o,k=divmod(int(m-r),12)
    return ('1','#1','2','#2','3','4','#4','5','#5','6','#6','7')[k]+("'"*o if o>0 else ','*(-o))
def score(notes,r,bar,grid,phase=0,final=None):
    from fractions import Fraction
    marks={.25:'//',.5:'/',.75:'/.',1:'',1.5:'.',2:':2',3:':3',4:':4'}
    if grid%3==0:marks.update({1/6:':1/6',1/3:':1/3',2/3:':2/3'})
    if grid%8==0:marks[.125]=':1/8'
    lengths={round(k*grid):v for k,v in marks.items() if abs(round(k*grid)-k*grid)<1e-6}
    length=round(bar*grid)
    pos=(phase+notes[0][0])%length
    out=[];glyphs=[]
    def emit(m,d):
        nonlocal pos
        assert d>=0
        while d:
            part=min(d,length-pos)
            if part not in lengths:
                if pos%grid:part=min(part,grid-pos%grid)
                part=max((k for k in lengths if k<=part),default=part)
            d-=part
            n=degree(m,r)+lengths.get(part,':'+str(Fraction(int(part),grid)))
            if m!=None and d:n+='~'
            out.append(n);glyphs.append(part)
            pos+=part
            if pos==length:out.append('|');pos=0
    for i,(a,b,m,*_) in enumerate(notes):
        c=notes[i+1][0] if i<len(notes)-1 else (final or b)
        assert a<b<=c,(a,b,c)
        emit(m,b-a);emit(None,c-b)
    return ' '.join(out),glyphs
def fit(ms):
    lo,hi=min(ms),max(ms)
    def cost(k):
        return 100*(max(0,60-lo-k)+max(0,hi+k-97))+(14 if k%12 else 0)+abs(statistics.median(ms)+k-74)*.4
    move=min(range(-48,49),key=cost)
    assert lo+move>=60 and hi+move<=97,(lo,hi)
    return move
def root_for(ms):
    def rate(k):
        return sum((m-k)%12 in [1,3,6,8,10] for m in ms)*2+abs(k+4-statistics.median(ms))*.13
    return min(range(60,84),key=rate)
def bounds(points,x):
    from bisect import bisect_right
    i=max(0,min(len(points)-2,bisect_right(points,[x,float('inf')])-1))
    (a,t),(b,u)=points[i:i+2]
    return t+(x-a)*(u-t)/(b-a)
def roundline(data):
    return [[float(round(x,8)),float(round(y,8))] for x,y in data]

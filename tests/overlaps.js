/* Editorial audit only. It never modifies the catalog. Six-note interval
   index, bounded search and linear fit adapted from Antigravity's review.
   Use independent written beats here, never matchTempo or recording speeds. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
function findOverlaps(scores) {
  if (!Array.isArray(scores) || scores.length < 2) return [];
  const N = scores.length;
  const K = 248832; // 12^5
  const MAX_DF = Math.max(12, Math.min(32, Math.floor(N * 0.015)));
  const MAX_PER_SCORE = 3;

  // 1. 清洗并压缩存储（只读，不修改输入）
  const clean = new Array(N);
  for (let s = 0; s < N; s++) {
    const item = scores[s];
    const src = item && Array.isArray(item.notes) ? item.notes : [];
    const bs = [], pcs = [], origIdx = [];
    for (let i = 0; i < src.length; i++) {
      const n = src[i];
      if (!n || !Number.isFinite(n.beat) || !Number.isFinite(n.m)) continue;
      if (bs.length && n.beat <= bs[bs.length - 1]) continue;
      bs.push(n.beat);
      pcs.push(((Math.round(n.m) % 12) + 12) % 12);
      origIdx.push(i);
    }
    clean[s] = {
      id: item ? item.id : s,
      len: bs.length,
      beat: Float64Array.from(bs),
      pc: Uint8Array.from(pcs),
      origIdx: Int32Array.from(origIdx),
    };
  }

  // 计算 6 音（5 音程）整型键，过滤同音重复与单调弱信息短动机
  const shingleKey = (pc, i) => {
    let k = 0, pcMask = 1 << pc[i], intMask = 0, zeros = 0;
    for (let t = 0; t < 5; t++) {
      const p1 = pc[i + t], p2 = pc[i + t + 1];
      const d = (p2 - p1 + 12) % 12;
      k = k * 12 + d;
      pcMask |= 1 << p2;
      if (d === 0) zeros++;
      else intMask |= 1 << d;
    }
    if (zeros >= 3) return -1;
    let pcs = 0, ints = 0;
    for (let x = pcMask; x; x &= x - 1) pcs++;
    for (let x = intMask; x; x &= x - 1) ints++;
    return pcs >= 3 && ints >= 2 ? k : -1;
  };

  // 2. Pass 1：统计全库 DF 与受限词频（构建停用表，规避常见短动机）
  const df = new Int32Array(K);
  const occ = new Int32Array(K);
  const lastS = new Int32Array(K).fill(-1);
  const perS = new Uint8Array(K);
  for (let s = 0; s < N; s++) {
    const sc = clean[s];
    for (let i = 0; i <= sc.len - 6; i++) {
      const k = shingleKey(sc.pc, i);
      if (k < 0) continue;
      if (lastS[k] !== s) { lastS[k] = s; perS[k] = 1; df[k]++; occ[k]++; }
      else if (perS[k] < MAX_PER_SCORE) { perS[k]++; occ[k]++; }
    }
  }

  // 3. Pass 2：构建扁平 CSR 倒排索引（仅保留 2 <= df <= MAX_DF 的罕见动机）
  const offsets = new Int32Array(K + 1);
  let totalPost = 0;
  for (let k = 0; k < K; k++) {
    offsets[k] = totalPost;
    if (df[k] >= 2 && df[k] <= MAX_DF) totalPost += occ[k];
  }
  offsets[K] = totalPost;
  if (!totalPost) return [];

  const postScore = new Int32Array(totalPost);
  const postPos = new Int32Array(totalPost);
  const cursor = offsets.slice(0, K);
  lastS.fill(-1);
  for (let s = 0; s < N; s++) {
    const sc = clean[s];
    for (let i = 0; i <= sc.len - 6; i++) {
      const k = shingleKey(sc.pc, i);
      if (k < 0 || df[k] < 2 || df[k] > MAX_DF) continue;
      if (lastS[k] !== s) { lastS[k] = s; perS[k] = 1; }
      else if (perS[k] < MAX_PER_SCORE) perS[k]++;
      else continue;
      const p = cursor[k]++;
      postScore[p] = s;
      postPos[p] = i;
    }
  }

  // 4. 稀疏桶内投票收集候选 (a, b, shift) 及锚点
  const pairVotes = new Map();
  for (let k = 0; k < K; k++) {
    const start = offsets[k], end = offsets[k + 1];
    if (end - start < 2) continue;
    for (let p = start; p < end; p++) {
      const a = postScore[p], posA = postPos[p], A = clean[a];
      const spanA = A.beat[posA + 5] - A.beat[posA];
      const midA = (A.beat[posA + 2] - A.beat[posA]) / spanA;
      for (let q = p + 1; q < end; q++) {
        const b = postScore[q];
        if (b === a) continue; // postScore 递增，必有 a < b
        const posB = postPos[q], B = clean[b];
        const spanB = B.beat[posB + 5] - B.beat[posB];
        const ratio = spanB / spanA;
        if (ratio < 0.2 || ratio > 5.0) continue;
        const midB = (B.beat[posB + 2] - B.beat[posB]) / spanB;
        if (Math.abs(midA - midB) > 0.25) continue;
        const shift = (B.pc[posB] - A.pc[posA] + 12) % 12;
        const pk = (a * N + b) * 12 + shift;
        let rec = pairVotes.get(pk);
        if (!rec) pairVotes.set(pk, (rec = { a, b, shift, count: 0, anchors: [] }));
        rec.count++;
        const anc = rec.anchors;
        if (anc.length < 8 && (!anc.length || anc.every(([x,y])=>Math.abs(posA-x)>=6||Math.abs(posB-y)>=6))) {
          anc.push([posA, posB, ratio]);
        }
      }
    }
  }

  // 5. 有界双向锚点扩展与 OLS 线性拍比验证
  const STEPS = [[1, 1], [2, 1], [1, 2], [2, 2], [3, 1], [1, 3]];
  const extend = (A, B, shift, sA, sB, r, off, tol) => {
    const bwd = [], fwd = [];
    for (let ia = sA, ib = sB; ;) {
      let hit = false;
      for (const [da, db] of STEPS) {
        const na = ia - da, nb = ib - db;
        if (na < 0 || nb < 0 || (B.pc[nb] - A.pc[na] + 12) % 12 !== shift) continue;
        const lr = (B.beat[ib] - B.beat[nb]) / (r * (A.beat[ia] - A.beat[na]));
        if (lr < 0.45 || lr > 2.2 || Math.abs(B.beat[nb] - (off + r * A.beat[na])) > tol) continue;
        bwd.push(na, nb); ia = na; ib = nb; hit = true; break;
      }
      if (!hit) break;
    }
    for (let ia = sA + 5, ib = sB + 5; ;) {
      let hit = false;
      for (const [da, db] of STEPS) {
        const na = ia + da, nb = ib + db;
        if (na >= A.len || nb >= B.len || (B.pc[nb] - A.pc[na] + 12) % 12 !== shift) continue;
        const lr = (B.beat[nb] - B.beat[ib]) / (r * (A.beat[na] - A.beat[ia]));
        if (lr < 0.45 || lr > 2.2 || Math.abs(B.beat[nb] - (off + r * A.beat[na])) > tol) continue;
        fwd.push(na, nb); ia = na; ib = nb; hit = true; break;
      }
      if (!hit) break;
    }
    const ps = [];
    for (let i = bwd.length - 2; i >= 0; i -= 2) ps.push(bwd[i], bwd[i + 1]);
    for (let t = 0; t < 6; t++) ps.push(sA + t, sB + t);
    for (let i = 0; i < fwd.length; i++) ps.push(fwd[i]);
    return ps;
  };
  const fitLine = (A, B, ps) => {
    const m = ps.length >> 1;
    let sa = 0, sb = 0, num = 0, den = 0;
    for (let i = 0; i < ps.length; i += 2) { sa += A.beat[ps[i]]; sb += B.beat[ps[i + 1]]; }
    const ma = sa / m, mb = sb / m;
    for (let i = 0; i < ps.length; i += 2) {
      const da = A.beat[ps[i]] - ma;
      num += da * (B.beat[ps[i + 1]] - mb); den += da * da;
    }
    if (den <= 1e-9) return null;
    const r = num / den;
    return { r, off: mb - r * ma };
  };

  const bestPerPair = new Map();
  for (const rec of pairVotes.values()) {
    if (rec.count < 2) continue;
    const A = clean[rec.a], B = clean[rec.b];
    for (const [sA, sB, seedR] of rec.anchors) {
      const seedOff = B.beat[sB] - seedR * A.beat[sA];
      let ps = extend(A, B, rec.shift, sA, sB, seedR, seedOff, Math.max(0.75, 0.9 * seedR));
      const f1 = ps.length >= 20 ? fitLine(A, B, ps) : null;
      if (!f1 || f1.r < 0.25 || f1.r > 4.0) continue;
      ps = extend(A, B, rec.shift, sA, sB, f1.r, f1.off, Math.max(0.55, 0.65 * f1.r));
      const m = ps.length >> 1;
      if(m<14)continue;
      const f2=fitLine(A,B,ps),a0=ps[0],b0=ps[1],a1=ps.at(-2),b1=ps.at(-1);
      const localCov=m/Math.max(a1-a0+1,b1-b0+1);
      if(!f2||localCov<.78||m<18&&Math.min(m/A.len,m/B.len)<.5)continue;
      const span=B.beat[b1]-B.beat[b0];
      let err2=0;
      const pcs=new Set(),ints=new Set();
      for(let j=0;j<ps.length;j+=2){
        const k=ps[j],pitch=A.pc[k];
        err2+=(f2.off+f2.r*A.beat[k]-B.beat[ps[j+1]])**2;
        pcs.add(pitch);
        if(j>0&&pitch!==A.pc[ps[j-2]])ints.add((pitch-A.pc[ps[j-2]]+12)%12);
      }
      const rmse=Math.sqrt(err2/m);
      if(rmse/Math.max(.5,f2.r)>.45||rmse/span>.04||ints.size<3||pcs.size<4&&m<20)continue;
      const pairKey=rec.a*N+rec.b,rank=m*localCov;
      if((bestPerPair.get(pairKey)?.rank||0)>=rank)continue;
      const range=(s,i,j)=>({startIndex:s.origIdx[i],endIndex:s.origIdx[j],startBeat:s.beat[i],endBeat:s.beat[j]});
      bestPerPair.set(pairKey,{rank,aId:A.id,bId:B.id,aRange:range(A,a0,a1),bRange:range(B,b0,b1),shift:rec.shift,beatRatio:f2.r,matches:m,localCov,covA:m/A.len,covB:m/B.len});
    }
  }
  return [...bestPerPair.values()].sort((a,b)=>b.rank-a.rank);
}

function verify(){
  const pitches=[0,2,4,7,9,7,4,5,4,2,0,7,9,11,0,9,7,5,4,7,2,4,5,2,0];
  const durations=[1,.5,.5,1,1,.5,.5,1,1,1,1.5,.5,1,.5,.5,1,1,.5,.5,1,1,.5,.5,1,1];
  function notes(pitch,ds,start=0){
    return pitch.map((m,i)=>{const beat=start;start+=ds[i%ds.length];return Object.freeze({m,beat});});
  }
  const a=notes(pitches,durations);
  const b=a.map(({m,beat},i)=>({m:m+5+(i===3?12:i===14?-12:0),beat:10.5+beat*.75+[0,.06,-.06][i%3]})).filter((_,i)=>i!==8&&i!==17);
  const [pair]=findOverlaps([{id:'4/4',notes:a},{id:'6/8',notes:b}]);
  assert.ok(pair&&pair.shift===5&&Math.abs(pair.beatRatio-.75)<.03&&pair.matches>=22&&pair.covB>.95);
  // Independent tails avoid manufacturing identical songs with a repeating mod-12 seed.
  let seed=91488;
  const fragment=n=>Array.from({length:n},()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)>>>12)%12);
  const short=Array.from({length:16},(_,id)=>({id,notes:notes([...fragment(14),0,2,4,5,7,5,4,2,...fragment(14)],[1,.5,1.5,1])}));
  assert.equal(findOverlaps(short).length,0);
  const full=Object.freeze({id:'long',notes:Object.freeze(notes([...fragment(50),...pitches,...fragment(45)],durations))});
  const clip=Object.freeze({id:'clip',notes:Object.freeze(notes(pitches.map(x=>x-3),durations.map(d=>d*2),4).filter((_,i)=>i!==12))});
  const [part]=findOverlaps([full,clip]);
  assert.ok(part&&part.shift===9&&Math.abs(part.beatRatio-2)<.05&&part.aRange.startIndex===50&&part.covB>=.95&&part.covA<.3);
}
verify();
global.window=global;
for(const f of ['core','rhythm','library','assets/pop','catalog','assets/jay','easybook','assets/world','collections'])require('../'+f+'.js');
const songs=new Map(Wind.library.map(s=>[s.id,s]));
const scores=[...songs.values()].map(s=>{
  const ns=Wind.parse(s.src,s.root,s.meter);
  return {id:s.id,notes:ns.filter((n,i)=>n.m!=null&&!ns[i-1]?.tie).map(({m,beat})=>({m,beat}))};
});
const seen=new Map();
for(const {id,notes} of scores){
  const key=notes.map(n=>[n.m,Math.round(n.beat*240)]).join('|');
  assert.ok(!seen.has(key),'identical attacks '+id+' & '+seen.get(key));
  seen.set(key,id);
}
const start=performance.now();
const hits=findOverlaps(scores);
const labels=id=>songs.get(id).name+' / '+songs.get(id).author;
const rows=hits.map(x=>({...x,left:labels(x.aId),right:labels(x.bId)}));
fs.writeFileSync(__dirname+'/results/overlaps.json',JSON.stringify(rows,null,2));
console.log({scores:scores.length,hits:rows.length,elapsedMs:Math.round(performance.now()-start),maxRSSMB:Math.round(process.resourceUsage().maxRSS/1024)});
for(const x of rows.slice(0,30))console.log(x.left,'|',x.right,x.matches,Math.round(x.covA*100),Math.round(x.covB*100));

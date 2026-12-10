const assert=require('node:assert/strict'),E=require('./linkage_engine');
let date=k=>`${Math.floor(k/12)}-${String(k%12+1).padStart(2,'0')}-01`,start=1990*12,asof='2026-12-10',end=E.key(asof,'M')-1;
let val=k=>Math.sin(k*.43)+Math.cos(k*.113)+Math.sin(k*.81)*.3;
let rows=Array.from({length:end-start+1},(_,i)=>[date(start+i),val(start+i)]), lagged=rows.map(([d],i)=>[d,val(start+i-3)]);
let db={PCEC96:{valid:true,rows,freq:'M',unit:'%'},TW_EXPORT:{valid:true,rows:lagged,freq:'M',unit:'%'}};
let read=id=>db[id];let r=E.evaluate('trade',read,asof,10);assert.equal(r.status,'ready');assert.equal(r.best.lag,3);assert.ok(Math.abs(r.best.r-1)<1e-9);assert.ok(r.lags.every(x=>x.n===r.lagN));assert.equal(r.points.length,120);assert.equal(r.rolling.at(-1).period,'2026-11');
// Reverse direction must be negative lag, not sign of correlation.
db.TW_EXPORT.rows=rows.map(([d],i)=>[d,val(start+i+2)]);assert.equal(E.evaluate('trade',read,asof,10).best.lag,-2);
db.TW_EXPORT.rows=rows.map(([d],i)=>[d,-val(start+i-3)]);let inv=E.evaluate('trade',read,asof,10);assert.equal(inv.best.lag,3);assert.ok(inv.best.r<-.9999);
db.TW_EXPORT.rows=lagged;db.PCEC96.rows=rows.filter(x=>x[0]!=='2026-09-01');let missing=E.evaluate('trade',read,asof,10);assert.equal(missing.direction.us.state,'unknown');assert.equal(missing.rolling.at(-1).r,null);assert.equal(missing.points.find(p=>p.period==='2026-09').us,null);assert.ok(missing.lagN<r.lagN||missing.lagN===r.lagN); // recent gap lies outside some lag target windows
let future=E.aggregate({freq:'M',rows:[['2026-11-01',2],['2026-12-01',3],['2027-01-01',4]]},'M',asof);assert.equal(future.size,1);
assert.equal(E.aggregate({freq:'M',rows:[['2026-07-01',1],['2026-08-01',2],['2026-09-01',3]]},'Q',asof).get(2026*4+2),2);
assert.equal(E.aggregate({freq:'M',rows:[['2026-07-01',1],['2026-09-01',3]]},'Q',asof).size,0);
assert.equal(E.aggregate({freq:'Q',rows:[['2026-08-01',1]]},'Q',asof).size,0);
let daily=Array.from({length:30},(_,i)=>[`2026-11-${String(i+1).padStart(2,'0')}`,4]);assert.equal(E.aggregate({freq:'D',rows:daily},'M',asof).size,1);assert.equal(E.aggregate({freq:'D',rows:daily.slice(1)},'M',asof).size,0);
assert.equal(E.corr([1,1,1],[1,2,3]),null);assert.equal(E.aggregate({freq:'M',rows:[['2026-11-31',3],['2026-10-01',2],['2026-10-01',2]]},'M',asof).size,0);
db.PCEC96.rows=rows;db.TW_EXPORT.valid=false;assert.equal(E.evaluate('trade',read,asof,10).status,'unknown');db.TW_EXPORT.valid=true;db.TW_EXPORT.rows=lagged.slice(-12);let small=E.evaluate('trade',read,asof,10);assert.equal(small.sync,null);assert.equal(small.best,null);
let z=E.standardize(r.points),vs=z.filter(x=>Number.isFinite(x.us));assert.ok(Math.abs(vs.reduce((s,x)=>s+x.us,0)/vs.length)<1e-10);assert.ok(Math.abs(vs.reduce((s,x)=>s+x.us*x.us,0)/vs.length-1)<1e-10);
assert.equal(E.pairs.length,9);console.log('PASS V12: 9 pairs, +/- lags, negative correlation, same lag sample dates, missing periods, completed periods, daily completeness, constant series, minimum sample, invalid data, Z-score.');

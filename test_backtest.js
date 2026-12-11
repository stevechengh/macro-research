const assert=require('node:assert/strict'), H=require('./backtest_engine'), E=require('./theory_engine');
const q={id:'GDPC1',freq:'Q',mode:'level'}, m={id:'UNRATE',freq:'M',mode:'level'};
assert.deepEqual(H.dates('2000-01','2000-03'),['2000-01-31','2000-02-29','2000-03-31']);
assert.deepEqual(H.available([['2000-01-01',100],['2000-04-01',200]],q,'2000-05-31','revised'),[['2000-01-01',100]]);
assert.equal(H.available([['2000-01-01',100]],q,'2000-04-30','revised').length,0);
let v=[['2000-01-01',10,'2000-02-10','2000-05-01'],['2000-01-01',20,'2000-05-02','9999-12-31'],['2000-06-01',99,'2000-01-01','9999-12-31']];
assert.deepEqual(H.available(v,m,'2000-03-31','vintage'),[['2000-01-01',10]]);assert.deepEqual(H.available(v,m,'2000-05-31','vintage'),[['2000-01-01',20]]);assert.deepEqual(H.available(v,m,'2000-01-31','vintage'),[]);assert.deepEqual(H.available([['2000-01-01',55]],m,'2000-05-31','vintage'),[]);
assert.equal(H.context([m],{UNRATE:[['2000-01-01',4]]},'2001-01-31','revised').get('UNRATE'),null);
assert.equal(H.run([],{},'2000-05-31','revised',E).i,-1);
let dates=H.dates('2000-01','2001-03'),labels=dates.map((d,i)=>[d,i>=6&&i<=8?1:0]);let rows=dates.map((d,i)=>({date:d,i:i===7?3:i===8?-1:i===10?0:1,alert:[1,7,10,14].includes(i),ready:true}));let a=H.evaluate(rows,labels);assert.equal(a.stats.tp,1);assert.equal(a.stats.fn,1);assert.equal(a.stats.unknown,1);assert.equal(a.stats.fp,0);assert.equal(a.stats.alarmTrue,2);assert.equal(a.stats.alarmCensored,2);assert.equal(a.events[0].lead,5);assert.equal(a.events[0].delay,1);assert.equal(a.events[0].recoveryDelay,2);let b=H.evaluate(rows,[...labels,...H.dates('2001-04','2001-09').map(d=>[d,0])]);assert.equal(b.stats.alarmFalse,2);assert.equal(b.stats.alarmCensored,0);assert.equal(H.evaluate(rows,[]).stats.unlabeled,15);
// Changing any future observation or vintage must not change the prior result.
let a1=H.run([q,m],{GDPC1:[['1999-01-01',10],['2000-01-01',12]],UNRATE:v},'2000-05-31','revised',E);let a2=H.run([q,m],{GDPC1:[['1999-01-01',10],['2000-01-01',12],['2000-10-01',999]],UNRATE:v},'2000-05-31','revised',E);assert.deepEqual(a1,a2);
console.log('PASS: leap month, release lag, vintage selection, no latest fallback, stale/missing, event lead/delay, confusion counts, unknown/censoring, future-observation isolation. Synthetic tests.');

// A missing year-ago endpoint must not reuse an older transformed month.
const ydef={id:'CPIAUCSL',freq:'M',mode:'yoy'};
const yr=[['2024-01-01',100],['2025-01-01',110],['2025-02-01',120]];
assert.equal(H.context([ydef],{CPIAUCSL:yr},'2025-04-01','revised').get('CPIAUCSL'),null);
console.log('PASS V15.1j missing latest YoY endpoint protection');
// V15.3a: quarter age from END; release lags and live gate unchanged.
const oldQ=[['1999-10-01',100],['2000-01-01',102],['2000-04-01',999]];
let hq=H.context([q],{GDPC1:oldQ},'2000-06-30','revised');assert.equal(hq.get('GDPC1','level',1).v,102);assert.equal(hq.diagnostics().find(x=>x.id==='GDPC1').age_days,91);
assert.equal(H.context([q],{GDPC1:oldQ.slice(0,2)},'2000-10-01','revised').get('GDPC1'),null);
assert.equal(H.context([q],{GDPC1:oldQ.slice(0,2)},'2000-06-30','live').get('GDPC1'),null);
let miss=H.context([q],{},'2000-06-30','revised');assert.equal(miss.get('GDPC1'),null);assert.equal(miss.diagnostics().find(x=>x.id==='GDPC1').status,'NO_SERIES');
let early=H.context([q],{GDPC1:[['2000-04-01',100]]},'2000-06-30','revised');assert.equal(early.get('GDPC1'),null);assert.equal(early.diagnostics().find(x=>x.id==='GDPC1').status,'NOT_AVAILABLE_AS_OF');
let stale=H.context([q],{GDPC1:oldQ.slice(0,2)},'2001-01-31','revised');assert.equal(stale.get('GDPC1'),null);assert.equal(stale.diagnostics().find(x=>x.id==='GDPC1').status,'STALE');
console.log('PASS historical period-end age, unchanged live policy, no early-release leakage, diagnostic categories');

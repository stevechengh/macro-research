const assert=require('node:assert/strict'),C=require('./calibration_engine'),T=require('./theory_engine'),H=require('./backtest_engine');
const dates=(m)=>`2020-${String(m).padStart(2,'0')}-01`;
const a=(i,sub=1,contract=false)=>({i,sub,s:{contract}});
let s=C.step(null,a(1),dates(1));assert.equal(s.i,1);
s=C.step(s,a(2),dates(2));assert.equal(s.i,1);assert.equal(s.pending,2);assert.equal(s.sub,-1);
let s2=C.step(s,a(2),dates(2));assert.equal(s2.count,0); // caller recomputes from prior month; direct duplicate resets, never advances counter
s=C.step(s,a(2),dates(3));assert.equal(s.i,2);assert.equal(s.pending,-1);
s=C.step(s,a(3,0,true),dates(4));assert.equal(s.i,3);assert.equal(s.sub,0);
s=C.step(s,a(-1),dates(5));assert.equal(s.i,-1);
s=C.step(s,a(0),dates(6));assert.equal(s.i,0);
const row=(i,d)=>({...a(i),date:d,anchor:d,rules:[]});
let rr=C.replay([row(1,dates(1)),row(2,dates(2)),{...row(2,dates(3)),anchor:dates(2)},row(2,dates(3))],2);assert.deepEqual(rr.map(r=>r.i),[1,1,1,2]);
let labels=C.twLabels(),map=new Map(labels);assert.equal(map.get('2022-01-01'),0);assert.equal(map.get('2022-02-01'),1);assert.equal(map.get('2023-04-01'),1);assert.equal(map.has('2023-05-01'),false);assert.equal(map.get('2020-04-01'),0);
let vals={};const x=(v,prev,date='2023-03-01')=>({v,prev,delta:v-prev,date});function context(){return {get:id=>vals[id]||null,history:(id,n)=>id==='TW_SCORE'?Array.from({length:n},(_,i)=>[`2022-${String(i+1).padStart(2,'0')}-01`,vals.TW_SCORE?.prev??18]):null}}
assert.equal(C.tw(context()).i,-1);vals={TW_LEAD:x(99,98),TW_COIN:x(99,98),TW_SCORE:x(18,15),TW_IP:x(-2,-6),TW_EXPORT:x(-1,-10),TW_PMI:x(49,45)};assert.equal(C.tw(context()).i,0);
vals={TW_LEAD:x(99,100),TW_COIN:x(99,100),TW_SCORE:x(16,24),TW_IP:x(-4,-1),TW_EXPORT:x(-2,2)};assert.equal(C.tw(context()).i,3);
vals.TW_LEAD=x(99,98);assert.equal(C.tw(context()).sub,2); // low score, production weak but leading improving
vals={TW_LEAD:x(102,100),TW_COIN:x(104,100),TW_SCORE:x(35,30),TW_IP:x(5,4),TW_EXPORT:x(4,3)};assert.equal(C.tw(context()).i,2);
vals.TW_SCORE=x(28,26);assert.equal(C.tw(context()).i,1);vals.TW_SCORE=x(28,26,'2023-02-01');assert.equal(C.tw(context()).i,-1);
vals.TW_SCORE=x(99,26);assert.equal(C.tw(context()).i,-1);
// Unknown is penalized, no labels fabricated after official range.
let m=C.metrics([{date:'2022-02-28',i:-1},{date:'2022-03-31',i:3},{date:'2020-04-30',i:1},{date:'2023-05-31',i:3}],labels);assert.equal(m.uPos,1);assert.equal(m.unlabeled,1);assert.equal(m.score,.75);
let synthetic=H.dates('2000-01','2006-12').map((d,i)=>row(i%24<8?3:1,d));let sl=synthetic.map(r=>[r.date,r.i===3?1:0]);let z=C.calibrate(synthetic,sl,'2004-01');assert.ok(z.chosen);assert.ok(z.testEligible);let zz=C.calibrate(synthetic,sl.map(([d,v])=>[d,d>='2004-01'?1-v:v]),'2004-01');assert.equal(z.chosen,zz.chosen);assert.equal(C.calibrate(synthetic.slice(0,4),sl,'2004-01').chosen,null);
let st=C.ruleStats([{date:'2023-04-30',rules:[{id:'H',title:'test',group:'榮景風險',state:true},{id:'L',title:'long',group:'長期循環',state:true}]}],labels);assert.equal(st[0].unscored,1);assert.equal(st[1].unscored,1);
// V8 must not use the undocumented investment threshold.
const base={run:()=>({s:{investmentDrop:true},i:2,sub:2,title:'baseline',rules:[]}),select:s=>{assert.equal(s.investmentDrop,null);return [2,1,'test']}};assert.equal(C.us({get:()=>null},base).sub,1);
console.log('PASS V8: TW four phases / bottom / alignment / range, NDC boundary and unlabeled dates, state persistence, shock, unknown, calibration isolation, rule censoring, D02 exclusion. Synthetic tests.');

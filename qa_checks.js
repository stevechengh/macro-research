/* QA runner for the actual embedded browser transform, not a duplicate implementation.
   Input via stdin; no network or DOM. */
const fs=require('node:fs'), vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2],'utf8');
function extract(start,end){let a=html.indexOf(start),b=html.indexOf(end,a+start.length);if(a<0||b<0)throw Error('Missing embedded function '+start);return html.slice(a,b)}
const ctx=vm.createContext({});vm.runInContext(extract('function period(d,f){','function clean(rows)')+extract('function transforms(rows,f,mode){','function series(id,mode)') ,ctx);
let inputs=JSON.parse(fs.readFileSync(0,'utf8')),results={};
for(let [id,obj] of Object.entries(inputs)){
 const modes=obj.freq==='Q'?['yoy','qoq','saar']:['yoy','mom','maar'];
 results[id]=Object.fromEntries(modes.map(m=>[m,ctx.transforms(obj.rows,obj.freq,m)]));
}
const t=ctx.transforms;
assert.equal(t([['2025-01-01',100],['2025-03-01',120]],'M','mom').length,0);
assert.equal(t([['2025-01-01',100],['2025-01-01',101],['2025-02-01',120]],'M','mom').length,0);
assert.equal(t([['2025-01-01',0],['2025-02-01',120]],'M','mom').length,0);
assert.ok(Math.abs(t([['2025-01-01',100],['2025-04-01',102]],'Q','saar')[0][1]-8.243216)<1e-8);
const H=require('./backtest_engine');
const h=H.context([{id:'ICSA',freq:'W',mode:'level'}],{ICSA:Array.from({length:8},(_,i)=>[new Date(Date.UTC(2026,0,3+i*7)).toISOString().slice(0,10),100000+i*1000])},'2026-02-28','revised').get('ICSA');
assert.equal(h.v,105500);assert.equal(h.prev,101500);
const L=require('./linkage_engine');assert.ok(Math.abs(L.corr([1,2,3],[2,4,6])-1)<1e-10);assert.equal(L.corr([1,1,1],[2,4,6]),null);
console.log(JSON.stringify({results,fixture_checks:8}));

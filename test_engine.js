const assert=require('node:assert/strict'); const E=require('./theory_engine');
const base={ready:true,contract:false,improve:false,priorWeak:false,expansion:true,lateRisk:false,earlyHeat:false,stable:false,recoveryBreadth:false,bottom:false,weakLabor:false,fallingDemand:false,down5:false,investmentDrop:false};
const cases=[
 ['R1',{priorWeak:true,improve:true,expansion:false},0,0],['R2',{priorWeak:true,improve:true,expansion:false,recoveryBreadth:true},0,1],['R3',{priorWeak:true,improve:true,recoveryBreadth:true},0,2],
 ['G1',{improve:true},1,0],['G2',{stable:true},1,1],['G3',{fallingDemand:true},1,2],
 ['H1',{earlyHeat:true},2,0],['H2',{lateRisk:true},2,1],['H3',{lateRisk:true,down5:true},2,2],
 ['D1',{contract:true,expansion:false},3,0],['D2',{contract:true,expansion:false,fallingDemand:true,weakLabor:true},3,1],['D3',{contract:true,expansion:false,bottom:true},3,2],
 ['missing',{ready:false},-1,-1],['mixed',{expansion:false},-1,-1],['partial growth',{stable:true,earlyHeat:null},1,-1],['conflict priority',{contract:true,lateRisk:true},3,0]];
for(const [name,patch,i,sub] of cases)assert.deepEqual(E.select({...base,...patch}).slice(0,2),[i,sub],name);
const missing={get:()=>null,history:()=>null,aligned:()=>false,manual:null,rd:null};let m=E.run(missing);assert.equal(m.i,-1);assert(m.rules.every(r=>r.state===null));assert.equal(m.rules.length,25);assert.equal(E.all(true,null),null);assert.equal(E.any(false,null),null);assert.equal(E.all(null,false),false);
const x=(v,prev,date='2026-07-01',f='Q')=>({v,prev,delta:v-prev,date,f});
const map={GDPC1:x(3,2),PCECC96:x(3,2),GPDIC1:x(4,3),UNRATE:x(4,4,'2026-10-01','M'),ICSA:x(200000,210000,'2026-11-28','W'),PAYEMS:x(2,1,'2026-10-01','M'),PRFIC1:x(2,1),Y033RX1Q020SBEA:x(3,2),PCEC96:x(3,2,'2026-10-01','M'),DSPIC96:x(4,3,'2026-10-01','M'),PSAVERT:x(5,4,'2026-10-01','M'),PCEPILFE:x(2,2,'2026-10-01','M'),PCEDGC96:x(3,2,'2026-10-01','M')};
const ctx={get:(id)=>map[id]||null,history:()=>null,manual:null,rd:null,aligned:(...a)=>a.every(Boolean)&&a.every(z=>z.date===a[0].date&&z.f===a[0].f)};let a=E.run(ctx);assert.equal(a.i,1);assert.equal(a.rules.find(r=>r.id==='D02').state,null);map.PCECC96=x(3,2,'2026-04-01');assert.equal(E.run(ctx).i,-1);
// five declines vs four declines, and strict reset after rebound
for(let arr of [[6,5,4,3,2,1],[6,5,4,3,2,3],[6,5,4,3,2,2]]){let r=E.run({...missing,history:(id,n)=>id==='PCECC96'&&n===6?arr.map((v,i)=>['2025Q'+i,v]):null});assert.equal(r.rules.find(r=>r.id==='D01').state,arr[5]===1);}
console.log('PASS: 16 selector paths, missing/tri-state, integrated growth, period mismatch, five-decline checks; synthetic cases only.');

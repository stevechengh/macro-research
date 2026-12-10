/* V11 descriptive historical analogs and conditional scenario paths, not forecasts. */
const ScenarioEngine=(()=>{
const catalog={US:[['GDPC1','實質 GDP','Q'],['PCECC96','實質消費','Q'],['GPDIC1','實質民間投資','Q'],['UNRATE','失業率','M'],['PCEPILFE','核心 PCE 通膨','M'],['PAYEMS','非農就業','M']],TW:[['TW_GDP','實質 GDP','Q'],['TW_CONS','實質消費','Q'],['TW_INV','實質固定資本形成','Q'],['TW_UNEMP','失業率','M'],['TW_CPI','CPI 通膨','M'],['TW_IP','工業生產','M']]};
const finite=Number.isFinite,mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
const qkey=d=>+d.slice(0,4)*4+Math.floor((+d.slice(5,7)-1)/3);
const qlabel=q=>`${Math.floor(q/4)} Q${q%4+1}`;
const qend=q=>new Date(Date.UTC(Math.floor(q/4),(q%4+1)*3,0)).toISOString().slice(0,10);
const quantile=(arr,p)=>{let a=[...arr].sort((x,y)=>x-y),i=(a.length-1)*p,j=Math.floor(i);return a[j]+(a[Math.min(j+1,a.length-1)]-a[j])*(i-j)};
function quarterly(entry,f,asof){let out=new Map(),group=new Map(),now=qkey(asof);for(let row of entry?.rows||[]){if(!Array.isArray(row)||!/^\d{4}-(0[1-9]|1[0-2])-01$/.test(row[0])||!finite(row[1]))continue;let [d,v]=row,q=qkey(d),m=+d.slice(5,7);if(q>=now||d>asof||(f==='Q'&&(m-1)%3!==0))continue;let a=group.get(q)||[];a.push([d,v]);group.set(q,a)}for(let [q,a] of group){let n=f==='Q'?1:3;if(a.length===n&&new Set(a.map(r=>r[0])).size===n)out.set(q,mean(a.map(r=>r[1])))}return out;}
function watch(country,features){let names=catalog[country].map(x=>x[1]),conditions=[{id:'demand',name:'內需與產出',ids:[0,1,2],positive:true},{id:'labor',name:'就業壓力',ids:[3],positive:false},{id:'activity',name:country==='US'?'就業動能':'製造動能',ids:[5],positive:true}];return conditions.map(c=>{let items=c.ids.map(i=>({name:names[i],delta:features[i].delta,latest:features[i].value}));let dirs=items.map(a=>Math.abs(a.delta)<=.15?'flat':(a.delta>0)===c.positive?'improve':'weaken');return {name:c.name,items,state:dirs.every(x=>x==='improve')?'改善':dirs.every(x=>x==='weaken')?'轉弱':dirs.every(x=>x==='flat')?'持平':'不一致'};});}
function evaluate(country,read,asof,options={}){
 let spec=catalog[country];if(!spec)throw Error('Unsupported country');let count=options.count??8;if(![5,8,12].includes(count))throw Error('Invalid analog count');
 let entries=spec.map(([id,name,freq])=>{let e=read(id);return {id,name,freq,valid:!!e?.valid,source:e?.source||'',url:e?.url||'',fetched:e?.fetched||'',reason:e?.reason||'未取得有效資料',map:quarterly(e,freq,asof)}});
 let evidence=entries.map(({map,...e})=>({...e,latest:map.size?qlabel(Math.max(...map.keys())):'—'}));let base={version:'11.0',country,asof,count,evidence,status:'unknown',matches:[],paths:[],history:[],features:[],watch:[],limitations:'修訂值探索性歷史比較；不是當時可用版本、預測模型、機率或信賴區間。'};
 const stop=(reason,more={})=>({...base,...more,reason});
 if(entries.some(e=>!e.valid||!e.map.size))return stop('必要序列尚未取得有效資料；不產生相似度或未來路徑。');
 let frame=q=>{let vals=entries.map(e=>e.map.get(q)),prev=entries.map(e=>e.map.get(q-1));return vals.every(finite)&&prev.every(finite)?vals.map((v,i)=>({value:v,delta:v-prev[i]})):null;};
 let latest=Math.min(...entries.map(e=>Math.max(...e.map.keys()))),anchor=null,ref;
 for(let q=latest;q>=qkey(asof)-2;q--){let r=frame(q);if(r){anchor=q;ref=r;break;}}
 if(anchor===null)return stop('六項指標最近兩季無法對齊；暫停情境推演。');
 let features=ref.map((f,i)=>({...f,id:entries[i].id,name:entries[i].name,unit:'%',quarter:qlabel(anchor)})),context={anchor:qlabel(anchor),anchorEnd:qend(anchor),features,watch:watch(country,features)};
 let history=[];for(let q=anchor-11;q<=anchor;q++)history.push({quarter:qlabel(q),end:qend(q),value:entries[0].map.get(q)??null});
 // Every candidate's full subsequent one-year path must be strictly before reference quarter.
 let pool=[];let first=Math.max(...entries.map(e=>Math.min(...e.map.keys())))+1;
 for(let q=first;q+4<anchor;q++){let f=frame(q),out=[1,2,3,4].map(h=>entries[0].map.get(q+h));if(f&&out.every(finite))pool.push({q,f,out});}
 if(pool.length<20)return stop('完整歷史候選少於20季，樣本不足。',{...context,history,poolSize:pool.length});
 // Fit scales solely to historical candidate features, never current reference or future outcomes.
 let scale=features.map((_,i)=>['value','delta'].map(k=>{let a=pool.map(p=>p.f[i][k]),m=mean(a);return Math.max(.25,Math.sqrt(mean(a.map(v=>(v-m)**2))))}));
 for(let p of pool){p.parts=p.f.map((x,i)=>Math.sqrt(((x.value-ref[i].value)/scale[i][0])**2/2+((x.delta-ref[i].delta)/scale[i][1])**2/2));p.distance=Math.sqrt(mean(p.parts.map(v=>v*v)));}
 pool.sort((a,b)=>a.distance-b.distance||a.q-b.q);let chosen=[];for(let p of pool){if(chosen.every(a=>Math.abs(a.q-p.q)>=4)){chosen.push(p);if(chosen.length>=count)break;}}
 let matches=chosen.map(p=>({quarter:qlabel(p.q),end:qend(p.q),distance:p.distance,features:p.f.map((f,i)=>({...f,id:entries[i].id,name:entries[i].name,distance:p.parts[i]})),gdp:p.f[0].value,outcomes:p.out.map((v,i)=>({months:(i+1)*3,quarter:qlabel(p.q+i+1),value:v,change:v-p.f[0].value}))}));
 if(chosen.length<5)return stop('可用且相隔至少四季的歷史樣本少於5組；不產生情境曲線。',{...context,history,matches,poolSize:pool.length,scale});
 let paths=[1,2,3,4].map(h=>{let changes=chosen.map(p=>p.out[h-1]-p.f[0].value),g=ref[0].value;return {months:h*3,quarter:qlabel(anchor+h),end:qend(anchor+h),low:g+quantile(changes,.25),base:g+quantile(changes,.5),high:g+quantile(changes,.75),sample:changes.length}});
 return {...base,...context,status:'ready',reason:'依相似歷史季度的後續 GDP 年增率變化，建立條件式參考路徑。',poolSize:pool.length,history,matches,paths,scale:features.map((f,i)=>({id:f.id,level:scale[i][0],delta:scale[i][1]}))};
}
return {catalog,evaluate,quarterly,qkey,qlabel,qend,quantile};})();
if(typeof module!=='undefined')module.exports=ScenarioEngine;

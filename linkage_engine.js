/* V12 descriptive US/TW linkage. No inference of causal effects or predictive claims. */
const LinkageEngine=(()=>{
const pairs=[
 ['gdp','整體景氣｜實質 GDP','GDPC1','TW_GDP','Q','兩國實質產出年增率，觀察景氣同步與背離。'],
 ['cons','內需｜實質民間消費','PCECC96','TW_CONS','Q','兩國家戶需求的成長動能。'],
 ['invest','投資｜民間投資與固定資本形成','GPDIC1','TW_INV','Q','美國民間投資含庫存；台灣固定資本形成含公部門，不是完全相同口徑。'],
 ['trade','需求｜美國消費與台灣出口','PCEC96','TW_EXPORT','M','實質消費與名目全球出口（新台幣）；不是對美出口或直接需求歸因。'],
 ['tech','設備｜美國設備投資與台灣半導體設備進口','Y033RX1Q020SBEA','TW_SEMI','Q','美國實質設備投資 vs 台灣名目半導體設備進口年增率的季度月均值；僅為科技投資代理，非 AI 專屬資料。'],
 ['orders','訂單｜耐久財與台灣外銷訂單動向','DGORDER','TW_ORDER','M','美國名目耐久財訂單年增率 vs 台灣外銷訂單動向擴散指數（家數），不是訂單金額。'],
 ['production','製造｜美國訂單與台灣工業生產','DGORDER','TW_IP','M','名目訂單與實體生產年增率；也受其他國家需求、價格與庫存影響。'],
 ['prices','物價｜兩國 CPI','CPIAUCSL','TW_CPI','M','兩國 CPI 年增率，物價籃子及季節調整口徑可能不同。'],
 ['rates','金融｜美國政策利率與台灣放款利率','DFF','TW_RATE','M','美國有效聯邦基金利率月均值 vs 台灣五大銀行新承做放款平均利率；非台灣央行政策利率。']
].map(([id,name,us,tw,freq,note])=>({id,name,us,tw,freq,note}));
const finite=Number.isFinite,mean=a=>a.reduce((s,v)=>s+v,0)/a.length;
function key(d,f){let y=+d.slice(0,4),m=+d.slice(5,7);return f==='Q'?y*4+Math.floor((m-1)/3):y*12+m-1}
function label(k,f){return f==='Q'?`${Math.floor(k/4)} Q${k%4+1}`:`${Math.floor(k/12)}-${String(k%12+1).padStart(2,'0')}`}
function validDate(d){return typeof d==='string'&&/^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/.test(d)&&!isNaN(Date.parse(d))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d}
function aggregate(entry,target,asof){let out=new Map(),groups=new Map();if(!entry||!['D','M','Q'].includes(entry.freq)||!['M','Q'].includes(target)||entry.freq==='Q'&&target==='M')return out;
 for(let row of entry.rows||[]){if(!Array.isArray(row)||!validDate(row[0])||!finite(row[1]))continue;let [d,v]=row,m=+d.slice(5,7);if(d>=asof||key(d,target)>=key(asof,target)||entry.freq!=='D'&&d.slice(8)!=='01'||entry.freq==='Q'&&(m-1)%3!==0)continue;let k=key(d,target),a=groups.get(k)||[];a.push([d,v]);groups.set(k,a)}
 for(let [k,a] of groups){let n=entry.freq==='D'?(target==='M'?new Date(Date.UTC(Math.floor(k/12),k%12+1,0)).getUTCDate():0):entry.freq==='M'&&target==='Q'?3:1;if(n&&a.length===n&&new Set(a.map(x=>x[0])).size===n)out.set(k,mean(a.map(x=>x[1])))}return out;
}
function corr(a,b){if(a.length!==b.length||a.length<2)return null;let x=mean(a),y=mean(b),xx=0,yy=0,xy=0;for(let i=0;i<a.length;i++){let u=a[i]-x,v=b[i]-y;xx+=u*u;yy+=v*v;xy+=u*v}return xx>1e-12&&yy>1e-12?Math.max(-1,Math.min(1,xy/Math.sqrt(xx*yy))):null}
function direction(map,k,n,eps){let a=Array.from({length:2*n},(_,i)=>map.get(k-2*n+1+i));if(!a.every(finite))return {state:'unknown',delta:null};let prev=mean(a.slice(0,n)),recent=mean(a.slice(n)),delta=recent-prev;return {state:delta>eps?'up':delta< -eps?'down':'flat',delta,prev,recent,window:n}}
function evaluate(id,read,asof,years=10){let p=pairs.find(x=>x.id===id);if(!p||![5,10,20].includes(years)||!validDate(asof))throw Error('Invalid linkage request');let a=read(p.us),b=read(p.tw),f=p.freq,per=f==='Q'?4:12,L=f==='Q'?4:6,min=f==='Q'?16:24;let A=aggregate(a,f,asof),B=aggregate(b,f,asof);let evidence=[a,b].map((e,i)=>({id:i?p.tw:p.us,name:e?.name|| (i?p.tw:p.us),unit:e?.unit||'%',source:e?.source||'',url:e?.url||'',fetched:e?.fetched||'',state:e?.state||'missing',valid:!!e?.valid,latest:(i?B:A).size?label(Math.max(...(i?B:A).keys()),f):'—',reason:e?.reason||''}));let base={version:'12.0',pair:p,asof,years,evidence,status:'unknown',points:[],lags:[],rolling:[],direction:null};let stop=(reason,extra={})=>({...base,...extra,reason});if(!a?.valid||!b?.valid||!A.size||!B.size)return stop('兩國必要資料未取得或過期；暫停連動判斷。');
 let latest=Math.min(Math.max(...A.keys()),Math.max(...B.keys())),anchor=null;for(let k=latest;k>=key(asof,f)-2;k--){if(A.has(k)&&B.has(k)){anchor=k;break}}if(anchor===null)return stop('最近兩個已結束期別無共同觀測值。');
 let first=anchor-years*per+1,points=[];for(let k=first;k<=anchor;k++)points.push({k,period:label(k,f),us:A.get(k)??null,tw:B.get(k)??null});
 let n=f==='Q'?2:3,us=direction(A,anchor,n,a.unit==='指數'?.5:.15),tw=direction(B,anchor,n,b.unit==='指數'?.5:.15);let state=us.state==='unknown'||tw.state==='unknown'?'資料不足':us.state==='up'&&tw.state==='up'?'同步加速／回升':us.state==='down'&&tw.state==='down'?'同步減速／下降':us.state==='up'&&tw.state==='down'||us.state==='down'&&tw.state==='up'?'方向背離':us.state==='flat'&&tw.state==='flat'?'雙方相對持平':'方向不完全一致';
 let common=points.filter(x=>finite(x.us)&&finite(x.tw)),sync=common.length>=min?corr(common.map(x=>x.us),common.map(x=>x.tw)):null;
 // All lags share exactly the same Taiwan dates and all US dates lie inside selected window, <= anchor.
 let eligible=[];for(let k=first+L;k<=anchor-L;k++){if(B.has(k)&&Array.from({length:2*L+1},(_,i)=>k-L+i).every(j=>A.has(j)))eligible.push(k)}
 let lags=Array.from({length:2*L+1},(_,i)=>{let lag=i-L;return {lag,n:eligible.length,r:eligible.length>=min?corr(eligible.map(k=>A.get(k-lag)),eligible.map(k=>B.get(k))):null}});
 let rolling=[],w=f==='Q'?16:36;for(let k=first+w-1;k<=anchor;k++){let rows=points.slice(k-first-w+1,k-first+1);rolling.push({period:label(k,f),k,r:rows.length===w&&rows.every(x=>finite(x.us)&&finite(x.tw))?corr(rows.map(x=>x.us),rows.map(x=>x.tw)):null})}
 let ranked=lags.filter(x=>finite(x.r)).sort((a,b)=>Math.abs(b.r)-Math.abs(a.r)||Math.abs(a.lag)-Math.abs(b.lag)||a.lag-b.lag);let best=ranked[0]||null;
 return {...base,status:'ready',reason:'依共同期間與相同樣本窗口計算描述性關聯。',anchor:label(anchor,f),anchorKey:anchor,points,sync,n:common.length,min,lagN:eligible.length,lags,best,rolling,rollingWindow:w,direction:{state,us,tw},limits:'修訂後資料；相關性與最大絕對相關的時差不代表因果或預測能力。重疊年增率、共同衝擊、樣本選擇均可能造成虛假關聯。'};
}
function standardize(points){let valid=points.filter(p=>finite(p.us)&&finite(p.tw));if(valid.length<2)return points.map(p=>({...p,us:null,tw:null}));let moments=k=>{let a=valid.map(p=>p[k]),m=mean(a);return [m,Math.sqrt(mean(a.map(x=>(x-m)**2)))]};let [mu,su]=moments('us'),[mt,st]=moments('tw');return points.map(p=>({...p,us:finite(p.us)&&finite(p.tw)&&su>1e-12?(p.us-mu)/su:null,tw:finite(p.us)&&finite(p.tw)&&st>1e-12?(p.tw-mt)/st:null}))}
return {pairs,key,label,aggregate,corr,evaluate,standardize};})();
if(typeof module!=='undefined')module.exports=LinkageEngine;

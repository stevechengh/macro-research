/* V14 descriptive markets and hypothetical sensitivity, not trading advice. */
const MarketEngine=(()=>{
 const defs=[
 ['SP500','美國 S&P 500','US','price','點','D','價格指數，不含股息；FRED 僅提供近十年。'],
 ['NASDAQCOM','美國 NASDAQ 綜合指數','US','price','點','D','科技權重較高，但不是純科技指數；不含股息。'],
 ['TAIEX','台灣加權股價指數','TW','price','點','D','證交所發行量加權股價指數，不含股息。'],
 ['CPROFIT','美國企業獲利（含 IVA、CCAdj）','US','growth','%','Q','BEA 全體企業名目獲利年增率，非上市公司 EPS。'],
 ['DGS10','美國10年期公債殖利率','US','rate','%','D','殖利率不是債券價格或 ETF 報酬。'],
 ['DGS2','美國2年期公債殖利率','US','rate','%','D','短天期利率觀察。'],
 ['DRBLACBS','美國商業與工業貸款逾期率','US','quarterRate','%','Q','全體商業銀行季調；貸款逾期率不是信用利差。'],
 ['DRCLACBS','美國消費貸款逾期率','US','quarterRate','%','Q','全體商業銀行季調；包含信用卡與其他消費貸款。'],
 ['BAMLH0A0HYM2','美國高收益債信用利差','US','rate','%','D','信用風險代理，擴大通常代表風險溢酬增加。'],
 ['DTWEXBGS','廣義美元指數','BOTH','price','指數','D','名目貿易加權美元指數，不是 DXY。'],
 ['DEXTAUS','美元兌新台幣','BOTH','price','TWD/USD','D','上升表示美元相對台幣升值；不是 ETF 實際匯率。'],
 ['DCOILWTICO','WTI 原油現貨','BOTH','oil','USD/桶','D','現貨價格，不等同原油期貨 ETF。'],
 ['GOLD','黃金（手動資料）','BOTH','price','USD/盎司','D','使用者匯入美元現貨或指定基準，未獨立核實。']
 ].map(([id,name,region,kind,unit,freq,note])=>({id,name,region,kind,unit,freq,note}));
 const validDate=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d;
 function validateRows(rows,asof,positive=true){let m=new Map();if(!Array.isArray(rows))throw Error('資料格式錯誤');for(let row of rows){if(!Array.isArray(row)||row.length!==2)throw Error('資料欄位錯誤');let [d,v]=row;if(!validDate(d)||d>asof||typeof v!=='number'||!Number.isFinite(v)||positive&&v<=0)throw Error('日期或數值無效：'+d);if(m.has(d)&&m.get(d)!==v)throw Error('重複日期數值衝突：'+d);m.set(d,v)}return [...m].sort((a,b)=>a[0].localeCompare(b[0]));}
 function parseCSV(text,asof){let lines=text.replace(/^\uFEFF/,'').trim().split(/\r?\n/);if(lines.shift()?.trim().toLowerCase()!=='date,value')throw Error('CSV 表頭必須為 date,value');let rows=lines.filter(x=>x.trim()).map(x=>{let a=x.split(',');if(a.length!==2||!a[1].trim())throw Error('每列須為日期,數值');return [a[0].trim(),Number(a[1])]});let r=validateRows(rows,asof);if(r.length<2)throw Error('至少兩筆觀測');return r;}
 const days=(a,b)=>(Date.parse(a)-Date.parse(b))/86400000;
 function shift(d,n){let a=new Date(d+'T00:00:00Z');a.setUTCDate(a.getUTCDate()-n);return a.toISOString().slice(0,10)}
 function yoy(rows){let m=new Map(rows.map(([d,v])=>[d,v]));return rows.flatMap(([d,v])=>{let b=m.get((+d.slice(0,4)-1)+d.slice(4));return b>0?[[d,(v/b-1)*100]]:[]})}
 function stats(rows,kind,asof,span=90,complete=true){let latest=rows.at(-1);if(!latest)return {latest:null,points:[],change:null,drawdown:null,reason:'尚無資料'};let start=shift(latest[0],span),p=rows.filter(r=>r[0]>=start),base=rows.filter(r=>r[0]<=start).at(-1),gap=['growth','quarterRate'].includes(kind)?110:10;let eligible=complete&&base&&days(start,base[0])<=gap&&(!['growth','quarterRate'].includes(kind)||span>=90);let delta=eligible?(['rate','growth','quarterRate'].includes(kind)?latest[1]-base[1]:base[1]>0&&latest[1]>0?(latest[1]/base[1]-1)*100:null):null;let dd=null;if(complete&&kind==='price'&&p.length>=20&&days(latest[0],p[0][0])>=span-10&&p.every((r,i)=>!i||days(r[0],p[i-1][0])<=10)){let peak=p[0][1];dd=0;for(let [,v] of p){peak=Math.max(peak,v);dd=Math.min(dd,(v/peak-1)*100)}}return {latest,base:eligible?base:null,points:p,change:delta,drawdown:dd,reason:eligible?'以最近有效觀測日期回推':complete?'缺少期初觀測':'部分月份資料缺漏，停止區間報酬計算',asof};}
 function sensitivities(eps,pe,duration,yieldPP,usd,fx){let a=[eps,pe,duration,yieldPP,usd,fx];if(!a.every(Number.isFinite)||eps<=-100||pe<=-100||duration<0||usd<=-100||fx<=-100)throw Error('無效假設');return {equity:((1+eps/100)*(1+pe/100)-1)*100,bond:-duration*yieldPP,ntd:((1+usd/100)*(1+fx/100)-1)*100};}
 function months(asof,n){let d=new Date(asof+'T00:00:00Z');d.setUTCDate(1);return Array.from({length:n+1},(_,i)=>{let x=new Date(d);x.setUTCMonth(x.getUTCMonth()-i);return x.toISOString().slice(0,7)});}
 function compareTotalReturn(inputs,asof,span){
  if(![30,90,365].includes(span)||!Array.isArray(inputs)||inputs.length<2||inputs.length>6)throw Error('選擇 2–6 檔含息指數及比較期間');
  let ids=new Set(),series=inputs.map(x=>{if(!/^0[0-9]{3,5}[A-Z]?$/.test(x.id)||ids.has(x.id))throw Error('ETF 代號無效或重複');ids.add(x.id);return {id:x.id,map:new Map(validateRows(x.rows,asof))}});
  let common=[...series[0].map.keys()].filter(d=>series.every(x=>x.map.has(d))).sort();if(!common.length)throw Error('沒有共同觀測日期');
  let end=common.at(-1),target=shift(end,span),start=common.filter(d=>d<=target).at(-1);if(!start||days(target,start)>7)throw Error('共同歷史資料不足以涵蓋所選期間');
  let dates=common.filter(d=>d>=start);if(dates.length<3||dates.some((d,i)=>i&&days(d,dates[i-1])>10))throw Error('共同觀測資料缺漏，停止比較');
  return {start,end,dates,series:series.map(x=>{let base=x.map.get(start),points=dates.map(d=>[d,x.map.get(d)/base*100]),peak=100,drawdown=0;for(let [,v] of points){peak=Math.max(peak,v);drawdown=Math.min(drawdown,(v/peak-1)*100)}return {id:x.id,points,change:points.at(-1)[1]-100,drawdown}})};
 }
 return {compareTotalReturn,defs,validDate,validateRows,parseCSV,yoy,stats,sensitivities,months,days};})();
if(typeof module!=='undefined')module.exports=MarketEngine;

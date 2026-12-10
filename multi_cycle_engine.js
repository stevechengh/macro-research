/* V10 Multi-cycle research. Independent evidence windows; no causal inference, probabilities or fixed periodicity. */
const MultiCycleEngine=(()=>{
const day=86400000;
const spec=(id,role,kind='level',band=.15)=>({id,role,kind,band});
const S=spec;
const catalog={US:[
 {id:'business',name:'總體景氣',scale:'中期',why:'消費、投資與就業共同決定經濟擴張的廣度。',next:'觀察消費、投資及就業是否同步轉弱。',metrics:[S('GDPC1','產出'),S('PCECC96','需求'),S('GPDIC1','投資'),S('PAYEMS','就業')]},
 {id:'productivity',name:'生產力與效率',scale:'長期',why:'效率提高有機會支撐實質產出，但投資不保證效率改善。',next:'觀察勞動生產力、成本及設備投資。',metrics:[S('OPHNFB','直接效率'),S('ULCNFB','單位成本'),S('Y033RX1Q020SBEA','設備投入'),S('RD_SHARE','研發占GDP比重','level',.05)]},
 {id:'population',name:'人口與勞動供給',scale:'長期',why:'工作年齡人口增速影響潛在勞動供給，仍需搭配參與率及工時。',next:'觀察工作年齡人口與實際勞動投入。',metrics:[S('LFWA64TTUSM647S','工作年齡人口','level',.05),S('POPTHM','總人口','level',.05),S('HOANBS','實際工時')]},
 {id:'inflation',name:'通膨環境',scale:'中期',why:'物價漲幅下降不等同物價下降；需分辨需求及供給。',next:'追蹤核心 PCE、CPI 與勞動成本。',metrics:[S('PCEPILFE','核心物價'),S('CPIAUCSL','整體物價'),S('ULCNFB','成本'),{...S('PCEPILFE_LONG','長期核心通膨'),dataId:'PCEPILFE',horizon:'長期'}]},
 {id:'finance',name:'利率與金融條件',scale:'短中期',why:'利率與信用條件會影響借貸，但政策利率不等同市場融資成本。',next:'比較政策利率、信用利差及金融情勢。',metrics:[S('DFF','政策利率','level',.1),S('BAMLH0A0HYM2','信用利差','level',.1),S('NFCI','金融情勢','level',.05),S('T10Y2Y','期限利差','level',.1)]},
 {id:'fiscal',name:'政府支出與政策背景',scale:'中期',why:'政府消費與投資是 GDP 的一部分；支出增加不等於財政立場放鬆。',next:'搭配稅收、移轉支付及赤字資料判斷財政立場。',metrics:[S('GCEC1','實質政府消費及投資'),S('SLCEC1','州與地方支出')]}
],TW:[
 {id:'business',name:'總體景氣',scale:'中期',why:'內需、出口與生產共同影響台灣景氣。',next:'比較出口、內需、領先與同時指標。',metrics:[S('TW_GDP','產出'),S('TW_CONS','需求'),S('TW_EXPORT','名目外需'),S('TW_IP','工業生產'),S('TW_LEAD','領先指標','level',.1)]},
 {id:'productivity',name:'生產力與效率',scale:'長期',why:'製造業投入與成本可提供線索；不能替代全體勞動生產力。',next:'觀察主計總處勞動生產力與工時，確認效率是否改善。',metrics:[S('TW_PROD_DIRECT','製造業直接效率'),S('TW_HOURS_DIRECT','每人月工時'),S('TW_COST','製造業單位成本'),S('TW_INV','實質固定資本形成'),S('TW_SEMI','名目設備進口')]},
 {id:'population',name:'人口與勞動供給',scale:'長期',why:'高齡化及工作年齡人口變化屬於結構因素；失業率不是人口指標。',next:'觀察全國15–64歲戶籍人口、總人口與扶養比。',metrics:[S('TW_WORKAGE_DIRECT','工作年齡人口','level',.05),S('TW_POP_DIRECT','總人口','level',.05),S('TW_OLD_SHARE','老年人口占比','level',.1),S('TW_DEP_RATIO','扶養比','level',.1),S('TW_UNEMP','失業率（輔助）')]},
 {id:'inflation',name:'通膨環境',scale:'中期',why:'台灣 CPI 反映消費價格，製造成本與進口價格亦可能影響物價。',next:'追蹤 CPI 及製造業成本；核心 CPI 尚待接入。',metrics:[S('TW_CPI','整體物價'),S('TW_COST','製造業單位成本'),{...S('TW_CPI_LONG','長期整體通膨'),dataId:'TW_CPI',horizon:'長期'}]},
 {id:'finance',name:'利率與金融條件',scale:'短中期',why:'銀行放款利率與貨幣供給是不同面向，不可直接視為信用緊縮或寬鬆。',next:'補充央行政策利率、匯率及信用條件。',metrics:[S('TW_RATE','銀行新承做放款利率','level',.1),S('TW_M1B','貨幣增速')]},
 {id:'fiscal',name:'政府支出與政策背景',scale:'中期',why:'政府消費與投資支撐總需求的程度須有直接數據。',next:'觀察實質政府消費年增率；仍需其他財政資料。',metrics:[S('TW_GOV_DIRECT','實質政府消費')]}
]};
const dateOK=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
const month=d=>+d.slice(0,4)*12+ +d.slice(5,7)-1;
const period=(d,f)=>f==='Q'?Math.floor(month(d)/3):month(d);
const mean=a=>a.reduce((s,r)=>s+r[1],0)/a.length;
function evidence(m,entry,asof,years=5,scale='中期'){
 const bad=reason=>({...m,state:'unknown',reason,rows:[],name:entry?.name||m.id,unit:entry?.unit||'',source:entry?.source||'',url:entry?.url||'',manual:!!entry?.manual});
 if(!entry||!entry.valid)return bad(entry?.reason||'未取得有效資料');
 if(!dateOK(asof))return bad('評估日期無效');
 let f=entry.freq,raw=entry.rows||[], rows=raw.filter(r=>dateOK(r[0])&&r[0]<=asof&&Number.isFinite(r[1]));
 if(!['Q','M','W','D'].includes(f)||!rows.length)return bad('無有效觀測');
 if(rows.some((r,i)=>i&&r[0]<=rows[i-1][0]))return bad('觀測日期重複或未排序');
 let last=rows.at(-1),lim={Q:180,M:90,W:28,D:15}[f];if(Date.parse(asof)-Date.parse(last[0])>lim*day)return bad('最新觀測已超出有效期限');
 // use complete quarters/months; weekly and daily observations compare completed calendar months, avoiding different trading-day counts.
 let map=new Map();for(let r of rows){let key=period(r[0],f);if((f==='Q'?key<period(asof,'Q'):month(r[0])<month(asof))){let a=map.get(key)||[];a.push(r);map.set(key,a)}}
 let agg=[...map].filter(([k,a])=>f==='D'?a.length>=15:f==='W'?a.length>=4:a.length===1).map(([k,a])=>[a[0][0],mean(a),k]);
 let n=scale==='長期'?(f==='Q'?4:12)*years:(f==='Q'?2:3),lastA=agg.at(-1), maxLag=f==='Q'?2:3;
 if(!lastA||period(asof,f)-lastA[2]>maxLag)return bad('最近完整比較期間缺漏');
 let b=agg.slice(-2*n);if(b.length<2*n||b.some((r,i)=>i&&r[2]!==b[i-1][2]+1))return bad('比較窗口不完整（需要 '+2*n+' 個連續'+(f==='Q'?'季度':'月份')+'）');
 let prev=b.slice(0,n),recent=b.slice(n),p=mean(prev),v=mean(recent),delta=v-p,band=m.band, state=Math.abs(delta)<=band?'flat':delta>0?'up':'down';
 return {...m,name:entry.name,unit:entry.unit,freq:f,mode:entry.mode,state,delta,previous:p,value:v,latest:last[1],date:last[0],start:recent[0][0],end:recent.at(-1)[0],prevStart:prev[0][0],prevEnd:prev.at(-1)[0],window:n+' '+(f==='Q'?'季':'月')+'均值 vs 前 '+n+' '+(f==='Q'?'季':'月')+'均值',rows:agg.slice(-Math.max(2*n,24)).map(r=>r.slice(0,2)),source:entry.source,url:entry.url,fetched:entry.fetched,manual:!!entry.manual};
}
const known=e=>e&&e.state!=='unknown';
function assessAxis(a,items,country,phase){let get=id=>items.find(e=>e.id===id),k=id=>known(get(id)),st=id=>get(id)?.state, label='資料不足',kind='unknown',text='缺少足夠直接證據，暫不作方向判定。';
 const set=(l,t,s)=>{label=l;kind=t;text=s};
 if(a.id==='business'){if(phase&&phase.i>=0)set(phase.title,'neutral','沿用 V8 景氣狀態機的候選階段。下方均值比較僅作補充，不重算分期。');else set('景氣待確認','unknown','V8 模型尚未取得足夠證據；不能由單一指標決定景氣。')}
 if(a.id==='productivity'){let id=country==='US'?'OPHNFB':'TW_PROD_DIRECT';if(k(id)){let e=get(id);set(st(id)==='up'?'效率增速改善':st(id)==='down'?'效率增速放緩':'效率增速大致持平',st(id),'直接勞動生產力的兩段均值比較。'+(country==='TW'?'僅製造業；來源見各項證據。':'僅非農商業部門。'));}else if(items.some(known))set('僅有輔助證據','unknown','設備投入或單位成本不等於生產力，不能判定效率循環。')}
 if(a.id==='population'){let id=country==='US'?'LFWA64TTUSM647S':'TW_WORKAGE_DIRECT';if(k(id)){let e=get(id);set(e.value<0?'工作年齡人口平均負成長':e.value>0?'工作年齡人口平均正成長':'工作年齡人口平均持平',e.value<0?'down':e.value>0?'up':'flat','比較工作年齡人口年增率均值；'+(st(id)==='down'?'增速較前段放緩。':st(id)==='up'?'增速較前段改善。':'增速變化不明顯。')+' 不代表實際勞動力或長期 GDP 必然同向。') }}
 if(a.id==='inflation'){let id=country==='US'?'PCEPILFE':'TW_CPI',id2=country==='US'?'CPIAUCSL':null;if(k(id)&&(!id2||k(id2))){let e=get(id);if(id2&&get(id2).end.slice(0,7)!==e.end.slice(0,7))set('物價期間未對齊','unknown','核心與整體物價的比較期不同，保留各自證據。');else if(id2&&st(id)!==st(id2))set('物價方向不一致','mixed','核心與整體物價的比較方向不同，需檢查價格結構。');else set(e.value<0?'平均物價負成長':st(id)==='down'?'通膨漲幅降溫':st(id)==='up'?'通膨漲幅升溫':'通膨漲幅大致持平',st(id),'比較物價年增率的兩段均值；'+(country==='TW'?'僅整體 CPI，非核心通膨。':'核心 PCE 與 CPI 方向一致。')+' 漲幅下降不等於價格下降。')}}
 if(a.id==='finance'){if(country==='US'&&k('NFCI')&&k('BAMLH0A0HYM2')){let a1=get('NFCI'),a2=get('BAMLH0A0HYM2');if(a1.end.slice(0,7)!==a2.end.slice(0,7))set('金融資料期間未對齊','unknown','信用利差與金融情勢的完整月份不同。');else if(a1.state!==a2.state)set('金融訊號不一致','mixed','信用利差與金融情勢未同步。');else set(a1.state==='up'?'金融條件相對轉緊':a1.state==='down'?'金融條件相對改善':'金融條件變化不明顯',a1.state,'觀察金融情勢與高收益信用利差的月均值方向；相對變化不代表絕對寬鬆或緊縮。') }else if(country==='TW'&&k('TW_RATE'))set(st('TW_RATE')==='up'?'銀行新貸利率上升':st('TW_RATE')==='down'?'銀行新貸利率下降':'銀行新貸利率大致持平',st('TW_RATE'),'僅銀行借貸成本，M1B 為補充；未建立整體金融條件指數。')}
 if(a.id==='fiscal'){let id=country==='US'?'GCEC1':'TW_GOV_DIRECT';if(k(id)){let e=get(id);set(st(id)==='up'?'實質政府支出增速上升':st(id)==='down'?'實質政府支出增速下降':'實質政府支出增速持平',st(id),'支出增速比較，不代表整體財政立場。'+(country==='TW'?'僅政府消費，不含全部政府投資。':''))}}
 return {...a,items,label,kind,text,coverage:items.filter(known).length,total:items.length};}
function evaluate(country,read,asof,years,phase){if(!catalog[country]||![1,3,5].includes(years))throw Error('Unsupported country/window');let axes=catalog[country].map(a=>assessAxis(a,a.metrics.map(m=>evidence(m,read(m.dataId||m.id),asof,years,m.horizon||a.scale)),country,phase));let p=axes.find(a=>a.id==='productivity'),b=axes.find(a=>a.id==='business'),i=axes.find(a=>a.id==='inflation'),f=axes.find(a=>a.id==='finance'),pop=axes.find(a=>a.id==='population');let notes=[];if(p.kind==='up'&&phase?.i===3)notes.push('長期效率改善與中期收縮候選可同時存在；效率增長不保證短期需求強勁。');if(p.kind==='up'&&i.kind==='down')notes.push('效率增速改善與物價漲幅降溫並存；這是供給改善的可能線索，不是因果證明。');if(phase?.i===1&&f.kind==='up')notes.push('成長候選與金融成本上升／條件轉緊並存，政策傳導可能有時滯。');if(pop.kind==='down'&&phase?.i===1)notes.push('工作年齡人口平均負成長與當期成長可並存，可能由效率、參與率或需求抵銷。');let lt=i.items.find(x=>x.horizon==='長期');if(known(lt)&&['up','down'].includes(i.kind)&&['up','down'].includes(lt.state)&&i.kind!==lt.state)notes.push('近期通膨方向與長期均值比較方向相反；短期降溫不一定代表長期物價環境已回到過去水準。');if(!notes.length)notes.push('不同時間尺度不應合併成單一分數；現有證據未觸發預設背離解讀，或直接證據不足。');return {version:'10.0',country,asof,years,axes,notes,limitations:'使用修訂後資料及自訂比較窗口；方向性研究，非官方循環認定或預測。'};}
// Optional locally imported direct series: strict schema, complete monthly/quarterly observation dates, no silent country substitution.
const manualDefs={TW_PROD_DIRECT:{name:'製造業勞動生產力指數年增率',freq:'M',mode:'yoy',unit:'%',url:'https://data.gov.tw/dataset/10903'},TW_WORKAGE_DIRECT:{name:'全國15–64歲工作年齡人口年增率',freq:'M',mode:'yoy',unit:'%',url:'https://data.gov.tw/dataset/14224'},TW_POP_DIRECT:{name:'全國總人口年增率',freq:'M',mode:'yoy',unit:'%',url:'https://data.gov.tw/dataset/14224'},TW_GOV_DIRECT:{name:'實質政府消費年增率',freq:'Q',mode:'level',unit:'%',url:'https://data.gov.tw/dataset/6801'}};
function parseManual(id,csv,asof){let d=manualDefs[id];if(!d||!dateOK(asof))throw Error('不支援的序列');let lines=csv.replace(/^\uFEFF/,'').trim().split(/\r?\n/);if(lines.shift()!=='date,value')throw Error('標題必須為 date,value');if(lines.length>3000)throw Error('資料過多');let rows=lines.map((line,i)=>{let p=line.trim().split(','),date=p[0],v=Number(p[1]);if(p.length!==2||!dateOK(date)||date>asof||date.slice(8)!=='01'||(d.freq==='Q'&&![1,4,7,10].includes(+date.slice(5,7)))||p[1].trim()===''||!Number.isFinite(v)||(d.mode==='yoy'&&v<=0))throw Error('第 '+(i+2)+' 列無效');return [date,v]});rows.sort((a,b)=>a[0].localeCompare(b[0]));if(rows.length<2||rows.some((r,i)=>i&&r[0]===rows[i-1][0]))throw Error('至少兩筆、不可重複日期');return rows;}
return {catalog,manualDefs,parseManual,evidence,evaluate};})();
if(typeof module!=='undefined')module.exports=MultiCycleEngine;

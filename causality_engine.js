/* V9 Economic Transmission Evidence. Descriptive tests of directional consistency, not causal identification. */
const CausalityEngine=(()=>{
const metric=(id,sign,note)=>({id,sign,note});
const node=(title,why,next,metrics)=>({title,why,next,metrics});
const M=metric,N=node;
const paths={US:[
{id:'demand',title:'需求減速與就業風險',intro:'工作機會與購買力轉弱，可能壓低消費、企業投資與整體產出。',limits:'所得也受轉移支付、薪資及物價影響；消費可能由儲蓄或信用支撐。',nodes:[
N('就業壓力上升','工作機會減少可能影響家戶信心與所得。','追蹤實質所得是否隨之放緩。',[M('PAYEMS',-1,'就業年增率放緩'),M('UNRATE',1,'失業率上升'),M('ICSA',1,'初領救濟四週均值上升')]),
N('購買力轉弱','實質所得增速放慢，家戶可用於消費的資源成長減少。','儲蓄及借款可能暫時支撐支出。',[M('DSPIC96',-1,'實質可支配所得增速下降')]),
N('消費減速','消費仍可能正成長，但增速下降可能壓縮企業收入增長。','觀察零售、耐久財與企業投資。',[M('PCEC96',-1,'實質消費增速下降'),M('RRSFS',-1,'實質零售增速下降')]),
N('企業投資降溫','需求不確定性可能降低企業擴張意願。','檢查設備及整體投資。',[M('GPDIC1',-1,'民間投資增速下降'),M('Y033RX1Q020SBEA',-1,'設備投資增速下降')]),
N('經濟成長放慢','需求與投資疲弱可能拖累整體成長，但政府支出與貿易亦會影響 GDP。','下一季 GDP 與就業能否止穩？',[M('GDPC1',-1,'實質 GDP 增速下降')])]},
{id:'investment',title:'投資與生產力成長',intro:'企業設備投入、效率與獲利改善，有機會形成較持久的成長。',limits:'投資效益有時滯；資本密集度、產業組成、景氣及工時均影響生產力。',nodes:[
N('設備投資擴張','增加設備可能提高未來產能及效率。','觀察生產力是否實際改善。',[M('Y033RX1Q020SBEA',1,'設備投資增速上升')]),
N('生產效率改善','每單位工時產出增加可能支撐潛在成長。','比較成本與企業獲利。',[M('OPHNFB',1,'生產力增速上升')]),
N('成本壓力降溫','效率提高可能降低單位產出成本，但薪資變動也會影響成本。','檢查利潤是否同步改善。',[M('ULCNFB',-1,'單位勞動成本增速下降')]),
N('企業獲利改善','成本與需求改善可能支撐盈餘；名目獲利受物價影響。','觀察 GDP 是否同步改善。',[M('CPROFIT',1,'名目企業獲利增速上升')]),
N('整體成長加速','企業擴張可能與總產出改善同時出現。','檢查效率改善的持續性。',[M('GDPC1',1,'GDP 增速上升')])]},
{id:'rates',title:'利率與金融緊縮',intro:'利率及信用條件可能透過借貸成本影響利率敏感型支出與通膨。',limits:'利率是內生政策反應，長債亦受期限溢酬影響；通膨變化不能單獨歸因升息。',source:'https://www.federalreserve.gov/aboutthefed/fedexplained/monetary-policy.htm',nodes:[
N('短期利率上升','政策利率環境改變可能影響其他利率。','比較長期利率與信用條件。',[M('DFF',1,'有效聯邦基金利率上升')]),
N('金融條件轉緊','市場利率、信用利差與金融條件可能使融資更困難。','追蹤房屋與企業設備支出。',[M('DGS10',1,'十年債殖利率上升'),M('NFCI',1,'金融情勢指數上升'),M('BAMLH0A0HYM2',1,'高收益信用利差擴大')]),
N('利率敏感支出減速','住宅與耐久財支出可能受借款成本影響。','檢查需求是否擴散減速。',[M('PRFIC1',-1,'住宅投資增速下降'),M('PCEDGC96',-1,'耐久財消費增速下降')]),
N('總需求降溫','較弱的需求可能緩解價格壓力。','觀察核心通膨，避免只看能源價格。',[M('PCEC96',-1,'實質消費增速下降')]),
N('核心通膨降溫','核心 PCE 漲幅下降不等於價格下降。','觀察供給、薪資及通膨持續性。',[M('PCEPILFE',-1,'核心 PCE 通膨率下降')])]},
{id:'recovery',title:'復甦與需求反彈',intro:'從弱勢低點開始的改善，可能先出現在訂單、就業或消費。',limits:'反彈可能由低基期、一次性刺激或補庫存造成；本路徑不判定是否已落底。',nodes:[
N('訂單動能改善','名目耐久財訂單增加可能反映需求改善，亦受價格及大型訂單影響。','觀察設備投資。',[M('DGORDER',1,'耐久財新訂單增速上升')]),
N('投資改善','企業恢復支出可能有助於產能與就業。','就業壓力是否減輕？',[M('Y033RX1Q020SBEA',1,'設備投資增速上升'),M('GPDIC1',1,'民間投資增速上升')]),
N('裁員壓力下降','裁員減少可能有助於家庭所得與信心。','觀察消費需求。',[M('ICSA',-1,'初領救濟均值下降'),M('UNRATE',-1,'失業率下降')]),
N('消費需求改善','實質消費增速回升可能支撐需求。','觀察 GDP 是否改善。',[M('PCEC96',1,'實質消費增速上升'),M('RRSFS',1,'實質零售增速上升')]),
N('產出動能改善','GDP 增速改善不必然代表已脫離衰退。','交叉檢查景氣判斷與歷史驗證。',[M('GDPC1',1,'GDP 增速上升')])]}],TW:[
{id:'exports',title:'外需、出口與產出',intro:'外銷訂單方向改善可能帶動出口、生產及國內成長。',limits:'外銷訂單動向是擴散指數；名目出口受匯率和價格影響；不是 AI 或半導體專屬需求。',nodes:[
N('外銷訂單改善','訂單方向改善可能反映未來需求。','確認出口值是否同步改善。',[M('TW_ORDER',1,'外銷訂單動向指數上升')]),
N('出口動能改善','名目出口增速回升可能支撐外需。','比對工業生產，排除價格或匯率單獨影響。',[M('TW_EXPORT',1,'新台幣名目出口增速上升')]),
N('工業生產擴張動能','實際生產指數增速改善可能反映需求與補庫存。','觀察設備投入及 PMI。',[M('TW_IP',1,'工業生產增速上升'),M('TW_PMI',1,'PMI 指數上升')]),
N('設備投入改善','設備進口是投入代理，不等於半導體產值或企業獲利。','確認固定資本形成。',[M('TW_SEMI',1,'半導體設備名目進口增速上升'),M('TW_INV',1,'實質固定資本形成增速上升')]),
N('GDP 動能改善','外需及投資可能支撐整體產出。','觀察消費與出口是否同步。',[M('TW_GDP',1,'實質 GDP 增速上升')])]},
{id:'domestic',title:'內需減速與就業',intro:'就業轉弱及內需降溫可能拖累服務業與總體成長。',limits:'失業率可能有季節性，名目營業額含批發而非純家戶消費；沒有即時所得指標。',nodes:[
N('就業壓力上升','就業市場轉弱可能壓抑所得與信心。','本版缺少所得序列，需額外查核。',[M('TW_UNEMP',1,'失業率上升')]),
N('民間消費減速','實質消費增速下降可能反映內需降溫。','比對名目營業額，考慮物價。',[M('TW_CONS',-1,'實質民間消費增速下降')]),
N('營業動能降溫','批零餐飲營業額與非製造業調查可補充內需訊號。','觀察同時指標。',[M('TW_RETAIL',-1,'名目批零餐飲增速下降'),M('TW_NMI',-1,'NMI 指數下降')]),
N('當期景氣轉弱','同時指標下降可能反映多領域經濟變化。','觀察 GDP 與外需是否抵銷。',[M('TW_COIN',-1,'同時指標下降')]),
N('總體成長放慢','內需轉弱可能拖累 GDP，但出口可能提供支撐。','觀察領先指標及景氣燈號。',[M('TW_GDP',-1,'實質 GDP 增速下降')])]},
{id:'rates',title:'銀行融資與需求降溫',intro:'台灣銀行借貸成本可能影響民間支出與通膨。',limits:'本版沒有央行政策利率及匯率序列；新承做放款利率不等於政策利率。貨幣供給是輔助訊號。',source:'https://www.cbc.gov.tw/tw/cp-2172-106398-8579e-1.html',nodes:[
N('銀行借貸成本上升','銀行新承做放款利率上升可能提高新借款成本。','觀察貨幣與民間支出。',[M('TW_RATE',1,'新承做放款利率上升')]),
N('貨幣增速放慢','M1B 增速放慢可能與流動性需求改變有關，不能直接視為信貸緊縮。','需搭配放款餘額及信用數據。',[M('TW_M1B',-1,'M1B 年增率下降')]),
N('投資與消費降溫','融資成本提高可能抑制部分支出。','比較兩項實質需求。',[M('TW_INV',-1,'固定資本形成增速下降'),M('TW_CONS',-1,'民間消費增速下降')]),
N('經濟動能下降','需求減速可能壓低產出增速。','比較外需與政府支出。',[M('TW_GDP',-1,'GDP 增速下降')]),
N('物價漲幅降溫','需求轉弱可能緩解通膨；匯率、能源及供給也會影響 CPI。','觀察物價結構與外部成本。',[M('TW_CPI',-1,'CPI 年增率下降')])]},
{id:'recovery',title:'領先訊號與景氣回升',intro:'領先指標、訂單與生產改善可能是景氣回升的早期線索。',limits:'領先與同時指標有組成重疊且可能修訂；指標上升不代表已確認景氣谷底。',nodes:[
N('領先指標改善','領先指標不含趨勢的上升可能反映未來動能改善。','比較訂單與製造業調查。',[M('TW_LEAD',1,'領先指標上升')]),
N('訂單與 PMI 改善','調查指數上升代表改善方向，低於 50 仍可能收縮。','工業生產是否同步改善？',[M('TW_ORDER',1,'外銷訂單動向上升'),M('TW_PMI',1,'PMI 指數上升')]),
N('生產與出口改善','外需與生產增速改善可能支持景氣。','觀察同時指標。',[M('TW_IP',1,'工業生產增速上升'),M('TW_EXPORT',1,'名目出口增速上升')]),
N('當期景氣改善','同時指標與燈號分數提供景氣廣度線索。','觀察 GDP 與就業。',[M('TW_COIN',1,'同時指標上升'),M('TW_SCORE',1,'景氣分數上升')]),
N('GDP 動能回升','產出改善可能與景氣復甦一致，但需長期驗證。','檢查模型候選階段及反向證據。',[M('TW_GDP',1,'GDP 增速上升')])]}]};
const day=86400000,month=d=>+d.slice(0,4)*12+(+d.slice(5,7)-1),period=(d,f)=>f==='Q'?Math.floor(month(d)/3):month(d),time=d=>Date.parse(d+'T00:00:00Z'),mean=a=>a.reduce((s,r)=>s+r[1],0)/a.length;
function evidence(m,d,rows,valid,asof){let fail=reason=>({...m,state:'unknown',reason,rows:[]});if(!d||!valid)return fail('缺少本次有效資料或資料過期');let a=rows||[],last=a.at(-1);if(!last||!Number.isFinite(time(last[0]))||time(last[0])>time(asof)||time(asof)-time(last[0])>({Q:180,M:90,W:28,D:15}[d.freq])*day)return fail('觀測期過期或無有效值');let n={Q:2,M:4,W:8,D:21}[d.freq],b=a.slice(-n);if(b.length<n||b.some((r,i)=>!Number.isFinite(r[1])||!Number.isFinite(time(r[0]))||(i&&time(r[0])<=time(b[i-1][0]))))return fail('比較窗口資料不足');if(d.freq==='W'&&b.some((r,i)=>i&&time(r[0])-time(b[i-1][0])!==7*day)||['M','Q'].includes(d.freq)&&b.some((r,i)=>i&&period(r[0],d.freq)-period(b[i-1][0],d.freq)!==1)||d.freq==='D'&&time(last[0])-time(b[0][0])>45*day)return fail('比較期間不連續');let v=d.freq==='W'?mean(b.slice(4)):last[1],prev=d.freq==='W'?mean(b.slice(0,4)):b[0][1],delta=v-prev,sg=Math.abs(delta)<1e-8?0:Math.sign(delta);let unit=d.unit||'%',deltaUnit=unit==='%'?'百分點':unit;return {...m,name:d.name,freq:d.freq,unit,deltaUnit,mode:d.mode,state:sg===0?'flat':sg===m.sign?'support':'against',v,prev,delta,date:last[0],previousDate:d.freq==='W'?b[3][0]:b[0][0],window:{Q:'較前一季',M:'較三個月前',W:'近四週均值 vs 前四週均值',D:'較前20筆日觀測'}[d.freq],rows:a.slice(-({Q:12,M:24,W:26,D:60}[d.freq]))};}
function nodeState(items){let s=items.filter(x=>x.state==='support').length,a=items.filter(x=>x.state==='against').length,f=items.filter(x=>x.state==='flat').length,u=items.length-s-a-f;return {s,a,f,u,state:s&&a?'mixed':u?'unknown':s?'support':a?'against':'flat'};}
function evaluate(path,read){let nodes=path.nodes.map(n=>{let items=n.metrics.map(read);return {...n,items,...nodeState(items)}});let edges=nodes.slice(1).map((b,i)=>{let a=nodes[i];if(a.state!=='support'||b.state!=='support')return '未建立一致證據';let list=[...a.items,...b.items],first=list[0];return list.every(x=>x.freq===first.freq&&(['Q','M'].includes(x.freq)?period(x.date,x.freq)===period(first.date,first.freq):x.date===first.date))?'同期間方向一致，非因果':'方向一致，期間不同'});return {...path,nodes,edges,counts:nodeState(nodes)};}
return {paths,evidence,nodeState,evaluate};})();
if(typeof module!=='undefined')module.exports=CausalityEngine;

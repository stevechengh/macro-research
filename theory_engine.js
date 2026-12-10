/* Independent macro-inspired rule engine v4.0. No DOM or network. All numeric implementation rules C-level. */
const TheoryEngine=(()=>{
const names=['復甦期','成長期','榮景期','衰退期'];
const all=(...a)=>a.some(x=>x===false)?false:a.some(x=>x==null)?null:true;
const any=(...a)=>a.some(x=>x===true)?true:a.some(x=>x==null)?null:false;
const not=x=>x==null?null:!x;
const f=(x,fn)=>x==null?null:fn(x);
const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
function select(s){ // explicit gates; no automatic votes or probability
 const {ready,contract,improve,priorWeak,expansion,lateRisk,earlyHeat,stable,recoveryBreadth,bottom,weakLabor,fallingDemand,down5,investmentDrop}=s;
 if(!ready)return [-1,-1,'核心季度未對齊或缺少就業資料'];
 if(contract===true){if(bottom===true)return [3,2,'廣泛收縮仍在，但落底方向改善'];if(fallingDemand===true&&weakLabor===true)return [3,1,'需求與勞動同步惡化'];return [3,0,'實體收縮與就業壓力出現'];}
 if(priorWeak===true&&improve===true){if(expansion===true&&recoveryBreadth===true)return [0,2,'需求已轉正且復甦領域廣泛改善'];if(recoveryBreadth===true)return [0,1,'復甦方向擴散'];return [0,0,'低檔反轉，擴散尚待確認'];}
 if(expansion===true&&lateRisk===true){if(down5===true||investmentDrop===true||fallingDemand===true)return [2,2,'擴張尚在，但需求與信用等風險累積'];return [2,1,'擴張伴隨多領域失衡'];}
 if(expansion===true&&earlyHeat===true&&weakLabor===false)return [2,0,'需求、投資與所得出現過熱特徵'];
 if(expansion===true&&weakLabor===false&&stable===true){if(earlyHeat===false&&lateRisk===false)return [1,1,'消費、就業與投資支持穩定成長'];return [1,-1,'擴張成立，前中後期證據不全'];}
 if(expansion===true&&weakLabor===false&&fallingDemand===false&&earlyHeat===false&&lateRisk===false){if(improve===true)return [1,0,'廣泛正成長、動能改善'];}
 if(expansion===true&&weakLabor===false&&fallingDemand===true&&lateRisk===false)return [1,2,'仍擴張，但需求降速；尚未形成榮景失衡'];
 return [-1,-1,'證據混合或不足，不強制分期'];
}
function run(ctx){
 const {get,history,manual,aligned}=ctx, rules=[];
 const val=x=>x?`${x.date} ${x.prev.toFixed(2)} → ${x.v.toFixed(2)} (${x.delta>=0?'+':''}${x.delta.toFixed(2)})`:'缺有效資料';
 function add(id,group,title,ids,state,desc,evidence,source='B',link='#cycleStudy'){rules.push({id,group,title,ids,state,desc,evidence,source,link});return state;}
 const g=get('GDPC1'),c=get('PCECC96'),v=get('GPDIC1'),u=get('UNRATE'),j=get('ICSA'),jobs=get('PAYEMS'),short=get('UEMPLT5'),dur=get('PCEDGC96'),orders=get('DGORDER'),ex=get('EXPGSC1'),im=get('IMPGSC1'),inc=get('DSPIC96'),sp=get('PCEC96'),sav=get('PSAVERT'),equip=get('Y033RX1Q020SBEA'),house=get('PRFIC1'),infl=get('PCEPILFE'),sent=get('UMCSENT'),gov=get('GCEC1'),inv=get('ISRATIO'),ret=get('RRSFS'),business=get('DRBLACBS'),consumer=get('DRCLACBS'),rate=get('DFF'),credit=get('NFCI');
 const up=x=>f(x,x=>x.delta>0),dn=x=>f(x,x=>x.delta<0),pos=x=>f(x,x=>x.v>0),neg=x=>f(x,x=>x.v<0),pair=(a,b,fn)=>aligned(a,b)?fn(a,b):null;
 const r1=add('R01','復甦','裁員壓力減緩',['ICSA','UEMPLT5'],all(dn(j),dn(short)),'初領四週均值及短期失業人口均下降。',val(j)+'；'+val(short),'A/B','#labor');
 const r2=add('R02','復甦','消費低檔改善',['PCEDGC96','RRSFS'],all(up(dur),up(ret)),'耐久財與零售年增率共同改善（代理）。',val(dur)+'；'+val(ret),'A/B','#consumption');
 const r3=add('R03','復甦','新訂單走出低迷',['DGORDER'],up(orders),'名目耐久財新訂單年增率改善，不等於實質投資。',val(orders),'A/B','#cycleStudy');
 const r4=add('R04','復甦','內外需求改善',['EXPGSC1','IMPGSC1'],pair(ex,im,(a,b)=>all(up(a),up(b))),'同季度實質進出口年增率均改善。',val(ex)+'；'+val(im),'A/B','#labor');
 const g1=add('G01','成長','遞延需求釋放代理',['PCEDGC96','DSPIC96','PSAVERT'],all(pos(dur),pos(inc),dn(sav)),'耐久財與實質所得正成長、儲蓄率下降；不能直接證實遞延需求。',[dur,inc,sav].map(val).join('；'),'B','#consumption');
 const g2=add('G02','成長','就業與消費正成長',['PAYEMS','PCEC96','UNRATE'],all(pos(jobs),pos(sp),f(u,x=>x.delta<=0)),'就業與實質消費年增率為正且失業率未升。',[jobs,sp,u].map(val).join('；'),'B','#labor');
 const g3=add('G03','成長','固定資本擴張',['PRFIC1','Y033RX1Q020SBEA'],pair(house,equip,(a,b)=>all(pos(a),pos(b))),'同季住宅與設備投資年增率均為正。',[house,equip].map(val).join('；'),'B','#investment');
 const g4=add('G04','成長','溫和通膨觀察',['PCEPILFE'],f(infl,x=>x.v>=1&&x.v<=3),'核心 PCE 年增率 1–3% 為研究用區間，非作者或 FED 正式門檻。',val(infl),'B','#productivity');
 const h1=add('H01','榮景風險','初領救濟低檔回升',['ICSA'],up(j),'四週均值回升；尚不能確認完整 U 型。',val(j),'B','#labor');
 const h2=add('H02','榮景風險','消費動能降溫',['PCECC96'],dn(c),'實質季度消費年增率低於前季。',val(c),'B','#consumption');
 const h3=add('H03','榮景風險','消費者信心轉弱',['UMCSENT'],dn(sent),'密西根信心指數較三個月前下降。',val(sent),'B','#cycleStudy');
 const h4=add('H04','榮景風險','投資高點反轉代理',['GPDIC1','PCEDGC96'],all(dn(v),dn(dur)),'投資及耐久財動能同降；不聲稱已辨認第二次支出潮。',[v,dur].map(val).join('；'),'B','#investment');
 const h5=add('H05','榮景風險','政府支出與需求背離',['GCEC1','PCECC96'],pair(gov,c,(a,b)=>all(up(a),dn(b))),'政府支出增速上升而消費減速；非必然政策因果。',[gov,c].map(val).join('；'),'B','#financial');
 const h6=add('H06','榮景風險','庫存積壓觀察',['ISRATIO','RRSFS'],all(up(inv),dn(ret)),'庫存銷售比上升且實質零售減速。',[inv,ret].map(val).join('；'),'B','#cycleStudy');
 const h7=add('H07','榮景風險','信用風險與金融緊縮',['DRBLACBS','DRCLACBS','NFCI','DFF'],all(any(up(business),up(consumer)),any(up(credit),up(rate))),'逾期率代理上行且金融條件或政策利率趨緊。',[business,consumer,credit,rate].map(val).join('；'),'B','#financial');
 const ch=history('PCECC96',6),vh=history('GPDIC1',2);
 const d1=add('D01','衰退','消費連續五季降速',['PCECC96'],f(ch,a=>a.slice(1).every((x,i)=>x[1]<a[i][1])),'公開導讀提及五季連降；取實質 PCE 為本工具選擇，六筆連續觀測。',ch?ch.map(x=>x[0]+' '+x[1].toFixed(2)+'%').join(' → '):'不足六季','A/導讀','#signals');
 const drop= f(vh,a=>a[1][1]-a[0][1]<-10);
 add('D02','衰退','投資急降幅度（原著門檻待核）',['GPDIC1'],null,'導讀「10%」分母與期間未明，不用此條宣告原著觸發。',vh?`年增率差 ${(vh[1][1]-vh[0][1]).toFixed(2)} pp；相對變化 ${vh[0][1]>0?((vh[1][1]/vh[0][1]-1)*100).toFixed(2)+'%':'不適用（前期非正）'}`:'缺連續兩季','A/導讀','#signals');
 const vs=get('GPDIC1','saar',1),es=get('Y033RX1Q020SBEA','saar',1),rs=get('RRSFS','maar',1);
 const b1=add('B01','落底','投資短期動能改善',['GPDIC1','Y033RX1Q020SBEA'],pair(vs,es,(a,b)=>all(up(a),up(b))),'同季民間與設備投資 SAAR 均高於前季。',[vs,es].map(val).join('；'),'A/導讀','#investment');
 const b2=add('B02','落底','零售月增年率改善',['RRSFS'],up(rs),'月增年率高於前月，單月易波動。',val(rs),'A/導讀','#signals');
 const b3=add('B03','落底','ISM 製造業 PMI 反彈',[],manual?manual.value>manual.prev:null,'手動輸入，兩期比較；尚未驗證完整低檔型態。',manual?`${manual.date} ${manual.prev} → ${manual.value}（手動）`:'尚無有效 PMI','A/導讀','#signals');
 const imbalance=aligned(sp,inc,sav)?all(sp.v>inc.v,dn(sav)):null;
 const earlyHeat=all(imbalance,up(v),pos(dur));
 add('H08','榮景風險','所得／消費／儲蓄失衡代理',['PCEC96','DSPIC96','PSAVERT'],imbalance,'同月實質消費增速高於所得且儲蓄率下滑；額外自建條件。',[sp,inc,sav].map(val).join('；'),'C','#consumption');
 const lateRisk=any(all(h2,h7),all(h2,h6,h1),all(h4,h7),all(h2,h3,h5,h1));
 const qready=aligned(g,c,v)&&!!u&&!!j&&!!jobs;
 const gh=history('GDPC1',4),ph=history('PCECC96',4),ih=history('GPDIC1',4);
 const priorWeak=gh&&ph&&ih?[gh,ph,ih].some(a=>a.slice(0,-1).some(x=>x[1]<0)):null;
 const weakLabor=all(up(u),any(up(j),dn(jobs))),fallingDemand=all(dn(c),dn(v));
 const contract=all(any(neg(g),all(neg(c),neg(v))),weakLabor,any(neg(c),neg(v)));
 const expansion=all(pos(g),pos(c),pos(v),pos(jobs));
 const improve=all(up(g),any(up(c),up(v)),not(weakLabor));
 const recoveryBreadth=all(r1,any(all(r2,r3),all(r2,r4),all(r3,r4)));
 const stable=all(g2,g3,g4,not(fallingDemand));
 const bottom=all(b1,b2,b3);
 const s={ready:qready,contract,improve,priorWeak,expansion,lateRisk,earlyHeat,stable,recoveryBreadth,bottom,weakLabor,fallingDemand,down5:d1,investmentDrop:drop};
 let [i,sub,why]=select(s);
 // Long-cycle: compare two non-overlapping five-year windows of quarterly productivity and monthly prices.
 const prod=history('OPHNFB',40),cost=history('ULCNFB',40),prices=history('PCEPILFE',120),rd=ctx.rd,work=get('LFWA64TTUSM647S'),pop=get('POPTHM');
 const compare=(a,n)=>a?{prev:avg(a.slice(0,n).map(x=>x[1])),v:avg(a.slice(-n).map(x=>x[1]))}:null;
 const p=compare(prod,20),k=compare(cost,20),pi=compare(prices,60);
 const trend=x=>x?`${x.prev.toFixed(2)}% → ${x.v.toFixed(2)}%`:'缺完整十年連續資料';
 let long='證據不足／混合';if(p&&k&&pi&&rd){if(p.v>p.prev&&k.v<k.prev&&pi.v<=pi.prev&&rd.delta>0)long='生產力主導特徵';else if(pi.v>pi.prev&&k.v>k.prev&&p.v<=p.prev)long='通膨主導特徵';}
 add('L01','長期循環','生產力五年均值加速',['OPHNFB'],p?p.v>p.prev:null,'近五年 vs 前五年年增率平均，C 級窗口。',trend(p),'A/C','#productivity');
 add('L02','長期循環','成本與核心通膨降溫',['ULCNFB','PCEPILFE'],k&&pi?k.v<k.prev&&pi.v<=pi.prev:null,'比較兩個不重疊五年均值。',trend(k)+'；'+trend(pi),'A/C','#productivity');
 add('L03','長期循環','研發占 GDP 比重增加',['Y694RC1Q027SBEA','GDP'],rd?rd.delta>0:null,'名目研發／名目 GDP；近四季平均對前四季。',rd?`${rd.prev.toFixed(2)}% → ${rd.v.toFixed(2)}%`:'缺同季度研發與 GDP','B','#structure');
 add('L04','長期循環','工作年齡人口增長',['LFWA64TTUSM647S','POPTHM'],pos(work),'15–64 歲人口年增率；不預測世代循環年份。',val(work)+'；總人口 '+val(pop),'A/C','#structure');
 const title=i<0?'混合訊號／待確認':names[i]+(sub<0?'・次階段未定':'・'+['前期','中期','後期'][sub])+'候選';
 return {i,sub,title,detail:why+'。C 級研究模型，尚未回測、非原著公式。',ev:qready?`${g.date}：GDP ${g.v.toFixed(2)}%，消費 ${c.v.toFixed(2)}%，投資 ${v.v.toFixed(2)}%。`:'核心資料不足，不作分期。',rules,s,long};
}
return {run,select,all,any};})();
if(typeof module!=='undefined')module.exports=TheoryEngine;

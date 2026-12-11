"""Deterministic report exports. No network, spreadsheet formula execution or external package."""
import csv, io, re
from html.parser import HTMLParser

ARTIFACTS=('research_report.html','research_report.md','research_evidence.csv')
class Markdown(HTMLParser):
    def __init__(self):super().__init__();self.out=[];self.body=False;self.ignore=0;self.anchor=None
    def handle_starttag(self,tag,attrs):
        if tag=='body':self.body=True
        if not self.body:return
        if tag=='nav':self.ignore+=1
        if self.ignore:return
        if tag in ('h1','h2','h3','h4'):self.out.append('\n\n'+'#'*int(tag[1])+' ')
        elif tag=='li':self.out.append('\n- ')
        elif tag in ('p','summary'):self.out.append('\n\n')
        elif tag=='br':self.out.append('\n  ')
        elif tag=='a':self.anchor=dict(attrs).get('href')
    def handle_endtag(self,tag):
        if tag=='nav' and self.ignore:self.ignore-=1;return
        if self.ignore or not self.body:return
        if tag=='a' and self.anchor:
            if self.anchor.startswith('https://'):self.out.append(' ('+self.anchor.replace('(','%28').replace(')','%29')+')')
            elif self.anchor.startswith('data/'):self.out.append(' ('+self.anchor+')')
            self.anchor=None
        elif tag in ('p','summary','ul','article','section'):self.out.append('\n')
        elif tag=='body':self.body=False
    def handle_data(self,data):
        if self.body and not self.ignore:self.out.append(re.sub(r'([\\`*_\[\]<>])',r'\\\1',data))

def markdown(html):
    p=Markdown();p.feed(html);return (re.sub(r'\n{3,}','\n\n',''.join(p.out)).strip()+'\n').encode('utf-8')

def safe_cell(v):
    if v is None:return ''
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r','\n')):return "'"+v
    return v

def evidence_csv(report,status):
    f=io.StringIO(newline='');w=csv.writer(f);w.writerow(['snapshot','patch','report_qa','region','role','model','target_period','evidence_ref','indicator','name','observation_date','measure','value','previous','delta','unit','delta_unit','comparison_periods','signal','classification','rule','current_eligible','source_path','source_url','payload_sha256','scope'])
    if status!='FAIL':
        for region,r in report['regions'].items():
            for g in r['groups']:
                for e in g['items']:
                    s=e['source'];w.writerow([safe_cell(v) for v in [report['generated'],report['patch'],status,region,g['role'],g['model'],g.get('target_period'),e['key'],e['id'],e['name'],e['date'],e['mode'],e['value'],e['previous'],e['delta'],e['unit'],e['delta_unit'],e['comparison_periods'],e['signal'],e['classification'],e['rule_text'],s['current_eligible'],s['path'],s['url'],s['sha256'],'研究候選；不是機率、因果或獨立前瞻驗證']])
    return f.getvalue().encode('utf-8-sig')

def exports(report,status,html):return {'research_report.md':markdown(html),'research_evidence.csv':evidence_csv(report,status)}

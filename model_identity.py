"""Identity of exact executable model slices and input qualification code, not HTML UI.
Old ledgers without this identifier remain separate; no inferred migration.
"""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def sha(x):return hashlib.sha256(x).hexdigest()
def identity(html,root=ROOT):
    parts={}
    for name in ('TheoryEngine','HistoricalEngine','CalibrationEngine'):
        a=html.index('const '+name+'=');b=html.index('if(typeof module',a);parts['embedded:'+name]=sha(html[a:b].encode())
    for name in ('defs','twDefs'):
        a=html.index('const '+name+'=[');b=html.index(';',html.index('].map(',a));parts['catalog:'+name]=sha(html[a:b+1].encode())
    for name in ('model_validation.js','economic_refinement.js','economic_optimization.js','model_validation.py','qa_engine.py','source_diagnostics.py','model_consolidation.py'):
        parts[name]=sha((Path(root)/name).read_bytes())
    return {'policy':'model-executable-and-eligibility-v1','components':parts,'sha256':sha(json.dumps(parts,sort_keys=True,separators=(',',':')).encode())}

def valid(obj):
    if not isinstance(obj,dict) or obj.get('policy')!='model-executable-and-eligibility-v1':return False
    p=obj.get('components');expected={'embedded:'+x for x in ('TheoryEngine','HistoricalEngine','CalibrationEngine')}|{'catalog:defs','catalog:twDefs'}|set(('model_validation.js','economic_refinement.js','economic_optimization.js','model_validation.py','qa_engine.py','source_diagnostics.py','model_consolidation.py'))
    return isinstance(p,dict) and set(p)==expected and all(isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) for v in p.values()) and obj.get('sha256')==sha(json.dumps(p,sort_keys=True,separators=(',',':')).encode())

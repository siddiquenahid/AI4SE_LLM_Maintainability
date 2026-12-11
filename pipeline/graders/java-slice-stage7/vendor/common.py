"""Write-once local SWE-Refactor expansion helpers."""
import difflib
import hashlib
import json
import re
from pathlib import Path

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
ARCHIVE=ROOT/'data/exploration/swe-refactor/SWE-Refactor.zip'
MEMBER='SWE-Refactor/pure_refactoring_data.json'
JDK=__import__('jdk_locator').jdk_bin()
def sha(data):return hashlib.sha256(data if isinstance(data,bytes) else data.encode()).hexdigest()
def rows(path):return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
def save(path,data):
    path=OUT/path;b=data if isinstance(data,bytes) else data.encode();path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():assert path.read_bytes()==b,f'Use a new revision: {path}'
    else:path.write_bytes(b)
    return str(path.relative_to(ROOT))
def dump(path,data):return save(path,json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def jsonl(path,data):return save(path,''.join(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n' for r in data))
def patch(a,b):return ''.join(l if l.endswith('\n') else l+'\n\\ No newline at end of file\n' for l in difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='a/source.java',tofile='b/source.java'))
TOKEN=re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]')
def java_method(source,name,occurrence=0):
    pattern=r'(?m)^(?![ \t]*(?:return|throw|new)\b)[ \t]*(?:(?:public|private|protected|static|final|synchronized)\s+)*(?:@\w+(?:\([^)]*\))?\s+)*[\w$.]+(?:<[^;\n{}]*>)?(?:\[\])*\s+'+re.escape(name)+r'\s*\('
    matches=list(re.finditer(pattern,source));m=matches[occurrence];brace=source.index('{',m.end());depth=0
    for t in TOKEN.finditer(source,brace):
        if t[0]=='{':depth+=1
        elif t[0]=='}':
            depth-=1
            if not depth:
                end=t.end()+(source[t.end():t.end()+1]=='\n')
                return dict(text=source[m.start():end],start=m.start(),end=end,start_line=source.count('\n',0,m.start())+1,end_line=source.count('\n',0,t.end())+1)
    raise ValueError(name)

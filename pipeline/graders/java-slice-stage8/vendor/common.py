import difflib,hashlib,json,re
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parent
JDK=__import__('jdk_locator').jdk_bin()
def sha(x):return hashlib.sha256(x if isinstance(x,bytes) else x.encode()).hexdigest()
def rows(p):return [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]
def save(p,data):
 p=OUT/p;b=data if isinstance(data,bytes) else data.encode();p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():assert p.read_bytes()==b,f'Use a new revision: {p}'
 else:p.write_bytes(b)
 return str(p.relative_to(ROOT))
def dump(p,x):return save(p,json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def jsonl(p,x):return save(p,''.join(json.dumps(v,ensure_ascii=False,allow_nan=False)+'\n' for v in x))
TOKEN=re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]')
def method(source,name,occurrence=0):
 pattern=r'(?m)^(?![ \t]*(?:return|throw|new)\b)[ \t]*(?:(?:public|private|protected|static|final|synchronized|default)\s+)*(?:@\w+(?:\([^)]*\))?\s+)*[\w$.]+(?:<[^;\n{}]*>)?(?:\[\])*\s+'+re.escape(name)+r'\s*\('
 m=list(re.finditer(pattern,source))[occurrence];brace=source.index('{',m.end());depth=0
 for t in TOKEN.finditer(source,brace):
  if t[0]=='{':depth+=1
  elif t[0]=='}':
   depth-=1
   if not depth:return dict(text=source[m.start():t.end()],start=m.start(),end=t.end(),start_line=source.count('\n',0,m.start())+1,end_line=source.count('\n',0,t.end())+1)
 raise ValueError(name)
def patch(a,b):return ''.join(l if l.endswith('\n') else l+'\n\\ No newline at end of file\n' for l in difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='a/source.java',tofile='b/source.java'))

"""Source/pair/task contract helpers for the authorized strengthening stage."""
from pathlib import Path
import ast, difflib, hashlib, json, re

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
JDK=__import__('jdk_locator').jdk_bin()

def sha(b):return hashlib.sha256(b if isinstance(b,bytes) else b.encode()).hexdigest()
def save(path,data):
    p=OUT/path;p.parent.mkdir(parents=True,exist_ok=True)
    b=data if isinstance(data,bytes) else data.encode()
    if p.exists():assert p.read_bytes()==b, f'Use a new revision, rather than replacing {p}'
    else:p.write_bytes(b)
    return str(p.relative_to(ROOT))
def dump(path,data):return save(path,json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def jsonl(path,rows):return save(path,''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
def rows(path):return [json.loads(s) for s in path.read_text().splitlines() if s]

def java_method(source,name,occurrence=0):
    """Balanced lexical span for a method declaration; strings/comments ignored."""
    pattern=r'(?m)^[ \t]*(?:public|private|protected)\b[^\n;{}]*\b'+re.escape(name)+r'\s*\('
    starts=list(re.finditer(pattern,source));match=starts[occurrence]
    start=match.start();brace=source.index('{',match.end())
    token=re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{}]')
    depth=0
    for t in token.finditer(source,brace):
        if t[0]=='{':depth+=1
        elif t[0]=='}':
            depth-=1
            if depth==0:
                end=t.end()
                if end<len(source) and source[end]=='\n':end+=1
                return {'text':source[start:end],'start_line':source.count('\n',0,start)+1,'end_line':source.count('\n',0,t.end())+1,'start':start,'end':end}
    raise ValueError(name)

def measurements(source,language):
    m={'utf8_bytes':len(source.encode()),'lines':len(source.splitlines()),'model_tokens':None}
    if language=='Python':
        tree=ast.parse(source);m['functions']=sum(isinstance(n,ast.FunctionDef) for n in ast.walk(tree))
        m['largest_function_statement_nodes']=max(sum(isinstance(x,ast.stmt) for x in ast.walk(n)) for n in ast.walk(tree) if isinstance(n,ast.FunctionDef))
    return m

def diff(a,b,ext):
    raw=list(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='a/source.'+ext,tofile='b/source.'+ext))
    return ''.join(s if s.endswith('\n') else s+'\n\\ No newline at end of file\n' for s in raw)

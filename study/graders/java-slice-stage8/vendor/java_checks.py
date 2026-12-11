"""Bounded exact-method execution of trusted local fixtures."""
import json,subprocess,tempfile,time,sys
from pathlib import Path
from common import *
import fixtures

def execute(key,source,v):
 code,name,spans=fixtures.program(key,source,v);digest=sha(code);cache=OUT/f'validation/cache/{digest}.json'
 # [vendored] result cache disabled: always compile and run
 result=dict(program_sha256=digest,compile_limit_seconds=25,run_limit_seconds=15,heap_mib=128);started=time.monotonic()
 with tempfile.TemporaryDirectory(prefix='swe8-java-') as d:
  p=Path(d)/(name+'.java');p.write_text(code)
  try:
   c=subprocess.run([str(JDK/'javac'),'-g:none','-Xlint:none','-d',d,str(p)],capture_output=True,text=True,timeout=25);result.update(compile_exit=c.returncode,compiler_stderr=c.stderr)
   if c.returncode:result['passed']=False
   else:
    r=subprocess.run([str(JDK/'java'),'-Xmx128m','-cp',d,name],capture_output=True,text=True,timeout=15);result.update(run_exit=r.returncode,stdout=r.stdout,stderr=r.stderr);records=[json.loads(l) for l in r.stdout.splitlines() if l.strip()];result.update(records=records,passed=r.returncode==0 and len(records)==len(fixtures.DATA[key]['cases']))
  except Exception as e:result.update(passed=False,error=dict(type=type(e).__name__,message=str(e)))
 result['wall_seconds']=time.monotonic()-started
 return result,code,spans

def main(revision):
 allrows=[]
 for pair in rows(OUT/'manifests/frozen-pairs-r2.jsonl'):
  key=pair['pair_id'][5:];obs={}
  for v in ['v0','v1']:
   source=(ROOT/pair['variant_paths'][v]).read_text();r,code,spans=execute(key,source,v)
   hp=save(f'private/harnesses/{revision}/{pair["pair_id"]}/{v}.java',code);path=dump(f'validation/{revision}/{pair["pair_id"]}/{v}.json',dict(r,source_sha256=sha(source),harness_path=hp,verbatim_spans=spans,scope='Selected verbatim declarations in explicit wrappers; not full-class/project compilation.'))
   obs[v]=dict(path=path,**r)
  equal=all(x['passed'] for x in obs.values()) and [x['result'] for x in obs['v0'].get('records',[])]==[x['result'] for x in obs['v1'].get('records',[])]
  row=dict(pair_id=pair['pair_id'],key=key,agree=equal,variants={v:dict(path=o['path'],passed=o['passed'],cases=len(o.get('records',[])),compile_exit=o['compile_exit']) for v,o in obs.items()});allrows.append(row);print(json.dumps(row),flush=True)
 dump(f'validation/{revision}/results.json',dict(all_passed=all(x['agree'] for x in allrows),pairs=allrows,model_calls=0))
if __name__=='__main__':main(sys.argv[1])

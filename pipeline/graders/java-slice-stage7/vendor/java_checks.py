"""Compile declared verbatim slices with bounded, explicit collaborators."""
import json
import subprocess
import tempfile
import time
from pathlib import Path
from common import OUT,ROOT,JDK,rows,sha,dump,save,java_method
import fixtures

def assemble(spec,source):
    names=spec['methods']
    if spec['key']=='csrf':names=[n for n in names if n!='visit']
    spans=[dict(name=n,**java_method(source,n)) for n in names]
    methods='\n'.join(s['text'] for s in spans)
    code=fixtures.program(spec,methods)
    return code,[{k:v for k,v in s.items() if k!='text'}|{'sha256':sha(s['text'])} for s in spans]

def execute(spec,source):
    code,spans=assemble(spec,source);digest=sha(code);cache=OUT/f'validation/cache/{digest}.json'
    # [vendored] result cache disabled: always compile and run
    started=time.monotonic();result=dict(program_sha256=digest,compiler=str(JDK/'javac'),jdk=str(JDK),heap_mib=128,compile_wall_limit_seconds=25,run_wall_limit_seconds=15)
    with tempfile.TemporaryDirectory(prefix='swe-refactor-check-') as work:
        p=Path(work);file=p/(spec['class_name']+'.java');file.write_text(code)
        try:
            compiled=subprocess.run([str(JDK/'javac'),'-g:none','-Xlint:none','-d',work,str(file)],capture_output=True,text=True,timeout=25)
            result['compile_exit']=compiled.returncode;result['compiler_stdout']=compiled.stdout;result['compiler_stderr']=compiled.stderr
            if compiled.returncode:result['passed']=False
            else:
                run=subprocess.run([str(JDK/'java'),'-Xmx128m','-cp',work,spec['class_name']],capture_output=True,text=True,timeout=15)
                result.update(run_exit=run.returncode,stdout=run.stdout,stderr=run.stderr)
                assert len(run.stdout.encode())<=8*1024**2
                records=[json.loads(line) for line in run.stdout.splitlines() if line.strip()]
                result.update(records=records,case_count=len(records),passed=run.returncode==0 and len(records)==len(fixtures.get(spec['key'])['cases']))
        except subprocess.TimeoutExpired as e:result.update(passed=False,timeout=True,error=str(e))
        except Exception as e:result.update(passed=False,error={'class':type(e).__name__,'message':str(e)})
    result['wall_seconds']=time.monotonic()-started
    # [vendored] cache write removed
    return result,code,spans

def main(revision,keys=None):
    pairs={p['pair_id']:p for p in rows(OUT/'manifests/frozen-pairs.jsonl')};results=[]
    for spec in rows(OUT/'manifests/specifications.jsonl'):
        if spec['key'] not in fixtures.DATA or keys and spec['key'] not in keys:continue
        pair=pairs[spec['pair_id']];observations={}
        for v in ['v0','v1']:
            source=(ROOT/pair['variant_paths'][v]).read_text();local=dict(spec,methods=spec['slice_methods'][v])
            result,code,spans=execute(local,source)
            hp=save(f'private/harnesses/{revision}/{spec["pair_id"]}/{v}/{spec["class_name"]}.java',code)
            bound=dict(result,source_path=pair['variant_paths'][v],source_sha256=sha(source),harness_path=hp,verbatim_method_spans=spans,
                       scope='Selected verbatim declarations inside a declared wrapper with explicit collaborator doubles; not whole-class/project compilation.')
            lp=dump(f'validation/{revision}/{spec["pair_id"]}/{v}.json',bound);observations[v]=dict(result=bound,path=lp)
        equal=all(x['result']['passed'] for x in observations.values()) and [r['result'] for r in observations['v0']['result'].get('records',[])]==[r['result'] for r in observations['v1']['result'].get('records',[])]
        row=dict(pair_id=spec['pair_id'],key=spec['key'],agree=equal,variants={v:{'path':o['path'],'passed':o['result']['passed'],'cases':o['result'].get('case_count',0),'compile_exit':o['result'].get('compile_exit')} for v,o in observations.items()})
        results.append(row);print(json.dumps(row),flush=True)
    dump(f'validation/{revision}/results.json',dict(pairs=results,all_passed=all(r['agree'] for r in results),pairs_checked=len(results),model_calls=0))

if __name__=='__main__':
    import sys
    main(sys.argv[1],set(sys.argv[2:]) or None)

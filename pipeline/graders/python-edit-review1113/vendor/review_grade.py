"""Reviewed edit grader. Other task families keep their delivered grader."""
import ast
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from common import *

def run(key,candidate,tests):
    try:ast.parse(Path(candidate).read_text())
    except Exception as exc:return {'syntax_passed':False,'accepted':False,'error':str(exc)}
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
    process=subprocess.Popen([sys.executable,'-B',str(OUT/'worker.py'),key,str(Path(candidate).resolve()),str(Path(tests).resolve())],
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,start_new_session=True)
    try:stdout,stderr=process.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid,signal.SIGKILL);process.communicate()
        return {'syntax_passed':True,'accepted':False,'timeout':True}
    try:
        assert len(stdout)<=8*1024**2
        result=json.loads(stdout)
    except Exception:
        return {'syntax_passed':True,'accepted':False,'worker_exit':process.returncode,'stderr':stderr.decode(errors='replace')[:2000]}
    result['syntax_passed']=True;result['worker_exit']=process.returncode
    result['accepted']=bool(result['accepted'] and process.returncode==0)
    return result

def grade(task_id,variant,candidate):
    task=next(t for t in rows(OUT/'manifests/effective-tasks.jsonl') if t['task_id']==task_id)
    assert task['task_type'] in ['feature_edit','bug_repair'] and variant in ['v0','v1']
    return run(task['profile_key'],candidate,ROOT/task['private_upstream_test_paths'][variant])

if __name__=='__main__':
    result=grade(*sys.argv[1:])
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},indent=2))

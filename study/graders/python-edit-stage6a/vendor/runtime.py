"""Resource-bounded subprocess wrapper. Not approved for arbitrary model output execution."""
import ast
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from common import OUT

def run(key,candidate,tests):
    start=time.monotonic()
    try:ast.parse(Path(candidate).read_text())
    except (SyntaxError,UnicodeError,ValueError) as e:
        return dict(accepted=False,syntax_passed=False,all_passed=False,error={'class':type(e).__name__,'message':str(e)})
    with __import__('tempfile').TemporaryDirectory(prefix='study-construction-') as work:
        process=subprocess.Popen([sys.executable,'-B',str(OUT/'worker.py'),key,str(Path(candidate).resolve()),str(Path(tests).resolve())],
                                 cwd=work,env={'PATH':os.environ.get('PATH',''),'PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0',
                                               'LANG':'en_US.UTF-8'},stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        try:stdout,stderr=process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.communicate()
            return dict(accepted=False,syntax_passed=True,all_passed=False,timeout=True,wall_seconds=time.monotonic()-start)
    try:
        assert len(stdout)<=8*1024**2,'worker output exceeded 8 MiB'
        result=json.loads(stdout)
    except Exception as e:
        return dict(accepted=False,syntax_passed=True,all_passed=False,worker_exit=process.returncode,
                    error=str(e),stderr=stderr.decode(errors='replace')[:2000],wall_seconds=time.monotonic()-start)
    result.update(syntax_passed=True,worker_exit=process.returncode,wall_seconds=time.monotonic()-start)
    result['accepted']=bool(process.returncode==0 and result['all_passed'] and result['upstream_tests']['passed'])
    return result

"""20s wall, 12s CPU construction checks; not arbitrary-code isolation."""
import ast
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from common import OUT

def run(key,candidate,active,raw=None,entry=None):
    started=time.monotonic()
    try:ast.parse(Path(candidate).read_text())
    except (SyntaxError,UnicodeError,ValueError) as e:return dict(accepted=False,syntax_passed=False,all_passed=False,error={'class':type(e).__name__,'message':str(e)})
    with tempfile.TemporaryDirectory(prefix='study-expansion-') as temp:
        process=subprocess.Popen([sys.executable,'-B',str(OUT/'worker.py'),key,str(Path(candidate).resolve()),str(Path(active).resolve()),str(Path(raw or active).resolve()),entry or '-'],
                                 cwd=temp,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,
                                 env={'PATH':os.environ.get('PATH',''),'PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':'0','LANG':'en_US.UTF-8'})
        try:stdout,stderr=process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.communicate()
            return dict(accepted=False,syntax_passed=True,all_passed=False,timeout=True,wall_seconds=time.monotonic()-started)
    try:
        assert len(stdout)<=16*1024**2,'worker output exceeds 16 MiB'
        result=json.loads(stdout)
    except Exception as e:return dict(accepted=False,syntax_passed=True,all_passed=False,worker_exit=process.returncode,error=str(e),stderr=stderr.decode(errors='replace')[:2000],wall_seconds=time.monotonic()-started)
    result.update(syntax_passed=True,worker_exit=process.returncode,wall_seconds=time.monotonic()-started)
    result['accepted']=bool(process.returncode==0 and result['all_passed'] and result['active_supplied_tests']['passed'])
    return result

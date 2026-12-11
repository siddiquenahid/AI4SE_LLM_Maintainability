"""Bounded review executor; no repository/dependency/model setup."""
import contextlib
import io
import json
import resource
import sys
from pathlib import Path
from profiles_overlay import observe

resource.setrlimit(resource.RLIMIT_CPU,(12,12))
resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
key,source_path,tests_path=sys.argv[1:]
source=Path(source_path).read_text();output=io.StringIO()
try:
    with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):result=observe(key,source)
    result['initialization_error']=None
except Exception as exc:
    result={'key':key,'cases':[],'all_passed':False,'initialization_error':{'class':type(exc).__name__,'message':str(exc)}}
try:
    with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):
        ns={'__name__':'__study_candidate__'};exec(compile(source,'source.py','exec'),ns)
        exec(compile(Path(tests_path).read_text(),'upstream_tests.py','exec'),ns)
    result['upstream_tests']={'passed':True,'exception':None}
except Exception as exc:
    result['upstream_tests']={'passed':False,'exception':{'class':type(exc).__name__,'message':str(exc)}}
result['accepted']=bool(result['all_passed'] and result['upstream_tests']['passed'])
result['captured_output']=output.getvalue()[:16384]
result['resource_limits']={'wall_seconds':20,'cpu_seconds':12,'whole_process_memory_limit':False}
result['peak_rss_native_units']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
print(json.dumps(result,ensure_ascii=False))

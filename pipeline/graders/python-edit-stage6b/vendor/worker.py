"""Bounded trusted fixtures, with deterministic supplied-test call records."""
import contextlib
import copy
import io
import json
import platform
import random
import resource
import sys
from pathlib import Path
from profiles import observe,invoke,pack,LIMITED,ExecutionBudgetExceeded

def main():
    limits={}
    for name,value in [('RLIMIT_CPU',12),('RLIMIT_AS',512*1024**2),('RLIMIT_FSIZE',16*1024**2)]:
        try:resource.setrlimit(getattr(resource,name),(value,value));limits[name]={'requested':value,'set':True}
        except (ValueError,OSError) as e:limits[name]={'requested':value,'set':False,'error':str(e)}
    key,candidate,active,raw,entry=sys.argv[1:];entry=None if entry=='-' else entry
    source=Path(candidate).read_text();output=io.StringIO()
    try:
        with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):result=observe(key,source,entry)
    except Exception as e:result=dict(key=key,cases=[],case_count=0,required_case_count=0,all_passed=False,initialization_error={'class':type(e).__name__,'message':str(e)})
    def supplied(path):
        calls=[];random.seed(20261113)
        try:
            with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):
                ns={'__name__':'__study_candidate__'};exec(compile(source,'candidate.py','exec'),ns)
                if entry:
                    implementation=ns[entry]
                    def wrapped(*args,**kwargs):
                        before=pack(copy.deepcopy([args,kwargs]));outcome=invoke(implementation,*args,budget=LIMITED.get(key),**kwargs)
                        calls.append({'inputs':before,'outcome':pack(outcome),'arguments_after':pack([args,kwargs])})
                        if outcome['harness_interruption']:raise ExecutionBudgetExceeded('supplied test call censored by line budget')
                        if outcome['exception']:raise RuntimeError('candidate exception: '+str(outcome['exception']))
                        return outcome['return']
                    ns[entry]=wrapped
                exec(compile(Path(path).read_text(),'supplied-tests.py','exec'),ns)
            return {'passed':True,'exception':None,'harness_interruption':False,'seed':20261113,'calls':calls}
        except Exception as e:return {'passed':False,'exception':None if isinstance(e,ExecutionBudgetExceeded) else {'class':type(e).__name__,'message':str(e)},'harness_interruption':isinstance(e,ExecutionBudgetExceeded),'seed':20261113,'calls':calls}
    result['active_supplied_tests']=supplied(active)
    result['raw_upstream_tests']=supplied(raw) if Path(raw).read_bytes()!=Path(active).read_bytes() else dict(result['active_supplied_tests'],reused_identical_active_test_bytes=True)
    result.update(resource_limits=limits,line_event_budget_per_entry=LIMITED.get(key),
                  peak_rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rss_units='bytes' if sys.platform=='darwin' else 'KiB',
                  python=sys.version,platform=platform.platform(),captured_output=output.getvalue()[:16384],captured_output_truncated=len(output.getvalue())>16384)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,default=lambda o:{'unserializable':type(o).__name__}))  # [vendored] no crash after the verdict

if __name__=='__main__':main()

"""Bounded trusted-development executor. This is not an untrusted-code sandbox."""
import contextlib
import io
import json
import platform
import resource
import sys
from pathlib import Path
from profiles import observe

def main():
    limits={}
    for name,value in [('RLIMIT_CPU',12),('RLIMIT_AS',512*1024**2),('RLIMIT_FSIZE',8*1024**2)]:
        try:
            resource.setrlimit(getattr(resource,name),(value,value));limits[name]={'requested':value,'set':True}
        except (ValueError,OSError) as e:limits[name]={'requested':value,'set':False,'error':str(e)}
    key,candidate,tests=sys.argv[1:]
    source=Path(candidate).read_text();output=io.StringIO()
    try:
        with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):result=observe(key,source)
    except Exception as e:
        result=dict(key=key,cases=[],case_count=0,required_case_count=0,all_passed=False,
                    initialization_error={'class':type(e).__name__,'message':str(e)})
    try:
        with contextlib.redirect_stdout(output),contextlib.redirect_stderr(output):
            ns={'__name__':'__study_candidate__'}
            exec(compile(source,'candidate.py','exec'),ns)
            exec(compile(Path(tests).read_text(),'upstream-tests.py','exec'),ns)
        result['upstream_tests']={'passed':True,'exception':None}
    except Exception as e:result['upstream_tests']={'passed':False,'exception':{'class':type(e).__name__,'message':str(e)}}
    result.update(resource_limits=limits,worker_peak_rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  rss_units='bytes' if sys.platform=='darwin' else 'KiB',python=sys.version,platform=platform.platform(),
                  captured_output=output.getvalue()[:16384],captured_output_truncated=len(output.getvalue())>16384)
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,default=lambda o:{'unserializable':type(o).__name__}))  # [vendored] no crash after the verdict

if __name__=='__main__':main()

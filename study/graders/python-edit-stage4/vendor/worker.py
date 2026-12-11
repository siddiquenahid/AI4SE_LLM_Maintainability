"""Bounded executor for trusted development sources, not a security sandbox."""
import contextlib
import io
import json
import resource
import sys
from pathlib import Path
from profiles import observe

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
    limits = {'cpu_seconds': 12, 'requested_address_space_bytes': 512 * 1024**2}
    try:
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
        limits['address_space_limit_set'] = True
    except (ValueError, OSError) as exc:
        limits['address_space_limit_set'] = False
        limits['address_space_limit_error'] = str(exc)
        try:
            resource.setrlimit(resource.RLIMIT_DATA, (512 * 1024**2, 512 * 1024**2))
            limits['data_segment_limit_set_bytes'] = 512 * 1024**2
        except (ValueError, OSError) as fallback:
            limits['data_segment_limit_set_bytes'] = None
            limits['data_segment_limit_error'] = str(fallback)
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
    key, source_path, tests_path = sys.argv[1:]
    source = Path(source_path).read_text()
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            result = observe(key, source)
        result['initialization_error'] = None
    except Exception as exc:
        result = {'key': key, 'cases': [], 'case_count': 0, 'all_passed': False,
                  'targeted_passed': False, 'regression_passed': False,
                  'initialization_error': {'class': type(exc).__name__, 'message': str(exc)}}
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            ns = {'__name__': '__study_candidate__'}
            exec(compile(source, 'source.py', 'exec'), ns)
            exec(compile(Path(tests_path).read_text(), 'upstream_tests.py', 'exec'), ns)
        result['upstream_tests'] = {'passed': True, 'exception': None}
    except Exception as exc:
        result['upstream_tests'] = {'passed': False, 'exception': {'class': type(exc).__name__, 'message': str(exc)}}
    result['captured_output'] = output.getvalue()[:16384]
    result['captured_output_truncated'] = len(output.getvalue()) > 16384
    result['resource_limits'] = limits
    result['worker_peak_rss_native_units'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result['rss_units'] = 'bytes on macOS; KiB on Linux'
    print(json.dumps(result, ensure_ascii=False))

if __name__ == '__main__':
    main()

"""Single-worker, bounded standard-library Python execution; no environment setup."""
import ast
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from common import OUT

def run(key, source_path, tests_path):
    start = time.monotonic()
    try:
        ast.parse(Path(source_path).read_text())
    except Exception as exc:
        return {'syntax_passed': False, 'all_passed': False,
                'error': {'class': type(exc).__name__, 'message': str(exc)}}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0')
    process = subprocess.Popen([sys.executable, '-B', str(OUT / 'worker.py'), key,
                                str(Path(source_path).resolve()), str(Path(tests_path).resolve())],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL);process.communicate()
        return {'syntax_passed': True, 'all_passed': False, 'timeout': True, 'wall_seconds': time.monotonic() - start}
    try:
        assert len(stdout) <= 8 * 1024**2, 'Worker output exceeded 8 MiB'
        result = json.loads(stdout)
    except Exception as exc:
        return {'syntax_passed': True, 'all_passed': False, 'worker_exit': process.returncode,
                'error': str(exc), 'stderr': stderr.decode(errors='replace')[:2000]}
    result.update(syntax_passed=True, worker_exit=process.returncode, wall_seconds=time.monotonic()-start)
    result['accepted'] = (process.returncode == 0 and result['all_passed'] and result['upstream_tests']['passed'])
    return result

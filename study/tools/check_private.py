#!/usr/bin/env python3
"""Refuse to commit private information (docs/PRIVACY.md).

usage: python3 tools/check_private.py               check every file git would commit (tracked + new, not ignored)
       python3 tools/check_private.py --staged      check only the staged versions (what the pre-commit hook runs)
       python3 tools/check_private.py --install-hook    install it as .git/hooks/pre-commit

Two kinds of checks:
  1. YOUR private values, collected from the places where private settings live on this computer:
     local/servers/*.json, runs/*/machine.json, ignored profiles left in configs/servers/, your home directory,
     user name and git e-mail. Any of them in a committed file is an error: ssh targets and options, hostnames,
     remote user names and home paths, the local home path.
  2. Generic patterns that are private for anyone: access tokens and private keys, absolute home paths of a real
     user (/home/<name>/, /Users/<name>/; placeholders such as USER or me are fine), personal e-mail addresses
     (outside upstream code: any pairs/ folder, which holds upstream dataset code, and the responses/ folders of
     runs, where model answers copy that code), and ssh connection options written as "-o Key=value".
A line containing "private-check: ok" is skipped (for deliberate examples). A file whose first 10 lines contain
"private-check: test-fixture" (tests with made-up users) is still checked for YOUR values and for tokens and keys,
but not for the generic home-path, e-mail and ssh-option patterns. Exit status 1 if anything is found.
Standard library only; Python 3.8+.
"""
import argparse, getpass, json, os, re, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'stages'))
from stagelib import split_server  # noqa: E402

PLACEHOLDER_USERS = {'USER', 'user', 'me', 'you', 'name', 'username', '<user>', 'runner', 'example', '...'}
EXAMPLE_TARGETS = {'mybox', 'my-gpu-server', 'gpu-box', 'box', 'here', 'other', 'b'}
EXAMPLE_EMAIL_DOMAINS = re.compile(r'(^|\.)example\.(com|org|net|edu)$|noreply|users\.noreply\.github\.com$')
GENERIC = [
    ('access token', re.compile(r'\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|'
                                r'hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})')),
    ('private key', re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----')),
    ('home path', re.compile(r'(?<![\w.-])/(?:home|Users)/([A-Za-z0-9._-]+)')),
    ('ssh option', re.compile(r'\b(ControlPath|IdentityFile|HostName|ProxyCommand|ProxyJump)=\S')),
    ('e-mail', re.compile(r'\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})\b')),
]


def git(*args):
    return subprocess.run(['git', *args], cwd=REPO, capture_output=True, text=True, check=True).stdout


def strings(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)
    elif isinstance(obj, str):
        yield obj


def private_values():
    """Exact strings that identify this person's machines or accounts -> reason."""
    found = {}
    profiles = []
    for p in list((REPO / 'local/servers').glob('*.json')) + list((REPO / 'configs/servers').glob('*.json')):
        if p.parent.name == 'servers' and p.parent.parent.name == 'configs' and p.name in ('example-remote.json', 'local-dev.json'):
            continue
        try:
            profiles.append((p, split_server(json.loads(p.read_text()))[1]))
        except (ValueError, OSError):
            continue
    for p in (REPO / 'runs').glob('*/machine.json'):
        try:
            profiles.append((p, json.loads(p.read_text()).get('server', {})))
        except (ValueError, OSError):
            continue
    for p, private in profiles:
        src = str(p.relative_to(REPO))
        ssh = private.get('ssh') or {}
        if ssh.get('target') and ssh['target'] not in EXAMPLE_TARGETS and len(ssh['target']) >= 3:
            found[ssh['target']] = f'ssh target from {src}'
        host = (private.get('setup') or {}).get('generated_from', {}).get('hostname')
        if host and host not in EXAMPLE_TARGETS:
            found[host] = f'hostname from {src}'
        for s in strings(private):
            for m in re.finditer(r'(?i)(?:HostName|User)=([^\s,"]+)', s):
                found[m.group(1)] = f'ssh setting from {src}'
            for m in re.finditer(r'/(?:home|Users|scratch)/([A-Za-z0-9._-]+)', s):
                if m.group(1) not in PLACEHOLDER_USERS:
                    found[m.group(0)] = f'path of user "{m.group(1)}" from {src}'
            for m in re.finditer(r'\bisc\d{4}-\d{2}\b|[A-Za-z0-9-]+\.(?:edu|ac\.[a-z]{2})\b', s):
                found[m.group(0)] = f'hostname from {src}'
    home = str(Path.home())
    found[home] = 'your home directory'
    user = getpass.getuser()
    if len(user) >= 4 and user not in PLACEHOLDER_USERS:
        found[user] = 'your local user name'
        found[user.replace('_', '-')] = 'your local user name'
    try:
        email = git('config', 'user.email').strip()
        if email:
            found[email] = 'your git e-mail'
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return {k: v for k, v in found.items() if len(k) >= 3}


def files(staged):
    if staged:
        names = git('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z').split('\0')
        return [(n, lambda n=n: subprocess.run(['git', 'show', f':{n}'], cwd=REPO, capture_output=True).stdout) for n in names if n]
    names = git('ls-files', '--cached', '--others', '--exclude-standard', '-z').split('\0')
    return [(n, lambda n=n: (REPO / n).read_bytes()) for n in names if n and (REPO / n).is_file()]


FIXTURE_SKIPS = {'home path', 'e-mail', 'ssh option'}


def upstream_code(name):
    """Upstream dataset code (any pairs/ folder, e.g. run bundles) or model answers that copy it (runs' responses/).
    Only the generic e-mail pattern is skipped there; your own values are still checked."""
    return name.startswith('pairs/') or '/pairs/' in name or re.search(r'(^|/)runs/.+/responses/', name) is not None


def check(name, text, values):
    out = []
    fixture = 'private-check: test-fixture' in '\n'.join(text.splitlines()[:10])
    for i, line in enumerate([name] + text.splitlines()):     # line 0 = the file name itself
        if 'private-check: ok' in line:
            continue
        for v, why in values.items():
            if v in line:
                out.append((i, why, v))
        for kind, rx in GENERIC:
            if fixture and kind in FIXTURE_SKIPS:
                continue
            for m in rx.finditer(line):
                if kind == 'home path' and m.group(1) in PLACEHOLDER_USERS:
                    continue
                if kind == 'e-mail' and (upstream_code(name) or EXAMPLE_EMAIL_DOMAINS.search(m.group(1).lower())):
                    continue
                out.append((i, kind, m.group(0)))
    return out


def install_hook():
    hook = REPO / '.git/hooks/pre-commit'
    if not hook.parent.exists():
        raise SystemExit('not a git repository (no .git/hooks)')
    hook.write_text('#!/bin/sh\n# installed by tools/check_private.py --install-hook\n'
                    'exec python3 "$(git rev-parse --show-toplevel)/tools/check_private.py" --staged\n')
    hook.chmod(0o755)
    print(f'installed {hook.relative_to(REPO)}: every commit is checked for private information')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--staged', action='store_true')
    ap.add_argument('--install-hook', action='store_true')
    a = ap.parse_args()
    if a.install_hook:
        return install_hook()
    values = private_values()
    problems, n = [], 0
    for name, read in files(a.staged):
        data = read()
        if b'\0' in data[:8192]:
            continue                                   # binary
        n += 1
        for line, why, what in check(name, data.decode('utf-8', 'replace'), values):
            problems.append(f'{name}:{line}: {why}: {what}')
    for p in problems[:200]:
        print('PRIVATE', p)
    if len(problems) > 200:
        print(f'... and {len(problems) - 200} more')
    print(f'check_private: {n} files checked, {len(problems)} problem(s)'
          + ('' if not problems else ' - move private values to local/ (docs/PRIVACY.md) or mark a deliberate example '
                                      'line with "private-check: ok"'))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()

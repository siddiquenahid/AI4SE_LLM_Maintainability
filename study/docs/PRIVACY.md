# Private settings: where they live and what gets committed

Running the experiment needs a few things that belong to one person and must never reach git: how to reach your
GPU machine (SSH alias, options, jump hosts, connection sockets), its hostname, your user name, and absolute paths
in your home directories. This repo keeps them in one git-ignored place, commits only templates, and checks every
commit.

## The rule

| What | Where | In git? |
|---|---|---|
| Your server profiles (ssh, hostname, paths, GPU index, port) | `local/servers/<name>.json` | **no**: all of `local/` is git-ignored |
| Anything else private you want to keep with the repo (notes, machine-name mappings) | `local/` | **no** |
| A run's private machine settings (copied from the profile at packaging time) | `runs/<id>/machine.json` | **no**: git-ignored, never fetched back from the server |
| Raw logs (vLLM output and pipeline commands contain machine paths) | `runs/<id>/logs/` | **no**: kept on your computer only |
| Templates showing the format | `configs/servers/example-remote.json`, `configs/servers/local-dev.json` | yes |
| A run's public settings: GPU type, port, sandbox (`server`) and the model file with its launch arguments and memory budget (`model`) | `runs/<id>/bundle/config.json` | yes |
| Prompts, answers, grades, reports, `server.json` (vLLM command with `<python>` and `<model_path>` placeholders) | `runs/<id>/` | yes |

Which profile fields are public is decided by an allowlist in `stages/stagelib.py` (`PUBLIC_SERVER_KEYS`,
`PUBLIC_GRADING_KEYS`): `served_model_name`, `port`, `startup_timeout_seconds`, `env`, `gpu` (name, memory, compute
capability), and `grading.sandbox/jobs/timeout_seconds/env`. **Every other field is private** (`vllm_python`,
`model_dirs`, ssh, ...), including fields added in the future. Model settings are not in the profile: they come from
the tracked `models/<name>.json`, which the bundle records in full. So every run still records everything needed to
compare or repeat it. `server.json` additionally records the vLLM version and the memory share actually used.

## Setting up your private settings (people and agents)

1. **SSH.** Make `ssh <alias>` work without a password prompt. Put the connection details in your own
   `~/.ssh/config` (outside the repo), for example:
   ```
   Host mybox
       HostName gpu1.cs.example.edu
       User me
       ProxyJump me@bastion.example.edu
   ```
   See `docs/REMOTE.md` for 2FA and connection sharing.
2. **Profile.** Let the tool write it:
   ```sh
   python3 run.py init-server --name mybox --ssh mybox
   ```
   This creates `local/servers/mybox.json` (private). To write one by hand instead, copy the template and fill in
   your values:
   ```sh
   mkdir -p local/servers && cp configs/servers/example-remote.json local/servers/mybox.json
   ```
   `docs/SETUP.md` ("What's in a profile") explains every field.
3. **Use it by name.** `--server mybox` means `local/servers/mybox.json`. Or set it once per shell:
   ```sh
   export MAINT_SERVER=mybox
   ```
4. **Install the commit check** (once per clone):
   ```sh
   python3 tools/check_private.py --install-hook
   ```

Agents: never write hostnames, user names, ssh options or absolute home paths into tracked files. If a task needs
such a value, read it from `local/servers/<name>.json`. If no profile exists, ask the person to create one with
`init-server`; don't guess and don't commit one.

## The check

```sh
python3 tools/check_private.py            # everything git would commit (tracked + new, not ignored)
python3 tools/check_private.py --staged   # only what is staged (what the pre-commit hook runs)
```

It fails if a file that would be committed contains:
- **your own private values**, collected from `local/servers/*.json`, `runs/*/machine.json`, your home directory,
  your local user name and your git e-mail. Examples: an ssh target or option, a hostname, `/home/<you>/...`;
- **generic leaks**, for anyone: access tokens and private keys, `/home/<name>/` or `/Users/<name>/` paths of a
  real user (placeholders like `USER` and `me` are fine), personal e-mail addresses outside `pairs/` (dataset code
  keeps its upstream authors), and ssh options written as `HostName=...` or `ControlPath=...`. <!-- private-check: ok -->

For a deliberate example, add `private-check: ok` to that line. `tests/test_privacy.py` also runs the check, so the
test suite fails on a leak.

## Runs made on someone else's computer

A cloned repo has the committed run records but not their `machine.json`. Reading, re-analyzing and re-grading
with `--regrade qa --unsandboxed-qa` all work without it. `status`, `fetch` and `stop` need to reach the machine,
so they ask for `--server <your profile>`.

## What is not covered

- **Git commit metadata.** Each commit stores the author name and e-mail from your git config. To keep your e-mail
  private, set a GitHub no-reply address for this repo:
  `git config user.email <id>+<login>@users.noreply.github.com`.
- **Model answers and grades** are committed as they are. They come from the model and the sandbox, not from your
  machine, but the check runs over them too.

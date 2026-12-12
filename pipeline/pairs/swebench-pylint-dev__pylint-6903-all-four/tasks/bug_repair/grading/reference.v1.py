# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/PyCQA/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/PyCQA/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import os
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Any, ClassVar

from pylint import config
from pylint.config._pylint_config import (
    _handle_pylint_config_commands,
    _register_generate_config_options,
)
from pylint.config.config_initialization import _config_initialization
from pylint.config.exceptions import ArgumentPreprocessingError
from pylint.config.utils import _preprocess_options
from pylint.constants import full_version
from pylint.lint.base_options import _make_run_options
from pylint.lint.pylinter import PyLinter
from pylint.reporters.base_reporter import BaseReporter

try:
    import multiprocessing
    from multiprocessing import synchronize  # noqa pylint: disable=unused-import
except ImportError:
    multiprocessing = None  # type: ignore[assignment]


def _query_cpu() -> int | None:
    """Try to determine number of CPUs allotted in a docker container.

    This is based on discussion and copied from suggestions in
    https://bugs.python.org/issue36054.
    """
    v1, v2 = None, None

    if Path("/sys/fs/cgroup/cpu/cpu.cfs_quota_us").is_file():
        with open("/sys/fs/cgroup/cpu/cpu.cfs_quota_us", encoding="utf-8") as v3:
            # Not useful for AWS Batch based jobs as result is -1, but works on local linux systems
            v1 = int(v3.read().rstrip())

    if (
        v1
        and v1 != -1
        and Path("/sys/fs/cgroup/cpu/cpu.cfs_period_us").is_file()
    ):
        with open("/sys/fs/cgroup/cpu/cpu.cfs_period_us", encoding="utf-8") as v3:
            v4 = int(v3.read().rstrip())
        # Divide quota by period and you should get num of allotted CPU to the container, rounded down if fractional.
        v2 = int(v1 / v4)
    else:
        if Path("/sys/fs/cgroup/cpu/cpu.shares").is_file():
            with open("/sys/fs/cgroup/cpu/cpu.shares", encoding="utf-8") as v3:
                v5 = int(v3.read().rstrip())
            # For AWS, gives correct value * 1024.
            v2 = int(v5 / 1024)

    # In K8s Pods also a fraction of a single core could be available
    # As multiprocessing is not able to run only a "fraction" of process
    # assume we have 1 CPU available
    if v2 == 0:
        v2 = 1

    return v2


def _cpu_count() -> int:
    """Use sched_affinity if available for virtualized or containerized
    environments.
    """
    cpu_share = _query_cpu()
    cpu_count = None
    sched_getaffinity = getattr(os, "sched_getaffinity", None)
    # pylint: disable=not-callable,using-constant-test,useless-suppression
    if sched_getaffinity:
        cpu_count = len(sched_getaffinity(0))
    else:
        if not multiprocessing:
            cpu_count = 1
        else:
            cpu_count = multiprocessing.cpu_count()
    if cpu_share is not None:
        return min(cpu_share, cpu_count)
    else:
        return cpu_count


UNUSED_PARAM_SENTINEL = object()


class Run:
    """Helper class to use as main for pylint with 'run(*sys.argv[1:])'."""

    LinterClass = PyLinter
    option_groups = (
        (
            "Commands",
            "Options which are actually commands. Options in this \
group are mutually exclusive.",
        ),
    )
    _is_pylint_config: ClassVar[bool] = False
    """Boolean whether or not this is a 'pylint-config' run.

    Used by _PylintConfigRun to make the 'pylint-config' command work.
    """

    def __init__(
        self,
        args: Sequence[str],
        reporter: BaseReporter | None = None,
        exit: bool = True,  # pylint: disable=redefined-builtin
        do_exit: Any = UNUSED_PARAM_SENTINEL,
    ) -> None:
        # Immediately exit if user asks for version
        if "--version" in args:
            print(full_version)
            sys.exit(0)

        self._rcfile: str | None = None
        self._output: str | None = None
        self._plugins: list[str] = []
        self.verbose: bool = False

        # Pre-process certain options and remove them from args list
        try:
            args = _preprocess_options(self, args)
        except ArgumentPreprocessingError as v6:
            print(v6, file=sys.stderr)
            sys.exit(32)

        # Determine configuration file
        if self._rcfile is None:
            v7 = next(config.find_default_config_files(), None)
            if v7:
                self._rcfile = str(v7)

        self.linter = v8 = self.LinterClass(
            _make_run_options(self),
            option_groups=self.option_groups,
            pylintrc=self._rcfile,
        )
        # register standard checkers
        v8.load_default_plugins()
        # load command line plugins
        v8.load_plugin_modules(self._plugins)

        v8.disable("I")
        v8.enable("c-extension-no-member")

        # Register the options needed for 'pylint-config'
        # By not registering them by default they don't show up in the normal usage message
        if self._is_pylint_config:
            _register_generate_config_options(v8._arg_parser)

        args = _config_initialization(
            v8, args, reporter, config_file=self._rcfile, verbose_mode=self.verbose
        )

        # Handle the 'pylint-config' command
        if self._is_pylint_config:
            warnings.warn(
                "NOTE: The 'pylint-config' command is experimental and usage can change",
                UserWarning,
            )
            v9 = _handle_pylint_config_commands(v8)
            if exit:
                sys.exit(v9)
            return
        else:
            # Display help messages if there are no files to lint
            if not args:
                print(v8.help())
                sys.exit(32)

            if v8.config.jobs < 0:
                print(
                    f"Jobs number ({v8.config.jobs}) should be greater than or equal to 0",
                    file=sys.stderr,
                )
                sys.exit(32)
            if v8.config.jobs > 1 or v8.config.jobs == 0:
                if multiprocessing is None:
                    print(
                        "Multiprocessing library is missing, fallback to single process",
                        file=sys.stderr,
                    )
                    v8.set_option("jobs", 1)
                else:
                    if v8.config.jobs == 0:
                        v8.config.jobs = _cpu_count()

            if not self._output:
                v8.check(args)
                v10 = v8.generate_reports()
            else:
                try:
                    with open(self._output, "w", encoding="utf-8") as v11:
                        v8.reporter.out = v11
                        v8.check(args)
                        v10 = v8.generate_reports()
                except OSError as v6:
                    print(v6, file=sys.stderr)
                    sys.exit(32)

            if do_exit is not UNUSED_PARAM_SENTINEL:
                warnings.warn(
                    "do_exit is deprecated and it is going to be removed in a future version.",
                    DeprecationWarning,
                )
                exit = do_exit

            if exit:
                if v8.config.exit_zero:
                    sys.exit(0)
                else:
                    if v8.any_fail_on_issues():
                        # We need to make sure we return a failing exit code in this case.
                        # So we use self.linter.msg_status if that is non-zero, otherwise we just return 1.
                        sys.exit(self.linter.msg_status or 1)
                    else:
                        if not (v10 is not None):
                            sys.exit(self.linter.msg_status)
                        else:
                            if not (v10 >= v8.config.fail_under):
                                # We need to make sure we return a failing exit code in this case.
                                # So we use self.linter.msg_status if that is non-zero, otherwise we just return 1.
                                sys.exit(self.linter.msg_status or 1)
                            else:
                                sys.exit(0)


class _PylintConfigRun(Run):
    """A private wrapper for the 'pylint-config' command."""

    _is_pylint_config: ClassVar[bool] = True
    """Boolean whether or not this is a 'pylint-config' run.

    Used by _PylintConfigRun to make the 'pylint-config' command work.
    """

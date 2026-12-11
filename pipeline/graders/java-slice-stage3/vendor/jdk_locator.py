"""Locate the JDK bin directory used by the Java graders.

Order: $MAINT_JAVA_HOME/bin, $JAVA_HOME/bin, then the directory of `javac` on PATH (symlinks resolved).
The study validated these graders on JDK 17; docs/SETUP.md explains how to check another version.
"""
import os, shutil
from pathlib import Path


def jdk_bin():
    for var in ('MAINT_JAVA_HOME', 'JAVA_HOME'):
        if os.environ.get(var):
            return Path(os.environ[var]) / 'bin'
    javac = shutil.which('javac')
    if not javac:
        raise RuntimeError('javac not found: install a JDK or set MAINT_JAVA_HOME')
    return Path(os.path.realpath(javac)).parent

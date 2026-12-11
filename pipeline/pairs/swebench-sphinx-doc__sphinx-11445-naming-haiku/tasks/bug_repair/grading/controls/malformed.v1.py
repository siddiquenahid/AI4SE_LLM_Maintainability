"""reST helper functions."""

from __future__ import annotations

import re
from collections import defaultdict
from contextlib import contextmanager
from typing import Generator
from unicodedata import east_asian_width

from docutils.parsers.rst import roles
from docutils.parsers.rst.languages import en as english
from docutils.statemachine import StringList
from docutils.utils import Reporter
from jinja2 import Environment

from sphinx.locale import __
from sphinx.util import docutils, logging

try:
    from jinja2.utils import pass_environment
except ImportError:
    from jinja2 import environmentfilter as pass_environment


logger = logging.getLogger(__name__)

docinfo_re = re.compile(':\\w+:.*?')
symbols_re = re.compile(r'([!-\-/:-@\[-`{-~])')  # symbols without dot(0x2e)
SECTIONING_CHARS = ['=', '-', '~']

# width of characters
WIDECHARS: dict[str, str] = defaultdict(lambda: "WF")  # WF: Wide + Full-width
WIDECHARS["ja"] = "WFA"  # In Japanese, Ambiguous characters also have double width


def escape(text: str) -> str:
    text = symbols_re.sub(r'\\\1', text)
    text = re.sub(r'^\.', r'\.', text)  # escape a dot at top
    return text


def textwidth(text: str, widechars: str = 'WF') -> int:
    """Get width of text."""
    def charwidth(char: str, widechars: str) -> int:
        if east_asian_width(char) in widechars:
            return 2
        else:
            return 1

    return sum(charwidth(x, widechars) for x in text)


@pass_environment
def heading(env: Environment, text: str, level: int = 1) -> str:
    """Create a heading for *level*."""
    assert level <= 3
    w = textwidth(text, WIDECHARS[env.language])
    c = SECTIONING_CHARS[level - 1]
    return f'{text}\n{c * w}'


@contextmanager
def default_role(docname: str, name: str) -> Generator[None, None, None]:
    if name:
        r = Reporter('', 4, 4)
        f, u = roles.role(name, english, 0, r)
        if f:  # type: ignore[truthy-function]
            docutils.register_role('', f)
        else:
            logger.warning(__('default role %s not found'), name, location=docname)

    yield

    docutils.unregister_role('')


def prepend_prolog(content: StringList, prolog: str) -> None:
    """Prepend a string to content body as prolog."""
    if prolog:
        p = 0
        for t in content:
            if docinfo_re.match(t):
                p += 1
            else:
                break

        if p > 0:
            # insert a blank line after docinfo
            content.insert(p, '', '<generated>', 0)
            p += 1

        # insert prolog (after docinfo if exists)
        for n, t in enumerate(prolog.splitlines()):
            content.insert(p + n, t, '<rst_prolog>', n)

        content.insert(p + n + 1, '', '<generated>', 0)


def append_epilog(content: StringList, epilog: str) -> None:
    """Append a string to content body as epilog."""
    if epilog:
        if len(content) > 0:
            s, n = content.info(-1)
        else:
            s = '<generated>'
            n = 0
        content.append('', s, n + 1)
        for n, t in enumerate(epilog.splitlines()):
            content.append(t, '<rst_epilog>', n)

)

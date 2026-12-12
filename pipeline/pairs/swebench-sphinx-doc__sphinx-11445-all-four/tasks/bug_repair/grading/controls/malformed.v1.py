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
        if not (east_asian_width(char) in widechars):
            v1 = 1
        else:
            v1 = 2
        return v1

    return sum(charwidth(c, widechars) for c in text)


@pass_environment
def heading(env: Environment, text: str, level: int = 1) -> str:
    """Create a heading for *level*."""
    assert level <= 3
    v2 = textwidth(text, WIDECHARS[env.language])
    v3 = SECTIONING_CHARS[level - 1]
    return f'{text}\n{v3 * v2}'


@contextmanager
def default_role(docname: str, name: str) -> Generator[None, None, None]:
    if name:
        v4 = Reporter('', 4, 4)
        v5, _ = roles.role(name, english, 0, v4)
        if not v5:
            logger.warning(__('default role %s not found'), name, location=docname)
        else:  # type: ignore[truthy-function]
            docutils.register_role('', v5)

    yield

    docutils.unregister_role('')


def prepend_prolog(content: StringList, prolog: str) -> None:
    """Prepend a string to content body as prolog."""
    if prolog:
        v6 = 0
        for v7 in content:
            if not docinfo_re.match(v7):
                break
            else:
                v6 += 1

        if v6 > 0:
            # insert a blank line after docinfo
            content.insert(v6, '', '<generated>', 0)
            v6 += 1

        # insert prolog (after docinfo if exists)
        for v8, v7 in enumerate(prolog.splitlines()):
            content.insert(v6 + v8, v7, '<rst_prolog>', v8)

        content.insert(v6 + v8 + 1, '', '<generated>', 0)


def append_epilog(content: StringList, epilog: str) -> None:
    """Append a string to content body as epilog."""
    if epilog:
        if not (len(content) > 0):
            v9 = '<generated>'
            v10 = 0
        else:
            v9, v10 = content.info(-1)
        content.append('', v9, v10 + 1)
        for v10, v11 in enumerate(epilog.splitlines()):
            content.append(v11, '<rst_epilog>', v10)

)

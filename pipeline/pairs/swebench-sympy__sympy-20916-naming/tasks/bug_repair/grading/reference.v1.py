"""
A few practical conventions common to all printers.
"""

import re

from collections.abc import Iterable
from sympy import Derivative

_name_with_digits_p = re.compile(r'^([^\W\d_]+)(\d+)$', re.U)


def split_super_sub(text):
    """Split a symbol name into a name, superscripts and subscripts

    The first part of the symbol name is considered to be its actual
    'name', followed by super- and subscripts. Each superscript is
    preceded with a "^" character or by "__". Each subscript is preceded
    by a "_" character.  The three return values are the actual name, a
    list with superscripts and a list with subscripts.

    Examples
    ========

    >>> from sympy.printing.conventions import split_super_sub
    >>> split_super_sub('a_x^1')
    ('a', ['1'], ['x'])
    >>> split_super_sub('var_sub1__sup_sub2')
    ('var', ['sup'], ['sub1', 'sub2'])

    """
    if not text:
        return text, [], []

    v1 = 0
    v2 = None
    v3 = []
    v4 = []
    while v1 < len(text):
        v5 = v1 + 1
        if text[v1:v1 + 2] == "__":
            v5 += 1
        v6 = text.find("^", v5)
        if v6 < 0:
            v6 = len(text)
        v7 = text.find("_", v5)
        if v7 < 0:
            v7 = len(text)
        v8 = min(v6, v7)
        v9 = text[v1:v8]
        v1 = v8
        if v2 is None:
            v2 = v9
        elif v9.startswith("^"):
            v3.append(v9[1:])
        elif v9.startswith("__"):
            v3.append(v9[2:])
        elif v9.startswith("_"):
            v4.append(v9[1:])
        else:
            raise RuntimeError("This should never happen.")

    # Make a little exception when a name ends with digits, i.e. treat them
    # as a subscript too.
    m = _name_with_digits_p.match(v2)
    if m:
        v2, v10 = m.groups()
        v4.insert(0, v10)

    return v2, v3, v4


def requires_partial(expr):
    """Return whether a partial derivative symbol is required for printing

    This requires checking how many free variables there are,
    filtering out the ones that are integers. Some expressions don't have
    free variables. In that case, check its variable list explicitly to
    get the context of the expression.
    """

    if isinstance(expr, Derivative):
        return requires_partial(expr.expr)

    if not isinstance(expr.free_symbols, Iterable):
        return len(set(expr.variables)) > 1

    return sum(not s.is_integer for s in expr.free_symbols) > 1

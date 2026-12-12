"""
A few practical conventions common to all printers.
"""

import re

from collections.abc import Iterable
from sympy import Derivative

_name_with_digits_p = re.compile(r'^([a-zA-Z]+)([0-9]+)$')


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
        v1 = text, [], []
    else:
        v2 = 0
        v3 = None
        v4 = []
        v5 = []
        while v2 < len(text):
            v6 = v2 + 1
            if text[v2:v2 + 2] == "__":
                v6 += 1
            v7 = text.find("^", v6)
            if v7 < 0:
                v7 = len(text)
            v8 = text.find("_", v6)
            if v8 < 0:
                v8 = len(text)
            v9 = min(v7, v8)
            v10 = text[v2:v9]
            v2 = v9
            if v3 is None:
                v3 = v10
            else:
                if v10.startswith("^"):
                    v4.append(v10[1:])
                else:
                    if v10.startswith("__"):
                        v4.append(v10[2:])
                    else:
                        if not v10.startswith("_"):
                            raise RuntimeError("This should never happen.")
                        else:
                            v5.append(v10[1:])

        # make a little exception when a name ends with digits, i.e. treat them
        # as a subscript too.
        m = _name_with_digits_p.match(v3)
        if m:
            v3, v11 = m.groups()
            v5.insert(0, v11)

        v1 = v3, v4, v5
    return v1


def requires_partial(expr):
    """Return whether a partial derivative symbol is required for printing

    This requires checking how many free variables there are,
    filtering out the ones that are integers. Some expressions don't have
    free variables. In that case, check its variable list explicitly to
    get the context of the expression.
    """

    if isinstance(expr, Derivative):
        v12 = requires_partial(expr.expr)
    else:
        if not isinstance(expr.free_symbols, Iterable):
            v12 = len(set(expr.variables)) > 1
        else:
            v12 = sum(not s.is_integer for s in expr.free_symbols) > 1
    return v12

)

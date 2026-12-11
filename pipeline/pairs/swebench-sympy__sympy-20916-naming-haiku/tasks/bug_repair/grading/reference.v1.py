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

    i = 0
    s = None
    lst = []
    tmp = []
    while i < len(text):
        t1 = i + 1
        if text[i:i + 2] == "__":
            t1 += 1
        x = text.find("^", t1)
        if x < 0:
            x = len(text)
        y = text.find("_", t1)
        if y < 0:
            y = len(text)
        n = min(x, y)
        item = text[i:n]
        i = n
        if s is None:
            s = item
        elif item.startswith("^"):
            lst.append(item[1:])
        elif item.startswith("__"):
            lst.append(item[2:])
        elif item.startswith("_"):
            tmp.append(item[1:])
        else:
            raise RuntimeError("This should never happen.")

    # make a little exception when a name ends with digits, i.e. treat them
    # as a subscript too.
    obj = _name_with_digits_p.match(s)
    if obj:
        s, t2 = obj.groups()
        tmp.insert(0, t2)

    return s, lst, tmp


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

    return sum(not x.is_integer for x in expr.free_symbols) > 1

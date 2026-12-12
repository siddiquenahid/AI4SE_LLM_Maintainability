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
        return text, [], []
    else:
        i = 0
        s = None
        lst = []
        val = []
        while i < len(text):
            j = i + 1
            if text[i:i + 2] == "__":
                j += 1
            k = text.find("^", j)
            if k < 0:
                k = len(text)
            p = text.find("_", j)
            if p < 0:
                p = len(text)
            q = min(k, p)
            item = text[i:q]
            i = q
            if s is None:
                s = item
            else:
                if item.startswith("^"):
                    lst.append(item[1:])
                else:
                    if item.startswith("__"):
                        lst.append(item[2:])
                    else:
                        if item.startswith("_"):
                            val.append(item[1:])
                        else:
                            raise RuntimeError("This should never happen.")

        # make a little exception when a name ends with digits, i.e. treat them
        # as a subscript too.
        obj = _name_with_digits_p.match(s)
        if obj:
            s, x = obj.groups()
            val.insert(0, x)

        return s, lst, val


def requires_partial(expr):
    """Return whether a partial derivative symbol is required for printing

    This requires checking how many free variables there are,
    filtering out the ones that are integers. Some expressions don't have
    free variables. In that case, check its variable list explicitly to
    get the context of the expression.
    """

    if isinstance(expr, Derivative):
        return requires_partial(expr.expr)
    else:
        if not isinstance(expr.free_symbols, Iterable):
            return len(set(expr.variables)) > 1
        else:
            return sum(not x.is_integer for x in expr.free_symbols) > 1

)

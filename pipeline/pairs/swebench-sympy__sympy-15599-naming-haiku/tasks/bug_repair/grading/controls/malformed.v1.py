from __future__ import print_function, division

from sympy.core.numbers import nan
from .function import Function


class Mod(Function):
    """Represents a modulo operation on symbolic expressions.

    Receives two arguments, dividend p and divisor q.

    The convention used is the same as Python's: the remainder always has the
    same sign as the divisor.

    Examples
    ========

    >>> from sympy.abc import x, y
    >>> x**2 % y
    Mod(x**2, y)
    >>> _.subs({x: 5, y: 6})
    1

    """

    @classmethod
    def eval(cls, p, q):
        from sympy.core.add import Add
        from sympy.core.mul import Mul
        from sympy.core.singleton import S
        from sympy.core.exprtools import gcd_terms
        from sympy.polys.polytools import gcd

        def doit(p, q):
            """Try to return p % q if both are numbers or +/-p is known
            to be less than or equal q.
            """

            if q == S.Zero:
                raise ZeroDivisionError("Modulo by zero")
            if p.is_infinite or q.is_infinite or p is nan or q is nan:
                return nan
            if p == S.Zero or p == q or p == -q or (p.is_integer and q == 1):
                return S.Zero

            if q.is_Number:
                if p.is_Number:
                    return (p % q)
                if q == 2:
                    if p.is_even:
                        return S.Zero
                    elif p.is_odd:
                        return S.One

            if hasattr(p, '_eval_Mod'):
                o = getattr(p, '_eval_Mod')(q)
                if o is not None:
                    return o

            # by ratio
            t = p/q
            try:
                n = int(t)
            except TypeError:
                pass
            else:
                if type(n) is int:
                    o = p - n*q
                    if (o*q < 0) == True:
                        o += q
                    return o

            # by difference
            # -2|q| < p < 2|q|
            n = abs(p)
            for z in range(2):
                n -= abs(q)
                if n.is_negative:
                    if q.is_positive:
                        if p.is_positive:
                            return n + q
                        elif p.is_negative:
                            return -n
                    elif q.is_negative:
                        if p.is_positive:
                            return n
                        elif p.is_negative:
                            return -n + q
                    break

        res = doit(p, q)
        if res is not None:
            return res

        # denest
        if isinstance(p, cls):
            qin = p.args[1]
            if qin % q == 0:
                return cls(p.args[0], q)
            elif (qin*(q - qin)).is_nonnegative:
                # |qinner| < |q| and have same sign
                return p
        elif isinstance(-p, cls):
            qin = (-p).args[1]
            if qin % q == 0:
                return cls(-(-p).args[0], q)
            elif (qin*(q + qin)).is_nonpositive:
                # |qinner| < |q| and have different sign
                return p
        elif isinstance(p, Add):
            # separating into modulus and non modulus
            both_l = non_mod_l, mod_l = [], []
            for item in p.args:
                both_l[isinstance(item, cls)].append(item)
            # if q same for all
            if mod_l and all(elem.args[1] == q for elem in mod_l):
                tmp = Add(*non_mod_l) + Add(*[i.args[0] for i in mod_l])
                return cls(tmp, q)

        elif isinstance(p, Mul):
            # separating into modulus and non modulus
            both_l = non_mod_l, mod_l = [], []
            for item in p.args:
                both_l[isinstance(item, cls)].append(item)

            if mod_l and all(elem.args[1] == q for elem in mod_l):
                # finding distributive term
                non_mod_l = [cls(val, q) for val in non_mod_l]
                t1 = []
                non_mod = []
                for k in non_mod_l:
                    if isinstance(k, cls):
                        t1.append(k.args[0])
                    else:
                        non_mod.append(k)
                t2 = Mul(*t1)
                s = Mul(*non_mod)
                t3 = Mul(*[i.args[0] for i in mod_l])
                tmp = t3*t2
                return s*cls(tmp, q)

        # XXX other possibilities?

        # extract gcd; any further simplification should be done by the user
        g = gcd(p, q)
        if g != 1:
            p, q = [
                gcd_terms(i/g, clear=False, fraction=False) for i in (p, q)]
        w, v = p, q

        # simplify terms
        # (x + y + 2) % x -> Mod(y + 2, x)
        if p.is_Add:
            seq = []
            for i in p.args:
                b = cls(i, q)
                if b.count(cls) > i.count(cls):
                    seq.append(i)
                else:
                    seq.append(b)
            if seq != list(p.args):
                p = Add(*seq)

        else:
            # handle coefficients if they are not Rational
            # since those are not handled by factor_terms
            # e.g. Mod(.6*x, .3*y) -> 0.3*Mod(2*x, y)
            ca, p = p.as_coeff_Mul()
            cb, q = q.as_coeff_Mul()
            flag = False
            if not ca.is_Rational or not cb.is_Rational:
                m = ca % cb
                if m == 0:
                    g *= cb
                    p *= int(ca/cb)
                    flag = True
            if not flag:
                p = ca*p
                q = cb*q

        # simple -1 extraction
        if p.could_extract_minus_sign() and q.could_extract_minus_sign():
            g, p, q = [-i for i in (g, p, q)]

        # check again to see if p and q can now be handled as numbers
        res = doit(p, q)
        if res is not None:
            return res*g

        # put 1.0 from G on inside
        if g.is_Float and g == 1:
            p *= g
            return cls(p, q, evaluate=False)
        elif g.is_Mul and g.args[0].is_Float and g.args[0] == 1:
            p = g.args[0]*p
            g = Mul._from_args(g.args[1:])
        return g*cls(p, q, evaluate=(p, q) != (w, v))

    def _eval_is_integer(self):
        from sympy.core.logic import fuzzy_and, fuzzy_not
        u, v = self.args
        if fuzzy_and([u.is_integer, v.is_integer, fuzzy_not(v.is_zero)]):
            return True

    def _eval_is_nonnegative(self):
        if self.args[1].is_positive:
            return True

    def _eval_is_nonpositive(self):
        if self.args[1].is_negative:
            return True

)

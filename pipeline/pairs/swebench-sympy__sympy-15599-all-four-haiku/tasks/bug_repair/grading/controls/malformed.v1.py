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
            else:
                if p.is_infinite or q.is_infinite or p is nan or q is nan:
                    return nan
                else:
                    if p == S.Zero or p == q or p == -q or (p.is_integer and q == 1):
                        return S.Zero
                    else:
                        if q.is_Number:
                            if p.is_Number:
                                return (p % q)
                            if q == 2:
                                if p.is_even:
                                    return S.Zero
                                else:
                                    if p.is_odd:
                                        return S.One

                        if hasattr(p, '_eval_Mod'):
                            tmp = getattr(p, '_eval_Mod')(q)
                            if tmp is not None:
                                return tmp

                        # by ratio
                        w = p/q
                        try:
                            s = int(w)
                        except TypeError:
                            pass
                        else:
                            if type(s) is int:
                                tmp = p - s*q
                                if (tmp*q < 0) == True:
                                    tmp += q
                                return tmp

                        # by difference
                        # -2|q| < p < 2|q|
                        s = abs(p)
                        for n in range(2):
                            s -= abs(q)
                            if s.is_negative:
                                if q.is_positive:
                                    if p.is_positive:
                                        return s + q
                                    else:
                                        if p.is_negative:
                                            return -s
                                else:
                                    if q.is_negative:
                                        if p.is_positive:
                                            return s
                                        else:
                                            if p.is_negative:
                                                return -s + q
                                break

        out = doit(p, q)
        if out is not None:
            return out

        # denest
        if isinstance(p, cls):
            qi = p.args[1]
            if qi % q == 0:
                return cls(p.args[0], q)
            else:
                if (qi*(q - qi)).is_nonnegative:
                    # |qinner| < |q| and have same sign
                    return p
        else:
            if isinstance(-p, cls):
                qi = (-p).args[1]
                if qi % q == 0:
                    return cls(-(-p).args[0], q)
                else:
                    if (qi*(q + qi)).is_nonpositive:
                        # |qinner| < |q| and have different sign
                        return p
            else:
                if isinstance(p, Add):
                    # separating into modulus and non modulus
                    both_l = non_mod_l, mod_l = [], []
                    for el in p.args:
                        both_l[isinstance(el, cls)].append(el)
                    # if q same for all
                    if mod_l:
                        if all(u.args[1] == q for u in mod_l):
                            v = Add(*non_mod_l) + Add(*[i.args[0] for i in mod_l])
                            return cls(v, q)
                else:
                    if isinstance(p, Mul):
                        # separating into modulus and non modulus
                        both_l = non_mod_l, mod_l = [], []
                        for el in p.args:
                            both_l[isinstance(el, cls)].append(el)

                        if mod_l:
                            if all(u.args[1] == q for u in mod_l):
                                # finding distributive term
                                non_mod_l = [cls(z, q) for z in non_mod_l]
                                mo = []
                                non_mod = []
                                for h in non_mod_l:
                                    if isinstance(h, cls):
                                        mo.append(h.args[0])
                                    else:
                                        non_mod.append(h)
                                pa = Mul(*mo)
                                pb = Mul(*non_mod)
                                pc = Mul(*[i.args[0] for i in mod_l])
                                v = pc*pa
                                return pb*cls(v, q)

        # XXX other possibilities?

        # extract gcd; any further simplification should be done by the user
        g = gcd(p, q)
        if g != 1:
            p, q = [
                gcd_terms(i/g, clear=False, fraction=False) for i in (p, q)]
        po, qo = p, q

        # simplify terms
        # (x + y + 2) % x -> Mod(y + 2, x)
        if p.is_Add:
            lst = []
            for i in p.args:
                val = cls(i, q)
                if val.count(cls) > i.count(cls):
                    lst.append(i)
                else:
                    lst.append(val)
            if lst != list(p.args):
                p = Add(*lst)

        else:
            # handle coefficients if they are not Rational
            # since those are not handled by factor_terms
            # e.g. Mod(.6*x, .3*y) -> 0.3*Mod(2*x, y)
            t1, p = p.as_coeff_Mul()
            t2, q = q.as_coeff_Mul()
            flag = False
            if not t1.is_Rational or not t2.is_Rational:
                res = t1 % t2
                if res == 0:
                    g *= t2
                    p *= int(t1/t2)
                    flag = True
            if not flag:
                p = t1*p
                q = t2*q

        # simple -1 extraction
        if p.could_extract_minus_sign():
            if q.could_extract_minus_sign():
                g, p, q = [-i for i in (g, p, q)]

        # check again to see if p and q can now be handled as numbers
        out = doit(p, q)
        if out is not None:
            return out*g

        # put 1.0 from G on inside
        if g.is_Float and g == 1:
            p *= g
            return cls(p, q, evaluate=False)
        else:
            if g.is_Mul and g.args[0].is_Float and g.args[0] == 1:
                p = g.args[0]*p
                g = Mul._from_args(g.args[1:])
        return g*cls(p, q, evaluate=(p, q) != (po, qo))

    def _eval_is_integer(self):
        from sympy.core.logic import fuzzy_and, fuzzy_not
        x, y = self.args
        if fuzzy_and([x.is_integer, y.is_integer, fuzzy_not(y.is_zero)]):
            return True

    def _eval_is_nonnegative(self):
        if self.args[1].is_positive:
            return True

    def _eval_is_nonpositive(self):
        if self.args[1].is_negative:
            return True

)

from sympy.core.numbers import nan
from .function import Function
from .kind import NumberKind


class Mod(Function):
    """Represents a modulo operation on symbolic expressions.

    Parameters
    ==========

    p : Expr
        Dividend.

    q : Expr
        Divisor.

    Notes
    =====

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

    kind = NumberKind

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

            if q.is_zero:
                raise ZeroDivisionError("Modulo by zero")
            else:
                if p.is_finite is False or q.is_finite is False or p is nan or q is nan:
                    return nan
                else:
                    if p is S.Zero or p == q or p == -q or (p.is_integer and q == 1):
                        return S.Zero

                    if q.is_Number:
                        if p.is_Number:
                            return p%q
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
                    ratio = p/q
                    if ratio.is_integer:
                        return S.Zero
                    try:
                        n = int(ratio)
                    except TypeError:
                        pass
                    else:
                        if isinstance(n, int):
                            tmp = p - n*q
                            if (tmp*q < 0) == True:
                                tmp += q
                            return tmp

                    # by difference
                    # -2|q| < p < 2|q|
                    n = abs(p)
                    for w in range(2):
                        n -= abs(q)
                        if n.is_negative:
                            if q.is_positive:
                                if p.is_positive:
                                    return n + q
                                else:
                                    if p.is_negative:
                                        return -n
                            else:
                                if q.is_negative:
                                    if p.is_positive:
                                        return n
                                    else:
                                        if p.is_negative:
                                            return -n + q
                            break

        res = doit(p, q)
        if res is not None:
            return res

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
                    bl = nm, ml = [], []
                    for el in p.args:
                        bl[isinstance(el, cls)].append(el)
                    # if q same for all
                    if ml and all(w.args[1] == q for w in ml):
                        nt = Add(*nm) + Add(*[k.args[0] for k in ml])
                        return cls(nt, q)
                else:
                    if isinstance(p, Mul):
                        # separating into modulus and non modulus
                        bl = nm, ml = [], []
                        for el in p.args:
                            bl[isinstance(el, cls)].append(el)

                        if ml and all(w.args[1] == q for w in ml):
                            # finding distributive term
                            nm = [cls(x, q) for x in nm]
                            mo = []
                            nmd = []
                            for m in nm:
                                if isinstance(m, cls):
                                    mo.append(m.args[0])
                                else:
                                    nmd.append(m)
                            pm = Mul(*mo)
                            pnm = Mul(*nmd)
                            pm1 = Mul(*[k.args[0] for k in ml])
                            nt = pm1*pm
                            return pnm*cls(nt, q)
                        else:
                            if q.is_Integer:
                                if q is not S.One:
                                    lst = []
                                    for k in nm:
                                        if k.is_Integer and (k % q is not S.Zero):
                                            lst.append(k%q)
                                        else:
                                            lst.append(k)
                                    nm = lst

                            p = Mul(*(nm + ml))

        # XXX other possibilities?

        # extract gcd; any further simplification should be done by the user
        g = gcd(p, q)
        if g != 1:
            p, q = [
                gcd_terms(k/g, clear=False, fraction=False) for k in (p, q)]
        pw, qw = p, q

        # simplify terms
        # (x + y + 2) % x -> Mod(y + 2, x)
        if p.is_Add:
            ag = []
            for k in p.args:
                val = cls(k, q)
                if val.count(cls) > k.count(cls):
                    ag.append(k)
                else:
                    ag.append(val)
            if ag != list(p.args):
                p = Add(*ag)

        else:
            # handle coefficients if they are not Rational
            # since those are not handled by factor_terms
            # e.g. Mod(.6*x, .3*y) -> 0.3*Mod(2*x, y)
            t1, p = p.as_coeff_Mul()
            t2, q = q.as_coeff_Mul()
            flag = False
            if not t1.is_Rational or not t2.is_Rational:
                rm = t1 % t2
                if rm == 0:
                    g *= t2
                    p *= int(t1/t2)
                    flag = True
            if not flag:
                p = t1*p
                q = t2*q

        # simple -1 extraction
        if p.could_extract_minus_sign() and q.could_extract_minus_sign():
            g, p, q = [-k for k in (g, p, q)]

        # check again to see if p and q can now be handled as numbers
        res = doit(p, q)
        if res is not None:
            return res*g

        # put 1.0 from G on inside
        if g.is_Float and g == 1:
            p *= g
            return cls(p, q, evaluate=False)
        else:
            if g.is_Mul and g.args[0].is_Float and g.args[0] == 1:
                p = g.args[0]*p
                g = Mul._from_args(g.args[1:])
        return g*cls(p, q, evaluate=(p, q) != (pw, qw))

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

    def _eval_rewrite_as_floor(self, a, b, **kwargs):
        from sympy.functions.elementary.integers import floor
        return a - b*floor(a/b)

)

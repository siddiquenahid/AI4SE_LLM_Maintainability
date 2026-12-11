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
            if p.is_finite is False or q.is_finite is False or p is nan or q is nan:
                return nan
            if p is S.Zero or p == q or p == -q or (p.is_integer and q == 1):
                return S.Zero

            if q.is_Number:
                if p.is_Number:
                    return p%q
                if q == 2:
                    if p.is_even:
                        return S.Zero
                    elif p.is_odd:
                        return S.One

            if hasattr(p, '_eval_Mod'):
                tmp = getattr(p, '_eval_Mod')(q)
                if tmp is not None:
                    return tmp

            # by ratio
            k = p/q
            if k.is_integer:
                return S.Zero
            try:
                n = int(k)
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
            for step in range(2):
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
            qi = p.args[1]
            if qi % q == 0:
                return cls(p.args[0], q)
            elif (qi*(q - qi)).is_nonnegative:
                # |qinner| < |q| and have same sign
                return p
        elif isinstance(-p, cls):
            qi = (-p).args[1]
            if qi % q == 0:
                return cls(-(-p).args[0], q)
            elif (qi*(q + qi)).is_nonpositive:
                # |qinner| < |q| and have different sign
                return p
        elif isinstance(p, Add):
            # separating into modulus and non modulus
            pair = lst, grp = [], []
            for e in p.args:
                pair[isinstance(e, cls)].append(e)
            # if q same for all
            if grp and all(w.args[1] == q for w in grp):
                total = Add(*lst) + Add(*[u.args[0] for u in grp])
                return cls(total, q)

        elif isinstance(p, Mul):
            # separating into modulus and non modulus
            pair = lst, grp = [], []
            for e in p.args:
                pair[isinstance(e, cls)].append(e)

            if grp and all(w.args[1] == q for w in grp):
                # finding distributive term
                lst = [cls(x, q) for x in lst]
                m = []
                nm = []
                for t in lst:
                    if isinstance(t, cls):
                        m.append(t.args[0])
                    else:
                        nm.append(t)
                pm = Mul(*m)
                pnm = Mul(*nm)
                pm1 = Mul(*[u.args[0] for u in grp])
                total = pm1*pm
                return pnm*cls(total, q)

            if q.is_Integer and q is not S.One:
                acc = []
                for u in lst:
                    if u.is_Integer and (u % q is not S.Zero):
                        acc.append(u%q)
                    else:
                        acc.append(u)
                lst = acc

            p = Mul(*(lst + grp))

        # XXX other possibilities?

        # extract gcd; any further simplification should be done by the user
        g = gcd(p, q)
        if g != 1:
            p, q = [
                gcd_terms(u/g, clear=False, fraction=False) for u in (p, q)]
        pw, qw = p, q

        # simplify terms
        # (x + y + 2) % x -> Mod(y + 2, x)
        if p.is_Add:
            ar = []
            for u in p.args:
                h = cls(u, q)
                if h.count(cls) > u.count(cls):
                    ar.append(u)
                else:
                    ar.append(h)
            if ar != list(p.args):
                p = Add(*ar)

        else:
            # handle coefficients if they are not Rational
            # since those are not handled by factor_terms
            # e.g. Mod(.6*x, .3*y) -> 0.3*Mod(2*x, y)
            ca, p = p.as_coeff_Mul()
            cb, q = q.as_coeff_Mul()
            flag = False
            if not ca.is_Rational or not cb.is_Rational:
                rr = ca % cb
                if rr == 0:
                    g *= cb
                    p *= int(ca/cb)
                    flag = True
            if not flag:
                p = ca*p
                q = cb*q

        # simple -1 extraction
        if p.could_extract_minus_sign() and q.could_extract_minus_sign():
            g, p, q = [-u for u in (g, p, q)]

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
        return g*cls(p, q, evaluate=(p, q) != (pw, qw))

    def _eval_is_integer(self):
        from sympy.core.logic import fuzzy_and, fuzzy_not
        a, b = self.args
        if fuzzy_and([a.is_integer, b.is_integer, fuzzy_not(b.is_zero)]):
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

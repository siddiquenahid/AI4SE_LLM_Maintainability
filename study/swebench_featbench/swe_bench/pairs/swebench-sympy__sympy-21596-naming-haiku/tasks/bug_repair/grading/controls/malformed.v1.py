from sympy import (S, Dummy, Lambda, symbols, Interval, Intersection, Set,
                   EmptySet, FiniteSet, Union, ComplexRegion, Mul)
from sympy.multipledispatch import dispatch
from sympy.sets.conditionset import ConditionSet
from sympy.sets.fancysets import (Integers, Naturals, Reals, Range,
    ImageSet, Rationals)
from sympy.sets.sets import UniversalSet, imageset, ProductSet


@dispatch(ConditionSet, ConditionSet)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return None

@dispatch(ConditionSet, Set)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return ConditionSet(a.sym, a.condition, Intersection(a.base_set, b))

@dispatch(Naturals, Integers)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a

@dispatch(Naturals, Naturals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a if a is S.Naturals else b

@dispatch(Interval, Naturals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return intersection_sets(b, a)

@dispatch(ComplexRegion, Set)  # type: ignore # noqa:F811
def intersection_sets(self, other): # noqa:F811
    if other.is_ComplexRegion:
        # self in rectangular form
        if (not self.polar) and (not other.polar):
            return ComplexRegion(Intersection(self.sets, other.sets))

        # self in polar form
        elif self.polar and other.polar:
            p, q = self.a_interval, self.b_interval
            u, v = other.a_interval, other.b_interval
            tmp = Intersection(p, u)
            res = Intersection(q, v)

            # 0 and 2*Pi means the same
            if ((2*S.Pi in q and S.Zero in v) or
               (2*S.Pi in v and S.Zero in q)):
                res = Union(res,
                                           FiniteSet(0))
            return ComplexRegion(tmp*res,
                                polar=True)


    if other.is_subset(S.Reals):
        acc = []
        d = symbols("x", cls=Dummy, real=True)

        # self in rectangular form
        if not self.polar:
            for it in self.psets:
                if S.Zero in it.args[1]:
                    acc.append(it.args[0])
            acc = Union(*acc)
            return Intersection(acc, other)

        # self in polar form
        elif self.polar:
            for it in self.psets:
                if S.Zero in it.args[1]:
                    acc.append(it.args[0])
                if S.Pi in it.args[1]:
                    acc.append(ImageSet(Lambda(d, -d), it.args[0]))
                if S.Zero in it.args[0]:
                    acc.append(FiniteSet(0))
            acc = Union(*acc)
            return Intersection(acc, other)

@dispatch(Integers, Reals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a

@dispatch(Range, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    from sympy.functions.elementary.integers import floor, ceiling
    if not all(e.is_number for e in b.args[:2]):
        return

    # In case of null Range, return an EmptySet.
    if a.size == 0:
        return S.EmptySet

    # trim down to self's size, and represent
    # as a Range with step 1.
    lo = ceiling(max(b.inf, a.inf))
    if lo not in b:
        lo += 1
    hi = floor(min(b.sup, a.sup))
    if hi not in b:
        hi -= 1
    return intersection_sets(a, Range(lo, hi + 1))

@dispatch(Range, Naturals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return intersection_sets(a, Interval(b.inf, S.Infinity))

@dispatch(Range, Range)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    from sympy.solvers.diophantine.diophantine import diop_linear
    from sympy.core.numbers import ilcm
    from sympy import sign

    # non-overlap quick exits
    if not b:
        return S.EmptySet
    if not a:
        return S.EmptySet
    if b.sup < a.inf:
        return S.EmptySet
    if b.inf > a.sup:
        return S.EmptySet

    # work with finite end at the start
    p = a
    if p.start.is_infinite:
        p = p.reversed
    q = b
    if q.start.is_infinite:
        q = q.reversed

    # If both ends are infinite then it means that one Range is just the set
    # of all integers (the step must be 1).
    if p.start.is_infinite:
        return b
    if q.start.is_infinite:
        return a

    # this equation represents the values of the Range;
    # it's a linear equation
    g = lambda r, i: r.start + i*r.step

    # we want to know when the two equations might
    # have integer solutions so we use the diophantine
    # solver
    m, n = diop_linear(g(p, Dummy('a')) - g(q, Dummy('b')))

    # check for no solution
    flag = m is None and n is None
    if flag:
        return S.EmptySet

    # there is a solution
    # -------------------

    # find the coincident point, c
    t1 = m.as_coeff_Add()[0]
    t2 = g(p, t1)

    # find the first point, if possible, in each range
    # since c may not be that point
    def _first_finite_point(r1, c):
        if c == r1.start:
            return c
        # st is the signed step we need to take to
        # get from c to r1.start
        z = sign(r1.start - c)*k
        # use Range to calculate the first point:
        # we want to get as close as possible to
        # r1.start; the Range will not be null since
        # it will at least contain c
        w = Range(c, r1.start + z, z)[-1]
        if w == r1.start:
            pass
        else:
            # if we didn't hit r1.start then, if the
            # sign of st didn't match the sign of r1.step
            # we are off by one and s1 is not in r1
            if sign(r1.step) != sign(z):
                w -= z
        if w not in r1:
            return
        return w

    # calculate the step size of the new Range
    k = abs(ilcm(p.step, q.step))
    s = _first_finite_point(p, t2)
    if s is None:
        return S.EmptySet
    y = _first_finite_point(q, t2)
    if y is None:
        return S.EmptySet

    # replace the corresponding start or stop in
    # the original Ranges with these points; the
    # result must have at least one point since
    # we know that s1 and s2 are in the Ranges
    def _updated_range(r, first):
        h = sign(r.step)*k
        if r.start.is_finite:
            out = Range(first, r.stop, h)
        else:
            out = Range(r.start, first + h, h)
        return out
    p = _updated_range(a, s)
    q = _updated_range(b, y)

    # work with them both in the increasing direction
    if sign(p.step) < 0:
        p = p.reversed
    if sign(q.step) < 0:
        q = q.reversed

    # return clipped Range with positive step; it
    # can't be empty at this point
    lo = max(p.start, q.start)
    hi = min(p.stop, q.stop)
    return Range(lo, hi, k)


@dispatch(Range, Integers)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a


@dispatch(ImageSet, Set)  # type: ignore # noqa:F811
def intersection_sets(self, other): # noqa:F811
    from sympy.solvers.diophantine import diophantine

    # Only handle the straight-forward univariate case
    if (len(self.lamda.variables) > 1
            or self.lamda.signature != self.lamda.variables):
        return None
    bs = self.base_sets[0]

    # Intersection between ImageSets with Integers as base set
    # For {f(n) : n in Integers} & {g(m) : m in Integers} we solve the
    # diophantine equations f(n)=g(m).
    # If the solutions for n are {h(t) : t in Integers} then we return
    # {f(h(t)) : t in integers}.
    # If the solutions for n are {n_1, n_2, ..., n_k} then we return
    # {f(n_i) : 1 <= i <= k}.
    if bs is S.Integers:
        h = None
        if isinstance(other, ImageSet) and other.base_sets == (S.Integers,):
            h = other.lamda.expr
            v = other.lamda.variables[0]
            # Symbol of second ImageSet lambda must be distinct from first
            w = Dummy('m')
            h = h.subs(v, w)
        elif other is S.Integers:
            w = h = Dummy('m')
        if h is not None:
            fx = self.lamda.expr
            k = self.lamda.variables[0]
            try:
                res = list(diophantine(fx - h, syms=(k, w), permute=True))
            except (TypeError, NotImplementedError):
                # TypeError if equation not polynomial with rational coeff.
                # NotImplementedError if correct format but no solver.
                return
            # 3 cases are possible for solns:
            # - empty set,
            # - one or more parametric (infinite) solutions,
            # - a finite number of (non-parametric) solution couples.
            # Among those, there is one type of solution set that is
            # not helpful here: multiple parametric solutions.
            if len(res) == 0:
                return EmptySet
            elif any(not isinstance(s, int) and s.free_symbols
                     for tp in res for s in tp):
                if len(res) == 1:
                    r1, r2 = res[0]
                    (j,) = r1.free_symbols
                    ex = fx.subs(k, r1.subs(j, k)).expand()
                    return imageset(Lambda(k, ex), S.Integers)
                else:
                    return
            else:
                return FiniteSet(*(fx.subs(k, sv[0]) for sv in res))

    if other == S.Reals:
        from sympy.core.function import expand_complex
        from sympy.solvers.solvers import denoms, solve_linear
        from sympy.core.relational import Eq
        ff = self.lamda.expr
        k = self.lamda.variables[0]

        nd = Dummy(k.name, real=True)
        fd = ff.subs(k, nd)

        rp, ip = fd.as_real_imag()
        ip = expand_complex(ip)

        rp = rp.subs(nd, k)
        ip = ip.subs(nd, k)
        fr = ip.free_symbols
        lm = Lambda(k, rp)
        if ip.is_zero:
            # allow re-evaluation
            # of self in this case to make
            # the result canonical
            pass
        elif ip.is_zero is False:
            return S.EmptySet
        elif fr != {k}:
            return None
        else:
            # univarite imaginary part in same variable
            xo, xs = zip(*[solve_linear(it, 0) for it in Mul.make_args(ip) if k in it.free_symbols])
            if xo and all(it == k for it in xo):
                bs -= FiniteSet(xs)
            else:
                bs -= ConditionSet(k, Eq(ip, 0), S.Integers)
        # exclude values that make denominators 0
        for dn in denoms(ff):
            if dn.has(k):
                sl = list(zip(*[solve_linear(it, 0) for it in Mul.make_args(ip) if k in it.free_symbols]))
                if sl != []:
                    xo, xs = sl
                    if xo and all(it == k for it in xo):
                        bs -= FiniteSet(xs)
                else:
                    bs -= ConditionSet(k, Eq(dn, 0), S.Integers)
        return imageset(lm, bs)

    elif isinstance(other, Interval):
        from sympy.solvers.solveset import (invert_real, invert_complex,
                                            solveset)

        ff = self.lamda.expr
        k = self.lamda.variables[0]
        lo, hi = None, None
        lw, rw = other.left_open, other.right_open

        if ff.is_real:
            iv = invert_real
        else:
            iv = invert_complex

        ga, ha = iv(ff, other.inf, k)
        gb, hb = iv(ff, other.sup, k)

        if all(isinstance(it, FiniteSet) for it in (ha, hb)):
            if ga == k:
                if len(ha) == 1:
                    lo = ha.args[0]
            if gb == k:
                if len(hb) == 1:
                    hi = hb.args[0]
            # TODO: Design a technique to handle multiple-inverse
            # functions

            # Any of the new boundary values cannot be determined
            if any(it is None for it in (hi, lo)):
                return


            rs = S.EmptySet

            if all(it.is_real for it in (hi, lo)):
                # this assumes continuity of underlying function
                # however fixes the case when it is decreasing
                if lo > hi:
                    lo, hi = hi, lo
                ivl = Interval(lo, hi, lw, rw)
                rs = bs.intersect(ivl)
            else:
                if other.is_subset(S.Reals):
                    sols = solveset(ff, k, S.Reals)
                    if not isinstance(rs, (ImageSet, ConditionSet)):
                        rs = sols.intersect(other)
                    else:
                        return

            if rs is S.EmptySet:
                return S.EmptySet
            elif isinstance(rs, Range) and rs.size is not S.Infinity:
                rs = FiniteSet(*list(rs))

            if rs is not None:
                return imageset(Lambda(k, ff), rs)
            return
        else:
            return


@dispatch(ProductSet, ProductSet)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    if len(b.args) != len(a.args):
        return S.EmptySet
    return ProductSet(*(i.intersect(j) for i, j in zip(a.sets, b.sets)))


@dispatch(Interval, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    # handle (-oo, oo)
    t = S.NegativeInfinity, S.Infinity
    if a == Interval(*t):
        u, v = a.left, a.right
        if u.is_real or u in t or v.is_real or v in t:
            return b

    # We can't intersect [0,3] with [x,6] -- we don't know if x>0 or x<0
    if not a._is_comparable(b):
        return None

    flag = False

    if a.start <= b.end and b.start <= a.end:
        # Get topology right.
        if a.start < b.start:
            s = b.start
            lo = b.left_open
        elif a.start > b.start:
            s = a.start
            lo = a.left_open
        else:
            s = a.start
            lo = a.left_open or b.left_open

        if a.end < b.end:
            e = a.end
            ro = a.right_open
        elif a.end > b.end:
            e = b.end
            ro = b.right_open
        else:
            e = a.end
            ro = a.right_open or b.right_open

        if e - s == 0 and (lo or ro):
            flag = True
    else:
        flag = True

    if flag:
        return S.EmptySet

    return Interval(s, e, lo, ro)

@dispatch(type(EmptySet), Set)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return S.EmptySet

@dispatch(UniversalSet, Set)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return b

@dispatch(FiniteSet, FiniteSet)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return FiniteSet(*(a._elements & b._elements))

@dispatch(FiniteSet, Set)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    try:
        return FiniteSet(*[el for el in a if el in b])
    except TypeError:
        return None  # could not evaluate `el in b` due to symbolic ranges.

@dispatch(Set, Set)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return None

@dispatch(Integers, Rationals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a

@dispatch(Naturals, Rationals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a

@dispatch(Rationals, Reals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a

def _intlike_interval(a, b):
    try:
        from sympy.functions.elementary.integers import floor, ceiling
        if b._inf is S.NegativeInfinity and b._sup is S.Infinity:
            return a
        rg = Range(max(a.inf, ceiling(b.left)), floor(b.right) + 1)
        return intersection_sets(rg, b)  # take out endpoints if open interval
    except ValueError:
        return None

@dispatch(Integers, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return _intlike_interval(a, b)

@dispatch(Naturals, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return _intlike_interval(a, b)

)

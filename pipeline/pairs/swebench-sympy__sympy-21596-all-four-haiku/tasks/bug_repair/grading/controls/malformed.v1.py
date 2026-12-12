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
        else:
            if self.polar and other.polar:
                t1, t2 = self.a_interval, self.b_interval
                s, d = other.a_interval, other.b_interval
                res = Intersection(t1, s)
                lst = Intersection(t2, d)

                # 0 and 2*Pi means the same
                if ((2*S.Pi in t2 and S.Zero in d) or
                   (2*S.Pi in d and S.Zero in t2)):
                    lst = Union(lst,
                                FiniteSet(0))
                return ComplexRegion(res*lst,
                                    polar=True)


    if other.is_subset(S.Reals):
        out = []
        y = symbols("x", cls=Dummy, real=True)

        # self in rectangular form
        if not self.polar:
            for item in self.psets:
                if S.Zero in item.args[1]:
                    out.append(item.args[0])
            out = Union(*out)
            return Intersection(out, other)

        # self in polar form
        else:
            if self.polar:
                for item in self.psets:
                    if S.Zero in item.args[1]:
                        out.append(item.args[0])
                    if S.Pi in item.args[1]:
                        out.append(ImageSet(Lambda(y, -y), item.args[0]))
                    if S.Zero in item.args[0]:
                        out.append(FiniteSet(0))
                out = Union(*out)
                return Intersection(out, other)

@dispatch(Integers, Reals)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return a

@dispatch(Range, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    from sympy.functions.elementary.integers import floor, ceiling
    if not all(k.is_number for k in b.args[:2]):
        return
    else:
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
    r1 = a
    if r1.start.is_infinite:
        r1 = r1.reversed
    r2 = b
    if r2.start.is_infinite:
        r2 = r2.reversed

    # If both ends are infinite then it means that one Range is just the set
    # of all integers (the step must be 1).
    if r1.start.is_infinite:
        return b
    if r2.start.is_infinite:
        return a

    # this equation represents the values of the Range;
    # it's a linear equation
    eq = lambda r, i: r.start + i*r.step

    # we want to know when the two equations might
    # have integer solutions so we use the diophantine
    # solver
    va, vb = diop_linear(eq(r1, Dummy('a')) - eq(r2, Dummy('b')))

    # check for no solution
    no_solution = va is None and vb is None
    if no_solution:
        return S.EmptySet

    # there is a solution
    # -------------------

    # find the coincident point, c
    a0 = va.as_coeff_Add()[0]
    c = eq(r1, a0)

    # find the first point, if possible, in each range
    # since c may not be that point
    def _first_finite_point(r1, c):
        if c == r1.start:
            return c
        # st is the signed step we need to take to
        # get from c to r1.start
        st = sign(r1.start - c)*step
        # use Range to calculate the first point:
        # we want to get as close as possible to
        # r1.start; the Range will not be null since
        # it will at least contain c
        s1 = Range(c, r1.start + st, st)[-1]
        if s1 == r1.start:
            pass
        else:
            # if we didn't hit r1.start then, if the
            # sign of st didn't match the sign of r1.step
            # we are off by one and s1 is not in r1
            if sign(r1.step) != sign(st):
                s1 -= st
        if s1 not in r1:
            return
        return s1

    # calculate the step size of the new Range
    step = abs(ilcm(r1.step, r2.step))
    s1 = _first_finite_point(r1, c)
    if s1 is None:
        return S.EmptySet
    s2 = _first_finite_point(r2, c)
    if s2 is None:
        return S.EmptySet

    # replace the corresponding start or stop in
    # the original Ranges with these points; the
    # result must have at least one point since
    # we know that s1 and s2 are in the Ranges
    def _updated_range(r, first):
        st = sign(r.step)*step
        if r.start.is_finite:
            rv = Range(first, r.stop, st)
        else:
            rv = Range(r.start, first + st, st)
        return rv
    r1 = _updated_range(a, s1)
    r2 = _updated_range(b, s2)

    # work with them both in the increasing direction
    if sign(r1.step) < 0:
        r1 = r1.reversed
    if sign(r2.step) < 0:
        r2 = r2.reversed

    # return clipped Range with positive step; it
    # can't be empty at this point
    start = max(r1.start, r2.start)
    stop = min(r1.stop, r2.stop)
    return Range(start, stop, step)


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
    bset = self.base_sets[0]

    # Intersection between ImageSets with Integers as base set
    # For {f(n) : n in Integers} & {g(m) : m in Integers} we solve the
    # diophantine equations f(n)=g(m).
    # If the solutions for n are {h(t) : t in Integers} then we return
    # {f(h(t)) : t in integers}.
    # If the solutions for n are {n_1, n_2, ..., n_k} then we return
    # {f(n_i) : 1 <= i <= k}.
    if bset is S.Integers:
        gq = None
        if isinstance(other, ImageSet) and other.base_sets == (S.Integers,):
            gq = other.lamda.expr
            vv = other.lamda.variables[0]
            # Symbol of second ImageSet lambda must be distinct from first
            w = Dummy('m')
            gq = gq.subs(vv, w)
        elif other is S.Integers:
            w = gq = Dummy('m')
        if gq is not None:
            fa = self.lamda.expr
            p = self.lamda.variables[0]
            try:
                res = list(diophantine(fa - gq, syms=(p, w), permute=True))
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
            else:
                if any(not isinstance(q, int) and q.free_symbols
                       for tp in res for q in tp):
                    if len(res) == 1:
                        sv, sm = res[0]
                        (tt,) = sv.free_symbols
                        ex = fa.subs(p, sv.subs(tt, p)).expand()
                        return imageset(Lambda(p, ex), S.Integers)
                    else:
                        return
                else:
                    return FiniteSet(*(fa.subs(p, q[0]) for q in res))

    if other == S.Reals:
        from sympy.core.function import expand_complex
        from sympy.solvers.solvers import denoms, solve_linear
        from sympy.core.relational import Eq
        fx = self.lamda.expr
        p = self.lamda.variables[0]

        pn = Dummy(p.name, real=True)
        fq = fx.subs(p, pn)

        rr, ii = fq.as_real_imag()
        ii = expand_complex(ii)

        rr = rr.subs(pn, p)
        ii = ii.subs(pn, p)
        fr = ii.free_symbols
        ll = Lambda(p, rr)
        if ii.is_zero:
            # allow re-evaluation
            # of self in this case to make
            # the result canonical
            pass
        else:
            if ii.is_zero is False:
                return S.EmptySet
            else:
                if fr != {p}:
                    return None
                else:
                    # univarite imaginary part in same variable
                    xx, xs = zip(*[solve_linear(e, 0) for e in Mul.make_args(ii) if p in e.free_symbols])
                    if xx and all(e == p for e in xx):
                        bset -= FiniteSet(xs)
                    else:
                        bset -= ConditionSet(p, Eq(ii, 0), S.Integers)
        # exclude values that make denominators 0
        for dn in denoms(fx):
            if dn.has(p):
                sl = list(zip(*[solve_linear(e, 0) for e in Mul.make_args(ii) if p in e.free_symbols]))
                if sl != []:
                    xx, xs = sl
                    if xx and all(e == p for e in xx):
                        bset -= FiniteSet(xs)
                else:
                    bset -= ConditionSet(p, Eq(dn, 0), S.Integers)
        return imageset(ll, bset)

    else:
        if isinstance(other, Interval):
            from sympy.solvers.solveset import (invert_real, invert_complex,
                                                solveset)

            fx = self.lamda.expr
            p = self.lamda.variables[0]
            lo, hi = None, None
            lop, rop = other.left_open, other.right_open

            if not fx.is_real:
                inv = invert_complex
            else:
                inv = invert_real

            ga, ha = inv(fx, other.inf, p)
            gb, hb = inv(fx, other.sup, p)

            if all(isinstance(e, FiniteSet) for e in (ha, hb)):
                if ga == p:
                    if len(ha) == 1:
                        lo = ha.args[0]
                if gb == p:
                    if len(hb) == 1:
                        hi = hb.args[0]
                # TODO: Design a technique to handle multiple-inverse
                # functions

                # Any of the new boundary values cannot be determined
                if any(e is None for e in (hi, lo)):
                    return


                rs = S.EmptySet

                if all(e.is_real for e in (hi, lo)):
                    # this assumes continuity of underlying function
                    # however fixes the case when it is decreasing
                    if lo > hi:
                        lo, hi = hi, lo
                    ivl = Interval(lo, hi, lop, rop)
                    rs = bset.intersect(ivl)
                else:
                    if other.is_subset(S.Reals):
                        sols = solveset(fx, p, S.Reals)
                        if isinstance(rs, (ImageSet, ConditionSet)):
                            return
                        else:
                            rs = sols.intersect(other)

                if rs is S.EmptySet:
                    return S.EmptySet
                else:
                    if isinstance(rs, Range) and rs.size is not S.Infinity:
                        rs = FiniteSet(*list(rs))

                if rs is not None:
                    return imageset(Lambda(p, fx), rs)
                return
            else:
                return


@dispatch(ProductSet, ProductSet)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    if len(b.args) != len(a.args):
        return S.EmptySet
    else:
        return ProductSet(*(m.intersect(n) for m, n in zip(a.sets, b.sets)))


@dispatch(Interval, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    # handle (-oo, oo)
    pair = S.NegativeInfinity, S.Infinity
    if a == Interval(*pair):
        lv, rv = a.left, a.right
        if lv.is_real or lv in pair or rv.is_real or rv in pair:
            return b

    # We can't intersect [0,3] with [x,6] -- we don't know if x>0 or x<0
    if not a._is_comparable(b):
        return None
    else:
        flag = False

        if a.start <= b.end and b.start <= a.end:
            # Get topology right.
            if a.start < b.start:
                s = b.start
                lo = b.left_open
            else:
                if a.start > b.start:
                    s = a.start
                    lo = a.left_open
                else:
                    s = a.start
                    lo = a.left_open or b.left_open

            if a.end < b.end:
                e = a.end
                ro = a.right_open
            else:
                if a.end > b.end:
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
        else:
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
        else:
            q = Range(max(a.inf, ceiling(b.left)), floor(b.right) + 1)
            return intersection_sets(q, b)  # take out endpoints if open interval
    except ValueError:
        return None

@dispatch(Integers, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return _intlike_interval(a, b)

@dispatch(Naturals, Interval)  # type: ignore # noqa:F811
def intersection_sets(a, b): # noqa:F811
    return _intlike_interval(a, b)

)

"""
A Printer for generating readable representation of most sympy classes.
"""

from __future__ import print_function, division

from sympy.core import S, Rational, Pow, Basic, Mul
from sympy.core.mul import _keep_coeff
from .printer import Printer
from sympy.printing.precedence import precedence, PRECEDENCE

import mpmath.libmp as mlib
from mpmath.libmp import prec_to_dps

from sympy.utilities import default_sort_key


class StrPrinter(Printer):
    printmethod = "_sympystr"
    _default_settings = {
        "order": None,
        "full_prec": "auto",
        "sympy_integers": False,
        "abbrev": False,
    }

    _relationals = dict()

    def parenthesize(self, item, level, strict=False):
        if (precedence(item) < level) or ((not strict) and precedence(item) <= level):
            return "(%s)" % self._print(item)
        else:
            return self._print(item)

    def stringify(self, args, sep, level=0):
        return sep.join([self.parenthesize(e, level) for e in args])

    def emptyPrinter(self, expr):
        if isinstance(expr, str):
            return expr
        elif isinstance(expr, Basic):
            if hasattr(expr, "args"):
                return repr(expr)
            else:
                raise
        else:
            return str(expr)

    def _print_Add(self, expr, order=None):
        if self.order == 'none':
            lst = list(expr.args)
        else:
            lst = self._as_ordered_terms(expr, order=order)

        n = precedence(expr)
        res = []
        for item in lst:
            tmp = self._print(item)
            if tmp.startswith('-'):
                flag = "-"
                tmp = tmp[1:]
            else:
                flag = "+"
            if precedence(item) < n:
                res.extend([flag, "(%s)" % tmp])
            else:
                res.extend([flag, tmp])
        flag = res.pop(0)
        if flag == '+':
            flag = ""
        return flag + ' '.join(res)

    def _print_BooleanTrue(self, expr):
        return "True"

    def _print_BooleanFalse(self, expr):
        return "False"

    def _print_Not(self, expr):
        return '~%s' %(self.parenthesize(expr.args[0],PRECEDENCE["Not"]))

    def _print_And(self, expr):
        return self.stringify(expr.args, " & ", PRECEDENCE["BitwiseAnd"])

    def _print_Or(self, expr):
        return self.stringify(expr.args, " | ", PRECEDENCE["BitwiseOr"])

    def _print_AppliedPredicate(self, expr):
        return '%s(%s)' % (self._print(expr.func), self._print(expr.arg))

    def _print_Basic(self, expr):
        res = [self._print(e) for e in expr.args]
        return expr.__class__.__name__ + "(%s)" % ", ".join(res)

    def _print_BlockMatrix(self, B):
        if B.blocks.shape == (1, 1):
            self._print(B.blocks[0, 0])
        return self._print(B.blocks)

    def _print_Catalan(self, expr):
        return 'Catalan'

    def _print_ComplexInfinity(self, expr):
        return 'zoo'

    def _print_Derivative(self, expr):
        t1 = expr.expr
        t2 = [k[0] if k[1] == 1 else k for k in expr.variable_count]
        return 'Derivative(%s)' % ", ".join(map(self._print, [t1] + t2))

    def _print_dict(self, d):
        ks = sorted(d.keys(), key=default_sort_key)
        out = []

        for k in ks:
            v = "%s: %s" % (self._print(k), self._print(d[k]))
            out.append(v)

        return "{%s}" % ", ".join(out)

    def _print_Dict(self, expr):
        return self._print_dict(expr)


    def _print_RandomDomain(self, d):
        if hasattr(d, 'as_boolean'):
            return 'Domain: ' + self._print(d.as_boolean())
        elif hasattr(d, 'set'):
            return ('Domain: ' + self._print(d.symbols) + ' in ' +
                    self._print(d.set))
        else:
            return 'Domain on ' + self._print(d.symbols)

    def _print_Dummy(self, expr):
        return '_' + expr.name

    def _print_EulerGamma(self, expr):
        return 'EulerGamma'

    def _print_Exp1(self, expr):
        return 'E'

    def _print_ExprCondPair(self, expr):
        return '(%s, %s)' % (self._print(expr.expr), self._print(expr.cond))

    def _print_FiniteSet(self, s):
        s = sorted(s, key=default_sort_key)
        if len(s) > 10:
            t1 = s[:3] + ['...'] + s[-3:]
        else:
            t1 = s
        return '{' + ', '.join(self._print(e) for e in t1) + '}'

    def _print_Function(self, expr):
        return expr.func.__name__ + "(%s)" % self.stringify(expr.args, ", ")

    def _print_GeometryEntity(self, expr):
        # GeometryEntity is special -- it's base is tuple
        return str(expr)

    def _print_GoldenRatio(self, expr):
        return 'GoldenRatio'

    def _print_ImaginaryUnit(self, expr):
        return 'I'

    def _print_Infinity(self, expr):
        return 'oo'

    def _print_Integral(self, expr):
        def _xab_tostr(xab):
            if len(xab) == 1:
                return self._print(xab[0])
            else:
                return self._print((xab[0],) + tuple(xab[1:]))
        s1 = ', '.join([_xab_tostr(lim) for lim in expr.limits])
        return 'Integral(%s, %s)' % (self._print(expr.function), s1)

    def _print_Interval(self, i):
        fmt =  'Interval{m}({a}, {b})'
        p, q, u, w = i.args
        if p.is_infinite and q.is_infinite:
            k = ''
        elif p.is_infinite and not w:
            k = ''
        elif q.is_infinite and not u:
            k = ''
        elif not u and not w:
            k = ''
        elif u and w:
            k = '.open'
        elif u:
            k = '.Lopen'
        else:
            k = '.Ropen'
        return fmt.format(**{'a': p, 'b': q, 'm': k})

    def _print_AccumulationBounds(self, i):
        return "AccumBounds(%s, %s)" % (self._print(i.min), self._print(i.max))

    def _print_Inverse(self, I):
        return "%s^-1" % self.parenthesize(I.arg, PRECEDENCE["Pow"])

    def _print_Lambda(self, obj):
        args, expr = obj.args
        if len(args) == 1:
            return "Lambda(%s, %s)" % (self._print(args.args[0]), self._print(expr))
        else:
            arg_string = ", ".join(self._print(arg) for arg in args)
            return "Lambda((%s), %s)" % (arg_string, self._print(expr))

    def _print_LatticeOp(self, expr):
        args = sorted(expr.args, key=default_sort_key)
        return expr.func.__name__ + "(%s)" % ", ".join(self._print(arg) for arg in args)

    def _print_Limit(self, expr):
        e, z, z0, dir = expr.args
        if str(dir) == "+":
            return "Limit(%s, %s, %s)" % tuple(map(self._print, (e, z, z0)))
        else:
            return "Limit(%s, %s, %s, dir='%s')" % tuple(map(self._print,
                                                            (e, z, z0, dir)))

    def _print_list(self, expr):
        return "[%s]" % self.stringify(expr, ", ")

    def _print_MatrixBase(self, expr):
        return expr._format_str(self)
    _print_SparseMatrix = \
        _print_MutableSparseMatrix = \
        _print_ImmutableSparseMatrix = \
        _print_Matrix = \
        _print_DenseMatrix = \
        _print_MutableDenseMatrix = \
        _print_ImmutableMatrix = \
        _print_ImmutableDenseMatrix = \
        _print_MatrixBase

    def _print_MatrixElement(self, expr):
        return self.parenthesize(expr.parent, PRECEDENCE["Atom"], strict=True) \
            + '[%s, %s]' % (self._print(expr.i), self._print(expr.j))

    def _print_MatrixSlice(self, expr):
        def strslice(x):
            x = list(x)
            if x[2] == 1:
                del x[2]
            if x[1] == x[0] + 1:
                del x[1]
            if x[0] == 0:
                x[0] = ''
            return ':'.join(map(self._print, x))
        return (self._print(expr.parent) + '[' +
                strslice(expr.rowslice) + ', ' +
                strslice(expr.colslice) + ']')

    def _print_DeferredVector(self, expr):
        return expr.name

    def _print_Mul(self, expr):

        pr = precedence(expr)

        m1, m2 = expr.as_coeff_Mul()
        if m1 < 0:
            expr = _keep_coeff(-m1, m2)
            sg = "-"
        else:
            sg = ""

        nu = []  # items in the numerator
        de = []  # items that are in the denominator (if any)

        if self.order not in ('old', 'none'):
            fs = expr.as_ordered_factors()
        else:
            # use make_args in case expr was something like -x -> x
            fs = Mul.make_args(expr)

        # Gather args for numerator/denominator
        for f in fs:
            if f.is_commutative and f.is_Pow and f.exp.is_Rational and f.exp.is_negative:
                if f.exp != -1:
                    de.append(Pow(f.base, -f.exp, evaluate=False))
                else:
                    de.append(Pow(f.base, -f.exp))
            elif f.is_Rational and f is not S.Infinity:
                if f.p != 1:
                    nu.append(Rational(f.p))
                if f.q != 1:
                    de.append(Rational(f.q))
            else:
                nu.append(f)

        nu = nu or [S.One]

        ns = [self.parenthesize(g, pr, strict=False) for g in nu]
        ds = [self.parenthesize(g, pr, strict=False) for g in de]

        if len(de) == 0:
            return sg + '*'.join(ns)
        elif len(de) == 1:
            return sg + '*'.join(ns) + "/" + ds[0]
        else:
            return sg + '*'.join(ns) + "/(%s)" % '*'.join(ds)

    def _print_MatMul(self, expr):
        cf, mm = expr.as_coeff_mmul()
        if cf.is_number and cf < 0:
            expr = _keep_coeff(-cf, mm)
            sg = "-"
        else:
            sg = ""

        return sg + '*'.join([self.parenthesize(el, precedence(expr))
            for el in expr.args])

    def _print_HadamardProduct(self, expr):
        return '.*'.join([self.parenthesize(el, precedence(expr))
            for el in expr.args])

    def _print_MatAdd(self, expr):
        lst = [self.parenthesize(el, precedence(expr))
             for el in expr.args]
        res = []
        for tmp in lst:
            if tmp.startswith('-'):
                flag = "-"
                tmp = tmp[1:]
            else:
                flag = "+"
            res.extend([flag, tmp])
        flag = res.pop(0)
        if flag == '+':
            flag = ""
        return flag + ' '.join(res)

    def _print_NaN(self, expr):
        return 'nan'

    def _print_NegativeInfinity(self, expr):
        return '-oo'

    def _print_Normal(self, expr):
        return "Normal(%s, %s)" % (self._print(expr.mu), self._print(expr.sigma))

    def _print_Order(self, expr):
        if all(q is S.Zero for q in expr.point) or not len(expr.variables):
            if len(expr.variables) <= 1:
                return 'O(%s)' % self._print(expr.expr)
            else:
                return 'O(%s)' % self.stringify((expr.expr,) + expr.variables, ', ', 0)
        else:
            return 'O(%s)' % self.stringify(expr.args, ', ', 0)

    def _print_Ordinal(self, expr):
        return expr.__str__()

    def _print_Cycle(self, expr):
        return expr.__str__()

    def _print_Permutation(self, expr):
        from sympy.combinatorics.permutations import Permutation, Cycle
        if Permutation.print_cyclic:
            if not expr.size:
                return '()'
            # before taking Cycle notation, see if the last element is
            # a singleton and move it to the head of the string
            s = Cycle(expr)(expr.size - 1).__repr__()[len('Cycle'):]
            last = s.rfind('(')
            if not last == 0 and ',' not in s[last:]:
                s = s[last:] + s[:last]
            s = s.replace(',', '')
            return s
        else:
            s = expr.support()
            if not s:
                if expr.size < 5:
                    return 'Permutation(%s)' % self._print(expr.array_form)
                return 'Permutation([], size=%s)' % self._print(expr.size)
            trim = self._print(expr.array_form[:s[-1] + 1]) + ', size=%s' % self._print(expr.size)
            use = full = self._print(expr.array_form)
            if len(trim) < len(full):
                use = trim
            return 'Permutation(%s)' % use

    def _print_TensorIndex(self, expr):
        return expr._print()

    def _print_TensorHead(self, expr):
        return expr._print()

    def _print_Tensor(self, expr):
        return expr._print()

    def _print_TensMul(self, expr):
        return expr._print()

    def _print_TensAdd(self, expr):
        return expr._print()

    def _print_PermutationGroup(self, expr):
        p = ['    %s' % self._print(a) for a in expr.args]
        return 'PermutationGroup([\n%s])' % ',\n'.join(p)

    def _print_PDF(self, expr):
        return 'PDF(%s, (%s, %s, %s))' % \
            (self._print(expr.pdf.args[1]), self._print(expr.pdf.args[0]),
            self._print(expr.domain[0]), self._print(expr.domain[1]))

    def _print_Pi(self, expr):
        return 'pi'

    def _print_PolyRing(self, ring):
        return "Polynomial ring in %s over %s with %s order" % \
            (", ".join(map(self._print, ring.symbols)),
            self._print(ring.domain), self._print(ring.order))

    def _print_FracField(self, field):
        return "Rational function field in %s over %s with %s order" % \
            (", ".join(map(self._print, field.symbols)),
            self._print(field.domain), self._print(field.order))

    def _print_FreeGroupElement(self, elm):
        return elm.__str__()

    def _print_PolyElement(self, poly):
        return poly.str(self, PRECEDENCE, "%s**%s", "*")

    def _print_FracElement(self, frac):
        if frac.denom == 1:
            return self._print(frac.numer)
        else:
            nm = self.parenthesize(frac.numer, PRECEDENCE["Mul"], strict=True)
            dn = self.parenthesize(frac.denom, PRECEDENCE["Atom"], strict=True)
            return nm + "/" + dn

    def _print_Poly(self, expr):
        ap = PRECEDENCE["Atom"] - 1
        tl, gl = [], [ self.parenthesize(q, ap) for q in expr.gens ]

        for mo, co in expr.terms():
            sm = []

            for j, ep in enumerate(mo):
                if ep > 0:
                    if ep == 1:
                        sm.append(gl[j])
                    else:
                        sm.append(gl[j] + "**%d" % ep)

            sm = "*".join(sm)

            if co.is_Add:
                if sm:
                    sc = "(" + self._print(co) + ")"
                else:
                    sc = self._print(co)
            else:
                if sm:
                    if co is S.One:
                        tl.extend(['+', sm])
                        continue

                    if co is S.NegativeOne:
                        tl.extend(['-', sm])
                        continue

                sc = self._print(co)

            if not sm:
                st = sc
            else:
                st = sc + "*" + sm

            if st.startswith('-'):
                tl.extend(['-', st[1:]])
            else:
                tl.extend(['+', st])

        if tl[0] in ['-', '+']:
            md = tl.pop(0)

            if md == '-':
                tl[0] = '-' + tl[0]

        fm = expr.__class__.__name__ + "(%s, %s"

        from sympy.polys.polyerrors import PolynomialError

        try:
            fm += ", modulus=%s" % expr.get_modulus()
        except PolynomialError:
            fm += ", domain='%s'" % expr.get_domain()

        fm += ")"

        for ix, el in enumerate(gl):
            if len(el) > 2 and (el[:1] == "(" and el[len(el) - 1:] == ")"):
                gl[ix] = el[1:len(el) - 1]

        return fm % (' '.join(tl), ', '.join(gl))

    def _print_ProductSet(self, p):
        return ' x '.join(self._print(set) for set in p.sets)

    def _print_AlgebraicNumber(self, expr):
        if expr.is_aliased:
            return self._print(expr.as_poly().as_expr())
        else:
            return self._print(expr.as_expr())

    def _print_Pow(self, expr, rational=False):
        pr = precedence(expr)

        if expr.exp is S.Half and not rational:
            return "sqrt(%s)" % self._print(expr.base)

        if expr.is_commutative:
            if -expr.exp is S.Half and not rational:
                # Note: Don't test "expr.exp == -S.Half" here, because that will
                # match -0.5, which we don't want.
                return "%s/sqrt(%s)" % tuple(map(self._print, (S.One, expr.base)))
            if expr.exp is -S.One:
                # Similarly to the S.Half case, don't test with "==" here.
                return '%s/%s' % (self._print(S.One),
                                  self.parenthesize(expr.base, pr, strict=False))

        pe = self.parenthesize(expr.exp, pr, strict=False)
        if self.printmethod == '_sympyrepr' and expr.exp.is_Rational and expr.exp.q != 1:
            # the parenthesized exp should be '(Rational(a, b))' so strip parens,
            # but just check to be sure.
            if pe.startswith('(Rational'):
                return '%s**%s' % (self.parenthesize(expr.base, pr, strict=False), pe[1:-1])
        return '%s**%s' % (self.parenthesize(expr.base, pr, strict=False), pe)

    def _print_UnevaluatedExpr(self, expr):
        return self._print(expr.args[0])

    def _print_MatPow(self, expr):
        PREC = precedence(expr)
        return '%s**%s' % (self.parenthesize(expr.base, PREC, strict=False),
                         self.parenthesize(expr.exp, PREC, strict=False))

    def _print_ImmutableDenseNDimArray(self, expr):
        return str(expr)

    def _print_ImmutableSparseNDimArray(self, expr):
        return str(expr)

    def _print_Integer(self, expr):
        if self._settings.get("sympy_integers", False):
            return "S(%s)" % (expr)
        return str(expr.p)

    def _print_Integers(self, expr):
        return 'S.Integers'

    def _print_Naturals(self, expr):
        return 'S.Naturals'

    def _print_Naturals0(self, expr):
        return 'S.Naturals0'

    def _print_Reals(self, expr):
        return 'S.Reals'

    def _print_int(self, expr):
        return str(expr)

    def _print_mpz(self, expr):
        return str(expr)

    def _print_Rational(self, expr):
        if expr.q == 1:
            return str(expr.p)
        else:
            if self._settings.get("sympy_integers", False):
                return "S(%s)/%s" % (expr.p, expr.q)
            return "%s/%s" % (expr.p, expr.q)

    def _print_PythonRational(self, expr):
        if expr.q == 1:
            return str(expr.p)
        else:
            return "%d/%d" % (expr.p, expr.q)

    def _print_Fraction(self, expr):
        if expr.denominator == 1:
            return str(expr.numerator)
        else:
            return "%s/%s" % (expr.numerator, expr.denominator)

    def _print_mpq(self, expr):
        if expr.denominator == 1:
            return str(expr.numerator)
        else:
            return "%s/%s" % (expr.numerator, expr.denominator)

    def _print_Float(self, expr):
        pc = expr._prec
        if pc < 5:
            dp = 0
        else:
            dp = prec_to_dps(expr._prec)
        if self._settings["full_prec"] is True:
            strip = False
        elif self._settings["full_prec"] is False:
            strip = True
        elif self._settings["full_prec"] == "auto":
            strip = self._print_level > 1
        ret = mlib.to_str(expr._mpf_, dp, strip_zeros=strip)
        if ret.startswith('-.0'):
            ret = '-0.' + ret[3:]
        elif ret.startswith('.0'):
            ret = '0.' + ret[2:]
        if ret.startswith('+'):
            # e.g., +inf -> inf
            ret = ret[1:]
        return ret

    def _print_Relational(self, expr):

        charmap = {
            "==": "Eq",
            "!=": "Ne",
            ":=": "Assignment",
            '+=': "AddAugmentedAssignment",
            "-=": "SubAugmentedAssignment",
            "*=": "MulAugmentedAssignment",
            "/=": "DivAugmentedAssignment",
            "%=": "ModAugmentedAssignment",
        }

        if expr.rel_op in charmap:
            return '%s(%s, %s)' % (charmap[expr.rel_op], self._print(expr.lhs),
                                   self._print(expr.rhs))

        return '%s %s %s' % (self.parenthesize(expr.lhs, precedence(expr)),
                           self._relationals.get(expr.rel_op) or expr.rel_op,
                           self.parenthesize(expr.rhs, precedence(expr)))

    def _print_ComplexRootOf(self, expr):
        return "CRootOf(%s, %d)" % (self._print_Add(expr.expr, order='lex'),
                                    expr.index)

    def _print_RootSum(self, expr):
        ar = [self._print_Add(expr.expr, order='lex')]

        if expr.fun is not S.IdentityFunction:
            ar.append(self._print(expr.fun))

        return "RootSum(%s)" % ", ".join(ar)

    def _print_GroebnerBasis(self, basis):
        nm = basis.__class__.__name__

        es = [ self._print_Add(el, order=basis.order)
                  for el in basis.exprs ]
        es = "[%s]" % ", ".join(es)

        gs = [ self._print(g) for g in basis.gens ]
        dm = "domain='%s'" % self._print(basis.domain)
        od = "order='%s'" % self._print(basis.order)

        ar = [es] + gs + [dm, od]

        return "%s(%s)" % (nm, ", ".join(ar))

    def _print_Sample(self, expr):
        return "Sample([%s])" % self.stringify(expr, ", ", 0)

    def _print_set(self, s):
        sv = sorted(s, key=default_sort_key)

        ar = ', '.join(self._print(el) for el in sv)
        if not ar:
            return "set()"
        return '{%s}' % ar

    def _print_frozenset(self, s):
        if not s:
            return "frozenset()"
        return "frozenset(%s)" % self._print_set(s)

    def _print_SparseMatrix(self, expr):
        from sympy.matrices import Matrix
        return self._print(Matrix(expr))

    def _print_Sum(self, expr):
        def _xab_tostr(xab):
            if len(xab) == 1:
                return self._print(xab[0])
            else:
                return self._print((xab[0],) + tuple(xab[1:]))
        s1 = ', '.join([_xab_tostr(lim) for lim in expr.limits])
        return 'Sum(%s, %s)' % (self._print(expr.function), s1)

    def _print_Symbol(self, expr):
        return expr.name
    _print_MatrixSymbol = _print_Symbol
    _print_RandomSymbol = _print_Symbol

    def _print_Identity(self, expr):
        return "I"

    def _print_ZeroMatrix(self, expr):
        return "0"

    def _print_Predicate(self, expr):
        return "Q.%s" % expr.name

    def _print_str(self, expr):
        return expr

    def _print_tuple(self, expr):
        if len(expr) == 1:
            return "(%s,)" % self._print(expr[0])
        else:
            return "(%s)" % self.stringify(expr, ", ")

    def _print_Tuple(self, expr):
        return self._print_tuple(expr)

    def _print_Transpose(self, T):
        return "%s.T" % self.parenthesize(T.arg, PRECEDENCE["Pow"])

    def _print_Uniform(self, expr):
        return "Uniform(%s, %s)" % (self._print(expr.a), self._print(expr.b))

    def _print_Union(self, expr):
        return 'Union(%s)' %(', '.join([self._print(a) for a in expr.args]))

    def _print_Complement(self, expr):
        return r' \ '.join(self._print(ss) for ss in expr.args)

    def _print_Quantity(self, expr):
        if self._settings.get("abbrev", False):
            return "%s" % expr.abbrev
        return "%s" % expr.name

    def _print_Quaternion(self, expr):
        sv = [self.parenthesize(p, PRECEDENCE["Mul"], strict=True) for p in expr.args]
        av = [sv[0]] + [p+"*"+q for p, q in zip(sv[1:], "ijk")]
        return " + ".join(av)

    def _print_Dimension(self, expr):
        return str(expr)

    def _print_Wild(self, expr):
        return expr.name + '_'

    def _print_WildFunction(self, expr):
        return expr.name + '_'

    def _print_Zero(self, expr):
        if self._settings.get("sympy_integers", False):
            return "S(0)"
        return "0"

    def _print_DMP(self, p):
        from sympy.core.sympify import SympifyError
        try:
            if p.ring is not None:
                # TODO incorporate order
                return self._print(p.ring.to_sympy(p))
        except SympifyError:
            pass

        cls = p.__class__.__name__
        rep = self._print(p.rep)
        dom = self._print(p.dom)
        ring = self._print(p.ring)

        return "%s(%s, %s, %s)" % (cls, rep, dom, ring)

    def _print_DMF(self, expr):
        return self._print_DMP(expr)

    def _print_Object(self, object):
        return 'Object("%s")' % object.name

    def _print_IdentityMorphism(self, morphism):
        return 'IdentityMorphism(%s)' % morphism.domain

    def _print_NamedMorphism(self, morphism):
        return 'NamedMorphism(%s, %s, "%s")' % \
               (morphism.domain, morphism.codomain, morphism.name)

    def _print_Category(self, category):
        return 'Category("%s")' % category.name

    def _print_BaseScalarField(self, field):
        return field._coord_sys._names[field._index]

    def _print_BaseVectorField(self, field):
        return 'e_%s' % field._coord_sys._names[field._index]

    def _print_Differential(self, diff):
        field = diff._form_field
        if hasattr(field, '_coord_sys'):
            return 'd%s' % field._coord_sys._names[field._index]
        else:
            return 'd(%s)' % self._print(field)

    def _print_Tr(self, expr):
        #TODO : Handle indices
        return "%s(%s)" % ("Tr", self._print(expr.args[0]))


def sstr(expr, **settings):
    """Returns the expression as a string.

    For large expressions where speed is a concern, use the setting
    order='none'. If abbrev=True setting is used then units are printed in
    abbreviated form.

    Examples
    ========

    >>> from sympy import symbols, Eq, sstr
    >>> a, b = symbols('a b')
    >>> sstr(Eq(a + b, 0))
    'Eq(a + b, 0)'
    """

    t1 = StrPrinter(settings)
    t2 = t1.doprint(expr)

    return t2


class StrReprPrinter(StrPrinter):
    """(internal) -- see sstrrepr"""

    def _print_str(self, s):
        return repr(s)


def sstrrepr(expr, **settings):
    """return expr in mixed str/repr form

       i.e. strings are returned in repr form with quotes, and everything else
       is returned in str form.

       This function could be useful for hooking into sys.displayhook
    """

    t1 = StrReprPrinter(settings)
    t2 = t1.doprint(expr)

    return t2

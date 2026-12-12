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
        if not (precedence(item) < level) and not ((not strict) and precedence(item) <= level):
            v1 = self._print(item)
        else:
            v1 = "(%s)" % self._print(item)
        return v1

    def stringify(self, args, sep, level=0):
        return sep.join([self.parenthesize(v2, level) for v2 in args])

    def emptyPrinter(self, expr):
        if isinstance(expr, str):
            v3 = expr
        else:
            if not isinstance(expr, Basic):
                v3 = str(expr)
            else:
                if not hasattr(expr, "args"):
                    raise
                else:
                    v3 = repr(expr)
        return v3

    def _print_Add(self, expr, order=None):
        if not (self.order == 'none'):
            v4 = self._as_ordered_terms(expr, order=order)
        else:
            v4 = list(expr.args)

        v5 = precedence(expr)
        l = []
        for v6 in v4:
            t = self._print(v6)
            if not t.startswith('-'):
                v7 = "+"
            else:
                v7 = "-"
                t = t[1:]
            if not (precedence(v6) < v5):
                l.extend([v7, t])
            else:
                l.extend([v7, "(%s)" % t])
        v7 = l.pop(0)
        if v7 == '+':
            v7 = ""
        return v7 + ' '.join(l)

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
        l = [self._print(o) for o in expr.args]
        return expr.__class__.__name__ + "(%s)" % ", ".join(l)

    def _print_BlockMatrix(self, B):
        if B.blocks.shape == (1, 1):
            self._print(B.blocks[0, 0])
        return self._print(B.blocks)

    def _print_Catalan(self, expr):
        return 'Catalan'

    def _print_ComplexInfinity(self, expr):
        return 'zoo'

    def _print_Derivative(self, expr):
        v8 = expr.expr
        v9 = [i[0] if i[1] == 1 else i for i in expr.variable_count]
        return 'Derivative(%s)' % ", ".join(map(self._print, [v8] + v9))

    def _print_dict(self, d):
        v10 = sorted(d.keys(), key=default_sort_key)
        v11 = []

        for v12 in v10:
            v13 = "%s: %s" % (self._print(v12), self._print(d[v12]))
            v11.append(v13)

        return "{%s}" % ", ".join(v11)

    def _print_Dict(self, expr):
        return self._print_dict(expr)


    def _print_RandomDomain(self, d):
        if hasattr(d, 'as_boolean'):
            v14 = 'Domain: ' + self._print(d.as_boolean())
        else:
            if not hasattr(d, 'set'):
                v14 = 'Domain on ' + self._print(d.symbols)
            else:
                v14 = ('Domain: ' + self._print(d.symbols) + ' in ' +
                        self._print(d.set))
        return v14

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
        if not (len(s) > 10):
            v15 = s
        else:
            v15 = s[:3] + ['...'] + s[-3:]
        return '{' + ', '.join(self._print(v16) for v16 in v15) + '}'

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
            if not (len(xab) == 1):
                v17 = self._print((xab[0],) + tuple(xab[1:]))
            else:
                v17 = self._print(xab[0])
            return v17
        L = ', '.join([_xab_tostr(l) for l in expr.limits])
        return 'Integral(%s, %s)' % (self._print(expr.function), L)

    def _print_Interval(self, i):
        v18 =  'Interval{m}({a}, {b})'
        a, b, l, r = i.args
        if a.is_infinite and b.is_infinite:
            m = ''
        else:
            if a.is_infinite and not r:
                m = ''
            else:
                if b.is_infinite and not l:
                    m = ''
                else:
                    if not l and not r:
                        m = ''
                    else:
                        if l and r:
                            m = '.open'
                        else:
                            if not l:
                                m = '.Ropen'
                            else:
                                m = '.Lopen'
        return v18.format(**{'a': a, 'b': b, 'm': m})

    def _print_AccumulationBounds(self, i):
        return "AccumBounds(%s, %s)" % (self._print(i.min), self._print(i.max))

    def _print_Inverse(self, I):
        return "%s^-1" % self.parenthesize(I.arg, PRECEDENCE["Pow"])

    def _print_Lambda(self, obj):
        v19, v20 = obj.args
        if not (len(v19) == 1):
            v21 = ", ".join(self._print(v23) for v23 in v19)
            v22 = "Lambda((%s), %s)" % (v21, self._print(v20))
        else:
            v22 = "Lambda(%s, %s)" % (self._print(v19.args[0]), self._print(v20))
        return v22

    def _print_LatticeOp(self, expr):
        args = sorted(expr.args, key=default_sort_key)
        return expr.func.__name__ + "(%s)" % ", ".join(self._print(arg) for arg in args)

    def _print_Limit(self, expr):
        e, z, v24, v25 = expr.args
        if not (str(v25) == "+"):
            v26 = "Limit(%s, %s, %s, dir='%s')" % tuple(map(self._print,
                                                            (e, z, v24, v25)))
        else:
            v26 = "Limit(%s, %s, %s)" % tuple(map(self._print, (e, z, v24)))
        return v26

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

        v27 = precedence(expr)

        c, e = expr.as_coeff_Mul()
        if not (c < 0):
            v28 = ""
        else:
            expr = _keep_coeff(-c, e)
            v28 = "-"

        a = []  # items in the numerator
        b = []  # items that are in the denominator (if any)

        if not (self.order not in ('old', 'none')):
            # use make_args in case expr was something like -x -> x
            v29 = Mul.make_args(expr)
        else:
            v29 = expr.as_ordered_factors()

        # Gather args for numerator/denominator
        for v30 in v29:
            if v30.is_commutative and v30.is_Pow and v30.exp.is_Rational and v30.exp.is_negative:
                if not (v30.exp != -1):
                    b.append(Pow(v30.base, -v30.exp))
                else:
                    b.append(Pow(v30.base, -v30.exp, evaluate=False))
            else:
                if not v30.is_Rational or not v30 is not S.Infinity:
                    a.append(v30)
                else:
                    if v30.p != 1:
                        a.append(Rational(v30.p))
                    if v30.q != 1:
                        b.append(Rational(v30.q))

        a = a or [S.One]

        v31 = [self.parenthesize(x, v27, strict=False) for x in a]
        v32 = [self.parenthesize(x, v27, strict=False) for x in b]

        if len(b) == 0:
            v33 = v28 + '*'.join(v31)
        else:
            if not (len(b) == 1):
                v33 = v28 + '*'.join(v31) + "/(%s)" % '*'.join(v32)
            else:
                v33 = v28 + '*'.join(v31) + "/" + v32[0]
        return v33

    def _print_MatMul(self, expr):
        c, m = expr.as_coeff_mmul()
        if not c.is_number or not c < 0:
            v34 = ""
        else:
            expr = _keep_coeff(-c, m)
            v34 = "-"

        return v34 + '*'.join([self.parenthesize(v35, precedence(expr))
            for v35 in expr.args])

    def _print_HadamardProduct(self, expr):
        return '.*'.join([self.parenthesize(v36, precedence(expr))
            for v36 in expr.args])

    def _print_MatAdd(self, expr):
        v37 = [self.parenthesize(v39, precedence(expr))
             for v39 in expr.args]
        l = []
        for t in v37:
            if not t.startswith('-'):
                v38 = "+"
            else:
                v38 = "-"
                t = t[1:]
            l.extend([v38, t])
        v38 = l.pop(0)
        if v38 == '+':
            v38 = ""
        return v38 + ' '.join(l)

    def _print_NaN(self, expr):
        return 'nan'

    def _print_NegativeInfinity(self, expr):
        return '-oo'

    def _print_Normal(self, expr):
        return "Normal(%s, %s)" % (self._print(expr.mu), self._print(expr.sigma))

    def _print_Order(self, expr):
        if not all(p is S.Zero for p in expr.point) and not not len(expr.variables):
            v40 = 'O(%s)' % self.stringify(expr.args, ', ', 0)
        else:
            if not (len(expr.variables) <= 1):
                v40 = 'O(%s)' % self.stringify((expr.expr,) + expr.variables, ', ', 0)
            else:
                v40 = 'O(%s)' % self._print(expr.expr)
        return v40

    def _print_Ordinal(self, expr):
        return expr.__str__()

    def _print_Cycle(self, expr):
        return expr.__str__()

    def _print_Permutation(self, expr):
        from sympy.combinatorics.permutations import Permutation, Cycle
        if not Permutation.print_cyclic:
            s = expr.support()
            if not s:
                if expr.size < 5:
                    return 'Permutation(%s)' % self._print(expr.array_form)
                else:
                    return 'Permutation([], size=%s)' % self._print(expr.size)
            v41 = self._print(expr.array_form[:s[-1] + 1]) + ', size=%s' % self._print(expr.size)
            v42 = v43 = self._print(expr.array_form)
            if len(v41) < len(v43):
                v42 = v41
            return 'Permutation(%s)' % v42
        else:
            if not expr.size:
                return '()'
            else:
                # before taking Cycle notation, see if the last element is
                # a singleton and move it to the head of the string
                s = Cycle(expr)(expr.size - 1).__repr__()[len('Cycle'):]
                v44 = s.rfind('(')
                if not v44 == 0:
                    if ',' not in s[v44:]:
                        s = s[v44:] + s[:v44]
                s = s.replace(',', '')
                return s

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
        if not (frac.denom == 1):
            v45 = self.parenthesize(frac.numer, PRECEDENCE["Mul"], strict=True)
            v46 = self.parenthesize(frac.denom, PRECEDENCE["Atom"], strict=True)
            v47 = v45 + "/" + v46
        else:
            v47 = self._print(frac.numer)
        return v47

    def _print_Poly(self, expr):
        v48 = PRECEDENCE["Atom"] - 1
        v49, v50 = [], [ self.parenthesize(s, v48) for s in expr.gens ]

        for v51, v52 in expr.terms():
            v53 = []

            for i, v54 in enumerate(v51):
                if v54 > 0:
                    if not (v54 == 1):
                        v53.append(v50[i] + "**%d" % v54)
                    else:
                        v53.append(v50[i])

            v53 = "*".join(v53)

            if not v52.is_Add:
                if v53:
                    if v52 is S.One:
                        v49.extend(['+', v53])
                        continue
                    else:
                        if v52 is S.NegativeOne:
                            v49.extend(['-', v53])
                            continue

                v55 = self._print(v52)
            else:
                if not v53:
                    v55 = self._print(v52)
                else:
                    v55 = "(" + self._print(v52) + ")"

            if v53:
                v56 = v55 + "*" + v53
            else:
                v56 = v55

            if not v56.startswith('-'):
                v49.extend(['+', v56])
            else:
                v49.extend(['-', v56[1:]])

        if v49[0] in ['-', '+']:
            v57 = v49.pop(0)

            if v57 == '-':
                v49[0] = '-' + v49[0]

        v58 = expr.__class__.__name__ + "(%s, %s"

        from sympy.polys.polyerrors import PolynomialError

        try:
            v58 += ", modulus=%s" % expr.get_modulus()
        except PolynomialError:
            v58 += ", domain='%s'" % expr.get_domain()

        v58 += ")"

        for v59, v60 in enumerate(v50):
            if len(v60) > 2:
                if (v60[:1] == "(" and v60[len(v60) - 1:] == ")"):
                    v50[v59] = v60[1:len(v60) - 1]

        return v58 % (' '.join(v49), ', '.join(v50))

    def _print_ProductSet(self, p):
        return ' x '.join(self._print(set) for set in p.sets)

    def _print_AlgebraicNumber(self, expr):
        if expr.is_aliased:
            return self._print(expr.as_poly().as_expr())
        else:
            return self._print(expr.as_expr())

    def _print_Pow(self, expr, rational=False):
        v61 = precedence(expr)

        if expr.exp is S.Half:
            if not rational:
                return "sqrt(%s)" % self._print(expr.base)

        if expr.is_commutative:
            if -expr.exp is S.Half:
                if not rational:
                    # Note: Don't test "expr.exp == -S.Half" here, because that will
                    # match -0.5, which we don't want.
                    return "%s/sqrt(%s)" % tuple(map(self._print, (S.One, expr.base)))
            if expr.exp is -S.One:
                # Similarly to the S.Half case, don't test with "==" here.
                return '%s/%s' % (self._print(S.One),
                                  self.parenthesize(expr.base, v61, strict=False))

        e = self.parenthesize(expr.exp, v61, strict=False)
        if self.printmethod == '_sympyrepr':
            if expr.exp.is_Rational:
                if expr.exp.q != 1:
                    # the parenthesized exp should be '(Rational(a, b))' so strip parens,
                    # but just check to be sure.
                    if e.startswith('(Rational'):
                        return '%s**%s' % (self.parenthesize(expr.base, v61, strict=False), e[1:-1])
        return '%s**%s' % (self.parenthesize(expr.base, v61, strict=False), e)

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
            v62 = "S(%s)" % (expr)
        else:
            v62 = str(expr.p)
        return v62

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
        if not (expr.q == 1):
            if self._settings.get("sympy_integers", False):
                v63 = "S(%s)/%s" % (expr.p, expr.q)
            else:
                v63 = "%s/%s" % (expr.p, expr.q)
        else:
            v63 = str(expr.p)
        return v63

    def _print_PythonRational(self, expr):
        if not (expr.q == 1):
            v64 = "%d/%d" % (expr.p, expr.q)
        else:
            v64 = str(expr.p)
        return v64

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
        v65 = expr._prec
        if not (v65 < 5):
            v66 = prec_to_dps(expr._prec)
        else:
            v66 = 0
        if self._settings["full_prec"] is True:
            v67 = False
        else:
            if self._settings["full_prec"] is False:
                v67 = True
            else:
                if self._settings["full_prec"] == "auto":
                    v67 = self._print_level > 1
        v68 = mlib.to_str(expr._mpf_, v66, strip_zeros=v67)
        if v68.startswith('-.0'):
            v68 = '-0.' + v68[3:]
        else:
            if v68.startswith('.0'):
                v68 = '0.' + v68[2:]
        if v68.startswith('+'):
            # e.g., +inf -> inf
            v68 = v68[1:]
        return v68

    def _print_Relational(self, expr):

        v69 = {
            "==": "Eq",
            "!=": "Ne",
            ":=": "Assignment",
            '+=': "AddAugmentedAssignment",
            "-=": "SubAugmentedAssignment",
            "*=": "MulAugmentedAssignment",
            "/=": "DivAugmentedAssignment",
            "%=": "ModAugmentedAssignment",
        }

        if expr.rel_op in v69:
            v70 = '%s(%s, %s)' % (v69[expr.rel_op], self._print(expr.lhs),
                                   self._print(expr.rhs))
        else:
            v70 = '%s %s %s' % (self.parenthesize(expr.lhs, precedence(expr)),
                               self._relationals.get(expr.rel_op) or expr.rel_op,
                               self.parenthesize(expr.rhs, precedence(expr)))
        return v70

    def _print_ComplexRootOf(self, expr):
        return "CRootOf(%s, %d)" % (self._print_Add(expr.expr, order='lex'),
                                    expr.index)

    def _print_RootSum(self, expr):
        v71 = [self._print_Add(expr.expr, order='lex')]

        if expr.fun is not S.IdentityFunction:
            v71.append(self._print(expr.fun))

        return "RootSum(%s)" % ", ".join(v71)

    def _print_GroebnerBasis(self, basis):
        v72 = basis.__class__.__name__

        v73 = [ self._print_Add(v78, order=basis.order)
                  for v78 in basis.exprs ]
        v73 = "[%s]" % ", ".join(v73)

        v74 = [ self._print(v79) for v79 in basis.gens ]
        v75 = "domain='%s'" % self._print(basis.domain)
        v76 = "order='%s'" % self._print(basis.order)

        v77 = [v73] + v74 + [v75, v76]

        return "%s(%s)" % (v72, ", ".join(v77))

    def _print_Sample(self, expr):
        return "Sample([%s])" % self.stringify(expr, ", ", 0)

    def _print_set(self, s):
        v80 = sorted(s, key=default_sort_key)

        v81 = ', '.join(self._print(v83) for v83 in v80)
        if not v81:
            v82 = "set()"
        else:
            v82 = '{%s}' % v81
        return v82

    def _print_frozenset(self, s):
        if not s:
            v84 = "frozenset()"
        else:
            v84 = "frozenset(%s)" % self._print_set(s)
        return v84

    def _print_SparseMatrix(self, expr):
        from sympy.matrices import Matrix
        return self._print(Matrix(expr))

    def _print_Sum(self, expr):
        def _xab_tostr(xab):
            if not (len(xab) == 1):
                v85 = self._print((xab[0],) + tuple(xab[1:]))
            else:
                v85 = self._print(xab[0])
            return v85
        L = ', '.join([_xab_tostr(l) for l in expr.limits])
        return 'Sum(%s, %s)' % (self._print(expr.function), L)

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
        if not (len(expr) == 1):
            v86 = "(%s)" % self.stringify(expr, ", ")
        else:
            v86 = "(%s,)" % self._print(expr[0])
        return v86

    def _print_Tuple(self, expr):
        return self._print_tuple(expr)

    def _print_Transpose(self, T):
        return "%s.T" % self.parenthesize(T.arg, PRECEDENCE["Pow"])

    def _print_Uniform(self, expr):
        return "Uniform(%s, %s)" % (self._print(expr.a), self._print(expr.b))

    def _print_Union(self, expr):
        return 'Union(%s)' %(', '.join([self._print(a) for a in expr.args]))

    def _print_Complement(self, expr):
        return r' \ '.join(self._print(v87) for v87 in expr.args)

    def _print_Quantity(self, expr):
        if self._settings.get("abbrev", False):
            v88 = "%s" % expr.abbrev
        else:
            v88 = "%s" % expr.name
        return v88

    def _print_Quaternion(self, expr):
        s = [self.parenthesize(i, PRECEDENCE["Mul"], strict=True) for i in expr.args]
        a = [s[0]] + [i+"*"+j for i, j in zip(s[1:], "ijk")]
        return " + ".join(a)

    def _print_Dimension(self, expr):
        return str(expr)

    def _print_Wild(self, expr):
        return expr.name + '_'

    def _print_WildFunction(self, expr):
        return expr.name + '_'

    def _print_Zero(self, expr):
        if self._settings.get("sympy_integers", False):
            v89 = "S(0)"
        else:
            v89 = "0"
        return v89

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

    p = StrPrinter(settings)
    s = p.doprint(expr)

    return s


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

    p = StrReprPrinter(settings)
    s = p.doprint(expr)

    return s

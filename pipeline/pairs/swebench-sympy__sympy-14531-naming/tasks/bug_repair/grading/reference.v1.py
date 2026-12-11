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
        return sep.join([self.parenthesize(v1, level) for v1 in args])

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
            v2 = list(expr.args)
        else:
            v2 = self._as_ordered_terms(expr, order=order)

        v3 = precedence(expr)
        l = []
        for v4 in v2:
            t = self._print(v4)
            if t.startswith('-'):
                v5 = "-"
                t = t[1:]
            else:
                v5 = "+"
            if precedence(v4) < v3:
                l.extend([v5, "(%s)" % t])
            else:
                l.extend([v5, t])
        v5 = l.pop(0)
        if v5 == '+':
            v5 = ""
        return v5 + ' '.join(l)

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
        v6 = expr.expr
        v7 = [i[0] if i[1] == 1 else i for i in expr.variable_count]
        return 'Derivative(%s)' % ", ".join(map(self._print, [v6] + v7))

    def _print_dict(self, d):
        v8 = sorted(d.keys(), key=default_sort_key)
        v9 = []

        for v10 in v8:
            v11 = "%s: %s" % (self._print(v10), self._print(d[v10]))
            v9.append(v11)

        return "{%s}" % ", ".join(v9)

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
            v12 = s[:3] + ['...'] + s[-3:]
        else:
            v12 = s
        return '{' + ', '.join(self._print(v13) for v13 in v12) + '}'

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
        L = ', '.join([_xab_tostr(l) for l in expr.limits])
        return 'Integral(%s, %s)' % (self._print(expr.function), L)

    def _print_Interval(self, i):
        v14 =  'Interval{m}({a}, {b})'
        a, b, l, r = i.args
        if a.is_infinite and b.is_infinite:
            m = ''
        elif a.is_infinite and not r:
            m = ''
        elif b.is_infinite and not l:
            m = ''
        elif not l and not r:
            m = ''
        elif l and r:
            m = '.open'
        elif l:
            m = '.Lopen'
        else:
            m = '.Ropen'
        return v14.format(**{'a': a, 'b': b, 'm': m})

    def _print_AccumulationBounds(self, i):
        return "AccumBounds(%s, %s)" % (self._print(i.min), self._print(i.max))

    def _print_Inverse(self, I):
        return "%s^-1" % self.parenthesize(I.arg, PRECEDENCE["Pow"])

    def _print_Lambda(self, obj):
        v15, v16 = obj.args
        if len(v15) == 1:
            return "Lambda(%s, %s)" % (self._print(v15.args[0]), self._print(v16))
        else:
            v17 = ", ".join(self._print(v18) for v18 in v15)
            return "Lambda((%s), %s)" % (v17, self._print(v16))

    def _print_LatticeOp(self, expr):
        args = sorted(expr.args, key=default_sort_key)
        return expr.func.__name__ + "(%s)" % ", ".join(self._print(arg) for arg in args)

    def _print_Limit(self, expr):
        e, z, v19, v20 = expr.args
        if str(v20) == "+":
            return "Limit(%s, %s, %s)" % tuple(map(self._print, (e, z, v19)))
        else:
            return "Limit(%s, %s, %s, dir='%s')" % tuple(map(self._print,
                                                            (e, z, v19, v20)))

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

        v21 = precedence(expr)

        c, e = expr.as_coeff_Mul()
        if c < 0:
            expr = _keep_coeff(-c, e)
            v22 = "-"
        else:
            v22 = ""

        a = []  # items in the numerator
        b = []  # items that are in the denominator (if any)

        if self.order not in ('old', 'none'):
            v23 = expr.as_ordered_factors()
        else:
            # use make_args in case expr was something like -x -> x
            v23 = Mul.make_args(expr)

        # Gather args for numerator/denominator
        for v24 in v23:
            if v24.is_commutative and v24.is_Pow and v24.exp.is_Rational and v24.exp.is_negative:
                if v24.exp != -1:
                    b.append(Pow(v24.base, -v24.exp, evaluate=False))
                else:
                    b.append(Pow(v24.base, -v24.exp))
            elif v24.is_Rational and v24 is not S.Infinity:
                if v24.p != 1:
                    a.append(Rational(v24.p))
                if v24.q != 1:
                    b.append(Rational(v24.q))
            else:
                a.append(v24)

        a = a or [S.One]

        v25 = [self.parenthesize(x, v21, strict=False) for x in a]
        v26 = [self.parenthesize(x, v21, strict=False) for x in b]

        if len(b) == 0:
            return v22 + '*'.join(v25)
        elif len(b) == 1:
            return v22 + '*'.join(v25) + "/" + v26[0]
        else:
            return v22 + '*'.join(v25) + "/(%s)" % '*'.join(v26)

    def _print_MatMul(self, expr):
        c, m = expr.as_coeff_mmul()
        if c.is_number and c < 0:
            expr = _keep_coeff(-c, m)
            v27 = "-"
        else:
            v27 = ""

        return v27 + '*'.join([self.parenthesize(v28, precedence(expr))
            for v28 in expr.args])

    def _print_HadamardProduct(self, expr):
        return '.*'.join([self.parenthesize(v29, precedence(expr))
            for v29 in expr.args])

    def _print_MatAdd(self, expr):
        v30 = [self.parenthesize(v32, precedence(expr))
             for v32 in expr.args]
        l = []
        for t in v30:
            if t.startswith('-'):
                v31 = "-"
                t = t[1:]
            else:
                v31 = "+"
            l.extend([v31, t])
        v31 = l.pop(0)
        if v31 == '+':
            v31 = ""
        return v31 + ' '.join(l)

    def _print_NaN(self, expr):
        return 'nan'

    def _print_NegativeInfinity(self, expr):
        return '-oo'

    def _print_Normal(self, expr):
        return "Normal(%s, %s)" % (self._print(expr.mu), self._print(expr.sigma))

    def _print_Order(self, expr):
        if all(p is S.Zero for p in expr.point) or not len(expr.variables):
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
            v33 = s.rfind('(')
            if not v33 == 0 and ',' not in s[v33:]:
                s = s[v33:] + s[:v33]
            s = s.replace(',', '')
            return s
        else:
            s = expr.support()
            if not s:
                if expr.size < 5:
                    return 'Permutation(%s)' % self._print(expr.array_form)
                return 'Permutation([], size=%s)' % self._print(expr.size)
            v34 = self._print(expr.array_form[:s[-1] + 1]) + ', size=%s' % self._print(expr.size)
            v35 = v36 = self._print(expr.array_form)
            if len(v34) < len(v36):
                v35 = v34
            return 'Permutation(%s)' % v35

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
            v37 = self.parenthesize(frac.numer, PRECEDENCE["Mul"], strict=True)
            v38 = self.parenthesize(frac.denom, PRECEDENCE["Atom"], strict=True)
            return v37 + "/" + v38

    def _print_Poly(self, expr):
        v39 = PRECEDENCE["Atom"] - 1
        v40, v41 = [], [ self.parenthesize(s, v39) for s in expr.gens ]

        for v42, v43 in expr.terms():
            v44 = []

            for i, v45 in enumerate(v42):
                if v45 > 0:
                    if v45 == 1:
                        v44.append(v41[i])
                    else:
                        v44.append(v41[i] + "**%d" % v45)

            v44 = "*".join(v44)

            if v43.is_Add:
                if v44:
                    v46 = "(" + self._print(v43) + ")"
                else:
                    v46 = self._print(v43)
            else:
                if v44:
                    if v43 is S.One:
                        v40.extend(['+', v44])
                        continue

                    if v43 is S.NegativeOne:
                        v40.extend(['-', v44])
                        continue

                v46 = self._print(v43)

            if not v44:
                v47 = v46
            else:
                v47 = v46 + "*" + v44

            if v47.startswith('-'):
                v40.extend(['-', v47[1:]])
            else:
                v40.extend(['+', v47])

        if v40[0] in ['-', '+']:
            v48 = v40.pop(0)

            if v48 == '-':
                v40[0] = '-' + v40[0]

        v49 = expr.__class__.__name__ + "(%s, %s"

        from sympy.polys.polyerrors import PolynomialError

        try:
            v49 += ", modulus=%s" % expr.get_modulus()
        except PolynomialError:
            v49 += ", domain='%s'" % expr.get_domain()

        v49 += ")"

        for v50, v51 in enumerate(v41):
            if len(v51) > 2 and (v51[:1] == "(" and v51[len(v51) - 1:] == ")"):
                v41[v50] = v51[1:len(v51) - 1]

        return v49 % (' '.join(v40), ', '.join(v41))

    def _print_ProductSet(self, p):
        return ' x '.join(self._print(set) for set in p.sets)

    def _print_AlgebraicNumber(self, expr):
        if expr.is_aliased:
            return self._print(expr.as_poly().as_expr())
        else:
            return self._print(expr.as_expr())

    def _print_Pow(self, expr, rational=False):
        v52 = precedence(expr)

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
                                  self.parenthesize(expr.base, v52, strict=False))

        e = self.parenthesize(expr.exp, v52, strict=False)
        if self.printmethod == '_sympyrepr' and expr.exp.is_Rational and expr.exp.q != 1:
            # the parenthesized exp should be '(Rational(a, b))' so strip parens,
            # but just check to be sure.
            if e.startswith('(Rational'):
                return '%s**%s' % (self.parenthesize(expr.base, v52, strict=False), e[1:-1])
        return '%s**%s' % (self.parenthesize(expr.base, v52, strict=False), e)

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
        v53 = expr._prec
        if v53 < 5:
            v54 = 0
        else:
            v54 = prec_to_dps(expr._prec)
        if self._settings["full_prec"] is True:
            v55 = False
        elif self._settings["full_prec"] is False:
            v55 = True
        elif self._settings["full_prec"] == "auto":
            v55 = self._print_level > 1
        v56 = mlib.to_str(expr._mpf_, v54, strip_zeros=v55)
        if v56.startswith('-.0'):
            v56 = '-0.' + v56[3:]
        elif v56.startswith('.0'):
            v56 = '0.' + v56[2:]
        if v56.startswith('+'):
            # e.g., +inf -> inf
            v56 = v56[1:]
        return v56

    def _print_Relational(self, expr):

        v57 = {
            "==": "Eq",
            "!=": "Ne",
            ":=": "Assignment",
            '+=': "AddAugmentedAssignment",
            "-=": "SubAugmentedAssignment",
            "*=": "MulAugmentedAssignment",
            "/=": "DivAugmentedAssignment",
            "%=": "ModAugmentedAssignment",
        }

        if expr.rel_op in v57:
            return '%s(%s, %s)' % (v57[expr.rel_op], self._print(expr.lhs),
                                   self._print(expr.rhs))

        return '%s %s %s' % (self.parenthesize(expr.lhs, precedence(expr)),
                           self._relationals.get(expr.rel_op) or expr.rel_op,
                           self.parenthesize(expr.rhs, precedence(expr)))

    def _print_ComplexRootOf(self, expr):
        return "CRootOf(%s, %d)" % (self._print_Add(expr.expr, order='lex'),
                                    expr.index)

    def _print_RootSum(self, expr):
        v58 = [self._print_Add(expr.expr, order='lex')]

        if expr.fun is not S.IdentityFunction:
            v58.append(self._print(expr.fun))

        return "RootSum(%s)" % ", ".join(v58)

    def _print_GroebnerBasis(self, basis):
        v59 = basis.__class__.__name__

        v60 = [ self._print_Add(v65, order=basis.order)
                  for v65 in basis.exprs ]
        v60 = "[%s]" % ", ".join(v60)

        v61 = [ self._print(v66) for v66 in basis.gens ]
        v62 = "domain='%s'" % self._print(basis.domain)
        v63 = "order='%s'" % self._print(basis.order)

        v64 = [v60] + v61 + [v62, v63]

        return "%s(%s)" % (v59, ", ".join(v64))

    def _print_Sample(self, expr):
        return "Sample([%s])" % self.stringify(expr, ", ", 0)

    def _print_set(self, s):
        v67 = sorted(s, key=default_sort_key)

        v68 = ', '.join(self._print(v69) for v69 in v67)
        if not v68:
            return "set()"
        return '{%s}' % v68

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
        return r' \ '.join(self._print(v70) for v70 in expr.args)

    def _print_Quantity(self, expr):
        if self._settings.get("abbrev", False):
            return "%s" % expr.abbrev
        return "%s" % expr.name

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

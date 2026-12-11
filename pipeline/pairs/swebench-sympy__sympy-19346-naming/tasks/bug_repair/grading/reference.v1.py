"""
A Printer for generating executable code.

The most important function here is srepr that returns a string so that the
relation eval(srepr(expr))=expr holds in an appropriate environment.
"""

from __future__ import print_function, division

from typing import Any, Dict

from sympy.core.function import AppliedUndef
from sympy.core.mul import Mul
from mpmath.libmp import repr_dps, to_str as mlib_to_str

from .printer import Printer


class ReprPrinter(Printer):
    printmethod = "_sympyrepr"

    _default_settings = {
        "order": None,
        "perm_cyclic" : True,
    }  # type: Dict[str, Any]

    def reprify(self, args, sep):
        """
        Prints each item in `args` and joins them with `sep`.
        """
        return sep.join([self.doprint(v1) for v1 in args])

    def emptyPrinter(self, expr):
        """
        The fallback printer.
        """
        if isinstance(expr, str):
            return expr
        elif hasattr(expr, "__srepr__"):
            return expr.__srepr__()
        elif hasattr(expr, "args") and hasattr(expr.args, "__iter__"):
            l = []
            for o in expr.args:
                l.append(self._print(o))
            return expr.__class__.__name__ + '(%s)' % ', '.join(l)
        elif hasattr(expr, "__module__") and hasattr(expr, "__name__"):
            return "<'%s.%s'>" % (expr.__module__, expr.__name__)
        else:
            return str(expr)

    def _print_Add(self, expr, order=None):
        v2 = self._as_ordered_terms(expr, order=order)
        v3 = len(v2)
        v2 = map(self._print, v2)
        v4 = type(expr).__name__
        if v3 > 255:  # Issue #10259, Python < 3.7
            return v4 + "(*[%s])" % ", ".join(v2)
        return v4 + "(%s)" % ", ".join(v2)

    def _print_Cycle(self, expr):
        return expr.__repr__()

    def _print_Permutation(self, expr):
        from sympy.combinatorics.permutations import Permutation, Cycle
        from sympy.utilities.exceptions import SymPyDeprecationWarning

        v5 = Permutation.print_cyclic
        if v5 is not None:
            SymPyDeprecationWarning(
                feature="Permutation.print_cyclic = {}".format(v5),
                useinstead="init_printing(perm_cyclic={})"
                .format(v5),
                issue=15201,
                deprecated_since_version="1.6").warn()
        else:
            v5 = self._settings.get("perm_cyclic", True)

        if v5:
            if not expr.size:
                return 'Permutation()'
            # before taking Cycle notation, see if the last element is
            # a singleton and move it to the head of the string
            s = Cycle(expr)(expr.size - 1).__repr__()[len('Cycle'):]
            v6 = s.rfind('(')
            if not v6 == 0 and ',' not in s[v6:]:
                s = s[v6:] + s[:v6]
            return 'Permutation%s' %s
        else:
            s = expr.support()
            if not s:
                if expr.size < 5:
                    return 'Permutation(%s)' % str(expr.array_form)
                return 'Permutation([], size=%s)' % expr.size
            v7 = str(expr.array_form[:s[-1] + 1]) + ', size=%s' % expr.size
            v8 = v9 = str(expr.array_form)
            if len(v7) < len(v9):
                v8 = v7
            return 'Permutation(%s)' % v8

    def _print_Function(self, expr):
        r = self._print(expr.func)
        r += '(%s)' % ', '.join([self._print(a) for a in expr.args])
        return r

    def _print_FunctionClass(self, expr):
        if issubclass(expr, AppliedUndef):
            return 'Function(%r)' % (expr.__name__)
        else:
            return expr.__name__

    def _print_Half(self, expr):
        return 'Rational(1, 2)'

    def _print_RationalConstant(self, expr):
        return str(expr)

    def _print_AtomicExpr(self, expr):
        return str(expr)

    def _print_NumberSymbol(self, expr):
        return str(expr)

    def _print_Integer(self, expr):
        return 'Integer(%i)' % expr.p

    def _print_Integers(self, expr):
        return 'Integers'

    def _print_Naturals(self, expr):
        return 'Naturals'

    def _print_Naturals0(self, expr):
        return 'Naturals0'

    def _print_Reals(self, expr):
        return 'Reals'

    def _print_EmptySet(self, expr):
        return 'EmptySet'

    def _print_EmptySequence(self, expr):
        return 'EmptySequence'

    def _print_list(self, expr):
        return "[%s]" % self.reprify(expr, ", ")

    def _print_dict(self, expr):
        sep = ", "
        dict_kvs = ["%s: %s" % (self.doprint(key), self.doprint(value)) for key, value in expr.items()]
        return "{%s}" % sep.join(dict_kvs)

    def _print_set(self, expr):
        if not expr:
            return "set()"
        return "{%s}" % self.reprify(expr, ", ")

    def _print_MatrixBase(self, expr):
        # special case for some empty matrices
        if (expr.rows == 0) ^ (expr.cols == 0):
            return '%s(%s, %s, %s)' % (expr.__class__.__name__,
                                       self._print(expr.rows),
                                       self._print(expr.cols),
                                       self._print([]))
        l = []
        for i in range(expr.rows):
            l.append([])
            for j in range(expr.cols):
                l[-1].append(expr[i, j])
        return '%s(%s)' % (expr.__class__.__name__, self._print(l))

    def _print_MutableSparseMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_SparseMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_ImmutableSparseMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_Matrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_DenseMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_MutableDenseMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_ImmutableMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_ImmutableDenseMatrix(self, expr):
        return self._print_MatrixBase(expr)

    def _print_BooleanTrue(self, expr):
        return "true"

    def _print_BooleanFalse(self, expr):
        return "false"

    def _print_NaN(self, expr):
        return "nan"

    def _print_Mul(self, expr, order=None):
        if self.order not in ('old', 'none'):
            v10 = expr.as_ordered_factors()
        else:
            # use make_args in case expr was something like -x -> x
            v10 = Mul.make_args(expr)

        v11 = len(v10)
        v10 = map(self._print, v10)
        v12 = type(expr).__name__
        if v11 > 255:  # Issue #10259, Python < 3.7
            return v12 + "(*[%s])" % ", ".join(v10)
        return v12 + "(%s)" % ", ".join(v10)

    def _print_Rational(self, expr):
        return 'Rational(%s, %s)' % (self._print(expr.p), self._print(expr.q))

    def _print_PythonRational(self, expr):
        return "%s(%d, %d)" % (expr.__class__.__name__, expr.p, expr.q)

    def _print_Fraction(self, expr):
        return 'Fraction(%s, %s)' % (self._print(expr.numerator), self._print(expr.denominator))

    def _print_Float(self, expr):
        r = mlib_to_str(expr._mpf_, repr_dps(expr._prec))
        return "%s('%s', precision=%i)" % (expr.__class__.__name__, r, expr._prec)

    def _print_Sum2(self, expr):
        return "Sum2(%s, (%s, %s, %s))" % (self._print(expr.f), self._print(expr.i),
                                           self._print(expr.a), self._print(expr.b))

    def _print_Symbol(self, expr):
        d = expr._assumptions.generator
        # print the dummy_index like it was an assumption
        if expr.is_Dummy:
            d['dummy_index'] = expr.dummy_index

        if d == {}:
            return "%s(%s)" % (expr.__class__.__name__, self._print(expr.name))
        else:
            v13 = ['%s=%s' % (k, v) for k, v in d.items()]
            return "%s(%s, %s)" % (expr.__class__.__name__,
                                   self._print(expr.name), ', '.join(v13))

    def _print_Predicate(self, expr):
        return "%s(%s)" % (expr.__class__.__name__, self._print(expr.name))

    def _print_AppliedPredicate(self, expr):
        return "%s(%s, %s)" % (expr.__class__.__name__, expr.func, expr.arg)

    def _print_str(self, expr):
        return repr(expr)

    def _print_tuple(self, expr):
        if len(expr) == 1:
            return "(%s,)" % self._print(expr[0])
        else:
            return "(%s)" % self.reprify(expr, ", ")

    def _print_WildFunction(self, expr):
        return "%s('%s')" % (expr.__class__.__name__, expr.name)

    def _print_AlgebraicNumber(self, expr):
        return "%s(%s, %s)" % (expr.__class__.__name__,
            self._print(expr.root), self._print(expr.coeffs()))

    def _print_PolyRing(self, ring):
        return "%s(%s, %s, %s)" % (ring.__class__.__name__,
            self._print(ring.symbols), self._print(ring.domain), self._print(ring.order))

    def _print_FracField(self, field):
        return "%s(%s, %s, %s)" % (field.__class__.__name__,
            self._print(field.symbols), self._print(field.domain), self._print(field.order))

    def _print_PolyElement(self, poly):
        v14 = list(poly.terms())
        v14.sort(key=poly.ring.order, reverse=True)
        return "%s(%s, %s)" % (poly.__class__.__name__, self._print(poly.ring), self._print(v14))

    def _print_FracElement(self, frac):
        v15 = list(frac.numer.terms())
        v15.sort(key=frac.field.order, reverse=True)
        v16 = list(frac.denom.terms())
        v16.sort(key=frac.field.order, reverse=True)
        v17 = self._print(v15)
        v18 = self._print(v16)
        return "%s(%s, %s, %s)" % (frac.__class__.__name__, self._print(frac.field), v17, v18)

    def _print_FractionField(self, domain):
        v19 = domain.__class__.__name__
        v20 = self._print(domain.field)
        return "%s(%s)" % (v19, v20)

    def _print_PolynomialRingBase(self, ring):
        v21 = ring.__class__.__name__
        v22 = self._print(ring.domain)
        v23 = ', '.join(map(self._print, ring.gens))
        v24 = str(ring.order)
        if v24 != ring.default_order:
            v25 = ", order=" + v24
        else:
            v25 = ""
        return "%s(%s, %s%s)" % (v21, v22, v23, v25)

    def _print_DMP(self, p):
        v26 = p.__class__.__name__
        v27 = self._print(p.rep)
        v28 = self._print(p.dom)
        if p.ring is not None:
            v29 = ", ring=" + self._print(p.ring)
        else:
            v29 = ""
        return "%s(%s, %s%s)" % (v26, v27, v28, v29)

    def _print_MonogenicFiniteExtension(self, ext):
        # The expanded tree shown by srepr(ext.modulus)
        # is not practical.
        return "FiniteExtension(%s)" % str(ext.modulus)

    def _print_ExtensionElement(self, f):
        v30 = self._print(f.rep)
        v31 = self._print(f.ext)
        return "ExtElem(%s, %s)" % (v30, v31)

    def _print_Manifold(self, manifold):
        v32 = manifold.func.__name__
        v33 = self._print(manifold.name)
        v34 = self._print(manifold.dim)
        return "%s(%s, %s)" % (v32, v33, v34)

    def _print_Patch(self, patch):
        v35 = patch.func.__name__
        v36 = self._print(patch.name)
        v37 = self._print(patch.manifold)
        return "%s(%s, %s)" % (v35, v36, v37)

    def _print_CoordSystem(self, coords):
        v38 = coords.func.__name__
        v39 = self._print(coords.name)
        v40 = self._print(coords.patch)
        v41 = self._print(coords._names)
        return "%s(%s, %s, %s)" % (v38, v39, v40, v41)

    def _print_BaseScalarField(self, bsf):
        v42 = bsf.func.__name__
        v43 = self._print(bsf._coord_sys)
        v44 = self._print(bsf._index)
        return "%s(%s, %s)" % (v42, v43, v44)

def srepr(expr, **settings):
    """return expr in repr form"""
    return ReprPrinter(settings).doprint(expr)

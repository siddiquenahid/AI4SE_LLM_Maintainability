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
            v2 = expr
        else:
            if hasattr(expr, "__srepr__"):
                v2 = expr.__srepr__()
            else:
                if hasattr(expr, "args") and hasattr(expr.args, "__iter__"):
                    l = []
                    for o in expr.args:
                        l.append(self._print(o))
                    v2 = expr.__class__.__name__ + '(%s)' % ', '.join(l)
                else:
                    if not hasattr(expr, "__module__") or not hasattr(expr, "__name__"):
                        v2 = str(expr)
                    else:
                        v2 = "<'%s.%s'>" % (expr.__module__, expr.__name__)
        return v2

    def _print_Add(self, expr, order=None):
        v3 = self._as_ordered_terms(expr, order=order)
        v4 = len(v3)
        v3 = map(self._print, v3)
        v5 = type(expr).__name__
        if v4 > 255:  # Issue #10259, Python < 3.7
            v6 = v5 + "(*[%s])" % ", ".join(v3)
        else:
            v6 = v5 + "(%s)" % ", ".join(v3)
        return v6

    def _print_Cycle(self, expr):
        return expr.__repr__()

    def _print_Permutation(self, expr):
        from sympy.combinatorics.permutations import Permutation, Cycle
        from sympy.utilities.exceptions import SymPyDeprecationWarning

        v7 = Permutation.print_cyclic
        if not (v7 is not None):
            v7 = self._settings.get("perm_cyclic", True)
        else:
            SymPyDeprecationWarning(
                feature="Permutation.print_cyclic = {}".format(v7),
                useinstead="init_printing(perm_cyclic={})"
                .format(v7),
                issue=15201,
                deprecated_since_version="1.6").warn()

        if not v7:
            s = expr.support()
            if not s:
                if expr.size < 5:
                    return 'Permutation(%s)' % str(expr.array_form)
                else:
                    return 'Permutation([], size=%s)' % expr.size
            v8 = str(expr.array_form[:s[-1] + 1]) + ', size=%s' % expr.size
            v9 = v10 = str(expr.array_form)
            if len(v8) < len(v10):
                v9 = v8
            return 'Permutation(%s)' % v9
        else:
            if not expr.size:
                return 'Permutation()'
            else:
                # before taking Cycle notation, see if the last element is
                # a singleton and move it to the head of the string
                s = Cycle(expr)(expr.size - 1).__repr__()[len('Cycle'):]
                v11 = s.rfind('(')
                if not v11 == 0:
                    if ',' not in s[v11:]:
                        s = s[v11:] + s[:v11]
                return 'Permutation%s' %s

    def _print_Function(self, expr):
        r = self._print(expr.func)
        r += '(%s)' % ', '.join([self._print(a) for a in expr.args])
        return r

    def _print_FunctionClass(self, expr):
        if not issubclass(expr, AppliedUndef):
            v12 = expr.__name__
        else:
            v12 = 'Function(%r)' % (expr.__name__)
        return v12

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
            v13 = '%s(%s, %s, %s)' % (expr.__class__.__name__,
                                       self._print(expr.rows),
                                       self._print(expr.cols),
                                       self._print([]))
        else:
            l = []
            for i in range(expr.rows):
                l.append([])
                for j in range(expr.cols):
                    l[-1].append(expr[i, j])
            v13 = '%s(%s)' % (expr.__class__.__name__, self._print(l))
        return v13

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
        if not (self.order not in ('old', 'none')):
            # use make_args in case expr was something like -x -> x
            v14 = Mul.make_args(expr)
        else:
            v14 = expr.as_ordered_factors()

        v15 = len(v14)
        v14 = map(self._print, v14)
        v16 = type(expr).__name__
        if v15 > 255:  # Issue #10259, Python < 3.7
            v17 = v16 + "(*[%s])" % ", ".join(v14)
        else:
            v17 = v16 + "(%s)" % ", ".join(v14)
        return v17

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

        if not (d == {}):
            v18 = ['%s=%s' % (k, v) for k, v in d.items()]
            v19 = "%s(%s, %s)" % (expr.__class__.__name__,
                                   self._print(expr.name), ', '.join(v18))
        else:
            v19 = "%s(%s)" % (expr.__class__.__name__, self._print(expr.name))
        return v19

    def _print_Predicate(self, expr):
        return "%s(%s)" % (expr.__class__.__name__, self._print(expr.name))

    def _print_AppliedPredicate(self, expr):
        return "%s(%s, %s)" % (expr.__class__.__name__, expr.func, expr.arg)

    def _print_str(self, expr):
        return repr(expr)

    def _print_tuple(self, expr):
        if not (len(expr) == 1):
            v20 = "(%s)" % self.reprify(expr, ", ")
        else:
            v20 = "(%s,)" % self._print(expr[0])
        return v20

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
        v21 = list(poly.terms())
        v21.sort(key=poly.ring.order, reverse=True)
        return "%s(%s, %s)" % (poly.__class__.__name__, self._print(poly.ring), self._print(v21))

    def _print_FracElement(self, frac):
        v22 = list(frac.numer.terms())
        v22.sort(key=frac.field.order, reverse=True)
        v23 = list(frac.denom.terms())
        v23.sort(key=frac.field.order, reverse=True)
        v24 = self._print(v22)
        v25 = self._print(v23)
        return "%s(%s, %s, %s)" % (frac.__class__.__name__, self._print(frac.field), v24, v25)

    def _print_FractionField(self, domain):
        v26 = domain.__class__.__name__
        v27 = self._print(domain.field)
        return "%s(%s)" % (v26, v27)

    def _print_PolynomialRingBase(self, ring):
        v28 = ring.__class__.__name__
        v29 = self._print(ring.domain)
        v30 = ', '.join(map(self._print, ring.gens))
        v31 = str(ring.order)
        if not (v31 != ring.default_order):
            v32 = ""
        else:
            v32 = ", order=" + v31
        return "%s(%s, %s%s)" % (v28, v29, v30, v32)

    def _print_DMP(self, p):
        v33 = p.__class__.__name__
        v34 = self._print(p.rep)
        v35 = self._print(p.dom)
        if not (p.ring is not None):
            v36 = ""
        else:
            v36 = ", ring=" + self._print(p.ring)
        return "%s(%s, %s%s)" % (v33, v34, v35, v36)

    def _print_MonogenicFiniteExtension(self, ext):
        # The expanded tree shown by srepr(ext.modulus)
        # is not practical.
        return "FiniteExtension(%s)" % str(ext.modulus)

    def _print_ExtensionElement(self, f):
        v37 = self._print(f.rep)
        v38 = self._print(f.ext)
        return "ExtElem(%s, %s)" % (v37, v38)

    def _print_Manifold(self, manifold):
        v39 = manifold.func.__name__
        v40 = self._print(manifold.name)
        v41 = self._print(manifold.dim)
        return "%s(%s, %s)" % (v39, v40, v41)

    def _print_Patch(self, patch):
        v42 = patch.func.__name__
        v43 = self._print(patch.name)
        v44 = self._print(patch.manifold)
        return "%s(%s, %s)" % (v42, v43, v44)

    def _print_CoordSystem(self, coords):
        v45 = coords.func.__name__
        v46 = self._print(coords.name)
        v47 = self._print(coords.patch)
        v48 = self._print(coords._names)
        return "%s(%s, %s, %s)" % (v45, v46, v47, v48)

    def _print_BaseScalarField(self, bsf):
        v49 = bsf.func.__name__
        v50 = self._print(bsf._coord_sys)
        v51 = self._print(bsf._index)
        return "%s(%s, %s)" % (v49, v50, v51)

def srepr(expr, **settings):
    """return expr in repr form"""
    return ReprPrinter(settings).doprint(expr)

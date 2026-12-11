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
        return sep.join([self.doprint(x) for x in args])

    def emptyPrinter(self, expr):
        """
        The fallback printer.
        """
        if isinstance(expr, str):
            return expr
        elif hasattr(expr, "__srepr__"):
            return expr.__srepr__()
        elif hasattr(expr, "args") and hasattr(expr.args, "__iter__"):
            acc = []
            for y in expr.args:
                acc.append(self._print(y))
            return expr.__class__.__name__ + '(%s)' % ', '.join(acc)
        elif hasattr(expr, "__module__") and hasattr(expr, "__name__"):
            return "<'%s.%s'>" % (expr.__module__, expr.__name__)
        else:
            return str(expr)

    def _print_Add(self, expr, order=None):
        lst = self._as_ordered_terms(expr, order=order)
        n = len(lst)
        lst = map(self._print, lst)
        s = type(expr).__name__
        if n > 255:  # Issue #10259, Python < 3.7
            return s + "(*[%s])" % ", ".join(lst)
        return s + "(%s)" % ", ".join(lst)

    def _print_Cycle(self, expr):
        return expr.__repr__()

    def _print_Permutation(self, expr):
        from sympy.combinatorics.permutations import Permutation, Cycle
        from sympy.utilities.exceptions import SymPyDeprecationWarning

        flag = Permutation.print_cyclic
        if flag is not None:
            SymPyDeprecationWarning(
                feature="Permutation.print_cyclic = {}".format(flag),
                useinstead="init_printing(perm_cyclic={})"
                .format(flag),
                issue=15201,
                deprecated_since_version="1.6").warn()
        else:
            flag = self._settings.get("perm_cyclic", True)

        if flag:
            if not expr.size:
                return 'Permutation()'
            # before taking Cycle notation, see if the last element is
            # a singleton and move it to the head of the string
            t1 = Cycle(expr)(expr.size - 1).__repr__()[len('Cycle'):]
            k = t1.rfind('(')
            if not k == 0 and ',' not in t1[k:]:
                t1 = t1[k:] + t1[:k]
            return 'Permutation%s' %t1
        else:
            t1 = expr.support()
            if not t1:
                if expr.size < 5:
                    return 'Permutation(%s)' % str(expr.array_form)
                return 'Permutation([], size=%s)' % expr.size
            t2 = str(expr.array_form[:t1[-1] + 1]) + ', size=%s' % expr.size
            u = w = str(expr.array_form)
            if len(t2) < len(w):
                u = t2
            return 'Permutation(%s)' % u

    def _print_Function(self, expr):
        q = self._print(expr.func)
        q += '(%s)' % ', '.join([self._print(y) for y in expr.args])
        return q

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
        m = []
        for a in range(expr.rows):
            m.append([])
            for b in range(expr.cols):
                m[-1].append(expr[a, b])
        return '%s(%s)' % (expr.__class__.__name__, self._print(m))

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
            lst = expr.as_ordered_factors()
        else:
            # use make_args in case expr was something like -x -> x
            lst = Mul.make_args(expr)

        n = len(lst)
        lst = map(self._print, lst)
        s = type(expr).__name__
        if n > 255:  # Issue #10259, Python < 3.7
            return s + "(*[%s])" % ", ".join(lst)
        return s + "(%s)" % ", ".join(lst)

    def _print_Rational(self, expr):
        return 'Rational(%s, %s)' % (self._print(expr.p), self._print(expr.q))

    def _print_PythonRational(self, expr):
        return "%s(%d, %d)" % (expr.__class__.__name__, expr.p, expr.q)

    def _print_Fraction(self, expr):
        return 'Fraction(%s, %s)' % (self._print(expr.numerator), self._print(expr.denominator))

    def _print_Float(self, expr):
        q = mlib_to_str(expr._mpf_, repr_dps(expr._prec))
        return "%s('%s', precision=%i)" % (expr.__class__.__name__, q, expr._prec)

    def _print_Sum2(self, expr):
        return "Sum2(%s, (%s, %s, %s))" % (self._print(expr.f), self._print(expr.i),
                                           self._print(expr.a), self._print(expr.b))

    def _print_Symbol(self, expr):
        g = expr._assumptions.generator
        # print the dummy_index like it was an assumption
        if expr.is_Dummy:
            g['dummy_index'] = expr.dummy_index

        if g == {}:
            return "%s(%s)" % (expr.__class__.__name__, self._print(expr.name))
        else:
            w = ['%s=%s' % (p, r) for p, r in g.items()]
            return "%s(%s, %s)" % (expr.__class__.__name__,
                                   self._print(expr.name), ', '.join(w))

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
        seq = list(poly.terms())
        seq.sort(key=poly.ring.order, reverse=True)
        return "%s(%s, %s)" % (poly.__class__.__name__, self._print(poly.ring), self._print(seq))

    def _print_FracElement(self, frac):
        u = list(frac.numer.terms())
        u.sort(key=frac.field.order, reverse=True)
        v = list(frac.denom.terms())
        v.sort(key=frac.field.order, reverse=True)
        w = self._print(u)
        z = self._print(v)
        return "%s(%s, %s, %s)" % (frac.__class__.__name__, self._print(frac.field), w, z)

    def _print_FractionField(self, domain):
        c = domain.__class__.__name__
        f = self._print(domain.field)
        return "%s(%s)" % (c, f)

    def _print_PolynomialRingBase(self, ring):
        c = ring.__class__.__name__
        d = self._print(ring.domain)
        g = ', '.join(map(self._print, ring.gens))
        o = str(ring.order)
        if o != ring.default_order:
            ostr = ", order=" + o
        else:
            ostr = ""
        return "%s(%s, %s%s)" % (c, d, g, ostr)

    def _print_DMP(self, p):
        c = p.__class__.__name__
        r = self._print(p.rep)
        d = self._print(p.dom)
        if p.ring is not None:
            s = ", ring=" + self._print(p.ring)
        else:
            s = ""
        return "%s(%s, %s%s)" % (c, r, d, s)

    def _print_MonogenicFiniteExtension(self, ext):
        # The expanded tree shown by srepr(ext.modulus)
        # is not practical.
        return "FiniteExtension(%s)" % str(ext.modulus)

    def _print_ExtensionElement(self, f):
        r = self._print(f.rep)
        e = self._print(f.ext)
        return "ExtElem(%s, %s)" % (r, e)

    def _print_Manifold(self, manifold):
        c = manifold.func.__name__
        n = self._print(manifold.name)
        d = self._print(manifold.dim)
        return "%s(%s, %s)" % (c, n, d)

    def _print_Patch(self, patch):
        c = patch.func.__name__
        n = self._print(patch.name)
        m = self._print(patch.manifold)
        return "%s(%s, %s)" % (c, n, m)

    def _print_CoordSystem(self, coords):
        c = coords.func.__name__
        n = self._print(coords.name)
        p = self._print(coords.patch)
        s = self._print(coords._names)
        return "%s(%s, %s, %s)" % (c, n, p, s)

    def _print_BaseScalarField(self, bsf):
        c = bsf.func.__name__
        d = self._print(bsf._coord_sys)
        i = self._print(bsf._index)
        return "%s(%s, %s)" % (c, d, i)

def srepr(expr, **settings):
    """return expr in repr form"""
    return ReprPrinter(settings).doprint(expr)

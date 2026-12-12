"""Abstract tensor product."""

from __future__ import print_function, division

from sympy import Expr, Add, Mul, Matrix, Pow, sympify
from sympy.core.compatibility import range
from sympy.core.trace import Tr
from sympy.printing.pretty.stringpict import prettyForm

from sympy.physics.quantum.qexpr import QuantumError
from sympy.physics.quantum.dagger import Dagger
from sympy.physics.quantum.commutator import Commutator
from sympy.physics.quantum.anticommutator import AntiCommutator
from sympy.physics.quantum.state import Ket, Bra
from sympy.physics.quantum.matrixutils import (
    numpy_ndarray,
    scipy_sparse_matrix,
    matrix_tensor_product
)


__all__ = [
    'TensorProduct',
    'tensor_product_simp'
]

#-----------------------------------------------------------------------------
# Tensor product
#-----------------------------------------------------------------------------

_combined_printing = False


def combined_tensor_printing(combined):
    """Set flag controlling whether tensor products of states should be
    printed as a combined bra/ket or as an explicit tensor product of different
    bra/kets. This is a global setting for all TensorProduct class instances.

    Parameters
    ----------
    combine : bool
        When true, tensor product states are combined into one ket/bra, and
        when false explicit tensor product notation is used between each
        ket/bra.
    """
    global _combined_printing
    _combined_printing = combined


class TensorProduct(Expr):
    """The tensor product of two or more arguments.

    For matrices, this uses ``matrix_tensor_product`` to compute the Kronecker
    or tensor product matrix. For other objects a symbolic ``TensorProduct``
    instance is returned. The tensor product is a non-commutative
    multiplication that is used primarily with operators and states in quantum
    mechanics.

    Currently, the tensor product distinguishes between commutative and non-
    commutative arguments.  Commutative arguments are assumed to be scalars and
    are pulled out in front of the ``TensorProduct``. Non-commutative arguments
    remain in the resulting ``TensorProduct``.

    Parameters
    ==========

    args : tuple
        A sequence of the objects to take the tensor product of.

    Examples
    ========

    Start with a simple tensor product of sympy matrices::

        >>> from sympy import I, Matrix, symbols
        >>> from sympy.physics.quantum import TensorProduct

        >>> m1 = Matrix([[1,2],[3,4]])
        >>> m2 = Matrix([[1,0],[0,1]])
        >>> TensorProduct(m1, m2)
        Matrix([
        [1, 0, 2, 0],
        [0, 1, 0, 2],
        [3, 0, 4, 0],
        [0, 3, 0, 4]])
        >>> TensorProduct(m2, m1)
        Matrix([
        [1, 2, 0, 0],
        [3, 4, 0, 0],
        [0, 0, 1, 2],
        [0, 0, 3, 4]])

    We can also construct tensor products of non-commutative symbols:

        >>> from sympy import Symbol
        >>> A = Symbol('A',commutative=False)
        >>> B = Symbol('B',commutative=False)
        >>> tp = TensorProduct(A, B)
        >>> tp
        AxB

    We can take the dagger of a tensor product (note the order does NOT reverse
    like the dagger of a normal product):

        >>> from sympy.physics.quantum import Dagger
        >>> Dagger(tp)
        Dagger(A)xDagger(B)

    Expand can be used to distribute a tensor product across addition:

        >>> C = Symbol('C',commutative=False)
        >>> tp = TensorProduct(A+B,C)
        >>> tp
        (A + B)xC
        >>> tp.expand(tensorproduct=True)
        AxC + BxC
    """
    is_commutative = False

    def __new__(cls, *args):
        if isinstance(args[0], (Matrix, numpy_ndarray, scipy_sparse_matrix)):
            v1 = matrix_tensor_product(*args)
        else:
            v2, v3 = cls.flatten(sympify(args))
            v2 = Mul(*v2)
            if len(v3) == 0:
                v1 = v2
            else:
                if not (len(v3) == 1):
                    v4 = Expr.__new__(cls, *v3)
                    v1 = v2 * v4
                else:
                    v1 = v2 * v3[0]
        return v1

    @classmethod
    def flatten(cls, args):
        # TODO: disallow nested TensorProducts.
        v5 = []
        v6 = []
        for v7 in args:
            v8, v9 = v7.args_cnc()
            v5.extend(list(v8))
            v6.append(Mul._from_args(v9))
        return v5, v6

    def _eval_adjoint(self):
        return TensorProduct(*[Dagger(i) for i in self.args])

    def _eval_rewrite(self, pattern, rule, **hints):
        sargs = self.args
        terms = [t._eval_rewrite(pattern, rule, **hints) for t in sargs]
        return TensorProduct(*terms).expand(tensorproduct=True)

    def _sympystr(self, printer, *args):
        from sympy.printing.str import sstr
        length = len(self.args)
        s = ''
        for i in range(length):
            if isinstance(self.args[i], (Add, Pow, Mul)):
                s = s + '('
            s = s + sstr(self.args[i])
            if isinstance(self.args[i], (Add, Pow, Mul)):
                s = s + ')'
            if i != length - 1:
                s = s + 'x'
        return s

    def _pretty(self, printer, *args):

        if (_combined_printing and
                (all([isinstance(arg, Ket) for arg in self.args]) or
                 all([isinstance(arg, Bra) for arg in self.args]))):

            length = len(self.args)
            pform = printer._print('', *args)
            for i in range(length):
                next_pform = printer._print('', *args)
                length_i = len(self.args[i].args)
                for j in range(length_i):
                    part_pform = printer._print(self.args[i].args[j], *args)
                    next_pform = prettyForm(*next_pform.right(part_pform))
                    if j != length_i - 1:
                        next_pform = prettyForm(*next_pform.right(', '))

                if len(self.args[i].args) > 1:
                    next_pform = prettyForm(
                        *next_pform.parens(left='{', right='}'))
                pform = prettyForm(*pform.right(next_pform))
                if i != length - 1:
                    pform = prettyForm(*pform.right(',' + ' '))

            pform = prettyForm(*pform.left(self.args[0].lbracket))
            pform = prettyForm(*pform.right(self.args[0].rbracket))
            return pform

        length = len(self.args)
        pform = printer._print('', *args)
        for i in range(length):
            next_pform = printer._print(self.args[i], *args)
            if isinstance(self.args[i], (Add, Mul)):
                next_pform = prettyForm(
                    *next_pform.parens(left='(', right=')')
                )
            pform = prettyForm(*pform.right(next_pform))
            if i != length - 1:
                if printer._use_unicode:
                    pform = prettyForm(*pform.right(u'\N{N-ARY CIRCLED TIMES OPERATOR}' + u' '))
                else:
                    pform = prettyForm(*pform.right('x' + ' '))
        return pform

    def _latex(self, printer, *args):

        if (_combined_printing and
                (all([isinstance(arg, Ket) for arg in self.args]) or
                 all([isinstance(arg, Bra) for arg in self.args]))):

            def _label_wrap(label, nlabels):
                return label if nlabels == 1 else r"\left\{%s\right\}" % label

            s = r", ".join([_label_wrap(arg._print_label_latex(printer, *args),
                                        len(arg.args)) for arg in self.args])

            return r"{%s%s%s}" % (self.args[0].lbracket_latex, s,
                                  self.args[0].rbracket_latex)

        length = len(self.args)
        s = ''
        for i in range(length):
            if isinstance(self.args[i], (Add, Mul)):
                s = s + '\\left('
            # The extra {} brackets are needed to get matplotlib's latex
            # rendered to render this properly.
            s = s + '{' + printer._print(self.args[i], *args) + '}'
            if isinstance(self.args[i], (Add, Mul)):
                s = s + '\\right)'
            if i != length - 1:
                s = s + '\\otimes '
        return s

    def doit(self, **hints):
        return TensorProduct(*[v10.doit(**hints) for v10 in self.args])

    def _eval_expand_tensorproduct(self, **hints):
        """Distribute TensorProducts across addition."""
        v11 = self.args
        v12 = []
        v13 = False
        for i in range(len(v11)):
            if isinstance(v11[i], Add):
                for v14 in v11[i].args:
                    v15 = TensorProduct(*v11[:i] + (v14,) + v11[i + 1:])
                    if isinstance(v15, TensorProduct):
                        v15 = v15._eval_expand_tensorproduct()
                    v12.append(v15)
                break

        if not v12:
            v16 = self
        else:
            v16 = Add(*v12)
        return v16

    def _eval_trace(self, **kwargs):
        v17 = kwargs.get('indices', None)
        v18 = tensor_product_simp(self)

        if not v17 is None and not len(v17) == 0:
            v19 = Mul(*[Tr(v21).doit() if v20 in v17 else v21
                         for v20, v21 in enumerate(v18.args)])
        else:
            v19 = Mul(*[Tr(v22).doit() for v22 in v18.args])
        return v19


def tensor_product_simp_Mul(e):
    """Simplify a Mul with TensorProducts.

    Current the main use of this is to simplify a ``Mul`` of ``TensorProduct``s
    to a ``TensorProduct`` of ``Muls``. It currently only works for relatively
    simple cases where the initial ``Mul`` only has scalars and raw
    ``TensorProduct``s, not ``Add``, ``Pow``, ``Commutator``s of
    ``TensorProduct``s.

    Parameters
    ==========

    e : Expr
        A ``Mul`` of ``TensorProduct``s to be simplified.

    Returns
    =======

    e : Expr
        A ``TensorProduct`` of ``Mul``s.

    Examples
    ========

    This is an example of the type of simplification that this function
    performs::

        >>> from sympy.physics.quantum.tensorproduct import \
                    tensor_product_simp_Mul, TensorProduct
        >>> from sympy import Symbol
        >>> A = Symbol('A',commutative=False)
        >>> B = Symbol('B',commutative=False)
        >>> C = Symbol('C',commutative=False)
        >>> D = Symbol('D',commutative=False)
        >>> e = TensorProduct(A,B)*TensorProduct(C,D)
        >>> e
        AxB*CxD
        >>> tensor_product_simp_Mul(e)
        (A*C)x(B*D)

    """
    # TODO: This won't work with Muls that have other composites of
    # TensorProducts, like an Add, Commutator, etc.
    # TODO: This only works for the equivalent of single Qbit gates.
    if not isinstance(e, Mul):
        v23 = e
    else:
        v24, v25 = e.args_cnc()
        v26 = len(v25)
        if v26 == 0:
            v23 = e
        else:
            if v26 == 1:
                if isinstance(v25[0], Pow):
                    v23 = Mul(*v24) * tensor_product_simp_Pow(v25[0])
                else:
                    v23 = e
            else:
                if e.has(TensorProduct):
                    v27 = v25[0]
                    if not isinstance(v27, TensorProduct):
                        if not isinstance(v27, Pow):
                            raise TypeError('TensorProduct expected, got: %r' % v27)
                        else:
                            if isinstance(v27.base, TensorProduct):
                                v27 = tensor_product_simp_Pow(v27)
                    v28 = len(v27.args)
                    v29 = list(v27.args)
                    for v30 in v25[1:]:
                        # TODO: check the hilbert spaces of next and current here.
                        if not isinstance(v30, TensorProduct):
                            if not isinstance(v30, Pow):
                                raise TypeError('TensorProduct expected, got: %r' % v30)
                            else:
                                if not isinstance(v30.base, TensorProduct):
                                    raise TypeError('TensorProduct expected, got: %r' % v30)
                                else:
                                    v31 = tensor_product_simp_Pow(v30)
                                    for i in range(len(v29)):
                                        v29[i] = v29[i] * v31.args[i]
                        else:
                            if v28 != len(v30.args):
                                raise QuantumError(
                                    'TensorProducts of different lengths: %r and %r' %
                                    (v27, v30)
                                )
                            else:
                                for i in range(len(v29)):
                                    v29[i] = v29[i] * v30.args[i]
                        v27 = v30
                    v23 = Mul(*v24) * TensorProduct(*v29)
                else:
                    if not e.has(Pow):
                        v23 = e
                    else:
                        v29 = [ tensor_product_simp_Pow(v32) for v32 in v25 ]
                        v23 = tensor_product_simp_Mul(Mul(*v24) * TensorProduct(*v29))
    return v23

def tensor_product_simp_Pow(e):
    """Evaluates ``Pow`` expressions whose base is ``TensorProduct``"""
    if not isinstance(e, Pow):
        return e

    if isinstance(e.base, TensorProduct):
        return TensorProduct(*[ b**e.exp for b in e.base.args])
    else:
        return e

def tensor_product_simp(e, **hints):
    """Try to simplify and combine TensorProducts.

    In general this will try to pull expressions inside of ``TensorProducts``.
    It currently only works for relatively simple cases where the products have
    only scalars, raw ``TensorProducts``, not ``Add``, ``Pow``, ``Commutators``
    of ``TensorProducts``. It is best to see what it does by showing examples.

    Examples
    ========

    >>> from sympy.physics.quantum import tensor_product_simp
    >>> from sympy.physics.quantum import TensorProduct
    >>> from sympy import Symbol
    >>> A = Symbol('A',commutative=False)
    >>> B = Symbol('B',commutative=False)
    >>> C = Symbol('C',commutative=False)
    >>> D = Symbol('D',commutative=False)

    First see what happens to products of tensor products:

    >>> e = TensorProduct(A,B)*TensorProduct(C,D)
    >>> e
    AxB*CxD
    >>> tensor_product_simp(e)
    (A*C)x(B*D)

    This is the core logic of this function, and it works inside, powers, sums,
    commutators and anticommutators as well:

    >>> tensor_product_simp(e**2)
    (A*C)x(B*D)**2

    """
    if isinstance(e, Add):
        v33 = Add(*[tensor_product_simp(v34) for v34 in e.args])
    else:
        if isinstance(e, Pow):
            if not isinstance(e.base, TensorProduct):
                v33 = tensor_product_simp(e.base) ** e.exp
            else:
                if not isinstance(e, Pow):
                    v33 = e
                else:
                    if not isinstance(e.base, TensorProduct):
                        v33 = e
                    else:
                        v33 = TensorProduct(*[ v35**e.exp for v35 in e.base.args])
        else:
            if isinstance(e, Mul):
                v33 = tensor_product_simp_Mul(e)
            else:
                if isinstance(e, Commutator):
                    v33 = Commutator(*[tensor_product_simp(v36) for v36 in e.args])
                else:
                    if not isinstance(e, AntiCommutator):
                        v33 = e
                    else:
                        v33 = AntiCommutator(*[tensor_product_simp(v37) for v37 in e.args])
    return v33

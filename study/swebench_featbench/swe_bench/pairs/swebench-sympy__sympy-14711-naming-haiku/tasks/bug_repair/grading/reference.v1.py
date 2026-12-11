from sympy.core.backend import (S, sympify, expand, sqrt, Add, zeros,
    ImmutableMatrix as Matrix)
from sympy import trigsimp
from sympy.core.compatibility import unicode
from sympy.utilities.misc import filldedent

__all__ = ['Vector']


class Vector(object):
    """The class used to define vectors.

    It along with ReferenceFrame are the building blocks of describing a
    classical mechanics system in PyDy and sympy.physics.vector.

    Attributes
    ==========

    simp : Boolean
        Let certain methods use trigsimp on their outputs

    """

    simp = False

    def __init__(self, inlist):
        """This is the constructor for the Vector class.  You shouldn't be
        calling this, it should only be used by other functions. You should be
        treating Vectors like you would with if you were doing the math by
        hand, and getting the first 3 from the standard basis vectors from a
        ReferenceFrame.

        The only exception is to create a zero vector:
        zv = Vector(0)

        """

        self.args = []
        if inlist == 0:
            inlist = []
        if isinstance(inlist, dict):
            data = inlist
        else:
            data = {}
            for item in inlist:
                if item[1] in data:
                    data[item[1]] += item[0]
                else:
                    data[item[1]] = item[0]

        for x, val in data.items():
            if val != Matrix([0, 0, 0]):
                self.args.append((val, x))

    def __hash__(self):
        return hash(tuple(self.args))

    def __add__(self, other):
        """The add operator for Vector. """
        if other == 0:
            return self
        other = _check_vector(other)
        return Vector(self.args + other.args)

    def __and__(self, other):
        """Dot product of two vectors.

        Returns a scalar, the dot product of the two Vectors

        Parameters
        ==========

        other : Vector
            The Vector which we are dotting with

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame, dot
        >>> from sympy import symbols
        >>> q1 = symbols('q1')
        >>> N = ReferenceFrame('N')
        >>> dot(N.x, N.x)
        1
        >>> dot(N.x, N.y)
        0
        >>> A = N.orientnew('A', 'Axis', [q1, N.x])
        >>> dot(N.y, A.y)
        cos(q1)

        """

        from sympy.physics.vector.dyadic import Dyadic
        if isinstance(other, Dyadic):
            return NotImplemented
        other = _check_vector(other)
        res = S(0)
        for n, t1 in enumerate(self.args):
            for m, t2 in enumerate(other.args):
                res += ((t2[0].T)
                        * (t2[1].dcm(t1[1]))
                        * (t1[0]))[0]
        if Vector.simp:
            return trigsimp(sympify(res), recursive=True)
        else:
            return sympify(res)

    def __div__(self, other):
        """This uses mul and inputs self and 1 divided by other. """
        return self.__mul__(sympify(1) / other)

    __truediv__ = __div__

    def __eq__(self, other):
        """Tests for equality.

        It is very import to note that this is only as good as the SymPy
        equality test; False does not always mean they are not equivalent
        Vectors.
        If other is 0, and self is empty, returns True.
        If other is 0 and self is not empty, returns False.
        If none of the above, only accepts other as a Vector.

        """

        if other == 0:
            other = Vector(0)
        try:
            other = _check_vector(other)
        except TypeError:
            return False
        if (self.args == []) and (other.args == []):
            return True
        elif (self.args == []) or (other.args == []):
            return False

        k = self.args[0][1]
        for c in k:
            if expand((self - other) & c) != 0:
                return False
        return True

    def __mul__(self, other):
        """Multiplies the Vector by a sympifyable expression.

        Parameters
        ==========

        other : Sympifyable
            The scalar to multiply this Vector with

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame
        >>> from sympy import Symbol
        >>> N = ReferenceFrame('N')
        >>> b = Symbol('b')
        >>> V = 10 * b * N.x
        >>> print(V)
        10*b*N.x

        """

        lst = [x for x in self.args]
        for n, item in enumerate(lst):
            lst[n] = (sympify(other) * lst[n][0], lst[n][1])
        return Vector(lst)

    def __ne__(self, other):
        return not self == other

    def __neg__(self):
        return self * -1

    def __or__(self, other):
        """Outer product between two Vectors.

        A rank increasing operation, which returns a Dyadic from two Vectors

        Parameters
        ==========

        other : Vector
            The Vector to take the outer product with

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame, outer
        >>> N = ReferenceFrame('N')
        >>> outer(N.x, N.x)
        (N.x|N.x)

        """

        from sympy.physics.vector.dyadic import Dyadic
        other = _check_vector(other)
        r = Dyadic(0)
        for n, t1 in enumerate(self.args):
            for m, t2 in enumerate(other.args):
                # it looks this way because if we are in the same frame and
                # use the enumerate function on the same frame in a nested
                # fashion, then bad things happen
                r += Dyadic([(t1[0][0] * t2[0][0], t1[1].x, t2[1].x)])
                r += Dyadic([(t1[0][0] * t2[0][1], t1[1].x, t2[1].y)])
                r += Dyadic([(t1[0][0] * t2[0][2], t1[1].x, t2[1].z)])
                r += Dyadic([(t1[0][1] * t2[0][0], t1[1].y, t2[1].x)])
                r += Dyadic([(t1[0][1] * t2[0][1], t1[1].y, t2[1].y)])
                r += Dyadic([(t1[0][1] * t2[0][2], t1[1].y, t2[1].z)])
                r += Dyadic([(t1[0][2] * t2[0][0], t1[1].z, t2[1].x)])
                r += Dyadic([(t1[0][2] * t2[0][1], t1[1].z, t2[1].y)])
                r += Dyadic([(t1[0][2] * t2[0][2], t1[1].z, t2[1].z)])
        return r

    def _latex(self, printer=None):
        """Latex Printing method. """

        from sympy.physics.vector.printing import VectorLatexPrinter

        lst = self.args  # just to shorten things
        if len(lst) == 0:
            return str(0)
        buf = []  # output list, to be concatenated to a string
        for n, x in enumerate(lst):
            for m in 0, 1, 2:
                # if the coef of the basis vector is 1, we skip the 1
                if lst[n][0][m] == 1:
                    buf.append(' + ' + lst[n][1].latex_vecs[m])
                # if the coef of the basis vector is -1, we skip the 1
                elif lst[n][0][m] == -1:
                    buf.append(' - ' + lst[n][1].latex_vecs[m])
                elif lst[n][0][m] != 0:
                    # If the coefficient of the basis vector is not 1 or -1;
                    # also, we might wrap it in parentheses, for readability.
                    s = VectorLatexPrinter().doprint(lst[n][0][m])
                    if isinstance(lst[n][0][m], Add):
                        s = "(%s)" % s
                    if s[0] == '-':
                        s = s[1:]
                        t = ' - '
                    else:
                        t = ' + '
                    buf.append(t + s + lst[n][1].latex_vecs[m])
        res = ''.join(buf)
        if res.startswith(' + '):
            res = res[3:]
        elif res.startswith(' '):
            res = res[1:]
        return res

    def _pretty(self, printer=None):
        """Pretty Printing method. """
        from sympy.physics.vector.printing import VectorPrettyPrinter
        from sympy.printing.pretty.stringpict import prettyForm
        obj = self

        class Fake(object):

            def render(self, *args, **kwargs):
                lst = obj.args  # just to shorten things
                if len(lst) == 0:
                    return unicode(0)
                opts = printer._settings if printer else {}
                pr = printer if printer else VectorPrettyPrinter(opts)
                buf = []  # output list, to be concatenated to a string
                for n, x in enumerate(lst):
                    for m in 0, 1, 2:
                        # if the coef of the basis vector is 1, we skip the 1
                        if lst[n][0][m] == 1:
                            q = pr._print(lst[n][1].pretty_vecs[m])
                        # if the coef of the basis vector is -1, we skip the 1
                        elif lst[n][0][m] == -1:
                            q = pr._print(lst[n][1].pretty_vecs[m])
                            q= prettyForm(*q.left(" - "))
                            t = prettyForm.NEG
                            q = prettyForm(binding=t, *q)
                        elif lst[n][0][m] != 0:
                            # If the basis vector coeff is not 1 or -1,
                            # we might wrap it in parentheses, for readability.
                            if isinstance(lst[n][0][m], Add):
                                q = pr._print(
                                    lst[n][0][m]).parens()
                            else:
                                q = pr._print(
                                    lst[n][0][m])
                            q = prettyForm(*q.right(" ",
                                                lst[n][1].pretty_vecs[m]))
                        else:
                            continue
                        buf.append(q)

                q = prettyForm.__add__(*buf)
                kwargs["wrap_line"] = kwargs.get("wrap_line")
                kwargs["num_columns"] = kwargs.get("num_columns")
                res = q.render(*args, **kwargs)
                w = [y.rstrip() for y in res.split("\n")]
                return "\n".join(w)

        return Fake()

    def __ror__(self, other):
        """Outer product between two Vectors.

        A rank increasing operation, which returns a Dyadic from two Vectors

        Parameters
        ==========

        other : Vector
            The Vector to take the outer product with

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame, outer
        >>> N = ReferenceFrame('N')
        >>> outer(N.x, N.x)
        (N.x|N.x)

        """

        from sympy.physics.vector.dyadic import Dyadic
        other = _check_vector(other)
        r = Dyadic(0)
        for n, t1 in enumerate(other.args):
            for m, t2 in enumerate(self.args):
                # it looks this way because if we are in the same frame and
                # use the enumerate function on the same frame in a nested
                # fashion, then bad things happen
                r += Dyadic([(t1[0][0] * t2[0][0], t1[1].x, t2[1].x)])
                r += Dyadic([(t1[0][0] * t2[0][1], t1[1].x, t2[1].y)])
                r += Dyadic([(t1[0][0] * t2[0][2], t1[1].x, t2[1].z)])
                r += Dyadic([(t1[0][1] * t2[0][0], t1[1].y, t2[1].x)])
                r += Dyadic([(t1[0][1] * t2[0][1], t1[1].y, t2[1].y)])
                r += Dyadic([(t1[0][1] * t2[0][2], t1[1].y, t2[1].z)])
                r += Dyadic([(t1[0][2] * t2[0][0], t1[1].z, t2[1].x)])
                r += Dyadic([(t1[0][2] * t2[0][1], t1[1].z, t2[1].y)])
                r += Dyadic([(t1[0][2] * t2[0][2], t1[1].z, t2[1].z)])
        return r

    def __rsub__(self, other):
        return (-1 * self) + other

    def __str__(self, printer=None, order=True):
        """Printing method. """
        from sympy.physics.vector.printing import VectorStrPrinter

        if not order or len(self.args) == 1:
            lst = list(self.args)
        elif len(self.args) == 0:
            return str(0)
        else:
            p = {y[1]: y[0] for y in self.args}
            ks = sorted(p.keys(), key=lambda z: z.index)
            lst = []
            for k in ks:
                lst.append((p[k], k))
        buf = []  # output list, to be concatenated to a string
        for n, x in enumerate(lst):
            for m in 0, 1, 2:
                # if the coef of the basis vector is 1, we skip the 1
                if lst[n][0][m] == 1:
                    buf.append(' + ' + lst[n][1].str_vecs[m])
                # if the coef of the basis vector is -1, we skip the 1
                elif lst[n][0][m] == -1:
                    buf.append(' - ' + lst[n][1].str_vecs[m])
                elif lst[n][0][m] != 0:
                    # If the coefficient of the basis vector is not 1 or -1;
                    # also, we might wrap it in parentheses, for readability.
                    s = VectorStrPrinter().doprint(lst[n][0][m])
                    if isinstance(lst[n][0][m], Add):
                        s = "(%s)" % s
                    if s[0] == '-':
                        s = s[1:]
                        t = ' - '
                    else:
                        t = ' + '
                    buf.append(t + s + '*' + lst[n][1].str_vecs[m])
        res = ''.join(buf)
        if res.startswith(' + '):
            res = res[3:]
        elif res.startswith(' '):
            res = res[1:]
        return res

    def __sub__(self, other):
        """The subraction operator. """
        return self.__add__(other * -1)

    def __xor__(self, other):
        """The cross product operator for two Vectors.

        Returns a Vector, expressed in the same ReferenceFrames as self.

        Parameters
        ==========

        other : Vector
            The Vector which we are crossing with

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame, Vector
        >>> from sympy import symbols
        >>> q1 = symbols('q1')
        >>> N = ReferenceFrame('N')
        >>> N.x ^ N.y
        N.z
        >>> A = N.orientnew('A', 'Axis', [q1, N.x])
        >>> A.x ^ N.y
        N.z
        >>> N.y ^ A.x
        - sin(q1)*A.y - cos(q1)*A.z

        """

        from sympy.physics.vector.dyadic import Dyadic
        if isinstance(other, Dyadic):
            return NotImplemented
        other = _check_vector(other)
        if other.args == []:
            return Vector(0)

        def _det(mat):
            """This is needed as a little method for to find the determinant
            of a list in python; needs to work for a 3x3 list.
            SymPy's Matrix won't take in Vector, so need a custom function.
            You shouldn't be calling this.

            """

            return (mat[0][0] * (mat[1][1] * mat[2][2] - mat[1][2] * mat[2][1])
                    + mat[0][1] * (mat[1][2] * mat[2][0] - mat[1][0] *
                    mat[2][2]) + mat[0][2] * (mat[1][0] * mat[2][1] -
                    mat[1][1] * mat[2][0]))

        res = []
        lst = other.args  # For brevity
        for n, x in enumerate(lst):
            t1 = x[1].x
            t2 = x[1].y
            t3 = x[1].z
            d = ([[t1, t2, t3], [self & t1, self & t2,
                self & t3], [Vector([lst[n]]) & t1,
                Vector([lst[n]]) & t2, Vector([lst[n]]) & t3]])
            res += _det(d).args
        return Vector(res)

    _sympystr = __str__
    _sympyrepr = _sympystr
    __repr__ = __str__
    __radd__ = __add__
    __rand__ = __and__
    __rmul__ = __mul__

    def separate(self):
        """
        The constituents of this vector in different reference frames,
        as per its definition.

        Returns a dict mapping each ReferenceFrame to the corresponding
        constituent Vector.

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame
        >>> R1 = ReferenceFrame('R1')
        >>> R2 = ReferenceFrame('R2')
        >>> v = R1.x + R2.x
        >>> v.separate() == {R1: R1.x, R2: R2.x}
        True

        """

        res = {}
        for t in self.args:
            res[t[1]] = Vector([t])
        return res

    def dot(self, other):
        return self & other
    dot.__doc__ = __and__.__doc__

    def cross(self, other):
        return self ^ other
    cross.__doc__ = __xor__.__doc__

    def outer(self, other):
        return self | other
    outer.__doc__ = __or__.__doc__

    def diff(self, var, frame, var_in_dcm=True):
        """Returns the partial derivative of the vector with respect to a
        variable in the provided reference frame.

        Parameters
        ==========
        var : Symbol
            What the partial derivative is taken with respect to.
        frame : ReferenceFrame
            The reference frame that the partial derivative is taken in.
        var_in_dcm : boolean
            If true, the differentiation algorithm assumes that the variable
            may be present in any of the direction cosine matrices that relate
            the frame to the frames of any component of the vector. But if it
            is known that the variable is not present in the direction cosine
            matrices, false can be set to skip full reexpression in the desired
            frame.

        Examples
        ========

        >>> from sympy import Symbol
        >>> from sympy.physics.vector import dynamicsymbols, ReferenceFrame
        >>> from sympy.physics.vector import Vector
        >>> Vector.simp = True
        >>> t = Symbol('t')
        >>> q1 = dynamicsymbols('q1')
        >>> N = ReferenceFrame('N')
        >>> A = N.orientnew('A', 'Axis', [q1, N.y])
        >>> A.x.diff(t, N)
        - q1'*A.z
        >>> B = ReferenceFrame('B')
        >>> u1, u2 = dynamicsymbols('u1, u2')
        >>> v = u1 * A.x + u2 * B.y
        >>> v.diff(u2, N, var_in_dcm=False)
        B.y

        """

        from sympy.physics.vector.frame import _check_frame

        var = sympify(var)
        _check_frame(frame)

        lst = []

        for t in self.args:
            x = t[0]
            y = t[1]
            if y == frame:
                lst += [(x.diff(var), frame)]
            else:
                # If the direction cosine matrix relating the component frame
                # with the derivative frame does not contain the variable.
                if not var_in_dcm or (frame.dcm(y).diff(var) ==
                                      zeros(3, 3)):
                    lst += [(x.diff(var),
                                        y)]
                else:  # else express in the frame
                    r = Vector([t]).express(frame)
                    d = r.args[0][0].diff(var)
                    lst += Vector([(d, frame)]).express(y).args

        return Vector(lst)

    def express(self, otherframe, variables=False):
        """
        Returns a Vector equivalent to this one, expressed in otherframe.
        Uses the global express method.

        Parameters
        ==========

        otherframe : ReferenceFrame
            The frame for this Vector to be described in

        variables : boolean
            If True, the coordinate symbols(if present) in this Vector
            are re-expressed in terms otherframe

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame, Vector, dynamicsymbols
        >>> q1 = dynamicsymbols('q1')
        >>> N = ReferenceFrame('N')
        >>> A = N.orientnew('A', 'Axis', [q1, N.y])
        >>> A.x.express(N)
        cos(q1)*N.x - sin(q1)*N.z

        """
        from sympy.physics.vector import express
        return express(self, otherframe, variables=variables)

    def to_matrix(self, reference_frame):
        """Returns the matrix form of the vector with respect to the given
        frame.

        Parameters
        ----------
        reference_frame : ReferenceFrame
            The reference frame that the rows of the matrix correspond to.

        Returns
        -------
        matrix : ImmutableMatrix, shape(3,1)
            The matrix that gives the 1D vector.

        Examples
        ========

        >>> from sympy import symbols
        >>> from sympy.physics.vector import ReferenceFrame
        >>> from sympy.physics.mechanics.functions import inertia
        >>> a, b, c = symbols('a, b, c')
        >>> N = ReferenceFrame('N')
        >>> vector = a * N.x + b * N.y + c * N.z
        >>> vector.to_matrix(N)
        Matrix([
        [a],
        [b],
        [c]])
        >>> beta = symbols('beta')
        >>> A = N.orientnew('A', 'Axis', (beta, N.x))
        >>> vector.to_matrix(A)
        Matrix([
        [                         a],
        [ b*cos(beta) + c*sin(beta)],
        [-b*sin(beta) + c*cos(beta)]])

        """

        return Matrix([self.dot(x) for x in
                       reference_frame]).reshape(3, 1)

    def doit(self, **hints):
        """Calls .doit() on each term in the Vector"""
        d = {}
        for v in self.args:
            d[v[1]] = v[0].applyfunc(lambda x: x.doit(**hints))
        return Vector(d)

    def dt(self, otherframe):
        """
        Returns a Vector which is the time derivative of
        the self Vector, taken in frame otherframe.

        Calls the global time_derivative method

        Parameters
        ==========

        otherframe : ReferenceFrame
            The frame to calculate the time derivative in

        """
        from sympy.physics.vector import time_derivative
        return time_derivative(self, otherframe)

    def simplify(self):
        """Returns a simplified Vector."""
        p = {}
        for t in self.args:
            p[t[1]] = t[0].simplify()
        return Vector(p)

    def subs(self, *args, **kwargs):
        """Substitution on the Vector.

        Examples
        ========

        >>> from sympy.physics.vector import ReferenceFrame
        >>> from sympy import Symbol
        >>> N = ReferenceFrame('N')
        >>> s = Symbol('s')
        >>> a = N.x * s
        >>> a.subs({s: 2})
        2*N.x

        """

        q = {}
        for t in self.args:
            q[t[1]] = t[0].subs(*args, **kwargs)
        return Vector(q)

    def magnitude(self):
        """Returns the magnitude (Euclidean norm) of self."""
        return sqrt(self & self)

    def normalize(self):
        """Returns a Vector of magnitude 1, codirectional with self."""
        return Vector(self.args + []) / self.magnitude()

    def applyfunc(self, f):
        """Apply a function to each component of a vector."""
        if not callable(f):
            raise TypeError("`f` must be callable.")

        w = {}
        for t in self.args:
            w[t[1]] = t[0].applyfunc(f)
        return Vector(w)

    def free_symbols(self, reference_frame):
        """
        Returns the free symbols in the measure numbers of the vector
        expressed in the given reference frame.

        Parameter
        =========

        reference_frame : ReferenceFrame
            The frame with respect to which the free symbols of the
            given vector is to be determined.

        """

        return self.to_matrix(reference_frame).free_symbols


class VectorTypeError(TypeError):

    def __init__(self, other, want):
        msg = filldedent("Expected an instance of %s, but received object "
                         "'%s' of %s." % (type(want), other, type(other)))
        super(VectorTypeError, self).__init__(msg)


def _check_vector(other):
    if not isinstance(other, Vector):
        raise TypeError('A Vector must be supplied')
    return other

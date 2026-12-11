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
            d = inlist
        else:
            d = {}
            for v3 in inlist:
                if v3[1] in d:
                    d[v3[1]] += v3[0]
                else:
                    d[v3[1]] = v3[0]

        for k, v in d.items():
            if v != Matrix([0, 0, 0]):
                self.args.append((v, k))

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
        v4 = S(0)
        for i, v1 in enumerate(self.args):
            for j, v2 in enumerate(other.args):
                v4 += ((v2[0].T)
                        * (v2[1].dcm(v1[1]))
                        * (v1[0]))[0]
        if Vector.simp:
            return trigsimp(sympify(v4), recursive=True)
        else:
            return sympify(v4)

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

        v5 = self.args[0][1]
        for v in v5:
            if expand((self - other) & v) != 0:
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

        v6 = [v for v in self.args]
        for i, v in enumerate(v6):
            v6[i] = (sympify(other) * v6[i][0], v6[i][1])
        return Vector(v6)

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
        v7 = Dyadic(0)
        for i, v in enumerate(self.args):
            for v8, v2 in enumerate(other.args):
                # it looks this way because if we are in the same frame and
                # use the enumerate function on the same frame in a nested
                # fashion, then bad things happen
                v7 += Dyadic([(v[0][0] * v2[0][0], v[1].x, v2[1].x)])
                v7 += Dyadic([(v[0][0] * v2[0][1], v[1].x, v2[1].y)])
                v7 += Dyadic([(v[0][0] * v2[0][2], v[1].x, v2[1].z)])
                v7 += Dyadic([(v[0][1] * v2[0][0], v[1].y, v2[1].x)])
                v7 += Dyadic([(v[0][1] * v2[0][1], v[1].y, v2[1].y)])
                v7 += Dyadic([(v[0][1] * v2[0][2], v[1].y, v2[1].z)])
                v7 += Dyadic([(v[0][2] * v2[0][0], v[1].z, v2[1].x)])
                v7 += Dyadic([(v[0][2] * v2[0][1], v[1].z, v2[1].y)])
                v7 += Dyadic([(v[0][2] * v2[0][2], v[1].z, v2[1].z)])
        return v7

    def _latex(self, printer=None):
        """Latex Printing method. """

        from sympy.physics.vector.printing import VectorLatexPrinter

        v9 = self.args  # just to shorten things
        if len(v9) == 0:
            return str(0)
        v10 = []  # output list, to be concatenated to a string
        for i, v in enumerate(v9):
            for j in 0, 1, 2:
                # if the coef of the basis vector is 1, we skip the 1
                if v9[i][0][j] == 1:
                    v10.append(' + ' + v9[i][1].latex_vecs[j])
                # if the coef of the basis vector is -1, we skip the 1
                elif v9[i][0][j] == -1:
                    v10.append(' - ' + v9[i][1].latex_vecs[j])
                elif v9[i][0][j] != 0:
                    # If the coefficient of the basis vector is not 1 or -1;
                    # also, we might wrap it in parentheses, for readability.
                    v11 = VectorLatexPrinter().doprint(v9[i][0][j])
                    if isinstance(v9[i][0][j], Add):
                        v11 = "(%s)" % v11
                    if v11[0] == '-':
                        v11 = v11[1:]
                        v12 = ' - '
                    else:
                        v12 = ' + '
                    v10.append(v12 + v11 + v9[i][1].latex_vecs[j])
        v13 = ''.join(v10)
        if v13.startswith(' + '):
            v13 = v13[3:]
        elif v13.startswith(' '):
            v13 = v13[1:]
        return v13

    def _pretty(self, printer=None):
        """Pretty Printing method. """
        from sympy.physics.vector.printing import VectorPrettyPrinter
        from sympy.printing.pretty.stringpict import prettyForm
        e = self

        class Fake(object):

            def render(self, *args, **kwargs):
                v14 = e.args  # just to shorten things
                if len(v14) == 0:
                    return unicode(0)
                v15 = printer._settings if printer else {}
                v16 = printer if printer else VectorPrettyPrinter(v15)
                v17 = []  # output list, to be concatenated to a string
                for i, v in enumerate(v14):
                    for j in 0, 1, 2:
                        # if the coef of the basis vector is 1, we skip the 1
                        if v14[i][0][j] == 1:
                            v18 = v16._print(v14[i][1].pretty_vecs[j])
                        # if the coef of the basis vector is -1, we skip the 1
                        elif v14[i][0][j] == -1:
                            v18 = v16._print(v14[i][1].pretty_vecs[j])
                            v18= prettyForm(*v18.left(" - "))
                            v19 = prettyForm.NEG
                            v18 = prettyForm(binding=v19, *v18)
                        elif v14[i][0][j] != 0:
                            # If the basis vector coeff is not 1 or -1,
                            # we might wrap it in parentheses, for readability.
                            if isinstance(v14[i][0][j], Add):
                                v18 = v16._print(
                                    v14[i][0][j]).parens()
                            else:
                                v18 = v16._print(
                                    v14[i][0][j])
                            v18 = prettyForm(*v18.right(" ",
                                                v14[i][1].pretty_vecs[j]))
                        else:
                            continue
                        v17.append(v18)

                v18 = prettyForm.__add__(*v17)
                kwargs["wrap_line"] = kwargs.get("wrap_line")
                kwargs["num_columns"] = kwargs.get("num_columns")
                v20 = v18.render(*args, **kwargs)
                v21 = [v22.rstrip() for v22 in v20.split("\n")]
                return "\n".join(v21)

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
        v23 = Dyadic(0)
        for i, v in enumerate(other.args):
            for v24, v2 in enumerate(self.args):
                # it looks this way because if we are in the same frame and
                # use the enumerate function on the same frame in a nested
                # fashion, then bad things happen
                v23 += Dyadic([(v[0][0] * v2[0][0], v[1].x, v2[1].x)])
                v23 += Dyadic([(v[0][0] * v2[0][1], v[1].x, v2[1].y)])
                v23 += Dyadic([(v[0][0] * v2[0][2], v[1].x, v2[1].z)])
                v23 += Dyadic([(v[0][1] * v2[0][0], v[1].y, v2[1].x)])
                v23 += Dyadic([(v[0][1] * v2[0][1], v[1].y, v2[1].y)])
                v23 += Dyadic([(v[0][1] * v2[0][2], v[1].y, v2[1].z)])
                v23 += Dyadic([(v[0][2] * v2[0][0], v[1].z, v2[1].x)])
                v23 += Dyadic([(v[0][2] * v2[0][1], v[1].z, v2[1].y)])
                v23 += Dyadic([(v[0][2] * v2[0][2], v[1].z, v2[1].z)])
        return v23

    def __rsub__(self, other):
        return (-1 * self) + other

    def __str__(self, printer=None, order=True):
        """Printing method. """
        from sympy.physics.vector.printing import VectorStrPrinter

        if not order or len(self.args) == 1:
            v25 = list(self.args)
        elif len(self.args) == 0:
            return str(0)
        else:
            d = {v[1]: v[0] for v in self.args}
            v26 = sorted(d.keys(), key=lambda x: x.index)
            v25 = []
            for v27 in v26:
                v25.append((d[v27], v27))
        v28 = []  # output list, to be concatenated to a string
        for i, v in enumerate(v25):
            for j in 0, 1, 2:
                # if the coef of the basis vector is 1, we skip the 1
                if v25[i][0][j] == 1:
                    v28.append(' + ' + v25[i][1].str_vecs[j])
                # if the coef of the basis vector is -1, we skip the 1
                elif v25[i][0][j] == -1:
                    v28.append(' - ' + v25[i][1].str_vecs[j])
                elif v25[i][0][j] != 0:
                    # If the coefficient of the basis vector is not 1 or -1;
                    # also, we might wrap it in parentheses, for readability.
                    v29 = VectorStrPrinter().doprint(v25[i][0][j])
                    if isinstance(v25[i][0][j], Add):
                        v29 = "(%s)" % v29
                    if v29[0] == '-':
                        v29 = v29[1:]
                        v30 = ' - '
                    else:
                        v30 = ' + '
                    v28.append(v30 + v29 + '*' + v25[i][1].str_vecs[j])
        v31 = ''.join(v28)
        if v31.startswith(' + '):
            v31 = v31[3:]
        elif v31.startswith(' '):
            v31 = v31[1:]
        return v31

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

        v32 = []
        v33 = other.args  # For brevity
        for i, v in enumerate(v33):
            v34 = v[1].x
            v35 = v[1].y
            v36 = v[1].z
            v37 = ([[v34, v35, v36], [self & v34, self & v35,
                self & v36], [Vector([v33[i]]) & v34,
                Vector([v33[i]]) & v35, Vector([v33[i]]) & v36]])
            v32 += _det(v37).args
        return Vector(v32)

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

        v38 = {}
        for x in self.args:
            v38[x[1]] = Vector([x])
        return v38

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

        v39 = []

        for v40 in self.args:
            v41 = v40[0]
            v42 = v40[1]
            if v42 == frame:
                v39 += [(v41.diff(var), frame)]
            else:
                # If the direction cosine matrix relating the component frame
                # with the derivative frame does not contain the variable.
                if not var_in_dcm or (frame.dcm(v42).diff(var) ==
                                      zeros(3, 3)):
                    v39 += [(v41.diff(var),
                                        v42)]
                else:  # else express in the frame
                    v43 = Vector([v40]).express(frame)
                    v44 = v43.args[0][0].diff(var)
                    v39 += Vector([(v44, frame)]).express(v42).args

        return Vector(v39)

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

        return Matrix([self.dot(v45) for v45 in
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
        d = {}
        for v in self.args:
            d[v[1]] = v[0].simplify()
        return Vector(d)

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

        d = {}
        for v in self.args:
            d[v[1]] = v[0].subs(*args, **kwargs)
        return Vector(d)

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

        d = {}
        for v in self.args:
            d[v[1]] = v[0].applyfunc(f)
        return Vector(d)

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

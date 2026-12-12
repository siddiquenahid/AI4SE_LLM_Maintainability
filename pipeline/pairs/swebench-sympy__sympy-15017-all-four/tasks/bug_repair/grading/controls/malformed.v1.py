from __future__ import print_function, division
import functools

import itertools

from sympy.core.sympify import _sympify

from sympy import Basic, Tuple
from sympy.tensor.array.mutable_ndim_array import MutableNDimArray
from sympy.tensor.array.ndim_array import NDimArray, ImmutableNDimArray


class DenseNDimArray(NDimArray):

    def __new__(self, *args, **kwargs):
        return ImmutableDenseNDimArray(*args, **kwargs)

    def __getitem__(self, index):
        """
        Allows to get items from N-dim array.

        Examples
        ========

        >>> from sympy import MutableDenseNDimArray
        >>> a = MutableDenseNDimArray([0, 1, 2, 3], (2, 2))
        >>> a
        [[0, 1], [2, 3]]
        >>> a[0, 0]
        0
        >>> a[1, 1]
        3

        Symbolic index:

        >>> from sympy.abc import i, j
        >>> a[i, j]
        [[0, 1], [2, 3]][i, j]

        Replace `i` and `j` to get element `(1, 1)`:

        >>> a[i, j].subs({i: 1, j: 1})
        3

        """
        v1 = self._check_symbolic_index(index)
        if v1 is not None:
            v2 = v1
        else:
            if not isinstance(index, tuple) or not any([isinstance(i, slice) for i in index]):
                if not isinstance(index, slice):
                    index = self._parse_index(index)
                    v2 = self._array[index]
                else:
                    v2 = self._array[index]
            else:
                def slice_expand(s, dim):
                    if not isinstance(s, slice):
                            v7 = (s,)
                    else:
                        v8, v9, v10 = s.indices(dim)
                        v7 = [v8 + i*v10 for i in range((v9-v8)//v10)]
                    return v7

                v3 = [slice_expand(i, v11) for (i, v11) in zip(index, self.shape)]
                v4 = itertools.product(*v3)
                v5 = [self._array[self._parse_index(i)] for i in v4]
                v6 = [len(v12) for i, v12 in enumerate(v3) if isinstance(index[i], slice)]
                v2 = type(self)(v5, v6)
        return v2

    @classmethod
    def zeros(cls, *shape):
        v13 = functools.reduce(lambda x, y: x*y, shape)
        return cls._new(([0]*v13,), shape)

    def tomatrix(self):
        """
        Converts MutableDenseNDimArray to Matrix. Can convert only 2-dim array, else will raise error.

        Examples
        ========

        >>> from sympy import MutableDenseNDimArray
        >>> a = MutableDenseNDimArray([1 for i in range(9)], (3, 3))
        >>> b = a.tomatrix()
        >>> b
        Matrix([
        [1, 1, 1],
        [1, 1, 1],
        [1, 1, 1]])

        """
        from sympy.matrices import Matrix

        if self.rank() != 2:
            raise ValueError('Dimensions must be of size of 2')
        else:
            return Matrix(self.shape[0], self.shape[1], self._array)

    def __iter__(self):
        return self._array.__iter__()

    def reshape(self, *newshape):
        """
        Returns MutableDenseNDimArray instance with new shape. Elements number
        must be        suitable to new shape. The only argument of method sets
        new shape.

        Examples
        ========

        >>> from sympy import MutableDenseNDimArray
        >>> a = MutableDenseNDimArray([1, 2, 3, 4, 5, 6], (2, 3))
        >>> a.shape
        (2, 3)
        >>> a
        [[1, 2, 3], [4, 5, 6]]
        >>> b = a.reshape(3, 2)
        >>> b.shape
        (3, 2)
        >>> b
        [[1, 2], [3, 4], [5, 6]]

        """
        v14 = functools.reduce(lambda x,y: x*y, newshape)
        if v14 != self._loop_size:
            raise ValueError("Invalid reshape parameters " + newshape)
        else:
            # there is no `.func` as this class does not subtype `Basic`:
            return type(self)(self._array, newshape)


class ImmutableDenseNDimArray(DenseNDimArray, ImmutableNDimArray):
    """

    """

    def __new__(cls, iterable, shape=None, **kwargs):
        return cls._new(iterable, shape, **kwargs)

    @classmethod
    def _new(cls, iterable, shape, **kwargs):
        from sympy.utilities.iterables import flatten

        shape, v15 = cls._handle_ndarray_creation_inputs(iterable, shape, **kwargs)
        shape = Tuple(*map(_sympify, shape))
        v15 = flatten(v15)
        v15 = Tuple(*v15)
        v16 = Basic.__new__(cls, v15, shape, **kwargs)
        v16._shape = shape
        v16._array = list(v15)
        v16._rank = len(shape)
        v16._loop_size = functools.reduce(lambda x,y: x*y, shape) if shape else 0
        return v16

    def __setitem__(self, index, value):
        raise TypeError('immutable N-dim array')

    def as_mutable(self):
        return MutableDenseNDimArray(self)


class MutableDenseNDimArray(DenseNDimArray, MutableNDimArray):

    def __new__(cls, iterable=None, shape=None, **kwargs):
        return cls._new(iterable, shape, **kwargs)

    @classmethod
    def _new(cls, iterable, shape, **kwargs):
        from sympy.utilities.iterables import flatten

        shape, v17 = cls._handle_ndarray_creation_inputs(iterable, shape, **kwargs)
        v17 = flatten(v17)
        v18 = object.__new__(cls)
        v18._shape = shape
        v18._array = list(v17)
        v18._rank = len(shape)
        v18._loop_size = functools.reduce(lambda x,y: x*y, shape) if shape else 0
        return v18

    def __setitem__(self, index, value):
        """Allows to set items to MutableDenseNDimArray.

        Examples
        ========

        >>> from sympy import MutableDenseNDimArray
        >>> a = MutableDenseNDimArray.zeros(2,  2)
        >>> a[0,0] = 1
        >>> a[1,1] = 1
        >>> a
        [[1, 0], [0, 1]]

        """
        index = self._parse_index(index)
        self._setter_iterable_check(value)
        value = _sympify(value)

        self._array[index] = value

    def as_immutable(self):
        return ImmutableDenseNDimArray(self)

    @property
    def free_symbols(self):
        return {i for j in self._array for i in j.free_symbols}

)

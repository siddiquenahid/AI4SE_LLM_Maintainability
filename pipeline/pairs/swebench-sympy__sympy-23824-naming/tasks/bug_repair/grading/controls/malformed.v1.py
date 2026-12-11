"""
    Module to handle gamma matrices expressed as tensor objects.

    Examples
    ========

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix as G, LorentzIndex
    >>> from sympy.tensor.tensor import tensor_indices
    >>> i = tensor_indices('i', LorentzIndex)
    >>> G(i)
    GammaMatrix(i)

    Note that there is already an instance of GammaMatrixHead in four dimensions:
    GammaMatrix, which is simply declare as

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix
    >>> from sympy.tensor.tensor import tensor_indices
    >>> i = tensor_indices('i', LorentzIndex)
    >>> GammaMatrix(i)
    GammaMatrix(i)

    To access the metric tensor

    >>> LorentzIndex.metric
    metric(LorentzIndex,LorentzIndex)

"""
from sympy.core.mul import Mul
from sympy.core.singleton import S
from sympy.matrices.dense import eye
from sympy.matrices.expressions.trace import trace
from sympy.tensor.tensor import TensorIndexType, TensorIndex,\
    TensMul, TensAdd, tensor_mul, Tensor, TensorHead, TensorSymmetry


# DiracSpinorIndex = TensorIndexType('DiracSpinorIndex', dim=4, dummy_name="S")


LorentzIndex = TensorIndexType('LorentzIndex', dim=4, dummy_name="L")


GammaMatrix = TensorHead("GammaMatrix", [LorentzIndex],
                         TensorSymmetry.no_symmetry(1), comm=None)


def extract_type_tens(expression, component):
    """
    Extract from a ``TensExpr`` all tensors with `component`.

    Returns two tensor expressions:

    * the first contains all ``Tensor`` of having `component`.
    * the second contains all remaining.


    """
    if isinstance(expression, Tensor):
        v1 = [expression]
    elif isinstance(expression, TensMul):
        v1 = expression.args
    else:
        raise ValueError('wrong type')

    # Collect all gamma matrices of the same dimension
    v2 = S.One
    v3 = S.One
    for i in v1:
        if isinstance(i, Tensor) and i.component == component:
            v2 *= i
        else:
            v3 *= i
    return v2, v3


def simplify_gamma_expression(expression):
    v4, v5 = extract_type_tens(expression, GammaMatrix)
    v6 = _simplify_single_line(v4)
    return v6 * v5


def simplify_gpgp(ex, sort=True):
    """
    simplify products ``G(i)*p(-i)*G(j)*p(-j) -> p(i)*p(-i)``

    Examples
    ========

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix as G, \
        LorentzIndex, simplify_gpgp
    >>> from sympy.tensor.tensor import tensor_indices, tensor_heads
    >>> p, q = tensor_heads('p, q', [LorentzIndex])
    >>> i0,i1,i2,i3,i4,i5 = tensor_indices('i0:6', LorentzIndex)
    >>> ps = p(i0)*G(-i0)
    >>> qs = q(i0)*G(-i0)
    >>> simplify_gpgp(ps*qs*qs)
    GammaMatrix(-L_0)*p(L_0)*q(L_1)*q(-L_1)
    """
    def _simplify_gpgp(ex):
        v7 = ex.components
        a = []
        v8 = []
        for i, v9 in enumerate(v7):
            v8.extend([i]*v9.rank)
        v10 = [(i[0], i[1], v8[i[0]], v8[i[1]]) for i in ex.dum]
        for i in range(len(v7)):
            if v7[i] != GammaMatrix:
                continue
            for v11 in v10:
                if v11[2] == i:
                    v12 = v11[3]
                elif v11[3] == i:
                    v12 = v11[2]
                else:
                    continue
                v13 = v7[v12]
                if v13.comm == 0 and v13.rank == 1:
                    a.append((i, v12))
        if not a:
            return ex
        v14 = set()
        v15 = []
        v16 = True
        v17 = S.One
        v18 = None
        while v16:
            v16 = False
            for i, v19 in enumerate(a[:-1]):
                if v19[0] in v14:
                    continue
                if v19[0] != a[i + 1][0] - 1:
                    continue
                if v7[v19[1]] != v7[a[i + 1][1]]:
                    continue
                v14.add(v19[0])
                v14.add(v19[1])
                v14.add(a[i + 1][0])
                v14.add(a[i + 1][1])
                if not v18:
                    v18 = ex.split()
                    v20 = TensorIndex('mu', LorentzIndex)
                v16 = True
                if i == 0:
                    v17 = ex.coeff
                v21 = v7[v19[1]](v20)*v7[v19[1]](-v20)
                if len(a) == 2:
                    v21 *= 4  # eye(4)
                v15.append(v21)
                break

        if v15:
            a = [x for j, x in enumerate(v18) if j not in v14]
            a.extend(v15)
            t = tensor_mul(*a)*v17
            # t = t.replace(lambda x: x.is_Matrix, lambda x: 1)
            return t
        else:
            return ex

    if sort:
        ex = ex.sorted_components()
    # this would be better off with pattern matching
    while 1:
        t = _simplify_gpgp(ex)
        if t != ex:
            ex = t
        else:
            return t


def gamma_trace(t):
    """
    trace of a single line of gamma matrices

    Examples
    ========

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix as G, \
        gamma_trace, LorentzIndex
    >>> from sympy.tensor.tensor import tensor_indices, tensor_heads
    >>> p, q = tensor_heads('p, q', [LorentzIndex])
    >>> i0,i1,i2,i3,i4,i5 = tensor_indices('i0:6', LorentzIndex)
    >>> ps = p(i0)*G(-i0)
    >>> qs = q(i0)*G(-i0)
    >>> gamma_trace(G(i0)*G(i1))
    4*metric(i0, i1)
    >>> gamma_trace(ps*ps) - 4*p(i0)*p(-i0)
    0
    >>> gamma_trace(ps*qs + ps*ps) - 4*p(i0)*p(-i0) - 4*p(i0)*q(-i0)
    0

    """
    if isinstance(t, TensAdd):
        v22 = TensAdd(*[_trace_single_line(x) for x in t.args])
        return v22
    t = _simplify_single_line(t)
    v22 = _trace_single_line(t)
    return v22


def _simplify_single_line(expression):
    """
    Simplify single-line product of gamma matrices.

    Examples
    ========

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix as G, \
        LorentzIndex, _simplify_single_line
    >>> from sympy.tensor.tensor import tensor_indices, TensorHead
    >>> p = TensorHead('p', [LorentzIndex])
    >>> i0,i1 = tensor_indices('i0:2', LorentzIndex)
    >>> _simplify_single_line(G(i0)*G(i1)*p(-i1)*G(-i0)) + 2*G(i0)*p(-i0)
    0

    """
    v23, v24 = extract_type_tens(expression, GammaMatrix)
    if v23 != 1:
        v23 = kahane_simplify(v23)
    v25 = v23*v24
    return v25


def _trace_single_line(t):
    """
    Evaluate the trace of a single gamma matrix line inside a ``TensExpr``.

    Notes
    =====

    If there are ``DiracSpinorIndex.auto_left`` and ``DiracSpinorIndex.auto_right``
    indices trace over them; otherwise traces are not implied (explain)


    Examples
    ========

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix as G, \
        LorentzIndex, _trace_single_line
    >>> from sympy.tensor.tensor import tensor_indices, TensorHead
    >>> p = TensorHead('p', [LorentzIndex])
    >>> i0,i1,i2,i3,i4,i5 = tensor_indices('i0:6', LorentzIndex)
    >>> _trace_single_line(G(i0)*G(i1))
    4*metric(i0, i1)
    >>> _trace_single_line(G(i0)*p(-i0)*G(i1)*p(-i1)) - 4*p(i0)*p(-i0)
    0

    """
    def _trace_single_line1(t):
        t = t.sorted_components()
        v26 = t.components
        v27 = len(v26)
        g = LorentzIndex.metric
        # gamma matirices are in a[i:j]
        v28 = 0
        for i in range(v27):
            if v26[i] == GammaMatrix:
                v28 = 1
                break

        for j in range(i + v28, v27):
            if v26[j] != GammaMatrix:
                break
        else:
            j = v27
        v29 = j - i
        if v29 == 0:
            v30 = t.coeff
            return t.nocoeff if v30 else t
        if v29 % 2 == 1:
            return TensMul.from_data(S.Zero, [], [], [])
        elif v29 > 4:
            # find the open matrix indices and connect them:
            a = t.split()
            v31 = a[i].get_indices()[0]
            v32 = a[i + 1].get_indices()[0]
            v33 = a[:i] + a[i + 2:]
            v34 = tensor_mul(*v33)*g(v31, v32)
            v34 = v34.contract_metric(g)
            v35 = [v34]
            v36 = 1
            for k in range(i + 2, j):
                v36 = -v36
                v32 = a[k].get_indices()[0]
                v33 = a[:i] + a[i + 1:k] + a[k + 1:]
                v37 = v36*tensor_mul(*v33)*g(v31, v32)
                v37 = v37.contract_metric(g)
                v37 = simplify_gpgp(v37, False)
                v35.append(v37)
            v38 = TensAdd(*v35)
            v38 = _trace_single_line(v38)
            return v38
        else:
            a = t.split()
            v34 = _gamma_trace1(*a[i:j])
            v39 = a[:i] + a[j:]
            v37 = tensor_mul(*v39)
            v38 = v34*v37
            if not v38:
                return v38
            v38 = v38.contract_metric(g)
            return v38

    t = t.expand()
    if isinstance(t, TensAdd):
        a = [_trace_single_line1(x)*x.coeff for x in t.args]
        return TensAdd(*a)
    elif isinstance(t, (Tensor, TensMul)):
        r = t.coeff*_trace_single_line1(t)
        return r
    else:
        return trace(t)


def _gamma_trace1(*a):
    v40 = 4  # FIXME specific for d=4
    g = LorentzIndex.metric
    if not a:
        return v40
    n = len(a)
    if n%2 == 1:
        #return TensMul.from_data(S.Zero, [], [], [])
        return S.Zero
    if n == 2:
        v41 = a[0].get_indices()[0]
        v42 = a[1].get_indices()[0]
        return v40*g(v41, v42)
    if n == 4:
        v41 = a[0].get_indices()[0]
        v42 = a[1].get_indices()[0]
        v43 = a[2].get_indices()[0]
        v44 = a[3].get_indices()[0]

        return v40*(g(v41, v42)*g(v43, v44) - \
           g(v41, v43)*g(v42, v44) + g(v41, v44)*g(v42, v43))


def kahane_simplify(expression):
    r"""
    This function cancels contracted elements in a product of four
    dimensional gamma matrices, resulting in an expression equal to the given
    one, without the contracted gamma matrices.

    Parameters
    ==========

    `expression`    the tensor expression containing the gamma matrices to simplify.

    Notes
    =====

    If spinor indices are given, the matrices must be given in
    the order given in the product.

    Algorithm
    =========

    The idea behind the algorithm is to use some well-known identities,
    i.e., for contractions enclosing an even number of `\gamma` matrices

    `\gamma^\mu \gamma_{a_1} \cdots \gamma_{a_{2N}} \gamma_\mu = 2 (\gamma_{a_{2N}} \gamma_{a_1} \cdots \gamma_{a_{2N-1}} + \gamma_{a_{2N-1}} \cdots \gamma_{a_1} \gamma_{a_{2N}} )`

    for an odd number of `\gamma` matrices

    `\gamma^\mu \gamma_{a_1} \cdots \gamma_{a_{2N+1}} \gamma_\mu = -2 \gamma_{a_{2N+1}} \gamma_{a_{2N}} \cdots \gamma_{a_{1}}`

    Instead of repeatedly applying these identities to cancel out all contracted indices,
    it is possible to recognize the links that would result from such an operation,
    the problem is thus reduced to a simple rearrangement of free gamma matrices.

    Examples
    ========

    When using, always remember that the original expression coefficient
    has to be handled separately

    >>> from sympy.physics.hep.gamma_matrices import GammaMatrix as G, LorentzIndex
    >>> from sympy.physics.hep.gamma_matrices import kahane_simplify
    >>> from sympy.tensor.tensor import tensor_indices
    >>> i0, i1, i2 = tensor_indices('i0:3', LorentzIndex)
    >>> ta = G(i0)*G(-i0)
    >>> kahane_simplify(ta)
    Matrix([
    [4, 0, 0, 0],
    [0, 4, 0, 0],
    [0, 0, 4, 0],
    [0, 0, 0, 4]])
    >>> tb = G(i0)*G(i1)*G(-i0)
    >>> kahane_simplify(tb)
    -2*GammaMatrix(i1)
    >>> t = G(i0)*G(-i0)
    >>> kahane_simplify(t)
    Matrix([
    [4, 0, 0, 0],
    [0, 4, 0, 0],
    [0, 0, 4, 0],
    [0, 0, 0, 4]])
    >>> t = G(i0)*G(-i0)
    >>> kahane_simplify(t)
    Matrix([
    [4, 0, 0, 0],
    [0, 4, 0, 0],
    [0, 0, 4, 0],
    [0, 0, 0, 4]])

    If there are no contractions, the same expression is returned

    >>> tc = G(i0)*G(i1)
    >>> kahane_simplify(tc)
    GammaMatrix(i0)*GammaMatrix(i1)

    References
    ==========

    [1] Algorithm for Reducing Contracted Products of gamma Matrices,
    Joseph Kahane, Journal of Mathematical Physics, Vol. 9, No. 10, October 1968.
    """

    if isinstance(expression, Mul):
        return expression
    if isinstance(expression, TensAdd):
        return TensAdd(*[kahane_simplify(v78) for v78 in expression.args])

    if isinstance(expression, Tensor):
        return expression

    assert isinstance(expression, TensMul)

    v45 = expression.args

    for v46 in v45:
        assert v46.component == GammaMatrix

    v47 = expression.free
    # spinor_free = [_ for _ in expression.free_in_args if _[1] != 0]

    # if len(spinor_free) == 2:
    #     spinor_free.sort(key=lambda x: x[2])
    #     assert spinor_free[0][1] == 1 and spinor_free[-1][1] == 2
    #     assert spinor_free[0][2] == 0
    # elif spinor_free:
    #     raise ValueError('spinor indices do not match')

    v48 = []
    for v49 in expression.dum:
        if expression.index_types[v49[0]] == LorentzIndex:
            v48.append((v49[0], v49[1]))

    v48 = sorted(v48)

    if len(v48) == 0:  # or GammaMatrixHead:
        # no contractions in `expression`, just return it.
        return expression

    # find the `first_dum_pos`, i.e. the position of the first contracted
    # gamma matrix, Kahane's algorithm as described in his paper requires the
    # gamma matrix expression to start with a contracted gamma matrix, this is
    # a workaround which ignores possible initial free indices, and re-adds
    # them later.

    v50 = min(map(min, v48))

    # for p1, p2, a1, a2 in expression.dum_in_args:
    #     if p1 != 0 or p2 != 0:
    #         # only Lorentz indices, skip Dirac indices:
    #         continue
    #     first_dum_pos = min(p1, p2)
    #     break

    v51 = len(v47) + len(v48)*2
    v52 = len(v48)

    v53 = [None]*v51
    for i in v47:
        v53[i[1]] = i[0]

    # `index_is_free` is a list of booleans, to identify index position
    # and whether that index is free or dummy.
    v54 = [False]*v51

    for i, v55 in enumerate(v47):
        v54[v55[1]] = True

    # `links` is a dictionary containing the graph described in Kahane's paper,
    # to every key correspond one or two values, representing the linked indices.
    # All values in `links` are integers, negative numbers are used in the case
    # where it is necessary to insert gamma matrices between free indices, in
    # order to make Kahane's algorithm work (see paper).
    v56 = {i: [] for i in range(v50, v51)}

    # `cum_sign` is a step variable to mark the sign of every index, see paper.
    v57 = -1
    # `cum_sign_list` keeps storage for all `cum_sign` (every index).
    v58 = [None]*v51
    v59 = 0

    # multiply `resulting_coeff` by the coefficient parameter, the rest
    # of the algorithm ignores a scalar coefficient.
    v60 = S.One

    # initialize a list of lists of indices. The outer list will contain all
    # additive tensor expressions, while the inner list will contain the
    # free indices (rearranged according to the algorithm).
    v61 = [[]]

    # start to count the `connected_components`, which together with the number
    # of contractions, determines a -1 or +1 factor to be multiplied.
    v62 = 1

    # First loop: here we fill `cum_sign_list`, and draw the links
    # among consecutive indices (they are stored in `links`). Links among
    # non-consecutive indices will be drawn later.
    for i, v63 in enumerate(v54):
        # if `expression` starts with free indices, they are ignored here;
        # they are later added as they are to the beginning of all
        # `resulting_indices` list of lists of indices.
        if i < v50:
            continue

        if v63:
            v59 += 1
            # if previous index was free as well, draw an arch in `links`.
            if v59 > 1:
                v56[i - 1].append(i)
                v56[i].append(i - 1)
        else:
            # Change the sign of the index (`cum_sign`) if the number of free
            # indices preceding it is even.
            v57 *= 1 if (v59 % 2) else -1
            if v59 == 0 and i != v50:
                # check if there are two consecutive dummy indices:
                # in this case create virtual indices with negative position,
                # these "virtual" indices represent the insertion of two
                # gamma^0 matrices to separate consecutive dummy indices, as
                # Kahane's algorithm requires dummy indices to be separated by
                # free indices. The product of two gamma^0 matrices is unity,
                # so the new expression being examined is the same as the
                # original one.
                if v57 == -1:
                    v56[-1-i] = [-1-i+1]
                    v56[-1-i+1] = [-1-i]
            if (i - v57) in v56:
                if i != v50:
                    v56[i].append(i - v57)
                if v59 != 0:
                    if i - v57 < len(v54):
                        if v54[i - v57]:
                            v56[i - v57].append(i)
            v59 = 0

        v58[i] = v57

    # The previous loop has only created links between consecutive free indices,
    # it is necessary to properly create links among dummy (contracted) indices,
    # according to the rules described in Kahane's paper. There is only one exception
    # to Kahane's rules: the negative indices, which handle the case of some
    # consecutive free indices (Kahane's paper just describes dummy indices
    # separated by free indices, hinting that free indices can be added without
    # altering the expression result).
    for i in v48:
        # get the positions of the two contracted indices:
        v64 = i[0]
        v65 = i[1]

        # create Kahane's upper links, i.e. the upper arcs between dummy
        # (i.e. contracted) indices:
        v56[v64].append(v65)
        v56[v65].append(v64)

        # create Kahane's lower links, this corresponds to the arcs below
        # the line described in the paper:

        # first we move `pos1` and `pos2` according to the sign of the indices:
        v66 = v64 + v58[v64]
        v67 = v65 + v58[v65]

        # otherwise, perform some checks before creating the lower arcs:

        # make sure we are not exceeding the total number of indices:
        if v66 >= v51:
            continue
        if v67 >= v51:
            continue

        # make sure we are not below the first dummy index in `expression`:
        if v66 < v50:
            continue
        if v67 < v50:
            continue

        # check if the previous loop created "virtual" indices between dummy
        # indices, in such a case relink `linkpos1` and `linkpos2`:
        if (-1-v66) in v56:
            v66 = -1-v66
        if (-1-v67) in v56:
            v67 = -1-v67

        # move only if not next to free index:
        if v66 >= 0 and not v54[v66]:
            v66 = v64

        if v67 >=0 and not v54[v67]:
            v67 = v65

        # create the lower arcs:
        if v67 not in v56[v66]:
            v56[v66].append(v67)
        if v66 not in v56[v67]:
            v56[v67].append(v66)

    # This loop starts from the `first_dum_pos` index (first dummy index)
    # walks through the graph deleting the visited indices from `links`,
    # it adds a gamma matrix for every free index in encounters, while it
    # completely ignores dummy indices and virtual indices.
    v68 = v50
    v69 = 0
    while True:
        if v68 in v56:
            v70 = v56.pop(v68)
        else:
            break

        if v69 in v70:
            v70.remove(v69)

        v69 = v68

        if v70:
            v68 = v70[0]
        else:
            break

        if v68 == v69:
            break
        if v68 >=0 and v53[v68] is not None:
            for v71 in v61:
                v71.append(v53[v68])

    # The following loop removes the remaining connected components in `links`.
    # If there are free indices inside a connected component, it gives a
    # contribution to the resulting expression given by the factor
    # `gamma_a gamma_b ... gamma_z + gamma_z ... gamma_b gamma_a`, in Kahanes's
    # paper represented as  {gamma_a, gamma_b, ... , gamma_z},
    # virtual indices are ignored. The variable `connected_components` is
    # increased by one for every connected component this loop encounters.

    # If the connected component has virtual and dummy indices only
    # (no free indices), it contributes to `resulting_indices` by a factor of two.
    # The multiplication by two is a result of the
    # factor {gamma^0, gamma^0} = 2 I, as it appears in Kahane's paper.
    # Note: curly brackets are meant as in the paper, as a generalized
    # multi-element anticommutator!

    while v56:
        v62 += 1
        v68 = min(v56.keys())
        v69 = v68
        # the inner loop erases the visited indices from `links`, and it adds
        # all free indices to `prepend_indices` list, virtual indices are
        # ignored.
        v72 = []
        while True:
            if v68 in v56:
                v70 = v56.pop(v68)
            else:
                break

            if v69 in v70:
                if len(v70) > 1:
                    v70.remove(v69)

            v69 = v68

            if v70:
                v68 = v70[0]

            if v68 >= v50 and v53[v68] is not None:
                v72.insert(0, v53[v68])
        # if `prepend_indices` is void, it means there are no free indices
        # in the loop (and it can be shown that there must be a virtual index),
        # loops of virtual indices only contribute by a factor of two:
        if len(v72) == 0:
            v60 *= 2
        # otherwise, add the free indices in `prepend_indices` to
        # the `resulting_indices`:
        else:
            v73 = v72
            v74 = list(reversed(v72))
            v61 = [v80 + v79 for v79 in v61 for v80 in (v73, v74)]

    # sign correction, as described in Kahane's paper:
    v60 *= -1 if (v52 - v62 + 1) % 2 else 1
    # power of two factor, as described in Kahane's paper:
    v60 *= 2**(v52)

    # If `first_dum_pos` is not zero, it means that there are trailing free gamma
    # matrices in front of `expression`, so multiply by them:
    for i in range(0, v50):
        [v81.insert(0, v53[i]) for v81 in v61]

    v75 = S.Zero
    for i in v61:
        v76 = S.One
        for j in i:
            v76 *= GammaMatrix(j)
        v75 += v76

    t = v60 * v75
    v77 = None
    if isinstance(t, TensAdd):
        v77 = t.args[0]
    elif isinstance(t, TensMul):
        v77 = t
    if v77:
        pass
    else:
        t = eye(4)*t
    return t

)

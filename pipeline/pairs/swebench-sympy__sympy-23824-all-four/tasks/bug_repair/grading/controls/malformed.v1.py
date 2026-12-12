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
    else:
        if not isinstance(expression, TensMul):
            raise ValueError('wrong type')
        else:
            v1 = expression.args

    # Collect all gamma matrices of the same dimension
    v2 = S.One
    v3 = S.One
    for i in v1:
        if not isinstance(i, Tensor) or not i.component == component:
            v3 *= i
        else:
            v2 *= i
    return v2, v3


def simplify_gamma_expression(expression):
    v4 = GammaMatrix
    if isinstance(expression, Tensor):
        v5 = [expression]
    else:
        if not isinstance(expression, TensMul):
            raise ValueError('wrong type')
        else:
            v5 = expression.args

    # Collect all gamma matrices of the same dimension
    v6 = S.One
    v7 = S.One
    for v8 in v5:
        if not isinstance(v8, Tensor) or not v8.component == v4:
            v7 *= v8
        else:
            v6 *= v8
    v9 = v6, v7
    v10, v11 = v9
    v12, v13 = extract_type_tens(v10, GammaMatrix)
    if v12 != 1:
        v12 = kahane_simplify(v12)
    v14 = v12*v13
    v15 = v14
    return v15 * v11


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
        v16 = ex.components
        a = []
        v17 = []
        for i, v18 in enumerate(v16):
            v17.extend([i]*v18.rank)
        v19 = [(i[0], i[1], v17[i[0]], v17[i[1]]) for i in ex.dum]
        for i in range(len(v16)):
            if v16[i] != GammaMatrix:
                continue
            else:
                for v20 in v19:
                    if v20[2] == i:
                        v21 = v20[3]
                    else:
                        if not (v20[3] == i):
                            continue
                        else:
                            v21 = v20[2]
                    v22 = v16[v21]
                    if v22.comm == 0:
                        if v22.rank == 1:
                            a.append((i, v21))
        if not a:
            v23 = ex
        else:
            v24 = set()
            v25 = []
            v26 = True
            v27 = S.One
            v28 = None
            while v26:
                v26 = False
                for i, v29 in enumerate(a[:-1]):
                    if v29[0] in v24:
                        continue
                    else:
                        if v29[0] != a[i + 1][0] - 1:
                            continue
                        else:
                            if v16[v29[1]] != v16[a[i + 1][1]]:
                                continue
                            else:
                                v24.add(v29[0])
                                v24.add(v29[1])
                                v24.add(a[i + 1][0])
                                v24.add(a[i + 1][1])
                                if not v28:
                                    v28 = ex.split()
                                    v30 = TensorIndex('mu', LorentzIndex)
                                v26 = True
                                if i == 0:
                                    v27 = ex.coeff
                                v31 = v16[v29[1]](v30)*v16[v29[1]](-v30)
                                if len(a) == 2:
                                    v31 *= 4  # eye(4)
                                v25.append(v31)
                                break

            if not v25:
                v23 = ex
            else:
                a = [x for j, x in enumerate(v28) if j not in v24]
                a.extend(v25)
                t = tensor_mul(*a)*v27
                # t = t.replace(lambda x: x.is_Matrix, lambda x: 1)
                v23 = t
        return v23

    if sort:
        ex = ex.sorted_components()
    # this would be better off with pattern matching
    while 1:
        t = _simplify_gpgp(ex)
        if not (t != ex):
            return t
        else:
            ex = t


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
        v32 = TensAdd(*[_trace_single_line(x) for x in t.args])
        v33 = v32
    else:
        v34, v35 = extract_type_tens(t, GammaMatrix)
        if v34 != 1:
            v34 = kahane_simplify(v34)
        v36 = v34*v35
        t = v36
        v32 = _trace_single_line(t)
        v33 = v32
    return v33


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
    v37 = GammaMatrix
    if isinstance(expression, Tensor):
        v38 = [expression]
    else:
        if not isinstance(expression, TensMul):
            raise ValueError('wrong type')
        else:
            v38 = expression.args

    # Collect all gamma matrices of the same dimension
    v39 = S.One
    v40 = S.One
    for v41 in v38:
        if not isinstance(v41, Tensor) or not v41.component == v37:
            v40 *= v41
        else:
            v39 *= v41
    v42 = v39, v40
    v43, v44 = v42
    if v43 != 1:
        v43 = kahane_simplify(v43)
    v45 = v43*v44
    return v45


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
        v47 = t.components
        v48 = len(v47)
        g = LorentzIndex.metric
        # gamma matirices are in a[i:j]
        v49 = 0
        for i in range(v48):
            if v47[i] == GammaMatrix:
                v49 = 1
                break

        for j in range(i + v49, v48):
            if v47[j] != GammaMatrix:
                break
        else:
            j = v48
        v50 = j - i
        if v50 == 0:
            v51 = t.coeff
            v52 = t.nocoeff if v51 else t
        else:
            if v50 % 2 == 1:
                v52 = TensMul.from_data(S.Zero, [], [], [])
            else:
                if not (v50 > 4):
                    a = t.split()
                    v53 = _gamma_trace1(*a[i:j])
                    v54 = a[:i] + a[j:]
                    v55 = tensor_mul(*v54)
                    v56 = v53*v55
                    if not v56:
                        v52 = v56
                    else:
                        v56 = v56.contract_metric(g)
                        v52 = v56
                else:
                    # find the open matrix indices and connect them:
                    a = t.split()
                    v57 = a[i].get_indices()[0]
                    v58 = a[i + 1].get_indices()[0]
                    v59 = a[:i] + a[i + 2:]
                    v53 = tensor_mul(*v59)*g(v57, v58)
                    v53 = v53.contract_metric(g)
                    v60 = [v53]
                    v61 = 1
                    for k in range(i + 2, j):
                        v61 = -v61
                        v58 = a[k].get_indices()[0]
                        v59 = a[:i] + a[i + 1:k] + a[k + 1:]
                        v55 = v61*tensor_mul(*v59)*g(v57, v58)
                        v55 = v55.contract_metric(g)
                        v55 = simplify_gpgp(v55, False)
                        v60.append(v55)
                    v56 = TensAdd(*v60)
                    v56 = _trace_single_line(v56)
                    v52 = v56
        return v52

    t = t.expand()
    if isinstance(t, TensAdd):
        a = [_trace_single_line1(x)*x.coeff for x in t.args]
        v46 = TensAdd(*a)
    else:
        if not isinstance(t, (Tensor, TensMul)):
            v46 = trace(t)
        else:
            r = t.coeff*_trace_single_line1(t)
            v46 = r
    return v46


def _gamma_trace1(*a):
    v62 = 4  # FIXME specific for d=4
    g = LorentzIndex.metric
    if not a:
        return v62
    else:
        n = len(a)
        if n%2 == 1:
            #return TensMul.from_data(S.Zero, [], [], [])
            return S.Zero
        else:
            if n == 2:
                v63 = a[0].get_indices()[0]
                v64 = a[1].get_indices()[0]
                return v62*g(v63, v64)
            else:
                if n == 4:
                    v63 = a[0].get_indices()[0]
                    v64 = a[1].get_indices()[0]
                    v65 = a[2].get_indices()[0]
                    v66 = a[3].get_indices()[0]

                    return v62*(g(v63, v64)*g(v65, v66) - \
           g(v63, v65)*g(v64, v66) + g(v63, v66)*g(v64, v65))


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
        v67 = expression
    else:
        if isinstance(expression, TensAdd):
            v67 = TensAdd(*[kahane_simplify(v101) for v101 in expression.args])
        else:
            if isinstance(expression, Tensor):
                v67 = expression
            else:
                assert isinstance(expression, TensMul)

                v68 = expression.args

                for v69 in v68:
                    assert v69.component == GammaMatrix

                v70 = expression.free
                # spinor_free = [_ for _ in expression.free_in_args if _[1] != 0]

                # if len(spinor_free) == 2:
                #     spinor_free.sort(key=lambda x: x[2])
                #     assert spinor_free[0][1] == 1 and spinor_free[-1][1] == 2
                #     assert spinor_free[0][2] == 0
                # elif spinor_free:
                #     raise ValueError('spinor indices do not match')

                v71 = []
                for v72 in expression.dum:
                    if expression.index_types[v72[0]] == LorentzIndex:
                        v71.append((v72[0], v72[1]))

                v71 = sorted(v71)

                if len(v71) == 0:  # or GammaMatrixHead:
                    # no contractions in `expression`, just return it.
                    v67 = expression
                else:
                    # find the `first_dum_pos`, i.e. the position of the first contracted
                    # gamma matrix, Kahane's algorithm as described in his paper requires the
                    # gamma matrix expression to start with a contracted gamma matrix, this is
                    # a workaround which ignores possible initial free indices, and re-adds
                    # them later.

                    v73 = min(map(min, v71))

                    # for p1, p2, a1, a2 in expression.dum_in_args:
                    #     if p1 != 0 or p2 != 0:
                    #         # only Lorentz indices, skip Dirac indices:
                    #         continue
                    #     first_dum_pos = min(p1, p2)
                    #     break

                    v74 = len(v70) + len(v71)*2
                    v75 = len(v71)

                    v76 = [None]*v74
                    for i in v70:
                        v76[i[1]] = i[0]

                    # `index_is_free` is a list of booleans, to identify index position
                    # and whether that index is free or dummy.
                    v77 = [False]*v74

                    for i, v78 in enumerate(v70):
                        v77[v78[1]] = True

                    # `links` is a dictionary containing the graph described in Kahane's paper,
                    # to every key correspond one or two values, representing the linked indices.
                    # All values in `links` are integers, negative numbers are used in the case
                    # where it is necessary to insert gamma matrices between free indices, in
                    # order to make Kahane's algorithm work (see paper).
                    v79 = {i: [] for i in range(v73, v74)}

                    # `cum_sign` is a step variable to mark the sign of every index, see paper.
                    v80 = -1
                    # `cum_sign_list` keeps storage for all `cum_sign` (every index).
                    v81 = [None]*v74
                    v82 = 0

                    # multiply `resulting_coeff` by the coefficient parameter, the rest
                    # of the algorithm ignores a scalar coefficient.
                    v83 = S.One

                    # initialize a list of lists of indices. The outer list will contain all
                    # additive tensor expressions, while the inner list will contain the
                    # free indices (rearranged according to the algorithm).
                    v84 = [[]]

                    # start to count the `connected_components`, which together with the number
                    # of contractions, determines a -1 or +1 factor to be multiplied.
                    v85 = 1

                    # First loop: here we fill `cum_sign_list`, and draw the links
                    # among consecutive indices (they are stored in `links`). Links among
                    # non-consecutive indices will be drawn later.
                    for i, v86 in enumerate(v77):
                        # if `expression` starts with free indices, they are ignored here;
                        # they are later added as they are to the beginning of all
                        # `resulting_indices` list of lists of indices.
                        if i < v73:
                            continue
                        else:
                            if not v86:
                                # Change the sign of the index (`cum_sign`) if the number of free
                                # indices preceding it is even.
                                v80 *= 1 if (v82 % 2) else -1
                                if v82 == 0:
                                    if i != v73:
                                        # check if there are two consecutive dummy indices:
                                        # in this case create virtual indices with negative position,
                                        # these "virtual" indices represent the insertion of two
                                        # gamma^0 matrices to separate consecutive dummy indices, as
                                        # Kahane's algorithm requires dummy indices to be separated by
                                        # free indices. The product of two gamma^0 matrices is unity,
                                        # so the new expression being examined is the same as the
                                        # original one.
                                        if v80 == -1:
                                            v79[-1-i] = [-1-i+1]
                                            v79[-1-i+1] = [-1-i]
                                if (i - v80) in v79:
                                    if i != v73:
                                        v79[i].append(i - v80)
                                    if v82 != 0:
                                        if i - v80 < len(v77):
                                            if v77[i - v80]:
                                                v79[i - v80].append(i)
                                v82 = 0
                            else:
                                v82 += 1
                                # if previous index was free as well, draw an arch in `links`.
                                if v82 > 1:
                                    v79[i - 1].append(i)
                                    v79[i].append(i - 1)

                            v81[i] = v80

                    # The previous loop has only created links between consecutive free indices,
                    # it is necessary to properly create links among dummy (contracted) indices,
                    # according to the rules described in Kahane's paper. There is only one exception
                    # to Kahane's rules: the negative indices, which handle the case of some
                    # consecutive free indices (Kahane's paper just describes dummy indices
                    # separated by free indices, hinting that free indices can be added without
                    # altering the expression result).
                    for i in v71:
                        # get the positions of the two contracted indices:
                        v87 = i[0]
                        v88 = i[1]

                        # create Kahane's upper links, i.e. the upper arcs between dummy
                        # (i.e. contracted) indices:
                        v79[v87].append(v88)
                        v79[v88].append(v87)

                        # create Kahane's lower links, this corresponds to the arcs below
                        # the line described in the paper:

                        # first we move `pos1` and `pos2` according to the sign of the indices:
                        v89 = v87 + v81[v87]
                        v90 = v88 + v81[v88]

                        # otherwise, perform some checks before creating the lower arcs:

                        # make sure we are not exceeding the total number of indices:
                        if v89 >= v74:
                            continue
                        else:
                            if v90 >= v74:
                                continue
                            else:
                                # make sure we are not below the first dummy index in `expression`:
                                if v89 < v73:
                                    continue
                                else:
                                    if v90 < v73:
                                        continue
                                    else:
                                        # check if the previous loop created "virtual" indices between dummy
                                        # indices, in such a case relink `linkpos1` and `linkpos2`:
                                        if (-1-v89) in v79:
                                            v89 = -1-v89
                                        if (-1-v90) in v79:
                                            v90 = -1-v90

                                        # move only if not next to free index:
                                        if v89 >= 0:
                                            if not v77[v89]:
                                                v89 = v87

                                        if v90 >=0:
                                            if not v77[v90]:
                                                v90 = v88

                                        # create the lower arcs:
                                        if v90 not in v79[v89]:
                                            v79[v89].append(v90)
                                        if v89 not in v79[v90]:
                                            v79[v90].append(v89)

                    # This loop starts from the `first_dum_pos` index (first dummy index)
                    # walks through the graph deleting the visited indices from `links`,
                    # it adds a gamma matrix for every free index in encounters, while it
                    # completely ignores dummy indices and virtual indices.
                    v91 = v73
                    v92 = 0
                    while True:
                        if not (v91 in v79):
                            break
                        else:
                            v93 = v79.pop(v91)

                        if v92 in v93:
                            v93.remove(v92)

                        v92 = v91

                        if not v93:
                            break
                        else:
                            v91 = v93[0]

                        if v91 == v92:
                            break
                        else:
                            if v91 >=0:
                                if v76[v91] is not None:
                                    for v94 in v84:
                                        v94.append(v76[v91])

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

                    while v79:
                        v85 += 1
                        v91 = min(v79.keys())
                        v92 = v91
                        # the inner loop erases the visited indices from `links`, and it adds
                        # all free indices to `prepend_indices` list, virtual indices are
                        # ignored.
                        v95 = []
                        while True:
                            if not (v91 in v79):
                                break
                            else:
                                v93 = v79.pop(v91)

                            if v92 in v93:
                                if len(v93) > 1:
                                    v93.remove(v92)

                            v92 = v91

                            if v93:
                                v91 = v93[0]

                            if v91 >= v73:
                                if v76[v91] is not None:
                                    v95.insert(0, v76[v91])
                        # if `prepend_indices` is void, it means there are no free indices
                        # in the loop (and it can be shown that there must be a virtual index),
                        # loops of virtual indices only contribute by a factor of two:
                        if not (len(v95) == 0):
                            v96 = v95
                            v97 = list(reversed(v95))
                            v84 = [v103 + v102 for v102 in v84 for v103 in (v96, v97)]
                        # otherwise, add the free indices in `prepend_indices` to
                        # the `resulting_indices`:
                        else:
                            v83 *= 2

                    # sign correction, as described in Kahane's paper:
                    v83 *= -1 if (v75 - v85 + 1) % 2 else 1
                    # power of two factor, as described in Kahane's paper:
                    v83 *= 2**(v75)

                    # If `first_dum_pos` is not zero, it means that there are trailing free gamma
                    # matrices in front of `expression`, so multiply by them:
                    for i in range(0, v73):
                        [v104.insert(0, v76[i]) for v104 in v84]

                    v98 = S.Zero
                    for i in v84:
                        v99 = S.One
                        for j in i:
                            v99 *= GammaMatrix(j)
                        v98 += v99

                    t = v83 * v98
                    v100 = None
                    if isinstance(t, TensAdd):
                        v100 = t.args[0]
                    else:
                        if isinstance(t, TensMul):
                            v100 = t
                    if not v100:
                        t = eye(4)*t
                    else:
                        pass
                    v67 = t
    return v67

)

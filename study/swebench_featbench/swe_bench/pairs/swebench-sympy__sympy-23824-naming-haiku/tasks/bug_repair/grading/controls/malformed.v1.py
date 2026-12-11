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
        lst = [expression]
    elif isinstance(expression, TensMul):
        lst = expression.args
    else:
        raise ValueError('wrong type')

    # Collect all gamma matrices of the same dimension
    res = S.One
    tmp = S.One
    for item in lst:
        if isinstance(item, Tensor) and item.component == component:
            res *= item
        else:
            tmp *= item
    return res, tmp


def simplify_gamma_expression(expression):
    val, rest = extract_type_tens(expression, GammaMatrix)
    res = _simplify_single_line(val)
    return res * rest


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
        comps = ex.components
        lst = []
        mp = []
        for n, c in enumerate(comps):
            mp.extend([n]*c.rank)
        dm = [(n[0], n[1], mp[n[0]], mp[n[1]]) for n in ex.dum]
        for n in range(len(comps)):
            if comps[n] != GammaMatrix:
                continue
            for d in dm:
                if d[2] == n:
                    q = d[3]
                elif d[3] == n:
                    q = d[2]
                else:
                    continue
                obj = comps[q]
                if obj.comm == 0 and obj.rank == 1:
                    lst.append((n, q))
        if not lst:
            return ex
        s = set()
        res = []
        flag = True
        val = S.One
        t1 = None
        while flag:
            flag = False
            for n, pair in enumerate(lst[:-1]):
                if pair[0] in s:
                    continue
                if pair[0] != lst[n + 1][0] - 1:
                    continue
                if comps[pair[1]] != comps[lst[n + 1][1]]:
                    continue
                s.add(pair[0])
                s.add(pair[1])
                s.add(lst[n + 1][0])
                s.add(lst[n + 1][1])
                if not t1:
                    t1 = ex.split()
                    u = TensorIndex('mu', LorentzIndex)
                flag = True
                if n == 0:
                    val = ex.coeff
                t2 = comps[pair[1]](u)*comps[pair[1]](-u)
                if len(lst) == 2:
                    t2 *= 4  # eye(4)
                res.append(t2)
                break

        if res:
            lst = [y for z, y in enumerate(t1) if z not in s]
            lst.extend(res)
            r = tensor_mul(*lst)*val
            # t = t.replace(lambda x: x.is_Matrix, lambda x: 1)
            return r
        else:
            return ex

    if sort:
        ex = ex.sorted_components()
    # this would be better off with pattern matching
    while 1:
        tmp = _simplify_gpgp(ex)
        if tmp != ex:
            ex = tmp
        else:
            return tmp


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
        r = TensAdd(*[_trace_single_line(e) for e in t.args])
        return r
    t = _simplify_single_line(t)
    r = _trace_single_line(t)
    return r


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
    p, q = extract_type_tens(expression, GammaMatrix)
    if p != 1:
        p = kahane_simplify(p)
    r = p*q
    return r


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
        comps = t.components
        m = len(comps)
        h = LorentzIndex.metric
        # gamma matirices are in a[i:j]
        f = 0
        for p in range(m):
            if comps[p] == GammaMatrix:
                f = 1
                break

        for q in range(p + f, m):
            if comps[q] != GammaMatrix:
                break
        else:
            q = m
        cnt = q - p
        if cnt == 0:
            c = t.coeff
            return t.nocoeff if c else t
        if cnt % 2 == 1:
            return TensMul.from_data(S.Zero, [], [], [])
        elif cnt > 4:
            # find the open matrix indices and connect them:
            lst = t.split()
            u1 = lst[p].get_indices()[0]
            u2 = lst[p + 1].get_indices()[0]
            w = lst[:p] + lst[p + 2:]
            d1 = tensor_mul(*w)*h(u1, u2)
            d1 = d1.contract_metric(h)
            xs = [d1]
            sg = 1
            for z in range(p + 2, q):
                sg = -sg
                u2 = lst[z].get_indices()[0]
                w = lst[:p] + lst[p + 1:z] + lst[z + 1:]
                d2 = sg*tensor_mul(*w)*h(u1, u2)
                d2 = d2.contract_metric(h)
                d2 = simplify_gpgp(d2, False)
                xs.append(d2)
            res = TensAdd(*xs)
            res = _trace_single_line(res)
            return res
        else:
            lst = t.split()
            d1 = _gamma_trace1(*lst[p:q])
            rest = lst[:p] + lst[q:]
            d2 = tensor_mul(*rest)
            res = d1*d2
            if not res:
                return res
            res = res.contract_metric(h)
            return res

    t = t.expand()
    if isinstance(t, TensAdd):
        lst = [_trace_single_line1(e)*e.coeff for e in t.args]
        return TensAdd(*lst)
    elif isinstance(t, (Tensor, TensMul)):
        res = t.coeff*_trace_single_line1(t)
        return res
    else:
        return trace(t)


def _gamma_trace1(*a):
    k = 4  # FIXME specific for d=4
    h = LorentzIndex.metric
    if not a:
        return k
    m = len(a)
    if m%2 == 1:
        #return TensMul.from_data(S.Zero, [], [], [])
        return S.Zero
    if m == 2:
        x = a[0].get_indices()[0]
        y = a[1].get_indices()[0]
        return k*h(x, y)
    if m == 4:
        x = a[0].get_indices()[0]
        y = a[1].get_indices()[0]
        z = a[2].get_indices()[0]
        w = a[3].get_indices()[0]

        return k*(h(x, y)*h(z, w) - \
           h(x, z)*h(y, w) + h(x, w)*h(y, z))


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
        return TensAdd(*[kahane_simplify(v) for v in expression.args])

    if isinstance(expression, Tensor):
        return expression

    assert isinstance(expression, TensMul)

    lst = expression.args

    for obj in lst:
        assert obj.component == GammaMatrix

    fr = expression.free
    # spinor_free = [_ for _ in expression.free_in_args if _[1] != 0]

    # if len(spinor_free) == 2:
    #     spinor_free.sort(key=lambda x: x[2])
    #     assert spinor_free[0][1] == 1 and spinor_free[-1][1] == 2
    #     assert spinor_free[0][2] == 0
    # elif spinor_free:
    #     raise ValueError('spinor indices do not match')

    dm = []
    for pr in expression.dum:
        if expression.index_types[pr[0]] == LorentzIndex:
            dm.append((pr[0], pr[1]))

    dm = sorted(dm)

    if len(dm) == 0:  # or GammaMatrixHead:
        # no contractions in `expression`, just return it.
        return expression

    # find the `first_dum_pos`, i.e. the position of the first contracted
    # gamma matrix, Kahane's algorithm as described in his paper requires the
    # gamma matrix expression to start with a contracted gamma matrix, this is
    # a workaround which ignores possible initial free indices, and re-adds
    # them later.

    lo = min(map(min, dm))

    # for p1, p2, a1, a2 in expression.dum_in_args:
    #     if p1 != 0 or p2 != 0:
    #         # only Lorentz indices, skip Dirac indices:
    #         continue
    #     first_dum_pos = min(p1, p2)
    #     break

    tot = len(fr) + len(dm)*2
    nc = len(dm)

    fp = [None]*tot
    for n in fr:
        fp[n[1]] = n[0]

    # `index_is_free` is a list of booleans, to identify index position
    # and whether that index is free or dummy.
    fl = [False]*tot

    for n, ix in enumerate(fr):
        fl[ix[1]] = True

    # `links` is a dictionary containing the graph described in Kahane's paper,
    # to every key correspond one or two values, representing the linked indices.
    # All values in `links` are integers, negative numbers are used in the case
    # where it is necessary to insert gamma matrices between free indices, in
    # order to make Kahane's algorithm work (see paper).
    d = {n: [] for n in range(lo, tot)}

    # `cum_sign` is a step variable to mark the sign of every index, see paper.
    sg = -1
    # `cum_sign_list` keeps storage for all `cum_sign` (every index).
    sl = [None]*tot
    bc = 0

    # multiply `resulting_coeff` by the coefficient parameter, the rest
    # of the algorithm ignores a scalar coefficient.
    cf = S.One

    # initialize a list of lists of indices. The outer list will contain all
    # additive tensor expressions, while the inner list will contain the
    # free indices (rearranged according to the algorithm).
    rl = [[]]

    # start to count the `connected_components`, which together with the number
    # of contractions, determines a -1 or +1 factor to be multiplied.
    cc = 1

    # First loop: here we fill `cum_sign_list`, and draw the links
    # among consecutive indices (they are stored in `links`). Links among
    # non-consecutive indices will be drawn later.
    for n, ff in enumerate(fl):
        # if `expression` starts with free indices, they are ignored here;
        # they are later added as they are to the beginning of all
        # `resulting_indices` list of lists of indices.
        if n < lo:
            continue

        if ff:
            bc += 1
            # if previous index was free as well, draw an arch in `links`.
            if bc > 1:
                d[n - 1].append(n)
                d[n].append(n - 1)
        else:
            # Change the sign of the index (`cum_sign`) if the number of free
            # indices preceding it is even.
            sg *= 1 if (bc % 2) else -1
            if bc == 0 and n != lo:
                # check if there are two consecutive dummy indices:
                # in this case create virtual indices with negative position,
                # these "virtual" indices represent the insertion of two
                # gamma^0 matrices to separate consecutive dummy indices, as
                # Kahane's algorithm requires dummy indices to be separated by
                # free indices. The product of two gamma^0 matrices is unity,
                # so the new expression being examined is the same as the
                # original one.
                if sg == -1:
                    d[-1-n] = [-1-n+1]
                    d[-1-n+1] = [-1-n]
            if (n - sg) in d:
                if n != lo:
                    d[n].append(n - sg)
                if bc != 0:
                    if n - sg < len(fl):
                        if fl[n - sg]:
                            d[n - sg].append(n)
            bc = 0

        sl[n] = sg

    # The previous loop has only created links between consecutive free indices,
    # it is necessary to properly create links among dummy (contracted) indices,
    # according to the rules described in Kahane's paper. There is only one exception
    # to Kahane's rules: the negative indices, which handle the case of some
    # consecutive free indices (Kahane's paper just describes dummy indices
    # separated by free indices, hinting that free indices can be added without
    # altering the expression result).
    for n in dm:
        # get the positions of the two contracted indices:
        pa = n[0]
        pb = n[1]

        # create Kahane's upper links, i.e. the upper arcs between dummy
        # (i.e. contracted) indices:
        d[pa].append(pb)
        d[pb].append(pa)

        # create Kahane's lower links, this corresponds to the arcs below
        # the line described in the paper:

        # first we move `pos1` and `pos2` according to the sign of the indices:
        la = pa + sl[pa]
        lb = pb + sl[pb]

        # otherwise, perform some checks before creating the lower arcs:

        # make sure we are not exceeding the total number of indices:
        if la >= tot:
            continue
        if lb >= tot:
            continue

        # make sure we are not below the first dummy index in `expression`:
        if la < lo:
            continue
        if lb < lo:
            continue

        # check if the previous loop created "virtual" indices between dummy
        # indices, in such a case relink `linkpos1` and `linkpos2`:
        if (-1-la) in d:
            la = -1-la
        if (-1-lb) in d:
            lb = -1-lb

        # move only if not next to free index:
        if la >= 0 and not fl[la]:
            la = pa

        if lb >=0 and not fl[lb]:
            lb = pb

        # create the lower arcs:
        if lb not in d[la]:
            d[la].append(lb)
        if la not in d[lb]:
            d[lb].append(la)

    # This loop starts from the `first_dum_pos` index (first dummy index)
    # walks through the graph deleting the visited indices from `links`,
    # it adds a gamma matrix for every free index in encounters, while it
    # completely ignores dummy indices and virtual indices.
    p = lo
    pp = 0
    while True:
        if p in d:
            nx = d.pop(p)
        else:
            break

        if pp in nx:
            nx.remove(pp)

        pp = p

        if nx:
            p = nx[0]
        else:
            break

        if p == pp:
            break
        if p >=0 and fp[p] is not None:
            for r in rl:
                r.append(fp[p])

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

    while d:
        cc += 1
        p = min(d.keys())
        pp = p
        # the inner loop erases the visited indices from `links`, and it adds
        # all free indices to `prepend_indices` list, virtual indices are
        # ignored.
        pre = []
        while True:
            if p in d:
                nx = d.pop(p)
            else:
                break

            if pp in nx:
                if len(nx) > 1:
                    nx.remove(pp)

            pp = p

            if nx:
                p = nx[0]

            if p >= lo and fp[p] is not None:
                pre.insert(0, fp[p])
        # if `prepend_indices` is void, it means there are no free indices
        # in the loop (and it can be shown that there must be a virtual index),
        # loops of virtual indices only contribute by a factor of two:
        if len(pre) == 0:
            cf *= 2
        # otherwise, add the free indices in `prepend_indices` to
        # the `resulting_indices`:
        else:
            ea = pre
            eb = list(reversed(pre))
            rl = [ec + r for r in rl for ec in (ea, eb)]

    # sign correction, as described in Kahane's paper:
    cf *= -1 if (nc - cc + 1) % 2 else 1
    # power of two factor, as described in Kahane's paper:
    cf *= 2**(nc)

    # If `first_dum_pos` is not zero, it means that there are trailing free gamma
    # matrices in front of `expression`, so multiply by them:
    for n in range(0, lo):
        [r.insert(0, fp[n]) for r in rl]

    rx = S.Zero
    for n in rl:
        te = S.One
        for q in n:
            te *= GammaMatrix(q)
        rx += te

    w = cf * rx
    u = None
    if isinstance(w, TensAdd):
        u = w.args[0]
    elif isinstance(w, TensMul):
        u = w
    if u:
        pass
    else:
        w = eye(4)*w
    return w

)

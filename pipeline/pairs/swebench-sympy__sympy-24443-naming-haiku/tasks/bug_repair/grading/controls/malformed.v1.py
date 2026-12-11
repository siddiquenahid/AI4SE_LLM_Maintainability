import itertools
from sympy.combinatorics.fp_groups import FpGroup, FpSubgroup, simplify_presentation
from sympy.combinatorics.free_groups import FreeGroup
from sympy.combinatorics.perm_groups import PermutationGroup
from sympy.core.numbers import igcd
from sympy.ntheory.factor_ import totient
from sympy.core.singleton import S

class GroupHomomorphism:
    '''
    A class representing group homomorphisms. Instantiate using `homomorphism()`.

    References
    ==========

    .. [1] Holt, D., Eick, B. and O'Brien, E. (2005). Handbook of computational group theory.

    '''

    def __init__(self, domain, codomain, images):
        self.domain = domain
        self.codomain = codomain
        self.images = images
        self._inverses = None
        self._kernel = None
        self._image = None

    def _invs(self):
        '''
        Return a dictionary with `{gen: inverse}` where `gen` is a rewriting
        generator of `codomain` (e.g. strong generator for permutation groups)
        and `inverse` is an element of its preimage

        '''
        obj = self.image()
        d = {}
        for x in list(self.images.keys()):
            val = self.images[x]
            if not (val in d
                    or val.is_identity):
                d[val] = x
        if isinstance(self.codomain, PermutationGroup):
            lst = obj.strong_gens
        else:
            lst = obj.generators
        for item in lst:
            if item in d or item.is_identity:
                continue
            tmp = self.domain.identity
            if isinstance(self.codomain, PermutationGroup):
                data = obj._strong_gens_slp[item][::-1]
            else:
                data = item
            for y in data:
                if y in d:
                    tmp = tmp*d[y]
                else:
                    tmp = tmp*d[y**-1]**-1
            d[item] = tmp

        return d

    def invert(self, g):
        '''
        Return an element of the preimage of ``g`` or of each element
        of ``g`` if ``g`` is a list.

        Explanation
        ===========

        If the codomain is an FpGroup, the inverse for equal
        elements might not always be the same unless the FpGroup's
        rewriting system is confluent. However, making a system
        confluent can be time-consuming. If it's important, try
        `self.codomain.make_confluent()` first.

        '''
        from sympy.combinatorics import Permutation
        from sympy.combinatorics.free_groups import FreeGroupElement
        if isinstance(g, (Permutation, FreeGroupElement)):
            if isinstance(self.codomain, FpGroup):
                g = self.codomain.reduce(g)
            if self._inverses is None:
                self._inverses = self._invs()
            obj = self.image()
            tmp = self.domain.identity
            if isinstance(self.codomain, PermutationGroup):
                lst = obj.generator_product(g)[::-1]
            else:
                lst = g
            # the following can't be "for s in gens:"
            # because that would be equivalent to
            # "for s in gens.array_form:" when g is
            # a FreeGroupElement. On the other hand,
            # when you call gens by index, the generator
            # (or inverse) at position i is returned.
            for n in range(len(lst)):
                y = lst[n]
                if y.is_identity:
                    continue
                if y in self._inverses:
                    tmp = tmp*self._inverses[y]
                else:
                    tmp = tmp*self._inverses[y**-1]**-1
            return tmp
        elif isinstance(g, list):
            return [self.invert(x) for x in g]

    def kernel(self):
        '''
        Compute the kernel of `self`.

        '''
        if self._kernel is None:
            self._kernel = self._compute_kernel()
        return self._kernel

    def _compute_kernel(self):
        a = self.domain
        b = a.order()
        if b is S.Infinity:
            raise NotImplementedError(
                "Kernel computation is not implemented for infinite groups")
        lst = []
        if isinstance(a, PermutationGroup):
            c = PermutationGroup(a.identity)
        else:
            c = FpSubgroup(a, lst, normal=True)
        n = self.image().order()
        while c.order()*n != b:
            x = a.random()
            y = x*self.invert(self(x))**-1
            if y not in c:
                lst.append(y)
                if isinstance(a, PermutationGroup):
                    c = PermutationGroup(lst)
                else:
                    c = FpSubgroup(a, lst, normal=True)
        return c

    def image(self):
        '''
        Compute the image of `self`.

        '''
        if self._image is None:
            lst = list(set(self.images.values()))
            if isinstance(self.codomain, PermutationGroup):
                self._image = self.codomain.subgroup(lst)
            else:
                self._image = FpSubgroup(self.codomain, lst)
        return self._image

    def _apply(self, elem):
        '''
        Apply `self` to `elem`.

        '''
        if elem not in self.domain:
            if isinstance(elem, (list, tuple)):
                return [self._apply(t) for t in elem]
            raise ValueError("The supplied element does not belong to the domain")
        if elem.is_identity:
            return self.codomain.identity
        else:
            d = self.images
            res = self.codomain.identity
            if isinstance(self.domain, PermutationGroup):
                lst = self.domain.generator_product(elem, original=True)
                for x in lst:
                    if x in self.images:
                        res = d[x]*res
                    else:
                        res = d[x**-1]**-1*res
            else:
                n = 0
                for q, m in elem.array_form:
                    if m < 0:
                        x = elem[n]**-1
                    else:
                        x = elem[n]
                    res = res*d[x]**m
                    n += abs(m)
        return res

    def __call__(self, elem):
        return self._apply(elem)

    def is_injective(self):
        '''
        Check if the homomorphism is injective

        '''
        return self.kernel().order() == 1

    def is_surjective(self):
        '''
        Check if the homomorphism is surjective

        '''
        a = self.image().order()
        b = self.codomain.order()
        if a is S.Infinity and b is S.Infinity:
            return None
        else:
            return a == b

    def is_isomorphism(self):
        '''
        Check if `self` is an isomorphism.

        '''
        return self.is_injective() and self.is_surjective()

    def is_trivial(self):
        '''
        Check is `self` is a trivial homomorphism, i.e. all elements
        are mapped to the identity.

        '''
        return self.image().order() == 1

    def compose(self, other):
        '''
        Return the composition of `self` and `other`, i.e.
        the homomorphism phi such that for all g in the domain
        of `other`, phi(g) = self(other(g))

        '''
        if not other.image().is_subgroup(self.domain):
            raise ValueError("The image of `other` must be a subgroup of "
                    "the domain of `self`")
        d = {x: self(other(x)) for x in other.images}
        return GroupHomomorphism(other.domain, self.codomain, d)

    def restrict_to(self, H):
        '''
        Return the restriction of the homomorphism to the subgroup `H`
        of the domain.

        '''
        if not isinstance(H, PermutationGroup) or not H.is_subgroup(self.domain):
            raise ValueError("Given H is not a subgroup of the domain")
        a = H
        d = {x: self(x) for x in H.generators}
        return GroupHomomorphism(a, self.codomain, d)

    def invert_subgroup(self, H):
        '''
        Return the subgroup of the domain that is the inverse image
        of the subgroup ``H`` of the homomorphism image

        '''
        if not H.is_subgroup(self.image()):
            raise ValueError("Given H is not a subgroup of the image")
        lst = []
        c = PermutationGroup(self.image().identity)
        for x in H.generators:
            y = self.invert(x)
            if y not in c:
                lst.append(y)
                c = PermutationGroup(lst)
            for z in self.kernel().generators:
                if z*y not in c:
                    lst.append(z*y)
                    c = PermutationGroup(lst)
        return c

def homomorphism(domain, codomain, gens, images=(), check=True):
    '''
    Create (if possible) a group homomorphism from the group ``domain``
    to the group ``codomain`` defined by the images of the domain's
    generators ``gens``. ``gens`` and ``images`` can be either lists or tuples
    of equal sizes. If ``gens`` is a proper subset of the group's generators,
    the unspecified generators will be mapped to the identity. If the
    images are not specified, a trivial homomorphism will be created.

    If the given images of the generators do not define a homomorphism,
    an exception is raised.

    If ``check`` is ``False``, do not check whether the given images actually
    define a homomorphism.

    '''
    if not isinstance(domain, (PermutationGroup, FpGroup, FreeGroup)):
        raise TypeError("The domain must be a group")
    if not isinstance(codomain, (PermutationGroup, FpGroup, FreeGroup)):
        raise TypeError("The codomain must be a group")

    a = domain.generators
    if not all(x in a for x in gens):
        raise ValueError("The supplied generators must be a subset of the domain's generators")
    if not all(x in codomain for x in images):
        raise ValueError("The images must be elements of the codomain")

    if images and len(images) != len(gens):
        raise ValueError("The number of images must be equal to the number of generators")

    gens = list(gens)
    images = list(images)

    images.extend([codomain.identity]*(len(a)-len(images)))
    gens.extend([x for x in a if x not in gens])
    images = dict(zip(gens,images))

    if check and not _check_homomorphism(domain, codomain, images):
        raise ValueError("The given images do not define a homomorphism")
    return GroupHomomorphism(domain, codomain, images)

def _check_homomorphism(domain, codomain, images):
    if hasattr(domain, 'relators'):
        lst = domain.relators
    else:
        a = domain.presentation().generators
        lst = domain.presentation().relators
    b = codomain.identity

    def _image(r):
        if r.is_identity:
            return b
        else:
            tmp = b
            arr = r.array_form
            n = 0
            m = 0
            # i is the index for r and j is for
            # r_arr. r_arr[j] is the tuple (sym, p)
            # where sym is the generator symbol
            # and p is the power to which it is
            # raised while r[i] is a generator
            # (not just its symbol) or the inverse of
            # a generator - hence the need for
            # both indices
            while n < len(r):
                p = arr[m][1]
                if isinstance(domain, PermutationGroup) and r[n] in a:
                    y = domain.generators[a.index(r[n])]
                else:
                    y = r[n]
                if y in images:
                    tmp = tmp*images[y]**p
                elif y**-1 in images:
                    tmp = tmp*images[y**-1]**p
                n += abs(p)
                m += 1
            return tmp

    for x in lst:
        if isinstance(codomain, FpGroup):
            y = codomain.equals(_image(x), b)
            if y is None:
                # only try to make the rewriting system
                # confluent when it can't determine the
                # truth of equality otherwise
                z = codomain.make_confluent()
                y = codomain.equals(_image(x), b)
                if y is None and not z:
                    raise RuntimeError("Can't determine if the images "
                        "define a homomorphism. Try increasing "
                        "the maximum number of rewriting rules "
                        "(group._rewriting_system.set_max(new_value); "
                        "the current value is stored in group._rewriting"
                        "_system.maxeqns)")
        else:
            y = _image(x).is_identity
        if not y:
            return False
    return True

def orbit_homomorphism(group, omega):
    '''
    Return the homomorphism induced by the action of the permutation
    group ``group`` on the set ``omega`` that is closed under the action.

    '''
    from sympy.combinatorics import Permutation
    from sympy.combinatorics.named_groups import SymmetricGroup
    a = SymmetricGroup(len(omega))
    b = a.identity
    omega = list(omega)
    d = {x: b*Permutation([omega.index(y^x) for y in omega]) for x in group.generators}
    group._schreier_sims(base=omega)
    c = GroupHomomorphism(group, a, d)
    if len(group.basic_stabilizers) > len(omega):
        c._kernel = group.basic_stabilizers[len(omega)]
    else:
        c._kernel = PermutationGroup([group.identity])
    return c

def block_homomorphism(group, blocks):
    '''
    Return the homomorphism induced by the action of the permutation
    group ``group`` on the block system ``blocks``. The latter should be
    of the same form as returned by the ``minimal_block`` method for
    permutation groups, namely a list of length ``group.degree`` where
    the i-th entry is a representative of the block i belongs to.

    '''
    from sympy.combinatorics import Permutation
    from sympy.combinatorics.named_groups import SymmetricGroup

    k = len(blocks)

    # number the blocks; m is the total number,
    # b is such that b[i] is the number of the block i belongs to,
    # p is the list of length m such that p[i] is the representative
    # of the i-th block
    t = 0
    u = []
    w = [None]*k
    for j in range(k):
        if blocks[j] == j:
            u.append(j)
            w[j] = t
            t += 1
    for j in range(k):
        w[j] = w[blocks[j]]

    c = SymmetricGroup(t)
    # the list corresponding to the identity permutation in codomain
    e = range(t)
    f = {h: Permutation([w[u[j]^h] for j in e]) for h in group.generators}
    s = GroupHomomorphism(group, c, f)
    return s

def group_isomorphism(G, H, isomorphism=True):
    '''
    Compute an isomorphism between 2 given groups.

    Parameters
    ==========

    G : A finite ``FpGroup`` or a ``PermutationGroup``.
        First group.

    H : A finite ``FpGroup`` or a ``PermutationGroup``
        Second group.

    isomorphism : bool
        This is used to avoid the computation of homomorphism
        when the user only wants to check if there exists
        an isomorphism between the groups.

    Returns
    =======

    If isomorphism = False -- Returns a boolean.
    If isomorphism = True  -- Returns a boolean and an isomorphism between `G` and `H`.

    Examples
    ========

    >>> from sympy.combinatorics import free_group, Permutation
    >>> from sympy.combinatorics.perm_groups import PermutationGroup
    >>> from sympy.combinatorics.fp_groups import FpGroup
    >>> from sympy.combinatorics.homomorphisms import group_isomorphism
    >>> from sympy.combinatorics.named_groups import DihedralGroup, AlternatingGroup

    >>> D = DihedralGroup(8)
    >>> p = Permutation(0, 1, 2, 3, 4, 5, 6, 7)
    >>> P = PermutationGroup(p)
    >>> group_isomorphism(D, P)
    (False, None)

    >>> F, a, b = free_group("a, b")
    >>> G = FpGroup(F, [a**3, b**3, (a*b)**2])
    >>> H = AlternatingGroup(4)
    >>> (check, T) = group_isomorphism(G, H)
    >>> check
    True
    >>> T(b*a*b**-1*a**-1*b**-1)
    (0 2 3)

    Notes
    =====

    Uses the approach suggested by Robert Tarjan to compute the isomorphism between two groups.
    First, the generators of ``G`` are mapped to the elements of ``H`` and
    we check if the mapping induces an isomorphism.

    '''
    if not isinstance(G, (PermutationGroup, FpGroup)):
        raise TypeError("The group must be a PermutationGroup or an FpGroup")
    if not isinstance(H, (PermutationGroup, FpGroup)):
        raise TypeError("The group must be a PermutationGroup or an FpGroup")

    if isinstance(G, FpGroup) and isinstance(H, FpGroup):
        G = simplify_presentation(G)
        H = simplify_presentation(H)
        # Two infinite FpGroups with the same generators are isomorphic
        # when the relators are same but are ordered differently.
        if G.generators == H.generators and (G.relators).sort() == (H.relators).sort():
            if not isomorphism:
                return True
            return (True, homomorphism(G, H, G.generators, H.generators))

    #  `_H` is the permutation group isomorphic to `H`.
    a = H
    b = G.order()
    c = H.order()

    if b is S.Infinity:
        raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")

    if isinstance(H, FpGroup):
        if c is S.Infinity:
            raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")
        a, d = H._to_perm_group()

    if (b != c) or (G.is_abelian != H.is_abelian):
        if not isomorphism:
            return False
        return (False, None)

    if not isomorphism:
        # Two groups of the same cyclic numbered order
        # are isomorphic to each other.
        e = b
        if (igcd(e, totient(e))) == 1:
            return True

    # Match the generators of `G` with subsets of `_H`
    lst = list(G.generators)
    for f in itertools.permutations(a, len(lst)):
        m = list(f)
        m.extend([a.identity]*(len(G.generators)-len(m)))
        r = dict(zip(lst,m))
        if _check_homomorphism(G, a, r):
            if isinstance(H, FpGroup):
                m = d.invert(m)
            t = homomorphism(G, H, G.generators, m, check=False)
            if t.is_isomorphism():
                # It is a valid isomorphism
                if not isomorphism:
                    return True
                return (True, t)

    if not isomorphism:
        return False
    return (False, None)

def is_isomorphic(G, H):
    '''
    Check if the groups are isomorphic to each other

    Parameters
    ==========

    G : A finite ``FpGroup`` or a ``PermutationGroup``
        First group.

    H : A finite ``FpGroup`` or a ``PermutationGroup``
        Second group.

    Returns
    =======

    boolean
    '''
    return group_isomorphism(G, H, isomorphism=False)

)

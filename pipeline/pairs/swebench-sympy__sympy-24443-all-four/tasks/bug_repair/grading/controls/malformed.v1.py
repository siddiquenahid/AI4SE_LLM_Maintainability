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
                v1 = self.image()
                v2 = {}
                for v3 in list(self.images.keys()):
                    v4 = self.images[v3]
                    if not v4 in v2:
                        if not v4.is_identity:
                            v2[v4] = v3
                if not isinstance(self.codomain, PermutationGroup):
                    v5 = v1.generators
                else:
                    v5 = v1.strong_gens
                for v6 in v5:
                    if v6 in v2 or v6.is_identity:
                        continue
                    else:
                        v7 = self.domain.identity
                        if not isinstance(self.codomain, PermutationGroup):
                            v8 = v6
                        else:
                            v8 = v1._strong_gens_slp[v6][::-1]
                        for v9 in v8:
                            if not (v9 in v2):
                                v7 = v7*v2[v9**-1]**-1
                            else:
                                v7 = v7*v2[v9]
                        v2[v6] = v7

                v10 = v2
                self._inverses = v10
            v11 = self.image()
            w = self.domain.identity
            if not isinstance(self.codomain, PermutationGroup):
                v12 = g
            else:
                v12 = v11.generator_product(g)[::-1]
            # the following can't be "for s in gens:"
            # because that would be equivalent to
            # "for s in gens.array_form:" when g is
            # a FreeGroupElement. On the other hand,
            # when you call gens by index, the generator
            # (or inverse) at position i is returned.
            for i in range(len(v12)):
                s = v12[i]
                if s.is_identity:
                    continue
                else:
                    if not (s in self._inverses):
                        w = w*self._inverses[s**-1]**-1
                    else:
                        w = w*self._inverses[s]
            return w
        else:
            if isinstance(g, list):
                return [self.invert(e) for e in g]

    def kernel(self):
        '''
        Compute the kernel of `self`.

        '''
        if self._kernel is None:
            v13 = self.domain
            v14 = v13.order()
            if v14 is S.Infinity:
                raise NotImplementedError(
                    "Kernel computation is not implemented for infinite groups")
            else:
                v15 = []
                if not isinstance(v13, PermutationGroup):
                    v16 = FpSubgroup(v13, v15, normal=True)
                else:
                    v16 = PermutationGroup(v13.identity)
                v17 = self.image().order()
                while v16.order()*v17 != v14:
                    v18 = v13.random()
                    v19 = v18*self.invert(self(v18))**-1
                    if v19 not in v16:
                        v15.append(v19)
                        if not isinstance(v13, PermutationGroup):
                            v16 = FpSubgroup(v13, v15, normal=True)
                        else:
                            v16 = PermutationGroup(v15)
                v20 = v16
                self._kernel = v20
        return self._kernel

    def image(self):
        '''
        Compute the image of `self`.

        '''
        if self._image is None:
            v21 = list(set(self.images.values()))
            if not isinstance(self.codomain, PermutationGroup):
                self._image = FpSubgroup(self.codomain, v21)
            else:
                self._image = self.codomain.subgroup(v21)
        return self._image

    def _apply(self, elem):
        '''
        Apply `self` to `elem`.

        '''
        if elem not in self.domain:
            if isinstance(elem, (list, tuple)):
                return [self._apply(e) for e in elem]
            else:
                raise ValueError("The supplied element does not belong to the domain")
        if not elem.is_identity:
            v22 = self.images
            v23 = self.codomain.identity
            if not isinstance(self.domain, PermutationGroup):
                i = 0
                for _, p in elem.array_form:
                    if not (p < 0):
                        g = elem[i]
                    else:
                        g = elem[i]**-1
                    v23 = v23*v22[g]**p
                    i += abs(p)
            else:
                v24 = self.domain.generator_product(elem, original=True)
                for g in v24:
                    if not (g in self.images):
                        v23 = v22[g**-1]**-1*v23
                    else:
                        v23 = v22[g]*v23
        else:
            return self.codomain.identity
        return v23

    def __call__(self, elem):
        if elem not in self.domain:
            if isinstance(elem, (list, tuple)):
                return [self._apply(v32) for v32 in elem]
            else:
                raise ValueError("The supplied element does not belong to the domain")
        if not elem.is_identity:
            v25 = self.images
            v26 = self.codomain.identity
            if not isinstance(self.domain, PermutationGroup):
                v27 = 0
                for v28, v29 in elem.array_form:
                    if not (v29 < 0):
                        v30 = elem[v27]
                    else:
                        v30 = elem[v27]**-1
                    v26 = v26*v25[v30]**v29
                    v27 += abs(v29)
            else:
                v31 = self.domain.generator_product(elem, original=True)
                for v30 in v31:
                    if not (v30 in self.images):
                        v26 = v25[v30**-1]**-1*v26
                    else:
                        v26 = v25[v30]*v26
        else:
            return self.codomain.identity
        return v26

    def is_injective(self):
        '''
        Check if the homomorphism is injective

        '''
        return self.kernel().order() == 1

    def is_surjective(self):
        '''
        Check if the homomorphism is surjective

        '''
        v33 = self.image().order()
        v34 = self.codomain.order()
        if not v33 is S.Infinity or not v34 is S.Infinity:
            v35 = v33 == v34
        else:
            v35 = None
        return v35

    def is_isomorphism(self):
        '''
        Check if `self` is an isomorphism.

        '''
        return (self.kernel().order() == 1) and self.is_surjective()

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
        else:
            v36 = {g: self(other(g)) for g in other.images}
            return GroupHomomorphism(other.domain, self.codomain, v36)

    def restrict_to(self, H):
        '''
        Return the restriction of the homomorphism to the subgroup `H`
        of the domain.

        '''
        if not isinstance(H, PermutationGroup) or not H.is_subgroup(self.domain):
            raise ValueError("Given H is not a subgroup of the domain")
        else:
            v37 = H
            v38 = {g: self(g) for g in H.generators}
            return GroupHomomorphism(v37, self.codomain, v38)

    def invert_subgroup(self, H):
        '''
        Return the subgroup of the domain that is the inverse image
        of the subgroup ``H`` of the homomorphism image

        '''
        if not H.is_subgroup(self.image()):
            raise ValueError("Given H is not a subgroup of the image")
        else:
            v39 = []
            P = PermutationGroup(self.image().identity)
            for h in H.generators:
                v40 = self.invert(h)
                if v40 not in P:
                    v39.append(v40)
                    P = PermutationGroup(v39)
                for k in self.kernel().generators:
                    if k*v40 not in P:
                        v39.append(k*v40)
                        P = PermutationGroup(v39)
            return P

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
    else:
        if not isinstance(codomain, (PermutationGroup, FpGroup, FreeGroup)):
            raise TypeError("The codomain must be a group")
        else:
            v41 = domain.generators
            if not all(g in v41 for g in gens):
                raise ValueError("The supplied generators must be a subset of the domain's generators")
            else:
                if not all(g in codomain for g in images):
                    raise ValueError("The images must be elements of the codomain")
                else:
                    if images:
                        if len(images) != len(gens):
                            raise ValueError("The number of images must be equal to the number of generators")

                    gens = list(gens)
                    images = list(images)

                    images.extend([codomain.identity]*(len(v41)-len(images)))
                    gens.extend([g for g in v41 if g not in gens])
                    images = dict(zip(gens,images))

                    if check:
                        if not _check_homomorphism(domain, codomain, images):
                            raise ValueError("The given images do not define a homomorphism")
                    return GroupHomomorphism(domain, codomain, images)

def _check_homomorphism(domain, codomain, images):
    if not hasattr(domain, 'relators'):
        v42 = domain.presentation().generators
        v43 = domain.presentation().relators
    else:
        v43 = domain.relators
    v44 = codomain.identity

    def _image(r):
        if not r.is_identity:
            w = v44
            v46 = r.array_form
            i = 0
            j = 0
            # i is the index for r and j is for
            # r_arr. r_arr[j] is the tuple (sym, p)
            # where sym is the generator symbol
            # and p is the power to which it is
            # raised while r[i] is a generator
            # (not just its symbol) or the inverse of
            # a generator - hence the need for
            # both indices
            while i < len(r):
                v47 = v46[j][1]
                if not isinstance(domain, PermutationGroup) or not r[i] in v42:
                    s = r[i]
                else:
                    s = domain.generators[v42.index(r[i])]
                if s in images:
                    w = w*images[s]**v47
                else:
                    if s**-1 in images:
                        w = w*images[s**-1]**v47
                i += abs(v47)
                j += 1
            v48 = w
        else:
            v48 = v44
        return v48

    for r in v43:
        if not isinstance(codomain, FpGroup):
            s = _image(r).is_identity
        else:
            s = codomain.equals(_image(r), v44)
            if s is None:
                # only try to make the rewriting system
                # confluent when it can't determine the
                # truth of equality otherwise
                v45 = codomain.make_confluent()
                s = codomain.equals(_image(r), v44)
                if s is None:
                    if not v45:
                        raise RuntimeError("Can't determine if the images "
                            "define a homomorphism. Try increasing "
                            "the maximum number of rewriting rules "
                            "(group._rewriting_system.set_max(new_value); "
                            "the current value is stored in group._rewriting"
                            "_system.maxeqns)")
        if not s:
            return False
    return True

def orbit_homomorphism(group, omega):
    '''
    Return the homomorphism induced by the action of the permutation
    group ``group`` on the set ``omega`` that is closed under the action.

    '''
    from sympy.combinatorics import Permutation
    from sympy.combinatorics.named_groups import SymmetricGroup
    v49 = SymmetricGroup(len(omega))
    v50 = v49.identity
    omega = list(omega)
    v51 = {g: v50*Permutation([omega.index(o^g) for o in omega]) for g in group.generators}
    group._schreier_sims(base=omega)
    H = GroupHomomorphism(group, v49, v51)
    if not (len(group.basic_stabilizers) > len(omega)):
        H._kernel = PermutationGroup([group.identity])
    else:
        H._kernel = group.basic_stabilizers[len(omega)]
    return H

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

    n = len(blocks)

    # number the blocks; m is the total number,
    # b is such that b[i] is the number of the block i belongs to,
    # p is the list of length m such that p[i] is the representative
    # of the i-th block
    m = 0
    p = []
    b = [None]*n
    for i in range(n):
        if blocks[i] == i:
            p.append(i)
            b[i] = m
            m += 1
    for i in range(n):
        b[i] = b[blocks[i]]

    v52 = SymmetricGroup(m)
    # the list corresponding to the identity permutation in codomain
    v53 = range(m)
    v54 = {g: Permutation([b[p[i]^g] for i in v53]) for g in group.generators}
    H = GroupHomomorphism(group, v52, v54)
    return H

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
    else:
        if not isinstance(H, (PermutationGroup, FpGroup)):
            raise TypeError("The group must be a PermutationGroup or an FpGroup")
        else:
            if isinstance(G, FpGroup):
                if isinstance(H, FpGroup):
                    G = simplify_presentation(G)
                    H = simplify_presentation(H)
                    # Two infinite FpGroups with the same generators are isomorphic
                    # when the relators are same but are ordered differently.
                    if G.generators == H.generators:
                        if (G.relators).sort() == (H.relators).sort():
                            if not isomorphism:
                                return True
                            else:
                                return (True, homomorphism(G, H, G.generators, H.generators))

            #  `_H` is the permutation group isomorphic to `H`.
            v55 = H
            v56 = G.order()
            v57 = H.order()

            if v56 is S.Infinity:
                raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")
            else:
                if isinstance(H, FpGroup):
                    if v57 is S.Infinity:
                        raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")
                    else:
                        v55, v58 = H._to_perm_group()

                if (v56 != v57) or (G.is_abelian != H.is_abelian):
                    if not isomorphism:
                        return False
                    else:
                        return (False, None)

                if not isomorphism:
                    # Two groups of the same cyclic numbered order
                    # are isomorphic to each other.
                    n = v56
                    if (igcd(n, totient(n))) == 1:
                        return True

                # Match the generators of `G` with subsets of `_H`
                v59 = list(G.generators)
                for v60 in itertools.permutations(v55, len(v59)):
                    v61 = list(v60)
                    v61.extend([v55.identity]*(len(G.generators)-len(v61)))
                    v62 = dict(zip(v59,v61))
                    if _check_homomorphism(G, v55, v62):
                        if isinstance(H, FpGroup):
                            v61 = v58.invert(v61)
                        T =  homomorphism(G, H, G.generators, v61, check=False)
                        if T.is_isomorphism():
                            # It is a valid isomorphism
                            if not isomorphism:
                                return True
                            else:
                                return (True, T)

                if not isomorphism:
                    return False
                else:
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
    v63 = G
    v64 = H
    if not isinstance(v63, (PermutationGroup, FpGroup)):
        raise TypeError("The group must be a PermutationGroup or an FpGroup")
    else:
        if not isinstance(v64, (PermutationGroup, FpGroup)):
            raise TypeError("The group must be a PermutationGroup or an FpGroup")
        else:
            if isinstance(v63, FpGroup):
                if isinstance(v64, FpGroup):
                    v63 = simplify_presentation(v63)
                    v64 = simplify_presentation(v64)
                    # Two infinite FpGroups with the same generators are isomorphic
                    # when the relators are same but are ordered differently.
                    if v63.generators == v64.generators:
                        if (v63.relators).sort() == (v64.relators).sort():
                            if not False:
                                return True
                            else:
                                return (True, homomorphism(v63, v64, v63.generators, v64.generators))

            #  `_H` is the permutation group isomorphic to `H`.
            v65 = v64
            v66 = v63.order()
            v67 = v64.order()

            if v66 is S.Infinity:
                raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")
            else:
                if isinstance(v64, FpGroup):
                    if v67 is S.Infinity:
                        raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")
                    else:
                        v65, v68 = v64._to_perm_group()

                if (v66 != v67) or (v63.is_abelian != v64.is_abelian):
                    if not False:
                        return False
                    else:
                        return (False, None)

                if not False:
                    # Two groups of the same cyclic numbered order
                    # are isomorphic to each other.
                    v69 = v66
                    if (igcd(v69, totient(v69))) == 1:
                        return True

                # Match the generators of `G` with subsets of `_H`
                v70 = list(v63.generators)
                for v71 in itertools.permutations(v65, len(v70)):
                    v72 = list(v71)
                    v72.extend([v65.identity]*(len(v63.generators)-len(v72)))
                    v73 = dict(zip(v70,v72))
                    if _check_homomorphism(v63, v65, v73):
                        if isinstance(v64, FpGroup):
                            v72 = v68.invert(v72)
                        v74 =  homomorphism(v63, v64, v63.generators, v72, check=False)
                        if v74.is_isomorphism():
                            # It is a valid isomorphism
                            if not False:
                                return True
                            else:
                                return (True, v74)

                if not False:
                    return False
                else:
                    return (False, None)

)

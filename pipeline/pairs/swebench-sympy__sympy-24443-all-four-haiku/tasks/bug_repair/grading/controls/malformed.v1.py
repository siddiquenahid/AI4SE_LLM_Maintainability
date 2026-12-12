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
                img = self.image()
                inv = {}
                for x in list(self.images.keys()):
                    y = self.images[x]
                    if not (y in inv
                            or y.is_identity):
                        inv[y] = x
                if isinstance(self.codomain, PermutationGroup):
                    lst = img.strong_gens
                else:
                    lst = img.generators
                for m in lst:
                    if m in inv or m.is_identity:
                        continue
                    res = self.domain.identity
                    if isinstance(self.codomain, PermutationGroup):
                        tmp = img._strong_gens_slp[m][::-1]
                    else:
                        tmp = m
                    for val in tmp:
                        if val in inv:
                            res = res*inv[val]
                        else:
                            res = res*inv[val**-1]**-1
                    inv[m] = res
                self._inverses = inv
            img = self.image()
            acc = self.domain.identity
            if not isinstance(self.codomain, PermutationGroup):
                lst = g
            else:
                lst = img.generator_product(g)[::-1]
            # the following can't be "for s in gens:"
            # because that would be equivalent to
            # "for s in gens.array_form:" when g is
            # a FreeGroupElement. On the other hand,
            # when you call gens by index, the generator
            # (or inverse) at position i is returned.
            for n in range(len(lst)):
                t = lst[n]
                if t.is_identity:
                    continue
                else:
                    if t in self._inverses:
                        acc = acc*self._inverses[t]
                    else:
                        acc = acc*self._inverses[t**-1]**-1
            return acc
        else:
            if isinstance(g, list):
                return [self.invert(q) for q in g]

    def kernel(self):
        '''
        Compute the kernel of `self`.

        '''
        if self._kernel is None:
            grp = self.domain
            go = grp.order()
            if go is S.Infinity:
                raise NotImplementedError(
                    "Kernel computation is not implemented for infinite groups")
            else:
                lst = []
                if isinstance(grp, PermutationGroup):
                    t1 = PermutationGroup(grp.identity)
                else:
                    t1 = FpSubgroup(grp, lst, normal=True)
                n = self.image().order()
                while t1.order()*n != go:
                    t2 = grp.random()
                    t3 = t2*self.invert(self(t2))**-1
                    if t3 not in t1:
                        lst.append(t3)
                        if isinstance(grp, PermutationGroup):
                            t1 = PermutationGroup(lst)
                        else:
                            t1 = FpSubgroup(grp, lst, normal=True)
                self._kernel = t1
        return self._kernel


    def image(self):
        '''
        Compute the image of `self`.

        '''
        if self._image is None:
            vs = list(set(self.images.values()))
            if not isinstance(self.codomain, PermutationGroup):
                self._image = FpSubgroup(self.codomain, vs)
            else:
                self._image = self.codomain.subgroup(vs)
        return self._image

    def _apply(self, elem):
        '''
        Apply `self` to `elem`.

        '''
        if elem not in self.domain:
            if isinstance(elem, (list, tuple)):
                return [self._apply(c) for c in elem]
            else:
                raise ValueError("The supplied element does not belong to the domain")
        else:
            if elem.is_identity:
                return self.codomain.identity
            else:
                mp = self.images
                acc = self.codomain.identity
                if not isinstance(self.domain, PermutationGroup):
                    j = 0
                    for u, pw in elem.array_form:
                        if not (pw < 0):
                            z = elem[j]
                        else:
                            z = elem[j]**-1
                        acc = acc*mp[z]**pw
                        j += abs(pw)
                else:
                    lst = self.domain.generator_product(elem, original=True)
                    for x in lst:
                        if x not in self.images:
                            acc = mp[x**-1]**-1*acc
                        else:
                            acc = mp[x]*acc
            return acc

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
        a1 = self.image().order()
        a2 = self.codomain.order()
        if a1 is S.Infinity and a2 is S.Infinity:
            out = None
        else:
            out = a1 == a2
        return out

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
        else:
            d = {c: self(other(c)) for c in other.images}
            return GroupHomomorphism(other.domain, self.codomain, d)

    def restrict_to(self, H):
        '''
        Return the restriction of the homomorphism to the subgroup `H`
        of the domain.

        '''
        if not isinstance(H, PermutationGroup) or not H.is_subgroup(self.domain):
            raise ValueError("Given H is not a subgroup of the domain")
        else:
            dm = H
            mp = {c: self(c) for c in H.generators}
            return GroupHomomorphism(dm, self.codomain, mp)

    def invert_subgroup(self, H):
        '''
        Return the subgroup of the domain that is the inverse image
        of the subgroup ``H`` of the homomorphism image

        '''
        if not H.is_subgroup(self.image()):
            raise ValueError("Given H is not a subgroup of the image")
        else:
            lst = []
            pg = PermutationGroup(self.image().identity)
            for e in H.generators:
                f = self.invert(e)
                if f not in pg:
                    lst.append(f)
                    pg = PermutationGroup(lst)
                for w in self.kernel().generators:
                    if w*f not in pg:
                        lst.append(w*f)
                        pg = PermutationGroup(lst)
            return pg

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
            gs = domain.generators
            if not all(c in gs for c in gens):
                raise ValueError("The supplied generators must be a subset of the domain's generators")
            else:
                if not all(c in codomain for c in images):
                    raise ValueError("The images must be elements of the codomain")
                else:
                    if images:
                        if len(images) != len(gens):
                            raise ValueError("The number of images must be equal to the number of generators")
                    gens = list(gens)
                    images = list(images)
                    images.extend([codomain.identity]*(len(gs)-len(images)))
                    gens.extend([c for c in gs if c not in gens])
                    images = dict(zip(gens,images))
                    if check:
                        if not _check_homomorphism(domain, codomain, images):
                            raise ValueError("The given images do not define a homomorphism")
                    return GroupHomomorphism(domain, codomain, images)

def _check_homomorphism(domain, codomain, images):
    if not hasattr(domain, 'relators'):
        gl = domain.presentation().generators
        rl = domain.presentation().relators
    else:
        rl = domain.relators
    idn = codomain.identity

    def _image(r):
        if r.is_identity:
            rv = idn
        else:
            acc = idn
            ra = r.array_form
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
                pw = ra[m][1]
                if not isinstance(domain, PermutationGroup) or r[n] not in gl:
                    sy = r[n]
                else:
                    sy = domain.generators[gl.index(r[n])]
                if sy in images:
                    acc = acc*images[sy]**pw
                else:
                    if sy**-1 in images:
                        acc = acc*images[sy**-1]**pw
                n += abs(pw)
                m += 1
            rv = acc
        return rv

    for x in rl:
        if not isinstance(codomain, FpGroup):
            t = _image(x).is_identity
        else:
            t = codomain.equals(_image(x), idn)
            if t is None:
                # only try to make the rewriting system
                # confluent when it can't determine the
                # truth of equality otherwise
                ok = codomain.make_confluent()
                t = codomain.equals(_image(x), idn)
                if t is None:
                    if not ok:
                        raise RuntimeError("Can't determine if the images "
                            "define a homomorphism. Try increasing "
                            "the maximum number of rewriting rules "
                            "(group._rewriting_system.set_max(new_value); "
                            "the current value is stored in group._rewriting"
                            "_system.maxeqns)")
        if not t:
            return False
    return True

def orbit_homomorphism(group, omega):
    '''
    Return the homomorphism induced by the action of the permutation
    group ``group`` on the set ``omega`` that is closed under the action.

    '''
    from sympy.combinatorics import Permutation
    from sympy.combinatorics.named_groups import SymmetricGroup
    cd = SymmetricGroup(len(omega))
    idn = cd.identity
    omega = list(omega)
    mp = {x: idn*Permutation([omega.index(y^x) for y in omega]) for x in group.generators}
    group._schreier_sims(base=omega)
    hm = GroupHomomorphism(group, cd, mp)
    if not (len(group.basic_stabilizers) > len(omega)):
        hm._kernel = PermutationGroup([group.identity])
    else:
        hm._kernel = group.basic_stabilizers[len(omega)]
    return hm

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

    cnt = len(blocks)

    # number the blocks; m is the total number,
    # b is such that b[i] is the number of the block i belongs to,
    # p is the list of length m such that p[i] is the representative
    # of the i-th block
    tot = 0
    q = []
    bb = [None]*cnt
    for a in range(cnt):
        if blocks[a] == a:
            q.append(a)
            bb[a] = tot
            tot += 1
    for a in range(cnt):
        bb[a] = bb[blocks[a]]

    cd = SymmetricGroup(tot)
    # the list corresponding to the identity permutation in codomain
    rg = range(tot)
    mp = {x: Permutation([bb[q[y]^x] for y in rg]) for x in group.generators}
    hm = GroupHomomorphism(group, cd, mp)
    return hm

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
                            ga = G.generators
                            ia = H.generators
                            if not isinstance(G, (PermutationGroup, FpGroup, FreeGroup)):
                                raise TypeError("The domain must be a group")
                            if not isinstance(H, (PermutationGroup, FpGroup, FreeGroup)):
                                raise TypeError("The codomain must be a group")
                            gs = G.generators
                            if not all(c in gs for c in ga):
                                raise ValueError("The supplied generators must be a subset of the domain's generators")
                            if not all(c in H for c in ia):
                                raise ValueError("The images must be elements of the codomain")
                            if ia:
                                if len(ia) != len(ga):
                                    raise ValueError("The number of images must be equal to the number of generators")
                            ga = list(ga)
                            ia = list(ia)
                            ia.extend([H.identity]*(len(gs)-len(ia)))
                            ga.extend([c for c in gs if c not in ga])
                            ia = dict(zip(ga, ia))
                            if not _check_homomorphism(G, H, ia):
                                raise ValueError("The given images do not define a homomorphism")
                            tt = GroupHomomorphism(G, H, ia)
                            return (True, tt)
            #  `_H` is the permutation group isomorphic to `H`.
            pg = H
            go = G.order()
            ho = H.order()

            if go is S.Infinity:
                raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")

            if isinstance(H, FpGroup):
                if ho is S.Infinity:
                    raise NotImplementedError("Isomorphism methods are not implemented for infinite groups.")
                pg, hi = H._to_perm_group()

            if (go != ho) or (G.is_abelian != H.is_abelian):
                if not isomorphism:
                    return False
                return (False, None)

            if not isomorphism:
                # Two groups of the same cyclic numbered order
                # are isomorphic to each other.
                z = go
                if (igcd(z, totient(z))) == 1:
                    return True

            # Match the generators of `G` with subsets of `_H`
            lst = list(G.generators)
            for sb in itertools.permutations(pg, len(lst)):
                mp = list(sb)
                mp.extend([pg.identity]*(len(G.generators)-len(mp)))
                mq = dict(zip(lst,mp))
                if _check_homomorphism(G, pg, mq):
                    if isinstance(H, FpGroup):
                        mp = hi.invert(mp)
                    ga = G.generators
                    ia = mp
                    if not isinstance(G, (PermutationGroup, FpGroup, FreeGroup)):
                        raise TypeError("The domain must be a group")
                    if not isinstance(H, (PermutationGroup, FpGroup, FreeGroup)):
                        raise TypeError("The codomain must be a group")
                    gs = G.generators
                    if not all(c in gs for c in ga):
                        raise ValueError("The supplied generators must be a subset of the domain's generators")
                    if not all(c in H for c in ia):
                        raise ValueError("The images must be elements of the codomain")
                    if ia:
                        if len(ia) != len(ga):
                            raise ValueError("The number of images must be equal to the number of generators")
                    ga = list(ga)
                    ia = list(ia)
                    ia.extend([H.identity]*(len(gs)-len(ia)))
                    ga.extend([c for c in gs if c not in ga])
                    ia = dict(zip(ga, ia))
                    tt = GroupHomomorphism(G, H, ia)
                    if tt.is_isomorphism():
                        # It is a valid isomorphism
                        if not isomorphism:
                            return True
                        else:
                            return (True, tt)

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
    return group_isomorphism(G, H, isomorphism=False)

)

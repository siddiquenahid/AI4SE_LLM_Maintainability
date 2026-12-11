def cycle_equality(c1, c2):
    """
    Takes two lists, c1 and c2, and returns True if the two lists represent the same cycle within a permutation group. 
    """
    if len(c1) != len(c2):
        return False
    v1 = c2.index(c1[0]) if c1[0] in c2 else -1

    if v1 == -1:
        return False
    return c1 == c2[v1:] + c2[:v1]

def permutation_equality(p1, p2):
    if len(p1) != len(p2):
        return False
    v2 = set()
    for v3 in p1:
        for v4, v5 in enumerate(p2):
            if v4 not in v2 and cycle_equality(v3, v5):
                v2.add(v4)
                break
        else:
            return False
    return True

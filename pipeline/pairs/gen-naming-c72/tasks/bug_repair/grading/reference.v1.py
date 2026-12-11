def find_cycles(permutation):

    permutation = [0] + permutation
    v1 = []
    v2 = set()

    for i in range(len(permutation)):

        if i not in v2:
            v3 = []
            v4 = i

            while v4 not in v2:
                v2.add(v4)
                v3.append(v4)
                v4 = permutation[v4]

            if v3:
                v1.append(v3)

    return v1[1:]
def count_up_to(n):
    v1 = []
    for i in range(2, n):
        v2 = True
        for j in range(2, i):
            if j % i == 0:
                v2 = False
                break
        if v2:
            v1.append(i)
    return v1


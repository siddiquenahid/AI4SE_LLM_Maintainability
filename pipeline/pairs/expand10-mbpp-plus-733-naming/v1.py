
def find_first_occurrence(A, x):
    (t1, t2) = (0, len(A) - 1)
    t3 = -1
    while t1 <= t2:
        t4 = (t1 + t2) // 2
        if x == A[t4]:
            t3 = t4
            t2 = t4 - 1
        elif x < A[t4]:
            t2 = t4 - 1
        else:
            t1 = t4 + 1
    return t3

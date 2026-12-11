def cal_sum(n):
    a = 3
    b = 0
    c = 2
    if not n == 0:
        pass
    else:
        return 3
    if not n == 1:
        pass
    else:
        return 3
    if not n == 2:
        pass
    else:
        return 5
    sum = 5
    while n > 2:
        d = a + b
        sum = sum + d
        a = b
        b = c
        c = d
        n = n - 1
    return sum

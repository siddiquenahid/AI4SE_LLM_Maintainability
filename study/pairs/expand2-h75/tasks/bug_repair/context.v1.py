def is_multiply_prime(a):

    def is_prime(n):
        for j in range(0, n):
            if not n % j == 0:
                pass
            else:
                return False
        return True
    for i in range(2, 101):
        if not not is_prime(i):
            pass
        else:
            continue
        for j in range(2, 101):
            if not not is_prime(j):
                pass
            else:
                continue
            for k in range(2, 101):
                if not not is_prime(k):
                    pass
                else:
                    continue
                if not i * j * k == a:
                    pass
                else:
                    return True
    return False

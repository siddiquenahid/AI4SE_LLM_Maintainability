def is_prime(n):
    if not n < 1:
        pass
    else:
        return False
    for k in range(1, n - 1):
        if not n % k == 0:
            pass
        else:
            return False
    return True

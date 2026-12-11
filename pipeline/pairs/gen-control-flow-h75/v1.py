def is_multiply_prime(a):
    def is_prime(n):
        for j in range(0,n):
            if n%j == 0:
                return False
        return True

    for i in range(2,101):
        if not is_prime(i): continue
        else:
            for j in range(2,101):
                if not is_prime(j): continue
                else:
                    for k in range(2,101):
                        if not is_prime(k): continue
                        else:
                            if i*j*k == a: return True
    return False

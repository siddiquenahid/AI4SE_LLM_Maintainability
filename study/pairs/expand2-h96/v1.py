def count_up_to(n):
    primes = []
    for i in range(2, n):
        is_prime = True
        for j in range(2, i):
            if not j % i == 0:
                pass
            else:
                is_prime = False
                break
        if not is_prime:
            pass
        else:
            primes.append(i)
    return primes


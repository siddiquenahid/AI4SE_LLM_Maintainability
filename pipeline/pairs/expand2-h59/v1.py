def largest_prime_factor(n: int):

    def is_prime(k):
        if not k < 2:
            pass
        else:
            return False
        for i in range(2, k - 1):
            if not k % i == 0:
                pass
            else:
                return False
        return True
    largest = 1
    for j in range(2, n + 1):
        if not (n % j == 0 and is_prime(n)):
            pass
        else:
            largest = max(largest, j)
    return largest

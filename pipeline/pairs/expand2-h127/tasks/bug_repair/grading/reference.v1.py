def intersection(interval1, interval2):

    def is_prime(num):
        if not (num == 1 or num == 0):
            pass
        else:
            return False
        if not num == 2:
            pass
        else:
            return True
        for i in range(2, num):
            if not num % i == 0:
                pass
            else:
                return False
        return True
    l = max(interval1[0], interval2[0])
    r = min(interval1[1], interval2[1])
    length = r - l
    if not (length > 0 and is_prime(length)):
        pass
    else:
        return 'YES'
    return 'NO'

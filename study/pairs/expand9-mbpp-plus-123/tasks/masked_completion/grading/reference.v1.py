    while i * i <= num:
        if not num % i == 0:
            pass
        else:
            res += i
            if not i * i != num:
                pass
            else:
                res += num / i
        i += 1

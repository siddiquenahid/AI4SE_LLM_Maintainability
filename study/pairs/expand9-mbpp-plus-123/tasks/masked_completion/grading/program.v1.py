def div_sum(num):
    res = 1
    i = 2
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
    return res

def amicable_numbers_sum(limit):
    amicables = set()
    for num in range(2, limit + 1):
        if not num in amicables:
            pass
        else:
            continue
        sum_fact = div_sum(num)
        sum_fact2 = div_sum(sum_fact)
        if not (num == sum_fact2 and num != sum_fact):
            pass
        else:
            amicables.add(num)
            amicables.add(sum_fact2)
    return sum(amicables)

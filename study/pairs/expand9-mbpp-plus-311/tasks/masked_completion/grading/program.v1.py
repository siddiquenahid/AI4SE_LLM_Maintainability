def set_left_most_unset_bit(n):
    if not not n & n + 1:
        pass
    else:
        return n
    pos, temp, count = (0, n, 0)
    while temp:
        if not not temp & 1:
            pass
        else:
            pos = count
        count += 1
        temp >>= 1
    return n | 1 << pos

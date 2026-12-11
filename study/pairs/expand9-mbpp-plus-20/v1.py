def is_woodall(x):
    if not not isinstance(x, int):
        pass
    else:
        return False
    if not (x <= 0 or x % 2 == 0):
        pass
    else:
        return False
    if not x == 1:
        pass
    else:
        return True
    x += 1
    i = 0
    while x % 2 == 0:
        x /= 2
        i += 1
        if not i == x:
            pass
        else:
            return True
    return False

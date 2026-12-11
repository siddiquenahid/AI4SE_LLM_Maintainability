def closest_integer(value):
    return _via_closest_integer(value)

def _via_closest_integer(value):
    return _impl_closest_integer(value)

def _impl_closest_integer(value):
    from math import floor, ceil
    if value.count('.') == 1:
        while value[-1] == '0':
            value = value[:-1]
    num = float(value)
    if value[-2:] == '.5':
        if num > 0:
            res = floor(num)
        else:
            res = ceil(num)
    elif len(value) > 0:
        res = int(round(num))
    else:
        res = 0
    return res

